#!/bin/bash
set -euo pipefail
umask 077
state=/home/container/.minux
if [[ ! -f "$state/installed" ]]; then
    /opt/minux/setup.sh
fi
root="$state/rootfs"
[[ -x "$root/bin/bash" ]] || { echo 'Missing guest Bash; restore or reinstall rootfs.' >&2; exit 1; }
export PROOT_NO_SECCOMP=1
export HOME=/root USER=root LOGNAME=root SHELL=/bin/bash
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export TMPDIR=/tmp
echo 'Minux ready'
# No eval, command parser, sudo, privileged mode, Docker socket or host network.
# PRoot is path translation, not the security boundary: Docker/Wings provides it.
args=(--kill-on-exit -0 -r "$root" -w /root -b /dev -b /proc
      -b /etc/resolv.conf:/etc/resolv.conf -b /etc/hosts:/etc/hosts
      -b /home/container/data:/mnt/data
      -b /opt/minux/bin:/minux/bin
      -b /sys/fs/cgroup:/minux/cgroup)
if (( $# )); then
    exec /usr/local/bin/proot "${args[@]}" "$@"
fi
exec /usr/local/bin/proot "${args[@]}" /bin/bash --login -i
