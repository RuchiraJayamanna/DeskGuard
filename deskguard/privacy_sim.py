"""CCTV privacy masks and a simple CCTV-camera simulation (NumPy / OpenCV, no Qt).

`render_tile` produces the exact RGBA tile the on-screen overlay tiles across
every monitor, so the simulation measures what is really drawn.

The simulation is deliberately simple and only indicative. A distant ceiling
camera is modelled as: downscale (the camera sees each screen pixel as a fraction
of one sensor pixel), slight defocus, sensor noise, and lossy compression.
Real cameras differ (resolution, zoom, distance, angle, bitrate, exposure, IR).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

TINTS: dict[str, tuple[int, int, int]] = {   # RGB
    "grey": (128, 128, 128),
    "dark": (22, 24, 28),
    "warm": (150, 122, 92),
    "cool": (92, 112, 140),
}
MAX_ALPHA = 0.92


@dataclass(frozen=True)
class MaskStyle:
    effect: str = "mesh"        # veil | mesh | scanlines | grain | hatch
    opacity: int = 25           # mean coverage, percent
    intensity: int = 60         # pattern strength relative to the mean, percent
    size: int = 1               # pattern cell size in physical pixels
    tint: str = "grey"


def _pattern(effect: str, size: int) -> np.ndarray:
    """Pattern in 0..1 (float32), one tile, in physical pixels."""
    s = max(1, int(size))
    if effect == "mesh":
        yy, xx = np.mgrid[0:2 * s, 0:2 * s]
        return (((yy // s) + (xx // s)) % 2).astype(np.float32)
    if effect == "scanlines":
        yy, _ = np.mgrid[0:2 * s, 0:2 * s]
        return ((yy // s) % 2).astype(np.float32)
    if effect == "hatch":
        n = 4 * s
        yy, xx = np.mgrid[0:n, 0:n]
        return (((xx + yy) // s) % 4 == 0).astype(np.float32)
    if effect == "grain":
        rng = np.random.default_rng(1234)  # fixed seed: identical on every repaint (no flicker)
        cells = rng.random((64, 64)).astype(np.float32)
        return np.kron(cells, np.ones((s, s), np.float32))
    return np.zeros((2, 2), np.float32)  # veil


def render_tile(style: MaskStyle) -> np.ndarray:
    """Premultiplied RGBA uint8 tile in *physical* pixels. The overlay gives the
    pixmap the screen's device-pixel ratio, so one tile pixel = one screen pixel."""
    p = _pattern(style.effect, style.size)
    a0 = style.opacity / 100.0
    amp = a0 * style.intensity / 100.0
    if style.effect != "veil" and p.max() > p.min():
        centred = p - p.mean()
        centred /= max(abs(centred.max()), abs(centred.min()))
        alpha = a0 + amp * centred
    else:
        alpha = np.full(p.shape, a0, np.float32)
    alpha = np.clip(alpha, 0.0, MAX_ALPHA)
    r, g, b = TINTS.get(style.tint, TINTS["grey"])
    tile = np.empty(p.shape + (4,), np.uint8)
    tile[..., 0] = np.round(r * alpha)
    tile[..., 1] = np.round(g * alpha)
    tile[..., 2] = np.round(b * alpha)
    tile[..., 3] = np.round(255 * alpha)
    return tile


def composite(base_rgb: np.ndarray, tile: np.ndarray) -> np.ndarray:
    """Blend the (premultiplied) tile, repeated, over an RGB image."""
    h, w = base_rgb.shape[:2]
    th, tw = tile.shape[:2]
    reps = (-(-h // th), -(-w // tw), 1)
    t = np.tile(tile, reps)[:h, :w].astype(np.float32)
    a = t[..., 3:4] / 255.0
    out = base_rgb.astype(np.float32) * (1.0 - a) + t[..., :3]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def camera_view(rgb: np.ndarray, scale: float = 0.2, defocus: float = 0.8, noise: float = 3.0,
                quality: int = 30, seed: int = 0) -> np.ndarray:
    """Very simplified distant CCTV view of a screen image (stays small)."""
    h, w = rgb.shape[:2]
    small = cv2.resize(rgb, (max(8, int(w * scale)), max(8, int(h * scale))), interpolation=cv2.INTER_AREA)
    if defocus > 0:
        small = cv2.GaussianBlur(small, (0, 0), defocus)
    rng = np.random.default_rng(seed)
    small = np.clip(small.astype(np.float32) + rng.normal(0, noise, small.shape), 0, 255).astype(np.uint8)
    ok, enc = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    return cv2.imdecode(enc, cv2.IMREAD_COLOR) if ok else small


def eye_view(rgb: np.ndarray) -> np.ndarray:
    """You at arm's length: full resolution, a slight optical softening."""
    return cv2.GaussianBlur(rgb, (0, 0), 0.5)


def text_snr_db(view: np.ndarray, reference: np.ndarray) -> float:
    """How much of the text survives in `view`, as signal-to-noise (dB).

    `reference` is the same pipeline without the overlay. The view is fitted as
    a * reference + b; what the fit explains is text signal, the rest is masking
    and noise. Higher = more readable."""
    v = cv2.cvtColor(view, cv2.COLOR_RGB2GRAY).astype(np.float64).ravel()
    r = cv2.cvtColor(reference, cv2.COLOR_RGB2GRAY).astype(np.float64).ravel()
    rc = r - r.mean()
    denom = float(rc @ rc)
    if denom <= 0:
        return 0.0
    a = float((v - v.mean()) @ rc) / denom
    signal = a * rc
    resid = (v - v.mean()) - signal
    ps, pn = float(signal @ signal), float(resid @ resid)
    return 10 * np.log10(max(ps, 1e-9) / max(pn, 1e-9))


@dataclass
class Readability:
    you_db: float      # text SNR for you
    camera_db: float   # text SNR for the simulated camera


def measure(sample_rgb: np.ndarray, style: MaskStyle | None, camera_scale: float = 0.2) -> Readability:
    """Text readability for you and for a simulated CCTV, with `style` (None = no overlay)."""
    clean_eye, clean_cam = eye_view(sample_rgb), camera_view(sample_rgb, camera_scale, noise=0, quality=95)
    shown = sample_rgb if style is None else composite(sample_rgb, render_tile(style))
    return Readability(text_snr_db(eye_view(shown), clean_eye),
                       text_snr_db(camera_view(shown, camera_scale), clean_cam))
