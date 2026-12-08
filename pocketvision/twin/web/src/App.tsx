import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button, median, percentile, type Detection } from "@edge/ui-kit";
import { api, type BenchmarksResponse, type ModelsResponse } from "./api";
import { Screen, type StageTimings } from "./Screen";
import { P95_MIN_FRAMES, Sections, type SessionSummary } from "./Sections";
import { saveAnnotatedFrame } from "./saveFrame";
import { useCamera } from "./useCamera";
import { useDetector, type FrameReading } from "./useDetector";

export const SAMPLE_SRC = "/plates/feed.png";
const MAX_SEND_WIDTH = 960;
const RUNTIME_LABEL: Record<string, string> = { tflite: "LiteRT", onnx: "ONNX Runtime", ncnn: "NCNN" };

const NO_TIMINGS: StageTimings = { captureMs: null, letterboxMs: null, inferenceMs: null, decodeMs: null, overlayMs: null };

// The layout fixture exists only in development builds: the dynamic import sits
// behind a compile-time constant, so production bundles do not contain it.
const FixtureApp = import.meta.env.DEV ? lazy(() => import("./fixtures/FixtureApp")) : null;

export function App() {
  if (FixtureApp && new URLSearchParams(location.search).get("fixture") === "comp") {
    return (
      <Suspense fallback={null}>
        <FixtureApp />
      </Suspense>
    );
  }
  return <LiveApp />;
}

