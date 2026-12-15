#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the archives of a launcher release before anything is packaged from them.

    verify_archives.py --version v0.2.1 --dir work/archives

The directory holds what the release job attached: the archives, the SHA256SUMS
file and its cosign bundle. This checks

1. the cosign signature of the checksum file, made keyless by release.yml of
   this repository at the tag (`--skip-signature` leaves it out, for the tests);
2. every archive against the signed checksums.

It stops at the first failure. No binary is built here.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from common import PLATFORMS, REPO_URL, archive_name, parse_version, sha256_file, sums_name

ISSUER = "https://token.actions.githubusercontent.com"


def identity(tag: str) -> str:
    """The workflow identity the checksum file must be signed by: this repository's release
    workflow, run for exactly this tag."""
    return f"{REPO_URL}/.github/workflows/release.yml@refs/tags/{tag}"


def read_sums_text(text: str) -> dict[str, str]:
    sums = {}
    for line in text.splitlines():
        digest, _, name = line.strip().partition("  ")
        if digest and name:
            sums[name.lstrip("*")] = digest
    return sums


def check_archives(directory: Path, sums: dict[str, str], wanted: list[str]) -> str | None:
    """Why an archive can't be trusted, or None if each is in the signed checksums and matches."""
    for name in wanted:
        if name not in sums:
            return f"{name} is not in the signed checksums"
        if not (directory / name).is_file():
            return f"{name} is missing"
        if sha256_file(directory / name) != sums[name]:
            return f"{name} does not match the signed checksum"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--skip-signature", action="store_true")
    args = parser.parse_args()
    version = parse_version(args.version)
    sums_file = args.dir / sums_name(version)
    wanted = [archive_name(version, p) for p in PLATFORMS]

    if not args.skip_signature:
        cmd = [
            "cosign",
            "verify-blob",
            "--certificate-identity",
            identity(version.tag),
            "--certificate-oidc-issuer",
            ISSUER,
            "--bundle",
            f"{sums_file}.sigstore.json",
            str(sums_file),
        ]
        print("+", " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True)
    problem = check_archives(args.dir, read_sums_text(sums_file.read_text(encoding="utf-8")), wanted)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    print(f"{len(wanted)} archives match the signed checksums")
    return 0


if __name__ == "__main__":
    sys.exit(main())
