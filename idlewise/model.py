"""Tiny, inspectable multiclass linear model. Runtime uses only Python's standard library."""
import json
import math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "assets" / "model.json"

def validate_pixels(pixels):
    if not isinstance(pixels, list) or len(pixels) != 64:
        raise ValueError("expected a list of 64 normalized pixels")
    if any(isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1 for p in pixels):
        raise ValueError("pixels must be finite numbers between zero and one")
    return pixels

def load_model(path=DEFAULT_MODEL):
    return json.loads(Path(path).read_text())

def predict(model, pixels):
    validate_pixels(pixels)
    scores = [b + sum(w*p for w,p in zip(row,pixels)) for row,b in zip(model["weights"],model["bias"])]
    return model["classes"][max(range(len(scores)), key=scores.__getitem__)]
