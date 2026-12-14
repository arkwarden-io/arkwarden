// SPDX-License-Identifier: Apache-2.0

package main

import (
	"bytes"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// The tests run the launcher as a subprocess of the test binary: with
// ARKWARDEN_TEST_MAIN set, the binary runs main instead of the tests.
func TestMain(m *testing.M) {
	if os.Getenv("ARKWARDEN_TEST_MAIN") == "1" {
		main()
		return
	}
	os.Exit(m.Run())
}

// fakeTools makes a directory of fake arkwarden-* commands, which print their
// arguments one per line and exit with $FAKE_EXIT, and returns it.
func fakeTools(t *testing.T, names ...string) string {
	t.Helper()
	if runtime.GOOS == "windows" {
		t.Skip("the fake tools are shell scripts")
	}
	dir := t.TempDir()
	script := "#!/bin/sh\nfor a in \"$@\"; do echo \"arg:$a\"; done\nexit ${FAKE_EXIT:-0}\n"
	for _, n := range names {
		if err := os.WriteFile(dir+"/arkwarden-"+n, []byte(script), 0o755); err != nil {
			t.Fatal(err)
		}
	}
	return dir
}

// launch runs the launcher with PATH set to dir and returns what it printed
// and its exit code.
func launch(t *testing.T, dir string, env []string, args ...string) (stdout, stderr string, code int) {
	t.Helper()
	var out, errOut bytes.Buffer
	cmd := exec.Command(os.Args[0], args...)
	cmd.Env = append([]string{"ARKWARDEN_TEST_MAIN=1", "PATH=" + dir, "GOCOVERDIR=" + os.Getenv("GOCOVERDIR")}, env...)
	cmd.Stdout, cmd.Stderr = &out, &errOut
	err := cmd.Run()
	if ee, ok := err.(*exec.ExitError); ok {
		code = ee.ExitCode()
	} else if err != nil {
		t.Fatal(err)
	}
	return out.String(), errOut.String(), code
}

func TestDispatch(t *testing.T) {
	dir := fakeTools(t, "import", "graph")
	tests := []struct {
		name       string
		args       []string
		env        []string
		wantCode   int
		wantStdout string // exact
		wantStderr string // substring
	}{
		{"passes args unchanged", []string{"import", "aws", "--services=vpc,sg,s3", "--regions=eu-west-2"}, nil, 0,
			"arg:aws\narg:--services=vpc,sg,s3\narg:--regions=eu-west-2\n", ""},
		{"keeps flags, spaces and empty args", []string{"graph", "--help", "a b", "", "-h"}, nil, 0,
			"arg:--help\narg:a b\narg:\narg:-h\n", ""},
		{"no args", []string{"graph"}, nil, 0, "", ""},
		{"exit code passes through", []string{"import", "x"}, []string{"FAKE_EXIT=3"}, 3, "arg:x\n", ""},
		{"help <tool> runs the tool's --help", []string{"help", "import"}, nil, 0, "arg:--help\n", ""},
		{"missing tool exits 127 with the hint", []string{"diagram"}, nil, 127, "",
			"arkwarden-diagram is not installed"},
		{"missing blastmap exits 127 with its hint", []string{"blastmap", "import"}, nil, 127, "",
			"arkwarden-blastmap is not installed (not found on PATH)\nTo install it: download arkwarden-blastmap.mjs from"},
		{"missing tool names the npm package", []string{"mcp"}, nil, 127, "", "npm install -g @arkwarden/mcp"},
		{"missing refactor looks for arkwarden-refactor", []string{"refactor", "assess"}, nil, 127, "", "arkwarden-refactor"},
		{"help for a missing tool exits 127", []string{"help", "refactor"}, nil, 127, "", "npm install -g @arkwarden/refactor"},
		{"unknown tool has no hint", []string{"nope"}, nil, 127, "", "arkwarden-nope is not installed"},
		{"an import command goes to arkwarden-import", []string{"discover", "aws", "--regions=eu-west-2"}, nil, 0,
			"arg:discover\narg:aws\narg:--regions=eu-west-2\n", ""},
		{"drift goes to arkwarden-import", []string{"drift", "infrastructure"}, nil, 0, "arg:drift\narg:infrastructure\n", ""},
		{"help <import command> runs its --help", []string{"help", "verify"}, nil, 0, "arg:verify\narg:--help\n", ""},
		{"a tool name wins over an import command", []string{"mcp"}, nil, 127, "", "arkwarden-mcp is not installed"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			stdout, stderr, code := launch(t, dir, tt.env, tt.args...)
			if code != tt.wantCode {
				t.Errorf("exit code = %d, want %d (stderr %q)", code, tt.wantCode, stderr)
			}
			if stdout != tt.wantStdout {
				t.Errorf("stdout = %q, want %q", stdout, tt.wantStdout)
			}
			if !strings.Contains(stderr, tt.wantStderr) {
				t.Errorf("stderr = %q, want it to contain %q", stderr, tt.wantStderr)
			}
		})
	}
}

