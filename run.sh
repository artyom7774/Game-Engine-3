#!/bin/sh
set -eu

cd -- "$(dirname -- "$0")"
if [ -x ./python/bin/python3 ]; then
    exec ./python/bin/python3 "Game Engine 3.py" "$@"
fi
if [ -x ./.venv/bin/python ]; then
    exec ./.venv/bin/python "Game Engine 3.py" "$@"
fi
exec python3 "Game Engine 3.py" "$@"
