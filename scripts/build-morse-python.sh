#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rev=378674bac41fb334ad510cd8757a23daddde71b5
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git clone --filter=blob:none https://github.com/navado/morse-rs.git "$tmp/morse-rs"
cd "$tmp/morse-rs"
git checkout "$rev"
python3 -m venv "$tmp/venv"
"$tmp/venv/bin/pip" install --disable-pip-version-check -q 'maturin==1.11.5'
"$tmp/venv/bin/maturin" build --release -m bindings/python/Cargo.toml -o "$tmp/wheels"
cd -
mkdir -p vendor
python3 - "$tmp" <<'PY'
import glob
import sys
import zipfile
from pathlib import Path

tmp = Path(sys.argv[1])
wheel = glob.glob(str(tmp / "wheels" / "morse_rs-0.2.0-*.whl"))[0]
with zipfile.ZipFile(wheel) as z:
    for name in z.namelist():
        if name.startswith("morse_rs/"):
            z.extract(name, "vendor")
        elif name.endswith("dist-info/licenses/THIRD_PARTY.md"):
            Path("third_party/morse-rs-python-THIRD_PARTY.md").write_bytes(z.read(name))
PY
python3 - <<'PY'
from pathlib import Path
from cw_decoder.morseapi import load_morse_rs
m = load_morse_rs(Path.cwd())
assert m is not None
print("morse_rs", m.__version__)
PY