func TestBadNamesRefused(t *testing.T) {
	// A tool outside PATH that a bad name could reach.
	dir := fakeTools(t, "import")
	for _, name := range []string{"../import", "a/b", `a\b`, "/bin/sh", "-x", "--flag", ""} {
		t.Run(name, func(t *testing.T) {
			_, stderr, code := launch(t, dir, nil, name, "arg")
			if code != 2 || !strings.Contains(stderr, "invalid tool name") {
				t.Errorf("exit code = %d, stderr = %q; want 2 and an invalid tool name message", code, stderr)
			}
		})
	}
	for _, name := range []string{"import", "graph", "x.y", "a-b"} {
		if !validToolName(name) {
			t.Errorf("validToolName(%q) = false, want true", name)
		}
	}
}

func TestHelpListing(t *testing.T) {
	dir := fakeTools(t, "import", "mcp", "custom")
	// Not executable, so not a tool.
	if err := os.WriteFile(dir+"/arkwarden-plain", []byte("data"), 0o644); err != nil {
		t.Fatal(err)
	}
	for _, args := range [][]string{nil, {"help"}, {"-h"}, {"--help"}} {
		t.Run(strings.Join(args, " "), func(t *testing.T) {
			stdout, stderr, code := launch(t, dir, nil, args...)
			if code != 0 || stderr != "" {
				t.Fatalf("exit code = %d, stderr = %q; want 0 and nothing", code, stderr)
			}
			if !strings.Contains(stdout, "Usage:") {
				t.Errorf("no usage in %q", stdout)
			}
			want := map[string]string{
				"import":   "installed",
				"mcp":      "installed",
				"graph":    "not installed: download it from https://github.com/arkwarden-io/arkwarden-graph/releases",
				"refactor": "not installed: npm install -g @arkwarden/refactor",
				"diagram":  "not installed: download arkwarden-diagram-<version>.mjs from https://github.com/arkwarden-io/arkwarden-diagram/releases, save it as arkwarden-diagram on your PATH and make it executable (needs Node.js 24)",
				"blastmap": "not installed: download arkwarden-blastmap.mjs from https://github.com/arkwarden-io/arkwarden-blastmap/releases, save it as arkwarden-blastmap on your PATH and make it executable (needs Node.js 24)",
				"runbooks": "not installed: download it from https://github.com/arkwarden-io/arkwarden-runbooks/releases",
			}
			for tool, status := range want {
				if !hasLine(stdout, "  "+tool, status) {
					t.Errorf("no %q line with %q in:\n%s", tool, status, stdout)
				}
			}
			other := stdout[strings.Index(stdout, "Other arkwarden-*"):]
			if !strings.Contains(other, "\n  custom") || strings.Contains(other, "plain") || strings.Contains(other, "import") {
				t.Errorf("other commands wrong:\n%s", other)
			}
		})
	}
}

// hasLine reports whether a line starts with start and ends with suffix after
// the tool's name, ignoring the padding between them.
func hasLine(out, start, status string) bool {
	for _, l := range strings.Split(out, "\n") {
		if strings.HasPrefix(l, start+" ") && strings.TrimSpace(strings.TrimPrefix(l, start)) == status {
			return true
		}
	}
	return false
}

func TestVersion(t *testing.T) {
	dir := t.TempDir()
	if runtime.GOOS == "windows" {
		t.Skip("subprocess tests skipped on Windows")
	}
	for _, arg := range []string{"version", "--version"} {
		stdout, _, code := launch(t, dir, nil, arg)
		if code != 0 || stdout != "arkwarden dev\n" {
			t.Errorf("%s: exit code = %d, stdout = %q", arg, code, stdout)
		}
	}
}

