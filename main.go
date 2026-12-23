// SPDX-License-Identifier: Apache-2.0

// Command arkwarden is a small launcher: `arkwarden <tool> [args...]` runs the
// installed `arkwarden-<tool>` command, the way git runs git-<tool>.
package main

import (
	"fmt"
	"io"
	"os"
	"os/exec"
	"runtime"
	"runtime/debug"
	"sort"
	"strings"
)

// version is set at release time with -ldflags "-X main.version=...". A build
// without it (go install) reports the module version the Go toolchain recorded.
var version = "dev"

// buildVersion is the version to report: the one set at release time, else the
// module version the Go toolchain recorded, else "dev".
func buildVersion() string {
	if version != "dev" {
		return version
	}
	if info, ok := debug.ReadBuildInfo(); ok && info.Main.Version != "" && info.Main.Version != "(devel)" {
		return info.Main.Version
	}
	return version
}

// A tool is one of the ArkWarden commands the launcher knows how to install.
type tool struct {
	name string // the launcher name; the command is arkwarden-<name>
	hint string // how to install it
	// windowsHint replaces hint on Windows, where the launcher runs a .mjs
	// tool with node instead of as a command.
	windowsHint string
}

// installHint is how to install the tool on the given operating system.
func (t tool) installHint(goos string) string {
	if goos == "windows" && t.windowsHint != "" {
		return t.windowsHint
	}
	return t.hint
}

// windowsNodeHint is the Windows install of a tool shipped as one .mjs file:
// the launcher runs arkwarden-<name>.mjs from PATH with node.
func windowsNodeHint(file, releases, command string) string {
	return fmt.Sprintf("download %s from %s and save it as %s.mjs in a folder on your PATH (needs Node.js 24 on PATH)",
		file, releases, command)
}

var knownTools = []tool{
	{"scan", "npm install -g @arkwarden/scan", ""},
	{"refactor", "npm install -g @arkwarden/refactor", ""},
	{"import", "download the archive for your cloud (aws, azure or google) from https://github.com/arkwarden-io/arkwarden-import/releases", ""},
	{"runbooks", "download it from https://github.com/arkwarden-io/arkwarden-runbooks/releases", ""},
	{"diagram", "download arkwarden-diagram-<version>.mjs from https://github.com/arkwarden-io/arkwarden-diagram/releases, save it as arkwarden-diagram on your PATH and make it executable (needs Node.js 24)",
		windowsNodeHint("arkwarden-diagram-<version>.mjs", "https://github.com/arkwarden-io/arkwarden-diagram/releases", "arkwarden-diagram")},
	{"blastmap", "download arkwarden-blastmap.mjs from https://github.com/arkwarden-io/arkwarden-blastmap/releases, save it as arkwarden-blastmap on your PATH and make it executable (needs Node.js 24)",
		windowsNodeHint("arkwarden-blastmap.mjs", "https://github.com/arkwarden-io/arkwarden-blastmap/releases", "arkwarden-blastmap")},
	{"graph", "download it from https://github.com/arkwarden-io/arkwarden-graph/releases", ""},
	{"mcp", "npm install -g @arkwarden/mcp", ""},
}

// importCommands are arkwarden-import's own commands, run without the tool name:
// `arkwarden discover aws` runs `arkwarden-import discover aws`. They are checked first, so
// no tool may be named like one (TestNoToolIsNamedLikeAnImportCommand): `verify` is
// Import's even though Diagram has a `verify` too, reached as `arkwarden diagram verify`.
var importCommands = map[string]bool{
	"discover": true, "drift": true, "verify": true, "pick": true, "export": true,
	"report": true, "fold": true, "services": true, "bootstrap": true, "cfn": true,
}

const exitNotFound = 127

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

// run returns the exit code. Dispatching to a tool replaces the process on
// Unix, so it only returns there when the tool cannot be started.
func run(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		printUsage(stdout)
		return 0
	}
	switch args[0] {
	case "help", "-h", "--help":
		if len(args) > 1 && args[0] == "help" {
			tool, rest := route(args[1:])
			return dispatch(tool, append(rest, "--help"), stderr)
		}
		printUsage(stdout)
		return 0
	case "version", "--version":
		fmt.Fprintln(stdout, "arkwarden", buildVersion())
		return 0
	}
	tool, rest := route(args)
	return dispatch(tool, rest, stderr)
}

// route picks the tool for a command line: an import command goes to arkwarden-import with
// the command kept as its first argument; anything else names the tool itself.
func route(args []string) (string, []string) {
	if importCommands[args[0]] {
		return "import", args
	}
	return args[0], args[1:]
}

func printUsage(w io.Writer) {
	fmt.Fprint(w, `arkwarden runs the installed ArkWarden tools.

Usage:
  arkwarden <tool> [args...]   run arkwarden-<tool> with the arguments
  arkwarden <command> [args...]
                               run an Import command: discover, drift, verify, pick,
                               export, report, fold, services, bootstrap, cfn
  arkwarden help <tool>        show a tool's own help
  arkwarden version            show the launcher's version

Tools:
`)
	known := map[string]bool{}
	for _, t := range knownTools {
		known[t.name] = true
		if _, err := exec.LookPath(commandName(t.name)); err == nil {
			fmt.Fprintf(w, "  %-9s installed\n", t.name)
		} else {
			fmt.Fprintf(w, "  %-9s not installed: %s\n", t.name, t.installHint(runtime.GOOS))
		}
	}
	var others []string
	for _, name := range pathTools() {
		if !known[name] {
			others = append(others, name)
		}
	}
	if len(others) > 0 {
		sort.Strings(others)
		fmt.Fprintf(w, "\nOther arkwarden-* commands on PATH:\n  %s\n", strings.Join(others, "\n  "))
	}
}
