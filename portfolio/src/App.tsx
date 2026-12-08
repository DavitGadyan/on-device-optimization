import { useEffect, useRef, useState } from "react";
import { AppBar, SectionTitle } from "@edge/ui-kit";
import data from "./data.json";
import { PROJECTS, type Project } from "./projects";

type Metric = { value: number | null; unit: string; label: string; source: string | null };
const metrics = data.projects as Record<string, Record<string, Metric>>;
const deviceKeys = (data as { device_keys?: Record<string, string[]> }).device_keys ?? {};
const hasMedia = (data as { media?: Record<string, boolean> }).media ?? {};
const REPO = "https://github.com/DavitGadyan/on-device-optimization";

function fmt(m: Metric): string | null {
  if (m.value == null) return null;
  if (m.unit === "" && m.value <= 1 && /recall|accuracy|correct|found|right|not found|mAP|WER|command/i.test(m.label)) {
    return /mAP/i.test(m.label) ? m.value.toFixed(3) : `${(m.value * 100).toFixed(m.value * 100 < 10 ? 1 : 0)} %`;
  }
  if (m.unit === "ms") return `${m.value >= 100 ? m.value.toFixed(0) : m.value.toFixed(1)} ms`;
  if (m.unit === "s") return `${m.value.toFixed(1)} s`;
  if (m.unit === "m") return `${m.value.toFixed(2)} m`;
  if (m.unit === "mm") return `${m.value.toFixed(1)} mm`;
  if (m.unit === "MB") return `${m.value.toFixed(2)} MB`;
  if (m.unit === "tokens/s") return `${m.value.toFixed(1)} tok/s`;
  return m.value.toFixed(3);
}

function MetricList({ keys, ms }: { keys: string[]; ms: Record<string, Metric> }) {
  return (
    <dl className="pf-metrics">
      {keys.map((k) => {
        const m = ms[k];
        if (!m) return null;
        const v = fmt(m);
        return (
          <div key={k} title={m.source ?? "No recorded run yet"}>
            <dt>{m.label.replace(/ ?\(twin[^)]*\)/, "")}</dt>
            <dd data-empty={v == null}>{v ?? "not yet measured"}</dd>
          </div>
        );
      })}
    </dl>
  );
}

function Card({ p, onOpen }: { p: Project; onOpen: (el: HTMLElement) => void }) {
  const ms = metrics[p.key] ?? {};
  const dev = (deviceKeys[p.key] ?? []).filter((k) => p.metrics.includes(k));
  const twin = p.metrics.filter((k) => !dev.includes(k));
  return (
    <article className="pf-card">
      {hasMedia[p.key] ? (
        <button type="button" className="pf-poster" onClick={(e) => onOpen(e.currentTarget)} aria-label={`Play the ${p.name} demo, 60 seconds`}>
          <img src={p.poster} alt="" loading="lazy" />
          <span className="pf-play">Play 60 s demo</span>
        </button>
      ) : (
        <div className="pf-poster pf-poster--empty"><p>Demo not yet recorded</p></div>
      )}
      <div className="pf-body">
        <h3>{p.name}</h3>
        <p className="pf-tag">{p.tagline}</p>
        <p className="pf-runs"><span>Runs on</span> {p.target}</p>
        <div className="pf-block">
          <p className="pf-block__title">Development machine (twin)</p>
          <MetricList keys={twin} ms={ms} />
        </div>
        {dev.length > 0 && (
          <div className="pf-block pf-block--device">
            <p className="pf-block__title">On the device</p>
            <MetricList keys={dev} ms={ms} />
          </div>
        )}
        <p className="pf-stack">{p.stack.join(" · ")}</p>
        <a className="pf-link" href={`${REPO}/tree/main/${p.key}`}>Code and results</a>
      </div>
    </article>
  );
}

