"""Part catalogue: geometry, colour and the top-face footprint used for auto-labelling oriented boxes."""

PARTS = {
    "bracket": {"size": (0.09, 0.045, 0.025), "rgb": (0.95, 0.55, 0.10), "shape": "box"},
    "cap": {"size": (0.07, 0.07, 0.02), "rgb": (0.15, 0.45, 0.95), "shape": "cylinder"},
    "block": {"size": (0.06, 0.06, 0.045), "rgb": (0.20, 0.75, 0.35), "shape": "box"},
}
BELT_Z = 0.40


def sdf(name: str, kind: str, x: float, y: float, yaw: float) -> str:
    p = PARTS[kind]
    sx, sy, sz = p["size"]
    r, g, b = p["rgb"]
    geom = (f"<cylinder><radius>{sx / 2}</radius><length>{sz}</length></cylinder>" if p["shape"] == "cylinder"
            else f"<box><size>{sx} {sy} {sz}</size></box>")
    return (f'<sdf version="1.9"><model name="{name}"><static>true</static><pose>{x} {y} {BELT_Z + sz / 2} 0 0 {yaw}</pose>'
            f'<link name="l"><visual name="v"><geometry>{geom}</geometry><material><ambient>{r} {g} {b} 1</ambient>'
            f'<diffuse>{r} {g} {b} 1</diffuse></material></visual></link></model></sdf>')
