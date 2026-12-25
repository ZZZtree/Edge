#!/usr/bin/env bash
# Build the pure protocol tests and the vendor-linked CLI/library on the robot host.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CXX="${CXX:-g++}"
MARVIN_SDK_ROOT="${MARVIN_SDK_ROOT:-$HOME/marvin-check.GorKED5n/sdk/contrlSDK100343}"
OUT="$ROOT/build"
mkdir -p "$OUT"

echo "[1/3] Pure protocol tests (no vendor dependency)"
"$CXX" -std=c++17 -O2 -Wall -Wextra -I"$ROOT/include" \
  "$ROOT/tests/protocol_tests.cpp" -o "$OUT/protocol_tests"

echo "[2/3] marvinctl + libmarvin_hand (vendor Marvin SDK)"
if [[ ! -f "$MARVIN_SDK_ROOT/MarvinSDK.h" ]]; then
  echo "Vendor SDK source not found at $MARVIN_SDK_ROOT" >&2
  echo "Set MARVIN_SDK_ROOT to the directory containing MarvinSDK.h and the .cpp sources" >&2
  exit 2
fi
# The repository's checked-in libMarvinSDK.so is not reliably the host ABI
# (the ARM64 checkout carried an x86-64 ELF). Build from the vendor sources.
if [[ ! -f "$OUT/libMarvinSDK.so" || "$MARVIN_SDK_ROOT/MarvinSDK.cpp" -nt "$OUT/libMarvinSDK.so" ]]; then
  echo "      compiling vendor control library from source"
  "$CXX" -O2 -fPIC -shared -DCMPL_LIN -I"$MARVIN_SDK_ROOT" \
    "$MARVIN_SDK_ROOT"/*.cpp -lpthread -lrt -o "$OUT/libMarvinSDK.so"
fi
"$CXX" -std=c++17 -O2 -Wall -Wextra -Wno-unused-parameter -DCMPL_LIN \
  -I"$ROOT/include" -I"$MARVIN_SDK_ROOT" \
  "$ROOT"/src/*.cpp "$ROOT/apps/marvinctl.cpp" \
  "$OUT/libMarvinSDK.so" -Wl,-rpath,"$OUT" \
  -lpthread -lrt -o "$OUT/marvinctl"
echo "[3/3] Build complete: $OUT/marvinctl"
