#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rev=378674bac41fb334ad510cd8757a23daddde71b5
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git clone --filter=blob:none https://github.com/navado/morse-rs.git "$tmp/morse-rs"
cd "$tmp/morse-rs"
git checkout "$rev"
cargo build --release --locked -p morse-cli
cd -
cp "$tmp/morse-rs/target/release/morse" bin/morse
cp "$tmp/morse-rs/LICENSE" third_party/morse-rs-LICENSE
chmod +x bin/morse
bin/morse --version
