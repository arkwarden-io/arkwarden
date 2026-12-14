// SPDX-License-Identifier: Apache-2.0

package main

import (
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
)

const prefix = "arkwarden-"

func commandName(name string) string { return prefix + name }

// validToolName refuses names that could point outside PATH or look like
// flags: empty, starting with '-', or containing a path separator.
func validToolName(name string) bool {
	return name != "" && !strings.HasPrefix(name, "-") && !strings.ContainsAny(name, `/\`+string(os.PathSeparator))
}

// dispatch runs arkwarden-<name> with args. It returns the exit code to use
// when the tool is refused, missing or cannot be started; otherwise the tool
// decides the exit code (see execTool).
func dispatch(name string, args []string, stderr io.Writer) int {
	if !validToolName(name) {
		fmt.Fprintf(stderr, "arkwarden: invalid tool name %q\n", name)
		return 2
	}
	cmd := commandName(name)
	path, err := exec.LookPath(cmd)
	if err != nil && !errors.Is(err, exec.ErrDot) && runtime.GOOS == "windows" {
		// Windows cannot run a .mjs file as a command, so run arkwarden-<name>.mjs with node.
		if script := findScript(filepath.SplitList(os.Getenv("PATH")), cmd); script != "" {
			node, nodeErr := exec.LookPath("node")
			if nodeErr != nil {
				_, _ = fmt.Fprintf(stderr, "arkwarden: %s needs Node.js 24 on PATH\n", script)
				return exitNotFound
			}
			return execTool(node, cmd, append([]string{script}, args...))
		}
	}
	if err != nil && !errors.Is(err, exec.ErrDot) {
		fmt.Fprintf(stderr, "arkwarden: %s is not installed (not found on PATH)\n", cmd)
		for _, t := range knownTools {
			if t.name == name {
				fmt.Fprintf(stderr, "To install it: %s\n", t.installHint(runtime.GOOS))
			}
		}
		return exitNotFound
	}
	if err != nil {
		fmt.Fprintf(stderr, "arkwarden: %s resolves to the current directory, which is refused: use a full path on PATH\n", cmd)
		return exitNotFound
	}
	return execTool(path, cmd, args)
}

// pathTools lists the names of the arkwarden-* executables in the PATH
// directories, without the prefix and, on Windows, the extension.
func pathTools() []string {
	seen := map[string]bool{}
	var names []string
	for _, dir := range filepath.SplitList(os.Getenv("PATH")) {
		entries, err := os.ReadDir(dir)
		if err != nil {
			continue
		}
		for _, e := range entries {
			name, ok := strings.CutPrefix(e.Name(), prefix)
			if !ok || e.IsDir() {
				continue
			}
			if name, ok = executableName(dir, e, name); ok && name != "" && !seen[name] {
				seen[name] = true
				names = append(names, name)
			}
		}
	}
	return names
}

// executableName reports whether the directory entry is runnable and returns
// its tool name.
func executableName(dir string, e os.DirEntry, name string) (string, bool) {
	info, err := e.Info()
	if err != nil {
		return "", false
	}
	if runtime.GOOS == "windows" {
		ext := strings.ToLower(filepath.Ext(name))
		switch ext {
		case ".exe", ".cmd", ".bat", ".com", ".mjs":
			return strings.TrimSuffix(name, filepath.Ext(name)), true
		}
		return "", false
	}
	// Follow symlinks (npm links its bins) before checking the mode.
	if info.Mode()&os.ModeSymlink != 0 {
		if info, err = os.Stat(filepath.Join(dir, e.Name())); err != nil {
			return "", false
		}
	}
	return name, info.Mode().IsRegular() && info.Mode()&0o111 != 0
}

// findScript returns the first <cmd>.mjs file in the given PATH directories.
// Relative directories are skipped, as exec.LookPath refuses the current one.
func findScript(dirs []string, cmd string) string {
	for _, dir := range dirs {
		if dir == "" || !filepath.IsAbs(dir) {
			continue
		}
		p := filepath.Join(dir, cmd+".mjs")
		if info, err := os.Stat(p); err == nil && info.Mode().IsRegular() {
			return p
		}
	}
	return ""
}
