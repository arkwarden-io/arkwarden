# SPDX-License-Identifier: Apache-2.0
"""What the packaging scripts share: the platforms, the version forms and how
a release archive is read."""

from __future__ import annotations

import hashlib
import io
import re
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "arkwarden-io/arkwarden"
REPO_URL = f"https://github.com/{REPO}"
BINARY = "arkwarden"
LICENSE_EXPRESSION = "Apache-2.0"
# The files a release archive carries besides the binary that the packages carry too.
LICENSE_FILES = ("LICENSE",)
SUMMARY = "The ArkWarden launcher: arkwarden <tool> runs the installed arkwarden-<tool> command"


@dataclass(frozen=True)
class Platform:
    """One operating system and architecture the release has a binary for."""

    goos: str
    goarch: str
    npm_os: str
    npm_cpu: str
    wheel_tags: tuple[str, ...]  # PEP 425 platform tags, as the compressed set a wheel name carries

    @property
    def exe(self) -> str:
        return ".exe" if self.goos == "windows" else ""

    @property
    def archive_suffix(self) -> str:
        return "zip" if self.goos == "windows" else "tar.gz"

    @property
    def npm_dir(self) -> str:
        return f"{self.npm_os}-{self.npm_cpu}"


# The Go binary is static (CGO_ENABLED=0), so the one Linux binary runs on glibc and on musl,
# and its wheel carries the tags of both.
PLATFORMS = (
    Platform("linux", "amd64", "linux", "x64", ("manylinux_2_17_x86_64", "manylinux2014_x86_64", "musllinux_1_1_x86_64")),
    Platform("linux", "arm64", "linux", "arm64", ("manylinux_2_17_aarch64", "manylinux2014_aarch64", "musllinux_1_1_aarch64")),
    Platform("darwin", "amd64", "darwin", "x64", ("macosx_11_0_x86_64",)),
    Platform("darwin", "arm64", "darwin", "arm64", ("macosx_11_0_arm64",)),
    Platform("windows", "amd64", "win32", "x64", ("win_amd64",)),
    Platform("windows", "arm64", "win32", "arm64", ("win_arm64",)),
)


@dataclass(frozen=True)
class Version:
    """A release in the forms npm, PyPI and the archives want."""

    go: str  # 0.2.1-rc.1: the number in the archives' names, and npm's
    pypi: str  # 0.2.1rc1 (PEP 440)

    @property
    def prerelease(self) -> bool:
        return "-" in self.go

    @property
    def tag(self) -> str:
        return f"v{self.go}"


_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?$")
_PEP440 = {"alpha": "a", "beta": "b", "rc": "rc"}


def parse_version(text: str) -> Version:
    """`v0.2.1`, `0.2.1` or `v0.2.1-rc.1`. Only release candidates and the like are taken as
    prereleases; anything else is refused, because a version can be published only once."""
    match = _VERSION.match(text)
    if not match:
        raise ValueError(f"not a version I publish: {text!r} (want v1.2.3 or v1.2.3-rc.1)")
    major, minor, patch, kind, number = match.groups()
    core = f"{major}.{minor}.{patch}"
    if kind is None:
        return Version(core, core)
    return Version(f"{core}-{kind}.{number}", f"{core}{_PEP440[kind]}{number}")


def archive_name(version: Version, platform: Platform) -> str:
    return f"{BINARY}_{version.go}_{platform.goos}_{platform.goarch}.{platform.archive_suffix}"


def sums_name(version: Version) -> str:
    return f"{BINARY}_{version.go}_SHA256SUMS"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class Unpacked:
    """What a release archive holds: the binary and the licence files, in a directory."""

    directory: Path
    binary: Path
    licenses: dict[str, Path]


def unpack(archive: Path, into: Path, platform: Platform) -> Unpacked:
    """Extract an archive of the release, refusing paths that leave `into` and links."""
    into.mkdir(parents=True, exist_ok=True)
    root = into.resolve()

    def target(name: str) -> Path | None:
        parts = [p for p in name.split("/") if p not in ("", ".")]
        if not parts or name.endswith("/"):
            return None
        dest = (root / Path(*parts)).resolve()
        if root not in dest.parents:
            raise ValueError(f"{archive.name}: {name!r} is outside the archive")
        return dest

    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                dest = target(info.filename)
                if dest is None:
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, dest.open("wb") as out:
                    _copy(src, out)
    else:
        with tarfile.open(archive, "r:gz") as tf:
            for member in tf:
                if not member.isfile():
                    if member.issym() or member.islnk():
                        raise ValueError(f"{archive.name}: {member.name!r} is a link")
                    continue
                dest = target(member.name)
                if dest is None:
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(member)
                assert src is not None
                with src, dest.open("wb") as out:
                    _copy(src, out)

    binary = root / f"{BINARY}{platform.exe}"
    if not binary.is_file():
        raise ValueError(f"{archive.name} has no {binary.name}")
    licenses = {}
    for name in LICENSE_FILES:
        path = root / name
        if not path.is_file():
            raise ValueError(f"{archive.name} has no {name}")
        licenses[name] = path
    return Unpacked(root, binary, licenses)


def _copy(src: io.BufferedIOBase | tarfile.ExFileObject, out: io.BufferedWriter) -> None:
    while chunk := src.read(1 << 20):
        out.write(chunk)


def source_note(version: Version, platform: Platform, archive_sha256: str, binary_sha256: str) -> str:
    """SOURCE.txt: where the binary of a package comes from, and how to check it."""
    return (
        f"ArkWarden launcher {version.tag}, {platform.goos}/{platform.goarch}\n"
        "\n"
        "The binary in this package is the one of the signed release, unchanged. Its source is at\n"
        f"{REPO_URL}/tree/{version.tag}\n"
        f"and the release it came from is at {REPO_URL}/releases/tag/{version.tag}\n"
        "(licence: Apache-2.0; see LICENSE).\n"
        "\n"
        f"archive sha256: {archive_sha256}\n"
        f"binary sha256:  {binary_sha256}\n"
    )
