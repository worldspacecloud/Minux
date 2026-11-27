package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestAllocation(t *testing.T) {
	t.Setenv("SERVER_MEMORY", "512")
	root := t.TempDir()
	for name, value := range map[string]string{"cpu.max": "150000 100000", "cpuset.cpus.effective": "0-3,6", "memory.max": "671088640"} {
		if err := os.WriteFile(filepath.Join(root, name), []byte(value), 0600); err != nil {
			t.Fatal(err)
		}
	}
	cpu, mem := allocation(root)
	if cpu != 1.5 || mem != 512*1024*1024 {
		t.Fatalf("cpu=%v mem=%v", cpu, mem)
	}
}
func TestUnlimitedDoesNotReportHost(t *testing.T) {
	t.Setenv("SERVER_MEMORY", "")
	cpu, mem := allocation(t.TempDir())
	if cpu != 0 || mem != 0 {
		t.Fatal(cpu, mem)
	}
}
func TestCPUSet(t *testing.T) {
	for input, want := range map[string]float64{"0-3,6": 5, "": 0, "2-1": 0, "abc": 0, "0": 1} {
		if got := cpus(input); got != want {
			t.Fatalf("%s: %v", input, got)
		}
	}
}
