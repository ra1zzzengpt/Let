"""Read-only Arch update checks. Never sync the system pacman database."""
import os
import re
import shutil
import subprocess


def check(source):
    if source == 'Pacman':
        if not shutil.which('checkupdates'):
            return [], 'Install pacman-contrib to check repository packages.'
        command = ['checkupdates', '--nocolor']
    else:
        helper = shutil.which('paru') or shutil.which('yay')
        if not helper:
            return [], 'Install paru or yay to check AUR packages.'
        command = [helper, '-Qua', '--color', 'never']
    try:
        result = subprocess.run(command, env=dict(os.environ, LC_ALL='C'), stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, errors='replace', timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return [], 'Check failed or timed out. Try again later.'
    if result.returncode:
        if source == 'Pacman' and result.returncode == 2:
            return [], ''
        return [], 'Check failed: ' + (result.stderr.strip()[:240] or f'exit {result.returncode}')
    rows = []
    for line in result.stdout.splitlines():
        match = re.fullmatch(r'(\S+)\s+(\S+)\s+->\s+(\S+)(?:\s+.*)?', line.strip())
        if match:
            rows.append(match.groups())
    if result.stdout.strip() and not rows:
        return [], 'Unexpected output from the package helper.'
    return sorted(rows), ''
