#!/usr/bin/env python3
"""Build every theme using its component-local builder; no package installation."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    for name in ('clion', 'rustrover', 'telegram', 'zen', 'firefox', 'discord', 'spotify'):
        subprocess.run([sys.executable, str(ROOT / 'themes' / name / 'build.py')],
                       cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
