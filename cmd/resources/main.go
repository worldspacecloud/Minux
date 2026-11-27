// resources reports container allocations, never falls back to host hardware.
package main

import (
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

func read(root, name string) string {
	b, _ := os.ReadFile(filepath.Join(root, name))
	return strings.TrimSpace(string(b))
}
func positive(s string) float64 {
	n, _ := strconv.ParseFloat(s, 64)
	if n > 0 && n < 1e18 {
		return n
	}
	return 0
}
func minimum(a, b float64) float64 {
	if a == 0 || (b > 0 && b < a) {
		return b
	}
	return a
}
func cpus(s string) float64 {
	var count float64
	if s == "" {
		return 0
	}
	for _, r := range strings.Split(s, ",") {
		parts := strings.Split(r, "-")
		lo, err := strconv.Atoi(parts[0])
		if err != nil || lo < 0 {
			return 0
		}
		if len(parts) == 1 {
			count++
			continue
		}
		if len(parts) != 2 {
			return 0
		}
		hi, err := strconv.Atoi(parts[1])
		if err != nil || hi < lo {
			return 0
		}
		count += float64(hi - lo + 1)
	}
	return count
}
func allocation(root string) (float64, float64) {
	memory := positive(read(root, "memory.max"))
	if memory == 0 {
		memory = positive(read(root, "memory/memory.limit_in_bytes"))
	}
	memory = minimum(memory, positive(os.Getenv("SERVER_MEMORY"))*1024*1024)
	var cpu float64
	fields := strings.Fields(read(root, "cpu.max"))
	if len(fields) == 2 && positive(fields[1]) > 0 {
		cpu = positive(fields[0]) / positive(fields[1])
	}
	if cpu == 0 {
		q := positive(read(root, "cpu/cpu.cfs_quota_us"))
		p := positive(read(root, "cpu/cpu.cfs_period_us"))
		if p > 0 {
			cpu = q / p
		}
	}
	set := read(root, "cpuset.cpus.effective")
	if set == "" {
		set = read(root, "cpuset/cpuset.cpus")
	}
	cpu = minimum(cpu, cpus(set))
	return cpu, memory
}
func main() {
	root := "/minux/cgroup"
	if _, err := os.Stat(root); err != nil {
		root = "/sys/fs/cgroup"
	}
	cpu, memory := allocation(root)
	mode := "all"
	if len(os.Args) > 1 {
		mode = os.Args[1]
	}
	if mode == "cpu" || mode == "all" {
		if cpu > 0 {
			fmt.Printf("%.2f vCPU (cgroup limit)\n", cpu)
		} else {
			fmt.Println("No finite CPU allocation detected")
		}
	}
	if mode == "memory" || mode == "all" {
		if memory > 0 {
			fmt.Printf("%.0f MiB (allocation)\n", memory/1024/1024)
		} else {
			fmt.Println("No finite memory allocation detected")
		}
	}
}
