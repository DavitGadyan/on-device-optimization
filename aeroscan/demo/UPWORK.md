# AeroScan: Upwork portfolio item

## Title

Drone Survey AI Companion: PX4, MAVSDK, Onboard Detection, Geotags

## Project description

Onboard perception for drone surveys, built against real autopilot software (PX4 SITL) in simulation. The companion computer uploads the survey, then detects vehicles and people (YOLO26n, ONNX Runtime). It geotags each detection with the pose interpolated at the frame's timestamp. Events are stored on board and synced when the link is up. People are pixelated. The offline ground station shows plan, track and detections. Geotag error: 0.23 m median; perception never commands the flight.

## Longer description (case study)

- **Constraint:** every detection must land in the right place on the map, the link can drop, and perception must never fly the drone.
- **Design:** MAVSDK telemetry at 20 Hz into a pose buffer; each 5 Hz camera frame is geotagged with the pose interpolated at its timestamp (no extrapolation past 200 ms). An inventory merges repeated sightings. SQLite plus an outbox that is marked only after the ground station confirms receipt. PX4 flies the uploaded plan and owns every failsafe.
- **Measured** (simulation on the development machine, Intel Core i5-1038NG7, Docker; `docs/benchmark-results/aeroscan/`):

| Camera delay | Reference objects found | Objects stored | Geotag error, median | p95 | Frame to event, median | Frames dropped |
|---|---|---|---|---|---|---|
| 0 ms | 84 of 129 | 87 | 0.23 m | 1.50 m | 225 ms | 45 % |
| 200 ms | 87 of 129 | 100 | 0.72 m | 2.47 m | 222 ms | 58 % |
| 500 ms | 93 of 129 | 140 | 1.57 m | 4.16 m | 232 ms | 56 % |

- **Findings:** a camera clock that lags telemetry by 0.5 s moves geotags by about 1.6 m and creates 53 extra objects, so camera-telemetry sync matters more than detector speed here. The detector's label for a car from above changes with its heading, so the reference had to cover 12 headings.
- **Limits:** a photographed site, not a 3D world: no motion blur, wind or terrain. This CPU dropped 45 % of frames at 5 Hz; the Jetson build is not yet measured. Any real flight needs the operator's permissions and a pilot who can take control.

## Skills / tags

Drone, PX4, MAVSDK, MAVLink, Computer Vision, Object Detection, YOLO, ONNX Runtime, Geospatial, Python, FastAPI, React, Edge AI, Simulation

## Files

| File | Use |
|---|---|
| `aeroscan-groundstation.mp4` | 60 s: a survey flight on the ground station, the downlink camera, link down and up, synced detections, scored missions |
| `01-ground-station.png` | Thumbnail: map with plan, track and detections, downlink camera, telemetry |
| `02-synced-detections.png` | Geotagged detections with crops and frame-to-event time |
| `03-missions.png` | The three scored flights: camera delay versus geotag error |
| `04-companion-safety.png` | Companion computer health and the safety and privacy rules |
