#!/usr/bin/env python3
"""Exercise actual distributions with Wings-like UID, mounts and restrictions."""
import argparse
import subprocess
import time
import urllib.request
import uuid

parser = argparse.ArgumentParser()
parser.add_argument('--image', default='minux:local')
parser.add_argument('--all', action='store_true', help='Test all six supported releases')
args = parser.parse_args()

def docker(*values, **kwargs):
    try:
        return subprocess.run(['docker', *values], text=True, check=True, **kwargs)
    except subprocess.CalledProcessError as error:
        if error.stdout:
            print(error.stdout, flush=True)
        raise

cases = [('alpine','3.23'), ('ubuntu','24.04'), ('debian','13')]
if args.all:
    cases = [('alpine','3.22'),('alpine','3.23'),('ubuntu','22.04'),('ubuntu','24.04'),('debian','12'),('debian','13')]
for distro, version in cases:
    volume = 'minux-test-' + uuid.uuid4().hex
    docker('volume','create',volume, stdout=subprocess.DEVNULL)
    try:
        docker('run','--rm','--user','0:0','--entrypoint','/bin/sh','-v',volume+':/home/container',args.image,'-c','chown 12345:12345 /home/container')
        base = ['run','--rm','--user','12345:12345','--read-only',
                '--tmpfs','/tmp:rw,exec,nosuid,size=128m',
                '--security-opt','no-new-privileges',
                '--memory','256m','--cpus','0.5',
                '-e','SERVER_MEMORY=192','-e','DISTRO='+distro,'-e','DISTRO_VERSION='+version,
                '-v',volume+':/home/container',args.image]
        for capability in ['SETPCAP','MKNOD','AUDIT_WRITE','NET_RAW','DAC_OVERRIDE','FOWNER','FSETID','NET_BIND_SERVICE','SYS_CHROOT','SETFCAP']:
            base[1:1] = ['--cap-drop',capability]
        package_command = 'apk add --no-cache jq fastfetch' if distro=='alpine' else 'apt-get update -qq && apt-get install -y --no-install-recommends jq'
        script = 'set -eu; test "$(id -u)" = 0; . /etc/os-release; echo "$ID $VERSION_ID"; /minux/bin/resources; '+package_command+'; jq --version; echo persisted > /etc/minux-test; echo data > /mnt/data/test'
        result = docker(*base, '/bin/bash','-c',script, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(result.stdout, flush=True)
        assert distro+' '+version in result.stdout, result.stdout
        assert '0.50 vCPU' in result.stdout, result.stdout
        assert '192 MiB' in result.stdout, result.stdout
        result = docker(*base, '/bin/bash','-c','set -eu; test "$(cat /etc/minux-test)" = persisted; test "$(cat /mnt/data/test)" = data; jq --version; echo PERSISTENCE_OK', stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert 'PERSISTENCE_OK' in result.stdout, result.stdout
        if distro == 'alpine':
            result = docker(*base, '/bin/bash','-c','fastfetch',stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            assert '0.50 vCPU' in result.stdout and '192 MiB' in result.stdout, result.stdout
            name = 'minux-net-' + uuid.uuid4().hex
            server = base[:-1] + ['--name',name,'--publish','127.0.0.1::18080','-d',args.image,
                       '/bin/bash','-c',"printf 'HTTP/1.0 200 OK\\r\\nContent-Length: 5\\r\\n\\r\\nMINUX' | nc -l -p 18080; sleep 2"]
            docker(*server,stdout=subprocess.DEVNULL)
            try:
                port = docker('port',name,'18080/tcp',stdout=subprocess.PIPE).stdout.strip()
                for attempt in range(30):
                    try:
                        with urllib.request.urlopen('http://'+port,timeout=2) as response:
                            assert response.read() == b'MINUX'
                        break
                    except OSError:
                        if attempt==29:
                            raise
                        time.sleep(0.2)
                print(distro,version,'PASS: Fastfetch allocation display and published HTTP port',flush=True)
            finally:
                subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print(distro, version, 'PASS: packages, allocations, arbitrary UID, read-only outer root, restart persistence',flush=True)
    finally:
        docker('volume','rm',volume,stdout=subprocess.DEVNULL)

# Pterodactyl's installation job has no stdin; its console does on first Start.
volume = 'minux-console-' + uuid.uuid4().hex
docker('volume','create',volume,stdout=subprocess.DEVNULL)
try:
    docker('run','--rm','--user','0:0','--entrypoint','/bin/sh','-v',volume+':/home/container',args.image,'-c','chown 12345:12345 /home/container')
    result = docker('run','--rm','-i','--user','12345:12345','--read-only',
                    '--tmpfs','/tmp:rw,exec,nosuid,size=128m',
                    '--security-opt','no-new-privileges','--cap-drop','ALL',
                    '-e','DISTRO=ask','-e','DISTRO_VERSION=ask','-v',volume+':/home/container',args.image,
                    input="1\n3.23\nprintf 'CONSOLE_OK\\n'\ncat /etc/os-release\nexit\n",
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    assert 'CONSOLE_OK' in result.stdout and 'ID=alpine' in result.stdout, result.stdout
    print('PASS: interactive distribution/version selection and normal Bash, with all capabilities dropped',flush=True)
finally:
    docker('volume','rm',volume,stdout=subprocess.DEVNULL)
