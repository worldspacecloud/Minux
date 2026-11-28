# Local verification — 2026-11-28

Built on an ARM64 Mac using Docker Desktop, with both `linux/amd64` and
`linux/arm64` present in the OCI index. Go resource-allocation tests passed
inside the build environment. Shell syntax, Python syntax and egg JSON checks
also passed.

All six ARM64 guests passed `python3 tests/smoke.py --all`:

| Guest | Signed package install | Allocations | Container recreation |
| --- | --- | --- | --- |
| Alpine 3.22 | jq + Fastfetch | 0.50 vCPU / 192 MiB | Preserved |
| Alpine 3.23 | jq + Fastfetch | 0.50 vCPU / 192 MiB | Preserved |
| Ubuntu 22.04 | jq | 0.50 vCPU / 192 MiB | Preserved |
| Ubuntu 24.04 | jq | 0.50 vCPU / 192 MiB | Preserved |
| Debian 12 | jq | 0.50 vCPU / 192 MiB | Preserved |
| Debian 13 | jq | 0.50 vCPU / 192 MiB | Preserved |

These tests used outer UID/GID `12345:12345`, a read-only outer root filesystem,
an executable `/tmp` tmpfs, `no-new-privileges`, Wings' dropped capabilities,
a 256 MiB Docker memory limit and a 0.5 CPU quota. `SERVER_MEMORY=192` verified
that the display prefers the Panel allocation over Docker's overhead allowance.
Both Alpine guests additionally passed real Fastfetch output and an HTTP
connection through a loopback-only published Docker port. A separate first-start
console test selected Alpine and its version and entered normal Bash, with
**all capabilities dropped**.

Full AMD64 runtime validation remains pending a native AMD64 machine. Docker
Desktop's AMD64 emulation could launch Bash, but its PRoot fake-UID behavior did
not pass the package test. This is not recorded as a successful AMD64 runtime
test. The included GitHub Actions workflow runs the same suite on separate
native AMD64 and ARM64 runners before it permits image publication.

No live Pterodactyl Panel or Wings node was available locally. Importing the egg,
Panel console behavior, node-specific seccomp policies and actual allocation
routing must still be checked on the target node. The local Docker restrictions
model the checked Wings v1.12.1 container configuration; they are not a full
Panel integration test or a security audit.

Build and ARM64 test logs are supplied locally in `dist/build.log` and
`dist/smoke-arm64.log`. The image checksum is in `dist/minux.oci.tar.sha256`.

## Panel console regression checks

The original line-editor display issue was reproduced against a real Docker
PTY. `tests/console.py` now drives 80-column PTYs under an arbitrary UID,
read-only outer root, no-new-privileges and all capabilities dropped. Local
ARM64 checks passed for Alpine 3.23, Ubuntu 24.04 and Debian 13:

* An 8 KiB command and multiline heredoc retain their exact content.
* Directory changes, exported variables and background jobs work in Bash.
* The Panel log contains no cursor-redraw escapes or bare carriage returns.
* Debian package installation produces plain progress output.
* Bash history and user login files survive container recreation.
* `CONSOLE_MODE=terminal` restores normal Readline for raw terminals.
* Submitting `exit` stops the container cleanly.

The workflow repeats these PTY checks on native AMD64 and ARM64 before
publishing each image. These checks model Wings' PTY/log transport; a live
Panel browser was not available for direct visual verification.
