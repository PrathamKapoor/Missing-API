"""TrueForge runtime discovery for health reporting."""
from importlib.util import find_spec


def health():
    available = find_spec("trueforge") is not None
    return {"available": available,
            "detail": "TrueForge runtime is importable." if available else "TrueForge runtime is not installed."}
