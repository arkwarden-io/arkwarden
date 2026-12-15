#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Install the built packages in a clean environment on this machine and run them.

    smoke.py --version v0.2.1 --packages dist

Installs the wheel for this machine (pip, in a new venv) and the npm tarball
(npm, in a new prefix), then checks that `arkwarden version` reports the
release and that `arkwarden <missing tool>` exits with 127, through the command
each puts on the PATH (and, for npm, through `node bin/arkwarden.js`). The
packages come from the directory, not from an index.

Used by the release workflow on every platform it publishes for, and by CI on a
test release on Linux, macOS and Windows.
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from common import BINARY, PLATFORMS, Platform, parse_version

WIN = sys.platform == "win32"


def host() -> Platform:
    machine = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine().lower()]
    goos = {"linux": "linux", "darwin": "darwin", "win32": "windows"}[sys.platform]
    return next(p for p in PLATFORMS if (p.goos, p.goarch) == (goos, machine))


def run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def check_command(command: list[str], want: str) -> None:
    got = run([*command, "version"]).stdout.strip()
    assert got == want, f"{command} version printed {got!r}, want {want!r}"
    missing = run([*command, "no-such-tool-for-the-smoke-test"], check=False)
    assert missing.returncode == 127, f"{command} on a missing tool exited {missing.returncode}, want 127"


def smoke_python(packages: Path, want: str) -> None:
    tags = ".".join(host().wheel_tags)
    found = sorted((packages / "python").glob(f"{BINARY}-*-py3-none-{tags}.whl"))
    if len(found) != 1:
        raise SystemExit(f"want one wheel for {tags} in {packages / 'python'}, found {[p.name for p in found]}")
    with tempfile.TemporaryDirectory(prefix="ak-smoke-") as tmp:
        venv = Path(tmp) / "venv"
        run([sys.executable, "-m", "venv", str(venv)])
        bin_dir = venv / ("Scripts" if WIN else "bin")
        python = bin_dir / ("python.exe" if WIN else "python")
        run([str(python), "-m", "pip", "install", "--quiet", "--no-index", str(found[0])])
        check_command([str(bin_dir / (BINARY + (".exe" if WIN else "")))], want)


def smoke_npm(packages: Path, want: str) -> None:
    found = sorted((packages / "npm").glob(f"{BINARY}-*.tgz"))
    if len(found) != 1:
        raise SystemExit(f"want one tarball in {packages / 'npm'}, found {[p.name for p in found]}")
    with tempfile.TemporaryDirectory(prefix="ak-smoke-") as tmp:
        prefix = Path(tmp)
        run([shutil.which("npm") or "npm", "install", "--prefix", str(prefix), "--no-audit", "--no-fund", "--ignore-scripts", str(found[0])])
        modules = prefix / "node_modules"
        check_command(["node", str(modules / BINARY / "bin" / f"{BINARY}.js")], want)
        check_command([str(modules / ".bin" / (f"{BINARY}.cmd" if WIN else BINARY))], want)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--packages", type=Path, required=True, help="the directory with python/ and npm/")
    args = parser.parse_args()
    want = f"{BINARY} v{parse_version(args.version).go}"
    packages = args.packages.resolve()
    smoke_python(packages, want)
    smoke_npm(packages, want)
    print(f"smoke test passed on {host().goos}/{host().goarch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
