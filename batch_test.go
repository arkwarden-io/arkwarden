// SPDX-License-Identifier: Apache-2.0

package main

import (
	"slices"
	"testing"
)

func TestIsBatchFile(t *testing.T) {
	for path, want := range map[string]bool{
		"arkwarden-scan.cmd": true, "arkwarden-scan.CMD": true, "x.bat": true, "x.Bat": true,
		"arkwarden-import.exe": false, "node": false, "x.cmd.exe": false, "x.mjs": false,
	} {
		if got := isBatchFile(path); got != want {
			t.Errorf("isBatchFile(%q) = %v, want %v", path, got, want)
		}
	}
}

func TestBatchUnsafeArg(t *testing.T) {
	for _, a := range []string{"x&y", "a|b", "a<b", "a>b", "HEAD^", "%USERNAME%", "!x!", `x"y`, "a\rb", "a\nb"} {
		if got, ok := batchUnsafeArg([]string{"ok", a}); !ok || got != a {
			t.Errorf("batchUnsafeArg(%q) = %q, %v; want it refused", a, got, ok)
		}
	}
	safe := []string{"", "a b", "--services=vpc,sg,s3", `C:\Program Files (x86)\x`, "feature/x-1_2.3", "o'brien", "@a;b"}
	if got, ok := batchUnsafeArg(safe); ok {
		t.Errorf("batchUnsafeArg refused %q", got)
	}
}

func TestBatchEnv(t *testing.T) {
	got := batchEnv([]string{"A=1"})
	if want := []string{"A=1", "NoDefaultCurrentDirectoryInExePath=1"}; !slices.Equal(got, want) {
		t.Errorf("batchEnv = %q, want %q", got, want)
	}
}
