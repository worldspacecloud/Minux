#!/usr/bin/env python3
"""Drive real Docker PTYs like Wings: submit full lines, inspect raw log output."""
import argparse
import fcntl
import hashlib
import os
import pty
import re
import select
import struct
import subprocess
import termios
import time
import tty
import uuid

parser = argparse.ArgumentParser()
parser.add_argument('--image', default='minux:console')
parser.add_argument('--distro', choices=['alpine', 'ubuntu', 'debian'])
args = parser.parse_args()


def docker(*values):
    return subprocess.run(['docker', *values], check=True, capture_output=True)


class Console:
    def __init__(self, volume, distro, version, mode='panel'):
        self.name = 'minux-pty-' + uuid.uuid4().hex
        self.master, slave = pty.openpty()
        tty.setraw(slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
        self.process = subprocess.Popen([
            'docker', 'run', '--rm', '-it', '--name', self.name,
            '--user', '12345:12345', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,exec,nosuid,size=128m',
            '--memory', '512m', '--cpus', '1',
            '-v', volume + ':/home/container',
            '-e', 'DISTRO=' + distro, '-e', 'DISTRO_VERSION=' + version,
            '-e', 'CONSOLE_MODE=' + mode, args.image,
        ], stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        os.close(slave)
        self.output = b''
        self.cursor = 0

    def send(self, value):
        pending = value.encode()
        while pending:
            written = os.write(self.master, pending)
            pending = pending[written:]

    def expect(self, pattern, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            match = re.search(pattern, self.output[self.cursor:])
            if match:
                end = self.cursor + match.end()
                result = self.output[self.cursor:end]
                self.cursor = end
                return result
            readable, _, _ = select.select([self.process.stdout], [], [], 0.2)
            if readable:
                chunk = os.read(self.process.stdout.fileno(), 65536)
                if not chunk:
                    break
                self.output += chunk
        raise AssertionError('Missing %r; output tail:\n%s' % (pattern, self.output[-3000:].decode(errors='replace')))

    def line(self, value, timeout=30):
        return self.expect(rb'(?:^|\r?\n)' + re.escape(value.encode()) + rb'\r?\n', timeout=timeout)

    def close(self):
        try:
            if self.process.poll() is None:
                self.send('exit\n')
                self.process.wait(timeout=10)
            assert self.process.returncode == 0, self.process.returncode
        finally:
            subprocess.run(['docker', 'rm', '-f', self.name], capture_output=True)
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()
            os.close(self.master)
            self.process.stdout.close()


for distro, version in [('alpine', '3.23'), ('ubuntu', '24.04'), ('debian', '13')]:
    if args.distro and distro != args.distro:
        continue
    volume = 'minux-console-' + uuid.uuid4().hex
    docker('volume', 'create', volume)
    try:
        docker('run', '--rm', '--user', '0:0', '--entrypoint', '/bin/sh',
               '-v', volume + ':/home/container', args.image, '-c',
               'chown 12345:12345 /home/container')
        console = Console(volume, distro, version)
        try:
            console.expect(rb'root@minux:.*# ')
            console.send("stty rows 24 cols 80; test \"$TERM\" = dumb && test \"$DEBIAN_FRONTEND\" = teletype && ! [[ -o emacs || -o vi ]] && printf '\\nPANEL_MODE_OK\\n'\n")
            console.line('PANEL_MODE_OK')
            value = 'long-command-' + 'x' * 8192
            digest = hashlib.sha256(value.encode()).hexdigest()
            console.send("printf '%s' '" + value + "' | sha256sum\n")
            console.expect(rb'(?:^|\r?\n)' + digest.encode() + rb'  -\r?\n')
            content = "alpha beta\nliteral '$HOME' and \\ slash\n"
            console.send("cat > /tmp/minux-paste <<'MINUX_EOF'\n" + content + 'MINUX_EOF\nsha256sum /tmp/minux-paste\n')
            console.expect(hashlib.sha256(content.encode()).hexdigest().encode() + rb'  /tmp/minux-paste\r?\n')
            console.send("cd /tmp\nexport MINUX_VALUE='state retained'\n[[ $PWD = /tmp && $MINUX_VALUE = 'state retained' ]] && printf '\\nSHELL_STATE_OK\\n'\n")
            console.line('SHELL_STATE_OK')
            console.send("(sleep 0.1; printf '\\nBACKGROUND_OK\\n') &\nwait\n")
            console.line('BACKGROUND_OK')
            if distro == 'debian':
                console.send("apt-get update && apt-get install -y --no-install-recommends jq && printf '\\nAPT_OUTPUT_OK\\n'\n")
                console.line('APT_OUTPUT_OK', timeout=120)
            console.send("printf '%s\\n' 'export MINUX_USER_PROFILE=loaded' > /root/.bash_profile\nprintf '\\nPROFILE_SAVED\\n'\n")
            console.line('PROFILE_SAVED')
            redraw = re.search(rb'\r(?!\n)', console.output)
            assert not redraw, 'Panel output contains cursor-return redraws: ' + repr(console.output[max(0, redraw.start()-100):redraw.start()+150])
            assert b'\x1b[' not in console.output, 'Panel output contains terminal escape sequences'
        finally:
            console.close()
        # A recreated container must apply the fix without replacing user files.
        console = Console(volume, distro, version)
        try:
            console.expect(rb'root@minux:.*# ')
            console.send("[[ $MINUX_USER_PROFILE = loaded ]] && grep -q MINUX_VALUE /root/.bash_history && printf '\\nRESTART_OK\\n'\n")
            console.line('RESTART_OK')
        finally:
            console.close()
        # A real terminal keeps Readline and does not inherit Panel-only settings.
        console = Console(volume, distro, version, mode='terminal')
        try:
            console.expect(rb'[#\$] ')
            console.send("[[ -o emacs || -o vi ]] && [[ -z ${APT_CONFIG-} ]] && printf '\\nTERMINAL_MODE_OK\\n'\n")
            console.line('TERMINAL_MODE_OK')
        finally:
            console.close()
        print(distro, version, 'PASS: 8 KiB command, heredoc, shell state, background jobs, clean PTY output, history, restart and Readline opt-in', flush=True)
    finally:
        docker('volume', 'rm', volume)
