#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the wheels of the PyPI project `arkwarden`, one for each platform, from
the archives of a verified release.

    build_wheels.py --version v0.2.1 --archives work/archives --out dist/python

Nothing is compiled: the binary in each wheel is the one in the release archive,
byte for byte. It is installed as a script (the wheel's `.data/scripts`), so pip
and pipx put `arkwarden` on the PATH; there is no Python code. The wheel is
written by hand (zipfile) so that the tags, the executable bit and the
timestamps are exactly what is wanted: a Linux wheel carries the tags of glibc
and musl, because the binary is static. The version is the tag's.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import sys
import tempfile
import zipfile
from pathlib import Path

from common import (
    BINARY,
    LICENSE_EXPRESSION,
    LICENSE_FILES,
    PLATFORMS,
    REPO_URL,
    ROOT,
    SUMMARY,
    Platform,
    Version,
    archive_name,
    parse_version,
    sha256_file,
    source_note,
    unpack,
)

TEMPLATE = ROOT / "packaging" / "python" / "README.md.tmpl"
DIST = BINARY


def b64(digest: bytes) -> str:
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def metadata(version: Version, readme: str) -> str:
    lines = [
        "Metadata-Version: 2.4",
        f"Name: {DIST}",
        f"Version: {version.pypi}",
        f"Summary: {SUMMARY}",
        "Keywords: arkwarden,launcher,terraform,opentofu,cli",
        f"Project-URL: Homepage, {REPO_URL}",
        f"Project-URL: Issues, {REPO_URL}/issues",
        f"Project-URL: Source, {REPO_URL}/tree/{version.tag}",
        f"License-Expression: {LICENSE_EXPRESSION}",
        *(f"License-File: {name}" for name in LICENSE_FILES),
        "License-File: SOURCE.txt",
        "Classifier: Development Status :: 4 - Beta",
        "Classifier: Environment :: Console",
        "Classifier: Programming Language :: Other",
        "Requires-Python: >=3.8",
        "Description-Content-Type: text/markdown",
        "",
        readme,
    ]
    return "\n".join(lines)


class WheelWriter:
    """Writes a wheel and its RECORD."""

    def __init__(self, path: Path) -> None:
        self.zip = zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9)
        self.record: list[tuple[str, str, int]] = []

    @staticmethod
    def _info(name: str, mode: int) -> zipfile.ZipInfo:
        info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = (0o100000 | mode) << 16
        info.create_system = 3  # Unix: the mode is kept
        return info

    def add_bytes(self, name: str, data: bytes, mode: int = 0o644) -> None:
        self.zip.writestr(self._info(name, mode), data, compresslevel=9)
        self.record.append((name, "sha256=" + b64(hashlib.sha256(data).digest()), len(data)))

    def close(self, dist_info: str) -> None:
        name = f"{dist_info}/RECORD"
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerows(self.record)
        writer.writerow([name, "", ""])
        self.zip.writestr(self._info(name, 0o644), out.getvalue().encode())
        self.zip.close()


def build_wheel(platform: Platform, version: Version, archive: Path, out_dir: Path) -> Path:
    dist_info = f"{DIST}-{version.pypi}.dist-info"
    data_dir = f"{DIST}-{version.pypi}.data"
    wheel = out_dir / f"{DIST}-{version.pypi}-py3-none-{'.'.join(platform.wheel_tags)}.whl"
    with tempfile.TemporaryDirectory(prefix="ak-unpack-") as tmp:
        unpacked = unpack(archive, Path(tmp), platform)
        note = source_note(version, platform, sha256_file(archive), sha256_file(unpacked.binary))
        readme = (
            TEMPLATE.read_text(encoding="utf-8")
            .replace("@TAG@", version.tag)
            .replace("@PLATFORM@", f"{platform.goos}/{platform.goarch}")
        )
        w = WheelWriter(wheel)
        w.add_bytes(f"{data_dir}/scripts/{BINARY}{platform.exe}", unpacked.binary.read_bytes(), mode=0o755)
        w.add_bytes(f"{dist_info}/METADATA", metadata(version, readme).encode())
        w.add_bytes(
            f"{dist_info}/WHEEL",
            (
                "Wheel-Version: 1.0\nGenerator: arkwarden (packaging/build_wheels.py)\n"
                "Root-Is-Purelib: false\n" + "".join(f"Tag: py3-none-{t}\n" for t in platform.wheel_tags)
            ).encode(),
        )
        for name, path in unpacked.licenses.items():
            w.add_bytes(f"{dist_info}/licenses/{name}", path.read_bytes())
        w.add_bytes(f"{dist_info}/licenses/SOURCE.txt", note.encode())
        w.close(dist_info)
    return wheel


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True, help="the release, such as v0.2.1 or v0.2.1-rc.1")
    parser.add_argument("--archives", type=Path, required=True, help="the directory with the release archives")
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "python")
    args = parser.parse_args()
    version = parse_version(args.version)
    args.out.mkdir(parents=True, exist_ok=True)
    for platform in PLATFORMS:
        archive = args.archives / archive_name(version, platform)
        if not archive.is_file():
            print(f"missing {archive}", file=sys.stderr)
            return 1
        wheel = build_wheel(platform, version, archive, args.out)
        print(f"{wheel.name}  {wheel.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
