#!/usr/bin/env python3
"""Local deployment helper. Never replaces existing credentials."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['init', 'up', 'down', 'status', 'logs'])
    args = parser.parse_args()
    if args.command == 'init':
        template = (ROOT / '.env.example').read_text().replace(
            'replace-with-a-long-random-token', secrets.token_hex(32))
        try:
            fd = os.open(ROOT / '.env', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            print('Existing .env preserved.')
        else:
            with os.fdopen(fd, 'w') as stream:
                stream.write(template)
            print('Created .env. Next: python3 manage.py up')
        return 0
    commands = {'up': ['up', '-d', '--build'], 'down': ['down'],
                'status': ['ps'], 'logs': ['logs', '-f', '--tail', '100']}
    try:
        return subprocess.call(['docker', 'compose', *commands[args.command]], cwd=ROOT)
    except FileNotFoundError:
        parser.exit(1, 'Docker is required; install Docker with Compose.\n')


if __name__ == '__main__':
    raise SystemExit(main())