export function App() {
  const [video, setVideo] = useState<Project | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const closeRef = useRef<HTMLButtonElement | null>(null);
  const close = () => { setVideo(null); opener.current?.focus(); };
  useEffect(() => {
    if (!video) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [video]);
  return (
    <>
      <AppBar name="Edge AI portfolio" identity={["6 applications", "on-device", "measured"]} />
      <main inert={video ? true : undefined}>
        <header className="pf-hero">
          <h2>Six AI systems that run where the data is</h2>
          <p className="pf-lead">By David Gadyan. Each goes from a model checkpoint to an application on its target hardware: export, quantisation, runtime choice, the product around inference, and measurement. Every number comes from a recorded run; hardware not yet connected reads "not yet measured".</p>
          <p className="pf-cta"><a className="ek-btn" data-tone="light" href={REPO}>Source and results on GitHub</a><a className="pf-link" href="https://davidgadyan.com">davidgadyan.com</a></p>
        </header>

        <section className="pf-grid" aria-label="Projects">
          {PROJECTS.map((p) => <Card key={p.key} p={p} onOpen={(el) => { opener.current = el; setVideo(p); }} />)}
        </section>

        <section className="pf-section" aria-labelledby="cases-title">
          <SectionTitle id="cases-title">Case studies</SectionTitle>
          <div className="pf-cases">
            {PROJECTS.map((p, i) => (
              <details key={p.key} className="pf-case" open={i === 0}>
                <summary><strong>{p.name}</strong><span>{p.story.tradeoff}</span></summary>
                <dl>
                  <dt>Constraint</dt><dd>{p.story.constraint}</dd>
                  <dt>Design</dt><dd>{p.story.design}</dd>
                  <dt>Optimisation</dt><dd>{p.story.optimisation}</dd>
                </dl>
              </details>
            ))}
          </div>
        </section>

        <section className="pf-section" aria-labelledby="hw-title">
          <SectionTitle id="hw-title">Hardware and runtimes</SectionTitle>
          <div className="ek-card pf-panel">
            <div className="ek-table-wrap">
              <table className="ek-table" data-stack="true">
                <thead><tr><th scope="col">Target</th><th scope="col">Runtime</th><th scope="col">Model format</th><th scope="col">Projects</th><th scope="col">Status</th></tr></thead>
                <tbody>
                  <tr><th scope="row">Android phone</th><td data-label="Runtime">LiteRT (GPU, NNAPI, CPU)</td><td data-label="Format">.tflite FP32 / FP16 / INT8</td><td data-label="Projects">PocketVision</td><td data-label="Status">Emulator run recorded; phone not yet measured</td></tr>
                  <tr><th scope="row">Snapdragon phone</th><td data-label="Runtime">ONNX Runtime + QNN EP</td><td data-label="Format">.onnx (QNN HTP)</td><td data-label="Projects">EdgeVoice</td><td data-label="Status">{metrics.edgevoice?.npu?.value != null ? "Profiled on AI Hub" : "Not yet measured"}</td></tr>
                  <tr><th scope="row">Jetson Orin Nano</th><td data-label="Runtime">TensorRT FP16 / INT8</td><td data-label="Format">.engine, built on the device</td><td data-label="Projects">SentinelEdge, RoboInspect, AeroScan</td><td data-label="Status">Deploy scripts ready; not yet measured</td></tr>
                  <tr><th scope="row">Raspberry Pi 4</th><td data-label="Runtime">NCNN (CPU)</td><td data-label="Format">NCNN param + bin</td><td data-label="Projects">SentinelEdge</td><td data-label="Status">Deploy scripts ready; not yet measured</td></tr>
                  <tr><th scope="row">Development machine</th><td data-label="Runtime">ONNX Runtime, LiteRT, llama.cpp</td><td data-label="Format">all of the above</td><td data-label="Projects">all six (desktop twins)</td><td data-label="Status">Measured, labelled as twin results</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>

        <section className="pf-section" aria-labelledby="rules-title">
          <SectionTitle id="rules-title">House rules</SectionTitle>
          <ul className="pf-rules">
            <li><strong>Measured or absent.</strong> No number without a recorded run on named hardware; development-machine results are labelled and never mixed with device results.</li>
            <li><strong>Same pipeline everywhere.</strong> One preprocessing and decode path with shared test vectors, ported to Kotlin and checked against Python.</li>
            <li><strong>Advisory where it matters.</strong> Robots and drones receive nothing when perception is unsure; flight control stays with PX4.</li>
            <li><strong>Offline proof.</strong> Agents and evaluations run in containers with no network.</li>
          </ul>
        </section>
      </main>
      {video && (
        <div className="pf-modal" role="dialog" aria-modal="true" aria-label={`${video.name} demo`} onClick={close}>
          <video src={video.video} controls autoPlay playsInline onClick={(e) => e.stopPropagation()} />
          <button ref={closeRef} type="button" className="pf-close" onClick={close}>Close</button>
        </div>
      )}
    </>
  );
}
