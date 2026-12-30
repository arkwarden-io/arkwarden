<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/arkwarden-io/.github/main/brand/logo-white.svg">
  <img alt="ArkWarden" src="https://raw.githubusercontent.com/arkwarden-io/.github/main/brand/logo-black.svg" width="240">
</picture>

# arkwarden

A tiny launcher for the ArkWarden command-line tools. `arkwarden <tool>` runs
the installed `arkwarden-<tool>` command, the way `git <tool>` runs
`git-<tool>`, so one command name reaches every tool and each tool stays a
separate download. Documentation for every tool is at
[arkwarden.io/docs](https://arkwarden.io/docs).

| Command | Tool | Install |
| --- | --- | --- |
| `arkwarden scan` | Scan | `npm install -g @arkwarden/scan` |
| `arkwarden refactor` | Refactor | `npm install -g @arkwarden/refactor` |
| `arkwarden import` | Import cloud resources as Terraform or OpenTofu | [releases](https://github.com/arkwarden-io/arkwarden-import/releases): the archive for your cloud (`aws`, `azure` or `google`) |
| `arkwarden runbooks` | Runbooks | [releases](https://github.com/arkwarden-io/arkwarden-runbooks/releases) |
| `arkwarden diagram` | Diagram | [releases](https://github.com/arkwarden-io/arkwarden-diagram/releases): save `arkwarden-diagram-<version>.mjs` as `arkwarden-diagram` on your `PATH` and make it executable (needs Node.js 24) |
| `arkwarden blastmap` | Put scanner findings (SARIF) on your architecture map and trace how each one spreads | [releases](https://github.com/arkwarden-io/arkwarden-blastmap/releases): save `arkwarden-blastmap.mjs` as `arkwarden-blastmap` on your `PATH` and make it executable (needs Node.js 24) |
| `arkwarden graph` | Graph | [releases](https://github.com/arkwarden-io/arkwarden-graph/releases) |
| `arkwarden mcp` | MCP server | `npm install -g @arkwarden/mcp` |

On Windows, save it as `arkwarden-diagram.mjs` (or `arkwarden-blastmap.mjs`) in a
folder on your `PATH` instead; the launcher runs it with `node`, which must be on
your `PATH` too.

## Install

```sh
npm install -g arkwarden
pipx install arkwarden        # or: pip install arkwarden
go install github.com/arkwarden-io/arkwarden@latest
```

Or download the archive for your system from the
[releases](https://github.com/arkwarden-io/arkwarden/releases), unpack it and
put `arkwarden` on your `PATH`.

The npm package and the Python wheels (Linux, macOS and Windows, x64 and arm64)
hold the launcher of the release unchanged, built from the signed archives, so
nothing is downloaded when they are installed. They are published by the release
workflow, with provenance (npm) and attestations (PyPI).

Then install the tools you want (see the table above). The launcher itself has
no dependencies and does nothing else.

## Verify a download

Each release carries a SHA-256 checksum file, a keyless [Sigstore](https://www.sigstore.dev/)
signature of it (`arkwarden_<version>_SHA256SUMS.sigstore.json`), and a build
provenance attestation for the archives, all made by the release workflow in
this repository. Check the archive against the checksums, then the checksums
against the signature (needs [cosign](https://docs.sigstore.dev/cosign/)):

```sh
sha256sum --ignore-missing -c arkwarden_<version>_SHA256SUMS
cosign verify-blob \
  --bundle arkwarden_<version>_SHA256SUMS.sigstore.json \
  --certificate-identity-regexp '^https://github.com/arkwarden-io/arkwarden/\.github/workflows/release\.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  arkwarden_<version>_SHA256SUMS
```

Or check the archive's provenance with the GitHub CLI:

```sh
gh attestation verify arkwarden_<version>_<os>_<arch>.tar.gz --repo arkwarden-io/arkwarden
```

`<version>` is the release number without the leading `v`. Windows archives are `.zip`; on macOS use `shasum -a 256 --ignore-missing -c` for the first command.

The tools you install separately are not covered by that: check each against its own release. Diagram and Blastmap ship one `.mjs` file, a `SHA256SUMS` file and a build provenance attestation, so before putting the file on your `PATH`:

```sh
sha256sum --ignore-missing -c SHA256SUMS
gh attestation verify arkwarden-diagram-<version>.mjs --repo arkwarden-io/arkwarden-diagram
```

(`arkwarden-blastmap.mjs` and `--repo arkwarden-io/arkwarden-blastmap` for Blastmap.)

## Usage

```sh
arkwarden discover aws --services=vpc,sg,s3 --regions=eu-west-2
arkwarden import aws --services=vpc,sg,s3 --regions=eu-west-2
arkwarden drift infrastructure
arkwarden refactor assess
arkwarden graph ...
```

Import's own commands run without the tool name: `discover`, `drift`, `verify`,
`pick`, `export`, `report`, `fold`, `services`, `bootstrap` and `cfn` all go to
`arkwarden-import`. No tool is named like one of them, so `arkwarden mcp` is the
MCP server. `arkwarden verify` is always Import's `verify`; Diagram's is
`arkwarden diagram verify`.

Arguments pass through unchanged. On Linux and macOS the launcher replaces
itself with the tool, so signals and exit codes are the tool's own; on Windows
it runs the tool and exits with its exit code.

On Windows, a tool installed with npm is a `.cmd` file, which `cmd.exe` runs.
For such a tool the launcher refuses an argument that holds `&`, `|`, `<`, `>`,
`^`, `%`, `!`, `"` or a line break, and exits with code 2, because `cmd.exe`
could read it as part of a command. It also sets
`NoDefaultCurrentDirectoryInExePath`, so the `.cmd` file does not take `node`
or another program from the current directory.

Neither protection covers the `arkwarden.cmd` file that npm makes for the
launcher itself: when a command goes through that file, `cmd.exe` runs it before
the launcher starts. Where arguments or the current directory are not trusted,
install the launcher with pipx or from a release archive.

```sh
arkwarden                # usage, and which tools are installed
arkwarden help import    # the tool's own help (arkwarden-import --help)
arkwarden version        # the launcher's version
```

If a tool is not installed, the launcher says which `arkwarden-<tool>` command
it did not find and how to install it, and exits with code 127. Any other
`arkwarden-*` command on your `PATH` works the same way and is listed by
`arkwarden help`. Tool names with a path separator or a leading `-` are
refused.

## Build

The packages for npm and PyPI are built from a release's archives by the scripts in
[`packaging/`](packaging), which the release workflow runs; `python -m unittest
discover -s packaging/tests` tests them.


```sh
go build -ldflags "-s -w -X main.version=v0.1.0" .
```

## Contributing

Contributions need a signed [CLA](CLA.md): the `CLA` check on your pull request tells you how to sign, once.

## Licence

Apache-2.0, see [LICENSE](LICENSE).

## Trade marks

ArkWarden™ is a trade mark of ArkWarden Ltd. Terraform is a trademark of HashiCorp, Inc. OpenTofu is a trademark of The Linux Foundation. Other names are trademarks of their owners. ArkWarden is not affiliated with, endorsed by or sponsored by any of them; their names are used only to say what the software works with.
