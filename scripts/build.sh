#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
context=$(mktemp /tmp/minux-context.XXXXXX)
trap 'rm -f "$context"' EXIT
python3 scripts/build-context.py "$context"
docker buildx build --platform linux/amd64,linux/arm64 --tag minux:local --output type=oci,dest=dist/minux.oci.tar - < "$context"
shasum -a 256 dist/minux.oci.tar > dist/minux.oci.tar.sha256
echo 'Created dist/minux.oci.tar (amd64 + arm64)'
