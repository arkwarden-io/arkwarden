// SPDX-License-Identifier: Apache-2.0

//go:build windows

package main

import (
	"errors"
	"fmt"
	"os"
	"os/exec"
)

// execTool runs the tool with the launcher's standard streams and returns its
// exit code, as Windows has no exec that replaces the process.
func execTool(path, name string, args []string) int {
	cmd := exec.Command(path, args...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	err := cmd.Run()
	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) {
		return exitErr.ExitCode()
	}
	if err != nil {
		fmt.Fprintf(os.Stderr, "arkwarden: cannot run %s: %v\n", name, err)
		return 1
	}
	return 0
}
