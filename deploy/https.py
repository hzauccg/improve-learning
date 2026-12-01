#!/usr/bin/env python3
"""Install the user-owned local HTTPS proxy on train.local; no system trust changes."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import plistlib
import ssl
import subprocess
import tarfile
import time
import urllib.request

VERSION = '2.11.9'
SHA512 = '166a8fdd183dc597ebe3a12d71e2e8eb313ab673ae8d3e286cb92bb0078d04233c23347543f7d7e8285b44136416e6718b0d106afe973de8ede4d81b6809c6bb'
LABEL = 'local.improve-learning.https'


def install():
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        raise SystemExit('This installer targets the Apple Silicon train.local server.')
    os.umask(0o077)
    data = Path(os.environ.get('MATH_DATA_DIR', Path.home()/'learning-data')).expanduser()
    folder = data/'https';folder.mkdir(parents=True, exist_ok=True);folder.chmod(0o700)
    binary = folder/'bin/caddy';binary.parent.mkdir(exist_ok=True)
    marker = folder/'bin/version'
    if not binary.is_file() or not marker.is_file() or marker.read_text() != VERSION:
        url = f'https://github.com/caddyserver/caddy/releases/download/v{VERSION}/caddy_{VERSION}_mac_arm64.tar.gz'
        with urllib.request.urlopen(url, timeout=90) as response:
            archive = response.read()
        if hashlib.sha512(archive).hexdigest() != SHA512:
            raise SystemExit('Caddy archive checksum mismatch; refusing to install.')
        with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as tar:
            executable = tar.extractfile('caddy').read()
        staging = binary.with_suffix('.new');staging.write_bytes(executable);staging.chmod(0o700);staging.replace(binary)
        marker.write_text(VERSION)
    caddyfile = folder/'Caddyfile'
    caddyfile.write_text('''{
    admin off
    auto_https disable_redirects
    skip_install_trust
    storage file_system {
        root %s
    }
    pki {
        ca local {
            name "Learning Local CA"
        }
    }
}
https://train.local:8443 {
    tls internal
    reverse_proxy 127.0.0.1:8088
}
''' % json.dumps(str(folder/'caddy-data')))
    subprocess.run([str(binary), 'validate', '--config', str(caddyfile), '--adapter', 'caddyfile'], check=True)
    logs = data/'logs';logs.mkdir(exist_ok=True)
    plist = Path.home()/'Library/LaunchAgents'/f'{LABEL}.plist'
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps({'Label':LABEL, 'ProgramArguments':[str(binary),'run','--config',str(caddyfile),'--adapter','caddyfile'],
        'RunAtLoad':True,'KeepAlive':True,'ThrottleInterval':10,'WorkingDirectory':str(folder),
        'StandardOutPath':str(logs/'https.log'),'StandardErrorPath':str(logs/'https-error.log')}))
    domain=f'gui/{os.getuid()}';target=f'{domain}/{LABEL}'
    loaded=subprocess.run(['launchctl','print',target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if loaded:
        subprocess.run(['launchctl','kickstart','-k',target],check=True)
    else:
        subprocess.run(['launchctl','bootstrap',domain,str(plist)],check=True)
    root = folder/'caddy-data/pki/authorities/local/root.crt'
    url = 'https://train.local:8443'
    for _ in range(30):
        try:
            context = ssl.create_default_context(cafile=str(root))
            with urllib.request.urlopen(url+'/healthz',context=context,timeout=3) as response:
                assert json.load(response)['status']=='ok'
            break
        except (OSError, ValueError, AssertionError):
            time.sleep(1)
    else:
        raise SystemExit('HTTPS health check failed. Inspect '+str(logs/'https-error.log'))
    # Enable secure sessions/certificate onboarding on subsequent ordinary application deployments.
    settings = folder/'site.json';temp = settings.with_suffix('.new')
    temp.write_text(json.dumps({'url':url,'certificate':str(root)}));temp.replace(settings)
    fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(root.read_text())).hexdigest().upper()
    print('HTTPS ready:',url)
    print('Public root certificate SHA-256:',fingerprint)
    print('Run bash deploy/update.sh to enable the setup page. No root certificate was installed into system trust.')


if __name__ == '__main__':
    install()
