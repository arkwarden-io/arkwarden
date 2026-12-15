#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the npm package `arkwarden` from the archives of a verified release and
pack it into a tarball.

    build_npm.py --version v0.2.1 --archives work/archives --out dist/npm

One package holds the launcher binary of every platform, in vendor/<os>-<cpu>/,
and a small Node shim (bin/arkwarden.js) that runs the one for this system. There
is no install script. Nothing is compiled: each binary is the one in the release
archive, byte for byte. The version is the tag's; nothing in the repository holds it.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from common import (
    BINARY,
    LICENSE_EXPRESSION,
    PLATFORMS,
    REPO_URL,
    ROOT,
    SUMMARY,
    Version,
    archive_name,
    parse_version,
    sha256_file,
    source_note,
    unpack,
)

TEMPLATE = ROOT / "packaging" / "npm"


def render(template: str, **values: str) -> str:
    text = (TEMPLATE / template).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace(f"@{key.upper()}@", value)
    return text


def build_package(version: Version, archives: Path, pkg: Path) -> None:
    (pkg / "bin").mkdir(parents=True)
    (pkg / "lib").mkdir()
    notes = []
    for platform in PLATFORMS:
        archive = archives / archive_name(version, platform)
        if not archive.is_file():
            raise FileNotFoundError(f"missing {archive}")
        with tempfile.TemporaryDirectory(prefix="ak-unpack-") as tmp:
            unpacked = unpack(archive, Path(tmp), platform)
            dest = pkg / "vendor" / platform.npm_dir / f"{BINARY}{platform.exe}"
            dest.parent.mkdir(parents=True)
            shutil.copy2(unpacked.binary, dest)
            dest.chmod(0o755)
            notes.append(source_note(version, platform, sha256_file(archive), sha256_file(unpacked.binary)))
            for name, path in unpacked.licenses.items():
                shutil.copyfile(path, pkg / name)
    (pkg / "SOURCE.txt").write_text("\n".join(notes), encoding="utf-8")
    values = {"tag": version.tag}
    shim = pkg / "bin" / f"{BINARY}.js"
    shim.write_text(render("bin/arkwarden.js.tmpl", **values), encoding="utf-8")
    shim.chmod(0o755)
    (pkg / "lib" / "index.js").write_text(render("lib/index.js.tmpl", **values), encoding="utf-8")
    (pkg / "lib" / "index.d.ts").write_text(render("lib/index.d.ts.tmpl", **values), encoding="utf-8")
    (pkg / "README.md").write_text(render("README.md.tmpl", **values), encoding="utf-8")
    manifest = {
        "name": "arkwarden",
        "version": version.go,
        "description": SUMMARY,
        "license": LICENSE_EXPRESSION,
        "author": "Gabriel Ignat",
        # npm checks this against the repository the provenance names.
        "repository": {"type": "git", "url": f"git+{REPO_URL}.git"},
        "homepage": REPO_URL,
        "bugs": {"url": f"{REPO_URL}/issues"},
        "keywords": ["arkwarden", "launcher", "terraform", "opentofu", "cli"],
        "main": "lib/index.js",
        "types": "lib/index.d.ts",
        "bin": {BINARY: f"bin/{BINARY}.js"},
        "engines": {"node": ">=18"},
        "os": sorted({p.npm_os for p in PLATFORMS}),
        "cpu": sorted({p.npm_cpu for p in PLATFORMS}),
        "files": ["bin", "lib", "vendor", "LICENSE", "SOURCE.txt", "README.md"],
        "publishConfig": {"access": "public", "provenance": True},
    }
    (pkg / "package.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def pack(pkg: Path, out: Path) -> Path:
    result = subprocess.run(
        [shutil.which("npm") or "npm", "pack", "--silent", "--ignore-scripts", "--pack-destination", str(out)],
        cwd=pkg,
        check=True,
        capture_output=True,
        text=True,
    )
    return out / result.stdout.strip().splitlines()[-1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True, help="the release, such as v0.2.1 or v0.2.1-rc.1")
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "npm")
    args = parser.parse_args()
    version = parse_version(args.version)
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ak-npm-") as tmp:
        pkg = Path(tmp) / "package"
        try:
            build_package(version, args.archives, pkg)
        except FileNotFoundError as err:
            print(err, file=sys.stderr)
            return 1
        tarball = pack(pkg, args.out)
    print(f"{tarball.name}  {tarball.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
