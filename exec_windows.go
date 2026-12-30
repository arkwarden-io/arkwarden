// SPDX-License-Identifier: Apache-2.0

//go:build windows

package main

import (
	"errors"
	"fmt"
	"os"
	"os/exec"
	"os/signal"
)

// execTool runs the tool with the launcher's standard streams and returns its
// exit code, as Windows has no exec that replaces the process. Ctrl+C reaches
// the tool through the shared console; the launcher ignores it and waits, so
// it neither dies before the tool has cleaned up nor loses the exit code.
//
// A batch file (.cmd, .bat) runs through cmd.exe: arguments it could read as
// syntax are refused, and it may not take commands from the current directory.
func execTool(path, name string, args []string) int {
	batch := isBatchFile(path)
	if arg, unsafe := batchUnsafeArg(args); batch && unsafe {
		fmt.Fprintf(os.Stderr, "arkwarden: cannot pass the argument %q to %s: it is a Windows batch file, where & | < > ^ %% ! \" and line breaks are not safe\n", arg, name)
		return 2
	}
	interrupts := make(chan os.Signal, 1)
	signal.Notify(interrupts, os.Interrupt)
	defer signal.Stop(interrupts)
	cmd := exec.Command(path, args...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	if batch {
		cmd.Env = batchEnv(os.Environ())
	}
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
