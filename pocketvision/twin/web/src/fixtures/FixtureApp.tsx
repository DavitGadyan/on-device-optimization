import { Screen } from "../Screen";
import { compCounts, compIdentity, compResult, compTimings } from "./comp";

const SAMPLE_SRC = "/plates/feed.png";

/** The approved mockup's state, for the layout comparison only (development builds). */
export default function FixtureApp() {
  return (
    <Screen
      identity={compIdentity}
      pillTone="live"
      pillTitle="Layout fixture"
      media={<img src={SAMPLE_SRC} alt="" />}
      sourceSize={{ width: 1344, height: 752 }}
      detections={compResult.detections}
      counts={compCounts}
      timings={{
        captureMs: compTimings.captureMs,
        letterboxMs: compResult.preprocess_latency_ms,
        inferenceMs: compResult.inference_latency_ms,
        decodeMs: compResult.postprocess_latency_ms,
        overlayMs: compTimings.overlayMs,
      }}
    />
  );
}
