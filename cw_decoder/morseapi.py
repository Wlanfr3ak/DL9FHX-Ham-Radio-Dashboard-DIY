import sys
from pathlib import Path


def load_morse_rs(root: Path):
    vendor = root / "vendor"
    if vendor.is_dir() and str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))
    try:
        import morse_rs
    except ImportError:
        return None
    return morse_rs
