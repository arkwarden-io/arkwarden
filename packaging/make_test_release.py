#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Make the archives of a release the way GoReleaser lays them out, for the
tests of the packaging scripts: one for each platform, with the checksum file.

    make_test_release.py --version v0.1.0 --out work/test-release [--binary PATH]

--binary is a real launcher binary, used for the platform of this machine; every
other archive gets a small stand-in script that answers `version` and exits 127
for anything else, as the launcher does for a missing tool.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import platform as host
import sys
import tarfile
import zipfile
from pathlib import Path

from common import BINARY, LICENSE_FILES, PLATFORMS, Platform, archive_name, parse_version, sums_name

HOST_OS = {"linux": "linux", "darwin": "darwin", "win32": "windows"}.get(sys.platform, "")
HOST_ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(host.machine().lower(), "")

STANDIN = """#!/bin/sh
# a stand-in for the arkwarden binary of a test release
case "$1" in
  version) echo "arkwarden vSTANDIN" ;;
  *) echo "stand-in: $*" >&2; exit 127 ;;
esac
"""


def add(archive: Path, platform: Platform, files: dict[str, tuple[bytes, int]]) -> None:
    if platform.goos == "windows":
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, (data, _mode) in files.items():
                zf.writestr(name, data)
        return
    with tarfile.open(archive, "w:gz") as tf:
        for name, (data, mode) in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = mode
            tf.addfile(info, io.BytesIO(data))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    version = parse_version(args.version)
    args.out.mkdir(parents=True, exist_ok=True)
    sums = []
    for platform in PLATFORMS:
        real = args.binary is not None and (platform.goos, platform.goarch) == (HOST_OS, HOST_ARCH)
        body = args.binary.read_bytes() if real and args.binary else STANDIN.replace("STANDIN", version.go).encode()
        files: dict[str, tuple[bytes, int]] = {f"{BINARY}{platform.exe}": (body, 0o755)}
        for name in LICENSE_FILES:
            files[name] = (f"TEST COPY OF {name}\n".encode(), 0o644)
        files["README.md"] = (b"test release\n", 0o644)
        archive = args.out / archive_name(version, platform)
        add(archive, platform, files)
        sums.append(f"{hashlib.sha256(archive.read_bytes()).hexdigest()}  {archive.name}")
    (args.out / sums_name(version)).write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(f"wrote {len(PLATFORMS)} archives and their checksums to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
