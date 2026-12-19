#!/usr/bin/env python3
"""Build an image and a deployment archive requiring no server checkout."""
import argparse
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', default='homelet-agent:local')
    parser.add_argument('--output', type=Path, default=Path('homelet-agent-deploy.tar.gz'))
    parser.add_argument('--sudo', action='store_true', help='Run only Docker commands through sudo')
    args = parser.parse_args()
    docker = ['sudo', 'docker'] if args.sudo else ['docker']
    subprocess.run([*docker, 'info'], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([*docker, 'build', '-t', args.image, str(ROOT)], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        # The caller owns the archive even when Docker runs as root.
        with (folder/'image.tar').open('wb') as image_file:
            subprocess.run([*docker, 'save', args.image], check=True, stdout=image_file)
        compose = (ROOT/'docker-compose.yml').read_text().replace('    build: .\n', '')
        (folder/'compose.yaml').write_text(compose)
        (folder/'.env.example').write_text((ROOT/'.env.example').read_text().replace('homelet-agent:local', args.image))
        (folder/'manage.py').write_text((ROOT/'manage.py').read_text().replace("['up', '-d', '--build']", "['up', '-d', '--pull', 'never']"))
        (folder/'README.txt').write_text('docker load -i image.tar\npython3 manage.py init\npython3 manage.py up\n\nPair laptop using AGENT_TOKEN from .env. Keep .env when updating.\n')
        with tarfile.open(args.output, 'w:gz') as archive:
            for path in folder.iterdir():
                archive.add(path, arcname=path.name)
    print(args.output.resolve())


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(f'Docker command failed (exit {error.returncode}). '
                         'If access to docker.sock was denied, retry with --sudo.') from None
    except OSError as error:
        raise SystemExit(f'Cannot create deployment archive: {error}') from None
    except KeyboardInterrupt:
        raise SystemExit('Cancelled.') from None
