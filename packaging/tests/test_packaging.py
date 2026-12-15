# SPDX-License-Identifier: Apache-2.0
"""The packaging scripts: the npm package and the wheels, built from a test release.

    python -m unittest discover -s packaging/tests
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

PACKAGING = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACKAGING))

import build_npm  # noqa: E402
import build_wheels  # noqa: E402
import verify_archives  # noqa: E402
from common import PLATFORMS, archive_name, parse_version, sha256_file, sums_name, unpack  # noqa: E402

POSIX = sys.platform != "win32"
VERSION = parse_version("v0.1.0")


def make_release(out: Path, version: str = "v0.1.0") -> None:
    subprocess.run(
        [sys.executable, str(PACKAGING / "make_test_release.py"), "--version", version, "--out", str(out)],
        check=True,
        capture_output=True,
    )


class Versions(unittest.TestCase):
    def test_a_tag_in_each_registry_s_form(self) -> None:
        for tag, pypi in [("v0.1.0", "0.1.0"), ("0.2.3", "0.2.3"), ("v0.1.0-rc.1", "0.1.0rc1"), ("v1.0.0-beta.2", "1.0.0b2")]:
            version = parse_version(tag)
            self.assertEqual(version.pypi, pypi)
            self.assertEqual(version.tag, f"v{version.go}")

    def test_a_tag_that_is_not_a_version_is_refused(self) -> None:
        for tag in ["v1", "latest", "v1.2.3-dirty", "v1.2.3+build", "v1.2.3-rc", "../v1.2.3"]:
            with self.assertRaisesRegex(ValueError, "not a version"):
                parse_version(tag)

    def test_a_release_candidate_is_a_prerelease(self) -> None:
        self.assertTrue(parse_version("v0.1.0-rc.1").prerelease)
        self.assertFalse(parse_version("v0.1.0").prerelease)


class Checksums(unittest.TestCase):
    def test_the_signed_checksums_are_read_and_compared(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "a.tar.gz").write_bytes(b"one")
            (tmp_path / "b.tar.gz").write_bytes(b"two")
            sums = verify_archives.read_sums_text(
                f"{hashlib.sha256(b'one').hexdigest()}  a.tar.gz\n{hashlib.sha256(b'other').hexdigest()}  b.tar.gz\n"
            )
            self.assertIsNone(verify_archives.check_archives(tmp_path, sums, ["a.tar.gz"]))
            self.assertIn("does not match", verify_archives.check_archives(tmp_path, sums, ["a.tar.gz", "b.tar.gz"]) or "")
            self.assertIn("not in the signed", verify_archives.check_archives(tmp_path, sums, ["c.tar.gz"]) or "")
            self.assertIn("is missing", verify_archives.check_archives(tmp_path, {"d.tar.gz": "0"}, ["d.tar.gz"]) or "")

    def test_a_test_release_passes_the_check_without_the_signature(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            make_release(Path(tmp))
            args = ["--version", "v0.1.0", "--dir", tmp, "--skip-signature"]
            done = subprocess.run([sys.executable, str(PACKAGING / "verify_archives.py"), *args], capture_output=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            (Path(tmp) / archive_name(VERSION, PLATFORMS[0])).write_bytes(b"tampered")
            done = subprocess.run([sys.executable, str(PACKAGING / "verify_archives.py"), *args], capture_output=True)
            self.assertEqual(done.returncode, 1)
            self.assertIn(b"does not match", done.stderr)

    def test_the_signature_must_be_from_this_tag_s_release_workflow(self) -> None:
        self.assertEqual(
            verify_archives.identity("v0.2.1"),
            "https://github.com/arkwarden-io/arkwarden/.github/workflows/release.yml@refs/tags/v0.2.1",
        )


class Archives(unittest.TestCase):
    def test_a_path_outside_the_archive_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("../evil", b"x")
            windows = next(p for p in PLATFORMS if p.goos == "windows")
            with self.assertRaisesRegex(ValueError, "outside the archive"):
                unpack(archive, Path(tmp) / "out", windows)

    def test_a_link_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                info = tarfile.TarInfo("arkwarden")
                info.type = tarfile.SYMTYPE
                info.linkname = "/bin/sh"
                tf.addfile(info)
            with self.assertRaisesRegex(ValueError, "is a link"):
                unpack(archive, Path(tmp) / "out", PLATFORMS[0])

    def test_an_archive_without_the_binary_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "empty.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                data = b"licence"
                info = tarfile.TarInfo("LICENSE")
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
            with self.assertRaisesRegex(ValueError, "has no arkwarden"):
                unpack(archive, Path(tmp) / "out", PLATFORMS[0])


class Wheels(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.archives = Path(cls.tmp.name) / "archives"
        make_release(cls.archives)
        cls.out = Path(cls.tmp.name) / "wheels"
        cls.out.mkdir()
        cls.wheels = {
            p: build_wheels.build_wheel(p, VERSION, cls.archives / archive_name(VERSION, p), cls.out) for p in PLATFORMS
        }

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_one_wheel_for_each_platform_with_its_tags(self) -> None:
        names = sorted(w.name for w in self.wheels.values())
        self.assertEqual(len(names), 6)
        self.assertIn("arkwarden-0.1.0-py3-none-win_arm64.whl", names)
        self.assertIn(
            "arkwarden-0.1.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.musllinux_1_1_x86_64.whl", names
        )

    def test_the_binary_is_installed_as_an_executable_script(self) -> None:
        for platform, wheel in self.wheels.items():
            with zipfile.ZipFile(wheel) as zf:
                info = zf.getinfo(f"arkwarden-0.1.0.data/scripts/arkwarden{platform.exe}")
                self.assertEqual((info.external_attr >> 16) & 0o777, 0o755)
                original = unpack(self.archives / archive_name(VERSION, platform), Path(self.tmp.name) / "x", platform)
                self.assertEqual(zf.read(info), original.binary.read_bytes())

    def test_the_metadata_names_the_project_and_the_version(self) -> None:
        with zipfile.ZipFile(self.wheels[PLATFORMS[0]]) as zf:
            meta = zf.read("arkwarden-0.1.0.dist-info/METADATA").decode()
            wheel = zf.read("arkwarden-0.1.0.dist-info/WHEEL").decode()
        self.assertIn("\nName: arkwarden\n", meta)
        self.assertIn("\nVersion: 0.1.0\n", meta)
        self.assertIn("\nLicense-Expression: Apache-2.0\n", meta)
        self.assertIn("pipx install arkwarden", meta)
        self.assertIn("Root-Is-Purelib: false", wheel)
        self.assertEqual(wheel.count("Tag: py3-none-"), 3)

    def test_the_record_lists_every_file_with_its_hash(self) -> None:
        for wheel in self.wheels.values():
            with zipfile.ZipFile(wheel) as zf:
                rows = list(csv.reader(io.StringIO(zf.read("arkwarden-0.1.0.dist-info/RECORD").decode())))
                names = {row[0] for row in rows}
                self.assertEqual(names, set(zf.namelist()))
                for name, digest, size in rows:
                    if name.endswith("/RECORD"):
                        continue
                    data = zf.read(name)
                    want = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
                    self.assertEqual((digest, int(size)), (want, len(data)), name)

    def test_the_same_release_gives_the_same_wheels(self) -> None:
        with tempfile.TemporaryDirectory() as again:
            for platform, wheel in self.wheels.items():
                other = build_wheels.build_wheel(platform, VERSION, self.archives / archive_name(VERSION, platform), Path(again))
                self.assertEqual(sha256_file(wheel), sha256_file(other), wheel.name)

    def test_a_prerelease_gets_pep_440_s_form(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            version = parse_version("v0.2.0-rc.1")
            make_release(Path(tmp) / "a", "v0.2.0-rc.1")
            platform = PLATFORMS[0]
            wheel = build_wheels.build_wheel(platform, version, Path(tmp) / "a" / archive_name(version, platform), Path(tmp))
            self.assertTrue(wheel.name.startswith("arkwarden-0.2.0rc1-py3-none-"))


@unittest.skipUnless(shutil.which("npm"), "npm is not installed")
class NpmPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.archives = Path(cls.tmp.name) / "archives"
        make_release(cls.archives)
        pkg = Path(cls.tmp.name) / "package"
        build_npm.build_package(VERSION, cls.archives, pkg)
        out = Path(cls.tmp.name) / "out"
        out.mkdir()
        cls.tarball = build_npm.pack(pkg, out)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_the_manifest_is_the_tag_s_and_runs_no_script(self) -> None:
        with tarfile.open(self.tarball) as tf:
            manifest = json.load(tf.extractfile("package/package.json"))  # type: ignore[arg-type]
        self.assertEqual(manifest["name"], "arkwarden")
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertEqual(manifest["bin"], {"arkwarden": "bin/arkwarden.js"})
        self.assertEqual(manifest["license"], "Apache-2.0")
        self.assertEqual(manifest["repository"]["url"], "git+https://github.com/arkwarden-io/arkwarden.git")
        self.assertEqual(manifest["os"], ["darwin", "linux", "win32"])
        self.assertNotIn("scripts", manifest)
        self.assertNotIn("dependencies", manifest)

    def test_the_binary_of_every_platform_is_in_it_unchanged(self) -> None:
        with tarfile.open(self.tarball) as tf:
            names = set(tf.getnames())
            for platform in PLATFORMS:
                member = f"package/vendor/{platform.npm_dir}/arkwarden{platform.exe}"
                self.assertIn(member, names)
                original = unpack(self.archives / archive_name(VERSION, platform), Path(self.tmp.name) / "x", platform)
                self.assertEqual(tf.extractfile(member).read(), original.binary.read_bytes())  # type: ignore[union-attr]
        for wanted in ["package/LICENSE", "package/SOURCE.txt", "package/README.md", "package/lib/index.js", "package/bin/arkwarden.js"]:
            self.assertIn(wanted, names)

    def test_the_version_is_in_the_files_the_package_shows(self) -> None:
        with tarfile.open(self.tarball) as tf:
            index = tf.extractfile("package/lib/index.js").read().decode()  # type: ignore[union-attr]
            readme = tf.extractfile("package/README.md").read().decode()  # type: ignore[union-attr]
        self.assertIn('RELEASE = "v0.1.0"', index)
        self.assertIn("v0.1.0", readme)
        self.assertNotIn("@TAG@", index + readme)


@unittest.skipUnless(POSIX and shutil.which("npm"), "the stand-in binary is a shell script, and npm is needed")
class Smoke(unittest.TestCase):
    def test_the_packages_install_and_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_release(root / "archives")
            build_wheels_args = ["--version", "v0.1.0", "--archives", str(root / "archives")]
            for script, out in (("build_wheels.py", "python"), ("build_npm.py", "npm")):
                subprocess.run(
                    [sys.executable, str(PACKAGING / script), *build_wheels_args, "--out", str(root / "dist" / out)],
                    check=True,
                    capture_output=True,
                )
            done = subprocess.run(
                [sys.executable, str(PACKAGING / "smoke.py"), "--version", "v0.1.0", "--packages", str(root / "dist")],
                capture_output=True,
                text=True,
            )
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
