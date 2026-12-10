#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 || ! -x "$1/bin/python3" ]]; then
    echo "Usage: $0 PORTABLE_PYTHON_DIRECTORY OUTPUT.tar.gz" >&2
    exit 2
fi

portable_python=$(realpath "$1")
output=$(realpath -m "$2")
root=$(cd "$(dirname "$0")/.." && pwd)
staging=$(mktemp -d)
trap 'rm -rf -- "$staging"' EXIT

bundle="$staging/Game-Engine-3"
mkdir -p "$bundle" "$(dirname "$output")"
tar -C "$root" --exclude=__pycache__ --exclude='*.pyd' --exclude='*.so' --exclude='*.c' \
    -cf - 'Game Engine 3.py' run.sh requirements.txt setup.py engine libs src \
    icon.png LICENSE.txt README.md descriptions | tar -C "$bundle" -xf -

cp -a "$portable_python" "$bundle/python"
chmod +x "$bundle/run.sh"

(
    cd "$bundle"
    export CC="${CC:-cc}" CXX="${CXX:-c++}"
    ./python/bin/python3 -m pip install --prefer-binary -r requirements.txt
    ./python/bin/python3 setup.py build_ext --inplace
    rm -rf -- build
)

tar -C "$staging" -czf "$output" Game-Engine-3
