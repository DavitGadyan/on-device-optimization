import { useCallback, useEffect, useRef, useState } from "react";
import type { InferenceResult } from "@edge/ui-kit";
import { detectSocketUrl, type DetectMessage } from "./api";

export type Link = "connecting" | "open" | "offline";

export interface FrameReading {
  result: InferenceResult;
  /** Size of the frame the detections refer to. */
  sourceSize: { width: number; height: number };
  /** Browser: grab the frame and JPEG-encode it, plus the server's JPEG decode. */
  captureMs: number;
  /** Browser: from the answer arriving to the boxes being painted. */
  overlayMs: number | null;
  /** Twin only: browser-to-container round trip minus the server's own work. */
  transportMs: number;
}

interface Pending {
  sentAt: number;
  encodeMs: number;
  sourceSize: { width: number; height: number };
  resolve: (reading: FrameReading) => void;
  reject: (error: Error) => void;
}

/** Sends frames to the twin backend one at a time and returns the measured reading for each. */
export function useDetector(enabled: boolean) {
  const [link, setLink] = useState<Link>(enabled ? "connecting" : "offline");
  const socketRef = useRef<WebSocket | null>(null);
  const pendingRef = useRef<Pending | null>(null);
  const frameIdRef = useRef(0);
  const configRef = useRef({ conf: 0.25 });

  useEffect(() => {
    if (!enabled) return;
    let closed = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let failures = 0; // consecutive closes without a successful open

    const connect = () => {
      setLink((prev) => (prev === "open" ? prev : "connecting"));
      const socket = new WebSocket(detectSocketUrl());
      socket.binaryType = "arraybuffer";
      socketRef.current = socket;
      socket.onopen = () => {
        failures = 0;
        setLink("open");
        socket.send(JSON.stringify({ type: "config", ...configRef.current }));
      };
      socket.onmessage = (event) => {
        const pending = pendingRef.current;
        if (!pending || typeof event.data !== "string") return;
        pendingRef.current = null;
        const received = performance.now();
        const message = JSON.parse(event.data) as DetectMessage | { error: string };
        if ("error" in message) {
          pending.reject(new Error(message.error));
          return;
        }
        pending.resolve({
          result: message.result,
          sourceSize: pending.sourceSize,
          captureMs: pending.encodeMs + message.decode_ms,
          overlayMs: null,
          transportMs: Math.max(received - pending.sentAt - message.server_total_ms, 0),
        });
      };
      socket.onclose = () => {
        pendingRef.current?.reject(new Error("The twin backend closed the connection."));
        pendingRef.current = null;
        if (closed) return;
        failures += 1;
        // One drop is a reconnect, not an outage: report offline only when reconnecting keeps failing.
        setLink(failures >= 2 ? "offline" : "connecting");
        retry = setTimeout(connect, failures === 1 ? 300 : 2000);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      socketRef.current?.close();
    };
  }, [enabled]);

  const setConfidence = useCallback((conf: number) => {
    configRef.current = { conf };
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: "config", conf }));
  }, []);

  /** Encode a drawable as JPEG and run it through the model. Rejects if a frame is already in flight. */
  const detect = useCallback(
    async (source: CanvasImageSource, width: number, height: number, canvas: HTMLCanvasElement): Promise<FrameReading> => {
      const socket = socketRef.current;
      if (!socket || socket.readyState !== WebSocket.OPEN) throw new Error("The twin backend is not connected.");
      if (pendingRef.current) throw new Error("busy");
      const started = performance.now();
      canvas.width = width;
      canvas.height = height;
      canvas.getContext("2d")!.drawImage(source, 0, 0, width, height);
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
      if (!blob) throw new Error("The browser could not encode the frame.");
      const buffer = await blob.arrayBuffer();
      const encodeMs = performance.now() - started;
      // The socket can close while the frame is being encoded.
      if (socket !== socketRef.current || socket.readyState !== WebSocket.OPEN) {
        throw new Error("The twin backend is not connected.");
      }
      return new Promise<FrameReading>((resolve, reject) => {
        pendingRef.current = { sentAt: performance.now(), encodeMs, sourceSize: { width, height }, resolve, reject };
        frameIdRef.current += 1;
        socket.send(buffer);
      });
    },
    [],
  );

  return { link, detect, setConfidence };
}
