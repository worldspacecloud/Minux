# Minux

Created with **CodeX + [WorldSpace.cloud](https://worldspace.cloud)**.

A normal Pterodactyl egg for a small, persistent Linux userspace. Choose Alpine,
Ubuntu or Debian, then its version, in the first-start console. Commands run in
the distribution's **real Bash**. No custom command interpreter, Wings fork,
privileged container, Docker socket, KVM or runtime QEMU.

[Verification results and remaining integration checks](docs/verification.md)

## What it provides

* Alpine 3.22 / 3.23, Ubuntu 22.04 / 24.04, Debian 12 / 13.
* One image supporting `linux/amd64` and `linux/arm64`.
* Offline rootfs installation; no download script fetched at server startup.
* Persistent packages, configuration and `/root` in `.minux/rootfs`.
* `/mnt/data` maps to the server's `data` directory for convenient SFTP uploads.
* PRoot emulates root inside that userspace; the outer process stays unprivileged.
* A Fastfetch default configuration displaying cgroup CPU and memory allocations.

## Honest limits

This is a container userspace, **not a VM**. PRoot translates filesystem syscalls
with `ptrace`; filesystem-heavy work has overhead. Executables match the node's
CPU architecture. There is no systemd boot, kernel management, real root,
mounting filesystems, kernel modules or guaranteed compatibility with all packages.
Run services directly, for example `python3 -m http.server 8080 --bind 0.0.0.0`.

**UFW cannot manage the network in a standard unprivileged egg.** Installing it
does not grant `NET_ADMIN`. Minux deliberately does not request this capability.
All allocations assigned to the server by Pterodactyl are available to programs
in the same container. Listen on `0.0.0.0` and the allocated container port.
Allowing an unallocated port in a guest firewall would not publish it on the node.
Inbound TCP/UDP mappings and host firewall rules remain the node admin's job.
Outbound connectivity and access between containers follow the node's existing
network policy; an egg cannot add host-level network isolation.

Docker enforces CPU/RAM limits set by Wings. Fastfetch's provided user config
shows cgroup allocation values, including fractional CPU quotas; when present,
`SERVER_MEMORY` caps the displayed memory at the Panel's allocation rather than
Wings' extra overhead allowance. No host CPU count or RAM total is used as a
fallback. Unlimited/unknown limits are reported as such. Fastfetch itself is not
preinstalled; install it using the guest's repositories if available. The static
helper also works directly: `/minux/bin/resources`.

This config changes **Fastfetch's default display only**. `/proc`, `free`, `lscpu`,
custom Fastfetch options and other tools can still expose host hardware data.
Transparent resource virtualization would need node-side LXCFS or equivalent,
which this project does not install. Disk quota remains managed by Pterodactyl;
`df` can report the host filesystem capacity. This egg cannot make every program
see a VM-sized disk or conceal all host hardware.

## Build locally on a Mac

Start Docker Desktop, then run:

```sh
bash scripts/build.sh
```

This creates `dist/minux.oci.tar` containing both architectures, without publishing
anything. `scripts/build-context.py` avoids AppleDouble/xattr failures on exFAT
volumes. Docker/BuildKit may emulate the other architecture **during builds**;
there is no emulator in the resulting runtime. Docker Desktop itself uses a
Linux VM on macOS; deployment on a Linux Wings node runs in Docker directly.

The universal image contains six compressed minimal rootfs seeds, so choosing a
distribution requires no registry credentials or installer network access. Its
download size is therefore larger than a single-distribution image; only the
chosen rootfs is extracted into the server's storage. The installed guest has
Bash, CA certificates, curl and basic process/network tools. The seeds remain in
read-only image layers shared between servers on a node.

## Pterodactyl

1. Publish the image to a registry the node can pull, or load it into the node's
   Docker image store. Do not upload the OCI archive through the Panel file manager.
2. Generate the egg for your image:

   ```sh
   python3 scripts/generate-egg.py --image ghcr.io/worldspacecloud/minux:latest
   ```

3. Import `eggs/egg-minux.json` into a nest and create a server with that egg.
4. Assign CPU, RAM, storage and all required network allocations in the Panel.
5. Start the server, choose the distribution, then choose a version. Alternatively
   set `DISTRO` and `DISTRO_VERSION` before the first start to skip the questions.
6. Use Bash normally. `exit` ends the session/server. The Panel Stop action sends
   `exit` to Bash; PRoot kills remaining guest processes when that shell exits.
   Kill remains available if a foreground program consumes input.

The installation phase only creates the data directory. Interactive input is
available **after Start**, not during Pterodactyl's noninteractive install job.
Startup variables do not replace an existing rootfs. To reinstall, stop the
server, back up `.minux`, move it aside, set the desired variables and start again.
Never share one rootfs between running servers or between CPU architectures.
Keep this image's entrypoint; it intentionally starts Bash without evaluating
the Panel's `STARTUP` environment string.

### Console behavior

The default `CONSOLE_MODE=panel` uses real interactive Bash with Readline
disabled. Wings submits complete lines and streams logs; it does not expose a
raw terminal to the browser. Readline's cursor movements can overwrite long
commands in that console. Panel mode uses a short prompt, preserves input echo,
accepts long lines, saves Bash history and loads the normal login files. APT
uses plain progress output, and debconf uses text prompts. Standard output is
streamed through a plain pipe so dpkg and similar tools recognize it as log
output; stdin and stderr keep the PTY for prompts and job control. Package confirmations
stay interactive. Existing installations receive these settings on their next
start; the rootfs and user configuration files are kept.

For a raw Docker terminal, set `CONSOLE_MODE=terminal` to retain normal Readline.
SSH sessions start the guest's usual shell and do not source the Panel-specific
startup configuration. Full-screen programs, Tab completion and raw Ctrl-key
handling still need a real terminal; the Panel's own command field controls its
input editing and command recall.

The standard Docker seccomp policy on supported modern Linux kernels normally
permits unprivileged tracing of child processes. A node with a stricter policy
may block PRoot. Do not solve that by enabling privileged mode: use a compatible
node or a different environment. Test on your actual Wings node before rollout.

## Security boundary

Docker/Wings namespaces, cgroups, capabilities and seccomp provide isolation.
PRoot is **not a sandbox**. A guest may bypass its path translation and access
the outer container filesystem as the same unprivileged UID, but this image
does not mount the node filesystem or Docker socket. There is no promise of
zero possible container escape: keep the node kernel, Docker and Wings updated.
Use standard Wings isolation and no additional host mounts or host networking.
Image builds install packages from the upstream distributions' repositories and
build PRoot 5.5.0 from the official source, pinned to commit
`25dc6a3134891f98a79f57ce1c2c1b23ff15cad1`, plus the included one-line ARM64
`faccessat2` syscall mapping fix. Without it, glibc readability checks incorrectly
fail inside the guest and APT rejects readable keyrings. Its corresponding
patched source, including submodules, is included in
`/usr/share/minux/proot-source.tar.gz` (GPL v2 or later).
The embedded SHA256 manifest detects accidental seed corruption; it is not an
independent signature against a compromised image publisher.

## Repository and container image

Source: [worldspacecloud/Minux](https://github.com/worldspacecloud/Minux).

```sh
docker pull ghcr.io/worldspacecloud/minux:latest
```

The image is published after the native AMD64 and ARM64 smoke tests pass in
GitHub Actions. The workflow publishes `latest` on `main`, along with version
and SHA tags as applicable. Pull requests only build and test. It also uploads
a ready-to-import egg artifact. The checked-in egg already uses
`ghcr.io/worldspacecloud/minux:latest`. Make the GHCR package public or configure
node registry authentication before deploying to a Wings node. Review base
image tags and action versions before releases; tags here are not immutable
digest pins.

## Credits

Minux was created with **CodeX + WorldSpace.cloud**. It uses the upstream Linux
distributions, PRoot and Tini; their respective licenses and credits apply.

## References

* [Wings container configuration](https://github.com/pterodactyl/wings/blob/v1.12.1/environment/docker/container.go)
* [PRoot design and limits](https://proot-me.github.io/)
* [Docker security](https://docs.docker.com/engine/security/)
* [LXCFS resource virtualization](https://github.com/lxc/lxcfs)
