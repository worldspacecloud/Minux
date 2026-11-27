#!/bin/bash
set -euo pipefail
state=/home/container/.minux
mkdir -p "$state" /home/container/data
if [[ -e "$state/installed" ]]; then
    echo 'Minux is already installed. Persistent rootfs kept.'
    exit 0
fi
distro=${DISTRO:-ask}
version=${DISTRO_VERSION:-ask}
if [[ "$distro" == ask ]]; then
    printf 'Base distribution:\n  1) Alpine Linux\n  2) Ubuntu\n  3) Debian\n'
    read -r -p 'Choose [1-3]: ' answer
    case "$answer" in 1|alpine) distro=alpine;; 2|ubuntu) distro=ubuntu;; 3|debian) distro=debian;; *) echo 'Invalid distribution' >&2; exit 1;; esac
fi
case "$distro" in
    alpine) versions='3.22 3.23'; default=3.23;;
    ubuntu) versions='22.04 24.04'; default=24.04;;
    debian) versions='12 13'; default=13;;
    *) echo 'Unsupported distribution' >&2; exit 1;;
esac
if [[ "$version" == ask ]]; then
    read -r -p "Version ($versions) [$default]: " version
    version=${version:-$default}
fi
case " $versions " in *" $version "*) ;; *) echo 'Unsupported version' >&2; exit 1;; esac
seed="$distro-$version.tar.gz"
(cd /opt/minux/seeds; sha256sum -c SHA256SUMS --quiet)
# Interrupted installations are never mistaken for a completed rootfs.
if [[ -e "$state/rootfs" ]]; then
    echo 'Incomplete rootfs found. Move .minux/rootfs aside before retrying.' >&2
    exit 1
fi
mkdir "$state/rootfs"
tar --no-same-owner --same-permissions -xzf "/opt/minux/seeds/$seed" -C "$state/rootfs"
root="$state/rootfs"
mkdir -p "$root"/{dev,proc,sys,tmp,run,mnt/data,minux/bin,root/.config/fastfetch}
# Runtime-generated defaults: no host GPU, disks, motherboard or host name.
cat > "$root/root/.config/fastfetch/config.jsonc" <<'JSON'
{
  "logo": {"type": "none"},
  "modules": [
    "os", "shell", "packages",
    {"type":"command", "key":"CPU allocation", "text":"/minux/bin/resources cpu"},
    {"type":"command", "key":"Memory allocation", "text":"/minux/bin/resources memory"},
    {"type":"custom", "key":"Environment", "format":"Pterodactyl / PRoot (shared kernel)"}
  ]
}
JSON
printf '%s\n' "$distro-$version" > "$state/installed"
echo "Installed $distro $version. Data: /mnt/data; root filesystem is persistent."
