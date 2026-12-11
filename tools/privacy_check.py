"""How much does CCTV privacy mode reduce what a distant camera can read? (simulation)

    python tools\\privacy_check.py [output folder]

Renders a small office document with the real UI font, applies each preset /
effect exactly as the overlay draws it, then simulates a ceiling CCTV camera
(downscale to 1/5, slight defocus, sensor noise, JPEG quality 30). Prints the
text signal-to-noise for you and for the camera, and saves side-by-side PNGs.

This is a rough model, not a promise: real cameras differ in resolution,
distance, zoom, compression, exposure and angle.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from deskguard.privacy_mode import PRESETS  # noqa: E402
from deskguard.privacy_sim import MaskStyle, camera_view, composite, measure, render_tile  # noqa: E402
from deskguard.ui.privacy_preview import CAMERA_SCALE, render_sample  # noqa: E402


def side_by_side(sample: np.ndarray, style: MaskStyle | None) -> np.ndarray:
    shown = sample if style is None else composite(sample, render_tile(style))
    cam = camera_view(shown, CAMERA_SCALE)
    cam = cv2.resize(cam, (sample.shape[1], sample.shape[0]), interpolation=cv2.INTER_NEAREST)
    gap = np.full((sample.shape[0], 12, 3), 255, np.uint8)
    return np.hstack([shown, gap, cam])


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "privacy_check")
    out.mkdir(parents=True, exist_ok=True)
    QGuiApplication.instance() or QGuiApplication([])
    sample = render_sample()
    base = measure(sample, None, CAMERA_SCALE)
    rows = [("none", None)] + [(f"preset:{k}", v) for k, v in PRESETS.items()]
    for eff in ("veil", "mesh", "scanlines", "grain", "hatch"):
        for op in (20, 30, 40):
            rows.append((f"{eff} {op}% size 3", MaskStyle(eff, op, 0 if eff == "veil" else 60, 3)))
    print(f"{'setting':26s} {'you (dB)':>9s} {'camera (dB)':>12s} {'camera drop':>12s}")
    for name, style in rows:
        r = base if style is None else measure(sample, style, CAMERA_SCALE)
        you = "clean" if style is None else f"{r.you_db:9.1f}"
        print(f"{name:26s} {you:>9s} {r.camera_db:12.1f} {base.camera_db - r.camera_db:12.1f}")
        img = side_by_side(sample, style)
        cv2.imwrite(str(out / f"{name.replace(':', '_').replace(' ', '_').replace('%', 'pct')}.png"),
                    cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print(f"\nImages (left: you, right: simulated camera) saved to {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
