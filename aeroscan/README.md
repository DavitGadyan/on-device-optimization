# AeroScan: drone survey companion (simulation)

A companion-computer application for inspection flights. PX4 flies a planned survey; the companion runs detection on the camera, geotags each object with the vehicle's position and attitude at the moment its frame was taken, keeps an inventory, stores crops (people pixelated) and events on board, and syncs them to the ground station when a link is available.

![ground station](demo/01-ground-station.png)

| Part | Path | Notes |
|---|---|---|
| Flight | PX4 SITL (`jonasvautherin/px4-gazebo-headless`) | real autopilot software, MAVLink; flies the uploaded mission and owns every failsafe |
| Companion | `companion/aeroscan/main.py` | MAVSDK telemetry (20 Hz), survey upload, 5 Hz camera loop, YOLO26n on ONNX Runtime, inventory, store-and-forward |
| Camera | `companion/aeroscan/camsim.py` | nadir camera over a photographed site (Pexels 9083321): one homography per frame from the vehicle pose; optional camera-to-telemetry delay for the sync experiment |
| Geometry | `companion/aeroscan/geo.py` | lawnmower plan, telemetry interpolation (no extrapolation past 200 ms), pixel-to-ground geotagging |
| Store | `companion/aeroscan/store.py` | SQLite + crops; outbox marked only after the ground station confirms; retention never deletes unsent data |
| Ground station | `groundstation/` | offline map (the site photo, no internet tiles), plan, track and detection pins, downlink camera, telemetry, perception and link switches, mission scores |
| Evaluation | `eval/reference.py`, `eval/evaluate.py` | reference object positions; per mission recall, geotag error, frame-to-event latency, sustained FPS, dropped frames, storage per flight hour |

The containers share an internal network with no route to the internet.

## Run

```sh
bash aeroscan/run_missions.sh      # reference objects, three flights (0, 200, 500 ms camera delay), scoring
foundation/scripts/dc --profile aeroscan up -d aeroscan-ground && pnpm --filter ./aeroscan/groundstation/web dev   # http://127.0.0.1:5106
```

## Results (simulation on this development machine)

Intel Core i5-1038NG7, Docker, PX4 SITL; 20 m altitude, 4 m/s, 5 Hz camera. Source: `docs/benchmark-results/aeroscan/evaluation_twin.json`.

| Camera delay | Reference objects found | Objects stored | Geotag error, median | p95 | Frame to event, median | Frames dropped |
|---|---|---|---|---|---|---|
| 0 ms | 84 of 129 | 87 | 0.23 m | 1.50 m | 225 ms | 45 % |
| 200 ms | 87 of 129 | 100 | 0.72 m | 2.47 m | 222 ms | 58 % |
| 500 ms | 93 of 129 | 140 | 1.57 m | 4.16 m | 232 ms | 56 % |

- The reference is the same camera model and detector over a grid of exact poses at 12 headings (`eval/reference.py`), so the geotag error comes only from telemetry timing and interpolation. The detector's label for a car depends on its heading in the image (north-up cars read as "cell phone"), which is why the reference covers 12 headings.
- A camera that lags telemetry by 0.5 s moves geotags by about 1.6 m (median) and creates extra objects: 140 stored instead of 87. More objects also match more reference points, so "found" rises with the delay; the stored-object count shows the cost.
- This CPU could not keep the 5 Hz camera loop: 45–58 % of frames were dropped (detector median 152 ms). The Jetson build is not yet measured.

**Safety note:** perception is advisory. The companion never commands position or velocity; it uploads the plan, starts it, and PX4 returns to launch. This is a simulation: any real flight needs the operator's permissions, visual line of sight, and a pilot who can take control at all times.
