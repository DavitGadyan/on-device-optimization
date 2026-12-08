import { useCallback, useEffect, useRef, useState } from "react";

export type CameraState =
  | { kind: "off" }
  | { kind: "starting" }
  | { kind: "on" }
  | { kind: "denied" }
  | { kind: "unavailable"; reason: string };

/** Browser camera with the lifecycle the Android app also handles: permission, tab hidden, device lost. */
export function useCamera() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [state, setState] = useState<CameraState>({ kind: "off" });

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setState({ kind: "off" });
  }, []);

  const start = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      setState({ kind: "unavailable", reason: "This browser has no camera access. Open the twin on localhost or over HTTPS." });
      return;
    }
    setState({ kind: "starting" });
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "environment" },
        audio: false,
      });
      streamRef.current = stream;
      stream.getVideoTracks()[0]?.addEventListener("ended", () => {
        streamRef.current = null;
        setState({ kind: "unavailable", reason: "The camera was disconnected." });
      });
      const video = videoRef.current;
      if (video) {
        video.srcObject = stream;
        await video.play();
      }
      setState({ kind: "on" });
    } catch (error) {
      const name = error instanceof DOMException ? error.name : "";
      if (name === "NotAllowedError" || name === "SecurityError") setState({ kind: "denied" });
      else if (name === "NotFoundError") setState({ kind: "unavailable", reason: "No camera was found on this machine." });
      else if (name === "NotReadableError") setState({ kind: "unavailable", reason: "The camera is in use by another application." });
      else setState({ kind: "unavailable", reason: error instanceof Error ? error.message : "The camera could not be started." });
    }
  }, []);

  useEffect(() => () => streamRef.current?.getTracks().forEach((track) => track.stop()), []);

  return { videoRef, state, start, stop };
}
