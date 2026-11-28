import argparse
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile


EXTENSION = Path(__file__).resolve().parent
OUTPUT = EXTENSION.parent / 'sendable_extension_file.zip'
BETA_PUBLIC_KEY = (
    'MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAyUDJarC84UWjvtA/UwJbMuaGUNLA2WCQg1TG/bwnon/CIGmM8xyaPD68s'
    'mmzIldplfRg6EpAi8s+W9Fz9ETbZwYHnMKSVMFOuPD9bc3jAOEQ4gcNEnwFtnBRI9oxk/APwNmijR9m3U7JQBgv+oaqSa27Ey2'
    'qEwWfSuzFVI0to8fQREIen4/kZB5L5MaXWordMBGqcPrO6OpqvfOlx1XHCVhNL098o6QW5DtxIfPvgxDvFRFniZStSNYjIKlhO'
    'ck+XMzWK6U80N+Eb/Fa3D+ozYSFcS4U8m0jrIDgn+VmF4Pb3+9LV4cKZzuAUMX4PAtdcFqmj1P/fbEbC+4R/pmG/QIDAQAB'
)
CLIENT_FILES = (
    'aperture.svg', 'auth.html', 'auth.css', 'auth.js', 'auth_client.js', 'check_client.js', 'content_script.js', 'platforms.js',
    'popup.css', 'popup.html', 'popup.js', 'service_worker.js', 'badge/claim-badge.js',
    'fonts/qwigley-LICENSE.txt', 'fonts/qwigley-latin-400-normal.woff2',
    'icons/aperture-16.png', 'icons/aperture-32.png', 'icons/aperture-48.png', 'icons/aperture-128.png',
    'icons/google-g.png',
)


def https_origin(value):
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use the deployed HTTPS origin.') from exc
    if (url.scheme != 'https' or not re.fullmatch(r'[a-z0-9.-]+', url.hostname or '')
            or url.username is not None or url.path not in ('', '/') or url.query or url.fragment):
        raise argparse.ArgumentTypeError('Use an HTTPS origin such as https://claimmesh.example.')
    return f'https://{url.hostname}' + (f':{port}' if port is not None else '')


def build(origin, auth_origin, auth_key):
    manifest = json.loads((EXTENSION / 'manifest.json').read_text(encoding='utf-8'))
    manifest['name'] = 'ClaimMesh Beta'
    manifest['version'] = '0.1.8'
    manifest['key'] = BETA_PUBLIC_KEY
    manifest['permissions'] = ['storage', 'identity']
    manifest['host_permissions'] = [f'{host}/*' for host in dict.fromkeys((origin, auth_origin))] if origin else []
    auth = dict(origin=auth_origin, key=auth_key) if origin else None
    instructions = (
        'Unzip this file. Open chrome://extensions, enable Developer mode, select Load unpacked, '
        'and choose the ClaimMesh folder. Open the ClaimMesh Beta popup and sign in with Google or '
        'your email and password. Use Forgot password if you need a new password. Verify your email if prompted. '
        'Refresh your LinkedIn or X feed before checking a post.\n'
        if origin else 'Preview package. Rebuild it with the deployed ClaimMesh and Supabase settings before sharing.\n'
    )
    with NamedTemporaryFile(dir=OUTPUT.parent, suffix='.tmp', delete=False) as temp:
        pending = Path(temp.name)
    try:
        with ZipFile(pending, 'w', ZIP_DEFLATED) as archive:
            for name in CLIENT_FILES:
                archive.write(EXTENSION / name, f'ClaimMesh/{name}')
            archive.writestr('ClaimMesh/manifest.json', json.dumps(manifest, indent=2) + '\n')
            archive.writestr('ClaimMesh/beta_config.js', f'globalThis.claimMeshBetaOrigin = {json.dumps(origin)};\n'
                             f'globalThis.claimMeshAuthConfig = {json.dumps(auth)};\n')
            archive.writestr('INSTALL.txt', instructions)
        pending.replace(OUTPUT)
    finally:
        pending.unlink(missing_ok=True)
    print(f'Wrote {OUTPUT}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build the private ClaimMesh extension beta.')
    commands = parser.add_subparsers(dest='command', required=True)
    package = commands.add_parser('build')
    package.add_argument('--origin', type=https_origin, help='Deployed HTTPS origin. Omit for a local preview ZIP.')
    package.add_argument('--auth-origin', type=https_origin, help='Supabase HTTPS origin.')
    package.add_argument('--auth-key', help='Supabase publishable key.')
    args = parser.parse_args()
    auth_origin = args.auth_origin or os.getenv('CLAIMMESH_SUPABASE_URL', '')
    auth_key = args.auth_key or os.getenv('CLAIMMESH_SUPABASE_PUBLISHABLE_KEY', '')
    if args.origin:
        try:
            auth_origin = https_origin(auth_origin)
        except argparse.ArgumentTypeError as exc:
            parser.error(str(exc))
        if not re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+', auth_key):
            parser.error('Use a Supabase publishable key for the extension package.')
    build(args.origin or '', auth_origin, auth_key)
