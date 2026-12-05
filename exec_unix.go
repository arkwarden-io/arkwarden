// SPDX-License-Identifier: Apache-2.0

//go:build !windows

package main

import (
	"fmt"
	"os"
	"syscall"
)

// execTool replaces the launcher with the tool, so signals and the exit code
// are the tool's own. It only returns if the tool cannot be started.
func execTool(path, name string, args []string) int {
	err := syscall.Exec(path, append([]string{name}, args...), os.Environ())
	fmt.Fprintf(os.Stderr, "arkwarden: cannot run %s: %v\n", name, err)
	return 1
}
