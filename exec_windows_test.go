// SPDX-License-Identifier: Apache-2.0

//go:build windows

package main

import (
	"bytes"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
)

const fakeToolExe = "arkwarden-fake.exe"

// A link to the test binary named arkwarden-fake.exe is the fake tool. It
// ignores Ctrl+Break, creates $FAKE_DIR/ready, waits for the test to create
// $FAKE_DIR/sent once the event has gone out, then exits 7 a little later, so a
// launcher that died on the event would lose that code.
func init() {
	if !strings.EqualFold(filepath.Base(os.Args[0]), fakeToolExe) {
		return
	}
	signal.Ignore(os.Interrupt)
	dir := os.Getenv("FAKE_DIR")
	if err := os.WriteFile(filepath.Join(dir, "ready"), nil, 0o644); err != nil {
		os.Exit(90)
	}
	if !waitForFile(filepath.Join(dir, "sent"), time.Minute) {
		os.Exit(91)
	}
	time.Sleep(500 * time.Millisecond)
	os.Exit(7)
}

func waitForFile(path string, timeout time.Duration) bool {
	for deadline := time.Now().Add(timeout); time.Now().Before(deadline); time.Sleep(20 * time.Millisecond) {
		if _, err := os.Stat(path); err == nil {
			return true
		}
	}
	return false
}

var (
	kernel32                     = syscall.NewLazyDLL("kernel32.dll")
	procAllocConsole             = kernel32.NewProc("AllocConsole")
	procGenerateConsoleCtrlEvent = kernel32.NewProc("GenerateConsoleCtrlEvent")
)

// Ctrl+Break reaches the launcher through the console it shares with the tool.
// The launcher must stay alive, wait for the tool and exit with its code.
func TestCtrlBreakKeepsLauncherAlive(t *testing.T) {
	// GenerateConsoleCtrlEvent needs a console shared with the target. Allocate
	// one if the test runs without; this fails harmlessly when there is one.
	procAllocConsole.Call()

	dir := t.TempDir()
	if err := os.Link(os.Args[0], filepath.Join(dir, fakeToolExe)); err != nil {
		t.Fatal(err)
	}

	var stderr bytes.Buffer
	cmd := exec.Command(os.Args[0], "fake")
	cmd.Env = append(os.Environ(), "ARKWARDEN_TEST_MAIN=1", "PATH="+dir, "FAKE_DIR="+dir)
	cmd.Stderr = &stderr
	cmd.SysProcAttr = &syscall.SysProcAttr{CreationFlags: syscall.CREATE_NEW_PROCESS_GROUP}
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	done := make(chan int, 1)
	go func() {
		err := cmd.Wait()
		if ee, ok := err.(*exec.ExitError); ok {
			done <- ee.ExitCode()
		} else if err != nil {
			done <- -1
		} else {
			done <- 0
		}
	}()
	defer cmd.Process.Kill()
	exited := func(code int) {
		t.Fatalf("launcher exited with %d (%#x), want it to wait for the tool's 7 (stderr %q)", code, uint32(code), stderr.String())
	}

	// A new executable can take a while to start on a machine with an
	// antivirus that scans it first.
	if !waitForFile(filepath.Join(dir, "ready"), 2*time.Minute) {
		t.Fatal("the tool never started")
	}

	// The launcher leads its own process group, so the event reaches the
	// launcher and the tool but not the test.
	if r, _, err := procGenerateConsoleCtrlEvent.Call(syscall.CTRL_BREAK_EVENT, uintptr(cmd.Process.Pid)); r == 0 {
		t.Fatalf("GenerateConsoleCtrlEvent: %v", err)
	}
	select {
	case code := <-done:
		exited(code)
	case <-time.After(time.Second):
	}
	if err := os.WriteFile(filepath.Join(dir, "sent"), nil, 0o644); err != nil {
		t.Fatal(err)
	}
	select {
	case code := <-done:
		if code != 7 {
			exited(code)
		}
	case <-time.After(30 * time.Second):
		t.Fatal("launcher did not exit after the tool did")
	}
}