function LiveApp() {
  const detector = useDetector(true);
  const camera = useCamera();
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [benchmarks, setBenchmarks] = useState<BenchmarksResponse | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reading, setReading] = useState<FrameReading | null>(null);
  const [frameError, setFrameError] = useState<string | null>(null);
  const [confidence, setConfidence] = useState(0.25);
  const [frozen, setFrozen] = useState(false);
  const [hidden, setHidden] = useState<ReadonlySet<string>>(new Set());
  const [seen, setSeen] = useState<readonly string[]>([]);
  const [switching, setSwitching] = useState(false);
  const [benchmarking, setBenchmarking] = useState(false);
  const [sessionTick, setSessionTick] = useState(0);

  const sampleRef = useRef<HTMLImageElement>(null);
  const scratchRef = useRef<HTMLCanvasElement | null>(null);
  const sessionRef = useRef({ startedAt: 0, frames: 0, inference: [] as number[], peak: new Map<string, number>() });

  const { detect } = detector; // stable; the detector object itself is new on every render
  const cameraOn = camera.state.kind === "on";
  const online = detector.link === "open";
  const scratch = () => (scratchRef.current ??= document.createElement("canvas"));

  const refresh = useCallback(async () => {
    try {
      const [m, b] = await Promise.all([api.models(), api.benchmarks()]);
      setModels(m);
      setBenchmarks(b);
      setLoadError(null);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : String(error));
    }
  }, []);

  useEffect(() => {
    if (online) void refresh();
  }, [online, refresh]);

  const accept = useCallback((next: FrameReading) => {
    const received = performance.now();
    const session = sessionRef.current;
    if (session.frames === 0) session.startedAt = Date.now();
    session.frames += 1;
    session.inference.push(next.result.inference_latency_ms);
    if (session.inference.length > 5000) session.inference.shift();
    const counts = new Map<string, number>();
    for (const det of next.result.detections) counts.set(det.class_name, (counts.get(det.class_name) ?? 0) + 1);
    for (const [name, count] of counts) session.peak.set(name, Math.max(session.peak.get(name) ?? 0, count));
    setSeen((prev) => {
      const fresh = [...counts.keys()].filter((name) => !prev.includes(name));
      return fresh.length ? [...prev, ...fresh].sort() : prev;
    });
    setFrameError(null);
    setReading(next);
    // Overlay cost: from the answer arriving to the first paint that shows its boxes.
    requestAnimationFrame(() => {
      const overlayMs = performance.now() - received;
      setReading((current) => (current === next ? { ...next, overlayMs } : current));
    });
  }, []);

  const runOnce = useCallback(
    async (source: HTMLImageElement | HTMLVideoElement) => {
      const width = source instanceof HTMLVideoElement ? source.videoWidth : source.naturalWidth;
      const height = source instanceof HTMLVideoElement ? source.videoHeight : source.naturalHeight;
      if (!width || !height) return;
      const scale = Math.min(1, MAX_SEND_WIDTH / width);
      try {
        accept(await detect(source, Math.round(width * scale), Math.round(height * scale), scratch()));
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        if (message !== "busy") setFrameError(message);
      }
    },
    [accept, detect],
  );

  // Sample image: one frame whenever something that changes the answer changes.
  const activeModel = models?.active ?? null;
  useEffect(() => {
    if (!online || cameraOn || !activeModel) return;
    const img = sampleRef.current;
    if (!img) return;
    if (img.complete && img.naturalWidth) void runOnce(img);
    else img.addEventListener("load", () => void runOnce(img), { once: true });
  }, [online, cameraOn, activeModel, confidence, runOnce]);

  // Camera: one frame in flight at a time, as fast as the model answers.
  useEffect(() => {
    if (!online || !cameraOn || frozen || !activeModel) return;
    let stopped = false;
    const video = camera.videoRef.current;
    const loop = async () => {
      while (!stopped) {
        if (video && video.readyState >= 2 && !document.hidden) await runOnce(video);
        await new Promise((resolve) => requestAnimationFrame(resolve));
      }
    };
    void loop();
    return () => {
      stopped = true;
    };
  }, [online, cameraOn, frozen, activeModel, camera.videoRef, runOnce]);

  useEffect(() => {
    detector.setConfidence(confidence);
  }, [confidence, detector]);

  useEffect(() => {
    const timer = setInterval(() => setSessionTick((tick) => tick + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const toggleFreeze = () => {
    const video = camera.videoRef.current;
    if (!video) return;
    if (frozen) {
      void video.play();
      setFrozen(false);
    } else {
      video.pause();
      setFrozen(true);
      void runOnce(video); // boxes for exactly the frame left on screen
    }
  };

  const stopCamera = () => {
    camera.stop();
    setFrozen(false);
    setReading(null);
  };

  const selectModel = async (artifact: string) => {
    setSwitching(true);
    try {
      setModels(await api.selectModel(artifact));
      sessionRef.current = { startedAt: 0, frames: 0, inference: [], peak: new Map() };
      setLoadError(null);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : String(error));
    } finally {
      setSwitching(false);
    }
  };

  const runBenchmark = async () => {
    setBenchmarking(true);
    try {
      await api.runTwinBenchmark();
      await refresh();
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : String(error));
    } finally {
      setBenchmarking(false);
    }
  };

  const detections: Detection[] = useMemo(
    () => (reading?.result.detections ?? []).filter((det) => !hidden.has(det.class_name)),
    [reading, hidden],
  );

  const activeEntry = models?.models.find((entry) => entry.artifact === models.active) ?? null;
  const identity = activeEntry
    ? [
        activeEntry.meta.model_name,
        RUNTIME_LABEL[activeEntry.meta.format] ?? activeEntry.meta.format,
        activeEntry.meta.precision,
        (() => {
          const [h, w] = activeEntry.meta.layout === "NHWC" ? activeEntry.meta.input_shape.slice(1, 3) : activeEntry.meta.input_shape.slice(2, 4);
          return `${w} x ${h}`;
        })(),
      ]
    : [];

  const timings: StageTimings = reading
    ? {
        captureMs: reading.captureMs,
        letterboxMs: reading.result.preprocess_latency_ms,
        inferenceMs: reading.result.inference_latency_ms,
        decodeMs: reading.result.postprocess_latency_ms,
        overlayMs: reading.overlayMs,
      }
    : NO_TIMINGS;

  const session = sessionRef.current;
  const summary: SessionSummary = useMemo(
    () => ({
      frames: session.frames,
      elapsedS: session.frames ? (Date.now() - session.startedAt) / 1000 : 0,
      inferenceMedianMs: median(session.inference),
      inferenceP95Ms: session.inference.length >= P95_MIN_FRAMES ? percentile(session.inference, 95) : null,
      samples: session.inference.length,
      peak: [...session.peak.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])),
      transportMs: reading?.transportMs ?? null,
      modelVersion: activeEntry?.meta.model_version ?? null,
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [sessionTick, reading, activeEntry],
  );

  let feedSlot = null;
  if (detector.link !== "open") {
    feedSlot = (
      <div className="pv-feed-message" role="status">
        <strong>{detector.link === "connecting" ? "Connecting to the twin backend" : "The twin backend is not running"}</strong>
        {detector.link === "offline" && (
          <p>
            Start it with <code>foundation/scripts/dc up pocketvision-twin</code>. This page reconnects by itself.
          </p>
        )}
      </div>
    );
  } else if (models && models.models.length === 0) {
    feedSlot = (
      <div className="pv-feed-message" role="status">
        <strong>No exported models found</strong>
        <p>
          Run <code>foundation/scripts/export_models.sh</code> to produce the LiteRT artifacts, then reload.
        </p>
      </div>
    );
  } else if (camera.state.kind === "denied") {
    feedSlot = (
      <div className="pv-feed-message" role="alert">
        <strong>Camera permission was refused</strong>
        <p>Allow the camera for this page in the browser's site settings, then try again. The sample image keeps working without it.</p>
        <Button tone="dark" onClick={() => void camera.start()}>Try again</Button>
      </div>
    );
  } else if (camera.state.kind === "unavailable") {
    feedSlot = (
      <div className="pv-feed-message" role="alert">
        <strong>Camera unavailable</strong>
        <p>{camera.state.reason}</p>
        <Button tone="dark" onClick={() => void camera.start()}>Try again</Button>
      </div>
    );
  } else if (frameError) {
    feedSlot = (
      <div className="pv-feed-message" role="alert">
        <strong>That frame could not be processed</strong>
        <p>{frameError}</p>
      </div>
    );
  }

  const mode = !online
    ? detector.link === "connecting" ? "connecting" : "backend offline"
    : cameraOn
      ? frozen ? "frame frozen" : "live camera"
      : "sample image";
  // Short visible form; the full sentence is the accessible name.
  const modeShort = !online ? (detector.link === "connecting" ? "connecting" : "offline") : cameraOn ? (frozen ? "frozen" : "live") : "sample";
  // Green whenever the backend answers with a model loaded; a ring only while not connected yet.
  const pillTone = detector.link === "offline" ? "error" : !online || !activeModel ? "idle" : frozen ? "idle" : "live";
  const pillTitle = `Desktop twin, ${mode}`;
  const stripLabel = reading
    ? `Last frame, ${cameraOn ? (frozen ? "frozen" : "live camera") : "sample image"}. Model warmed with 10 runs on load.`
    : undefined;

  return (
    <Screen
      identity={identity}
      pillTone={pillTone}
      pillTitle={pillTitle}
      pillLabel={`Twin · ${modeShort}`}
      stripLabel={stripLabel}
      media={
        <>
          <img ref={sampleRef} src={SAMPLE_SRC} alt="" hidden={cameraOn || camera.state.kind === "starting"} />
          <video ref={camera.videoRef} muted playsInline hidden={!cameraOn} />
        </>
      }
      sourceSize={reading?.sourceSize ?? null}
      detections={detections}
      timings={timings}
      feedSlot={feedSlot}
      countsEmpty={reading ? undefined : "Counts appear once the first frame has been processed."}
    >
      <div className="pv-controls">
        <div className="pv-controls__group">
          {cameraOn ? (
            <Button onClick={stopCamera}>Stop camera</Button>
          ) : (
            <Button onClick={() => void camera.start()} disabled={!online} busy={camera.state.kind === "starting"}>
              {camera.state.kind === "starting" ? "Starting camera" : "Start camera"}
            </Button>
          )}
          <Button onClick={toggleFreeze} disabled={!cameraOn} pressed={frozen}>
            {frozen ? "Resume" : "Freeze frame"}
          </Button>
          <Button
            disabled={!reading}
            onClick={() => {
              const source = cameraOn ? camera.videoRef.current : sampleRef.current;
              if (source && reading) saveAnnotatedFrame(source, reading.sourceSize, detections);
            }}
          >
            Save annotated frame
          </Button>
        </div>
        <div className="pv-controls__spacer" />
        <label className="pv-field">
          <span>
            Confidence <output>{confidence.toFixed(2)}</output>
          </span>
          <input type="range" min={0.05} max={0.95} step={0.05} value={confidence} onChange={(event) => setConfidence(Number(event.target.value))} />
        </label>
        <label className="pv-field">
          <span>Model variant</span>
          <select value={models?.active ?? ""} disabled={!models || models.models.length === 0 || switching} onChange={(event) => void selectModel(event.target.value)}>
            {(models?.models ?? []).map((entry) => (
              <option key={entry.artifact} value={entry.artifact}>
                {entry.artifact}
              </option>
            ))}
          </select>
        </label>
      </div>
      {seen.length > 0 && (
        <div className="pv-chips" role="group" aria-labelledby="chips-label">
          <span className="pv-chips__label" id="chips-label">Show classes</span>
          {seen.map((name) => (
            <button
              key={name}
              type="button"
              className="pv-chip"
              aria-pressed={!hidden.has(name)}
              onClick={() =>
                setHidden((prev) => {
                  const next = new Set(prev);
                  if (next.has(name)) next.delete(name);
                  else next.add(name);
                  return next;
                })
              }
            >
              {name}
            </button>
          ))}
        </div>
      )}
      <Sections
        models={models}
        benchmarks={benchmarks}
        loadError={loadError}
        summary={summary}
        onRunBenchmark={runBenchmark}
        benchmarking={benchmarking}
        canBenchmark={online && !!activeEntry && !cameraOn}
      />
    </Screen>
  );
}
