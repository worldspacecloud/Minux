#!/usr/bin/env python3
"""Portable Docker context, excluding macOS AppleDouble/xattr sidecars on exFAT."""
import sys
import tarfile
from pathlib import Path
root = Path(__file__).resolve().parent.parent
with tarfile.open(sys.argv[1], 'w', format=tarfile.USTAR_FORMAT) as tar:
    for item in ['Dockerfile', 'go.mod', 'cmd', 'scripts', 'patches']:
        for path in sorted((root / item).rglob('*')) if (root / item).is_dir() else [root / item]:
            if path.is_file() and not any(p.startswith('._') or p == '__pycache__' for p in path.parts):
                tar.add(path, arcname=str(path.relative_to(root)), recursive=False)
