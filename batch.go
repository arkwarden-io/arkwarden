// SPDX-License-Identifier: Apache-2.0

package main

import (
	"path/filepath"
	"strings"
)

// Windows runs a .cmd or .bat file, such as the shim npm makes for a tool,
// through cmd.exe. These rules are used by execTool on Windows only; they are
// plain functions so that they are tested on every system.

// batchUnsafeChars are the characters cmd.exe can read as syntax in an
// argument of a batch file, quoted or not. Go quotes arguments for programs, not
// for cmd.exe, so an argument holding one cannot be passed on safely.
const batchUnsafeChars = "&|<>^%!\"\r\n"

func isBatchFile(path string) bool {
	ext := filepath.Ext(path)
	return strings.EqualFold(ext, ".cmd") || strings.EqualFold(ext, ".bat")
}

// batchUnsafeArg returns the first argument that must not reach a batch file.
func batchUnsafeArg(args []string) (string, bool) {
	for _, a := range args {
		if strings.ContainsAny(a, batchUnsafeChars) {
			return a, true
		}
	}
	return "", false
}

// batchEnv stops cmd.exe looking in the current directory before PATH for a
// command named without a path, as an npm shim names node.
func batchEnv(environ []string) []string {
	return append(environ, "NoDefaultCurrentDirectoryInExePath=1")
}
