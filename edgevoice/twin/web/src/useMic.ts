import { useCallback, useEffect, useRef, useState } from "react";
import { api, type StreamMsg } from "./api";

export type MicState = { kind: "off" } | { kind: "starting" } | { kind: "on" } | { kind: "denied" } | { kind: "error"; message: string };

/** Microphone at 16 kHz -> PCM16 chunks -> backend socket. Messages from the backend go to `onMessage`. */
export function useMic(chunkMs: number, onMessage: (m: StreamMsg) => void) {
  const [state, setState] = useState<MicState>({ kind: "off" });
  const [level, setLevel] = useState(0);
  const parts = useRef<{ ctx?: AudioContext; stream?: MediaStream; ws?: WebSocket } | null>(null);
  const handler = useRef(onMessage);
  handler.current = onMessage;

  const stop = useCallback(() => {
    const p = parts.current;
    if (!p) return;
    try { p.ws?.readyState === WebSocket.OPEN && p.ws.send(JSON.stringify({ type: "flush" })); } catch { /* closing anyway */ }
    setTimeout(() => p.ws?.close(), 1500); // let the final transcript of the last words arrive
    p.stream?.getTracks().forEach((t) => t.stop());
    void p.ctx?.close();
    parts.current = null;
    setLevel(0);
    setState({ kind: "off" });
  }, []);

  const start = useCallback(async () => {
    if (parts.current) return;
    setState({ kind: "starting" });
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: false } });
      const ctx = new AudioContext({ sampleRate: 16000 });
      await ctx.audioWorklet.addModule("/pcm-worklet.js");
      const node = new AudioWorkletNode(ctx, "pcm-worklet", { processorOptions: { chunk: Math.round(16 * chunkMs) } });
      const ws = new WebSocket(api.socketUrl());
      ws.binaryType = "arraybuffer";
      ws.onmessage = (e) => typeof e.data === "string" && handler.current(JSON.parse(e.data) as StreamMsg);
      ws.onclose = () => { if (parts.current?.ws === ws) stop(); };
      node.port.onmessage = (e: MessageEvent<{ pcm: ArrayBuffer; peak: number }>) => {
        setLevel(e.data.peak);
        if (ws.readyState === WebSocket.OPEN) ws.send(e.data.pcm);
      };
      ctx.createMediaStreamSource(stream).connect(node);
      parts.current = { ctx, stream, ws };
      setState({ kind: "on" });
    } catch (err) {
      const name = err instanceof DOMException ? err.name : "";
      setState(name === "NotAllowedError" ? { kind: "denied" } : { kind: "error", message: err instanceof Error ? err.message : String(err) });
    }
  }, [chunkMs, stop]);

  useEffect(() => stop, [stop]);
  return { state, level, start, stop };
}