// A tool found through the current directory must never run: a repository that
// plants arkwarden-import in its root would otherwise get code execution.
func TestToolInCurrentDirectoryRefused(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("the fake tools are shell scripts")
	}
	for _, path := range []string{".", "rel", ":/nonexistent", ".:/nonexistent"} {
		t.Run("PATH="+path, func(t *testing.T) {
			dir := fakeTools(t, "import")
			if err := os.Mkdir(dir+"/rel", 0o755); err != nil {
				t.Fatal(err)
			}
			if err := os.Rename(dir+"/arkwarden-import", dir+"/rel/arkwarden-import"); err != nil {
				t.Fatal(err)
			}
			// "." entries resolve against the working directory, which holds the
			// tool; the relative entry "rel" is searched from the directory above it.
			cwd := dir + "/rel"
			if path == "rel" {
				cwd = dir
			}
			var out, errOut bytes.Buffer
			cmd := exec.Command(os.Args[0], "import", "aws")
			cmd.Dir = cwd
			cmd.Env = []string{"ARKWARDEN_TEST_MAIN=1", "PATH=" + path, "GOCOVERDIR=" + os.Getenv("GOCOVERDIR")}
			cmd.Stdout, cmd.Stderr = &out, &errOut
			code := 0
			if ee, ok := cmd.Run().(*exec.ExitError); ok {
				code = ee.ExitCode()
			}
			if code != exitNotFound || out.Len() != 0 || !strings.Contains(errOut.String(), "resolves to the current directory") {
				t.Errorf("exit code = %d, stdout = %q, stderr = %q; want 127, no output and a current directory refusal", code, out.String(), errOut.String())
			}
		})
	}
}

// A .mjs file is not a command on Windows, which finds only the extensions in
// PATHEXT: the launcher runs it with node, so the Diagram and Blastmap hints
// there ask for the .mjs file on PATH, not for a file that is "made executable".
func TestInstallHintWindowsShim(t *testing.T) {
	for _, tool := range knownTools {
		switch tool.name {
		case "diagram", "blastmap":
			cmd := commandName(tool.name)
			win := tool.installHint("windows")
			for _, want := range []string{cmd + ".mjs", "PATH", "Node.js 24"} {
				if !strings.Contains(win, want) {
					t.Errorf("%s: windows hint %q lacks %q", tool.name, win, want)
				}
			}
			if strings.Contains(win, "executable") {
				t.Errorf("%s: windows hint %q still says to make the file executable", tool.name, win)
			}
			if got := tool.installHint("linux"); !strings.Contains(got, "make it executable") || strings.Contains(got, ".cmd") {
				t.Errorf("%s: unix hint = %q, want the executable bit and no .cmd", tool.name, got)
			}
		default:
			if tool.installHint("windows") != tool.installHint("linux") {
				t.Errorf("%s: the hint differs between Windows and Linux", tool.name)
			}
		}
	}
}

// findScript finds arkwarden-<name>.mjs in the PATH directories in order and
// never in a relative directory, as exec.LookPath refuses the current one.
func TestFindScript(t *testing.T) {
	rel, first, second := "relative", t.TempDir(), t.TempDir()
	if err := os.WriteFile(filepath.Join(second, "arkwarden-diagram.mjs"), []byte(""), 0o644); err != nil {
		t.Fatal(err)
	}
	if got := findScript([]string{rel, first, second}, "arkwarden-diagram"); got != filepath.Join(second, "arkwarden-diagram.mjs") {
		t.Errorf("findScript = %q, want the file in the second directory", got)
	}
	if err := os.WriteFile(filepath.Join(first, "arkwarden-diagram.mjs"), []byte(""), 0o644); err != nil {
		t.Fatal(err)
	}
	if got := findScript([]string{first, second}, "arkwarden-diagram"); got != filepath.Join(first, "arkwarden-diagram.mjs") {
		t.Errorf("findScript = %q, want the first directory on PATH", got)
	}
	if got := findScript([]string{first}, "arkwarden-blastmap"); got != "" {
		t.Errorf("findScript = %q for a missing tool, want empty", got)
	}
	t.Chdir(t.TempDir())
	if err := os.Mkdir(rel, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(rel, "arkwarden-mcp.mjs"), []byte(""), 0o644); err != nil {
		t.Fatal(err)
	}
	if got := findScript([]string{rel}, "arkwarden-mcp"); got != "" {
		t.Errorf("findScript = %q from a relative directory, want empty", got)
	}
}

// An Import command is routed before a tool name, so no tool may be named like
// one: it could never be reached. `verify` is Import's, and Diagram's is
// reached through the tool name.
func TestNoToolIsNamedLikeAnImportCommand(t *testing.T) {
	for _, tl := range knownTools {
		if importCommands[tl.name] {
			t.Errorf("the tool %q is also an Import command, so `arkwarden %s` never reaches it", tl.name, tl.name)
		}
	}
	for _, c := range []struct {
		args []string
		tool string
		rest []string
	}{
		{[]string{"verify", "x"}, "import", []string{"verify", "x"}},
		{[]string{"diagram", "verify", "x"}, "diagram", []string{"verify", "x"}},
		{[]string{"mcp"}, "mcp", []string{}},
	} {
		tool, rest := route(c.args)
		if tool != c.tool || strings.Join(rest, " ") != strings.Join(c.rest, " ") {
			t.Errorf("route(%v) = %q %v, want %q %v", c.args, tool, rest, c.tool, c.rest)
		}
	}
}
