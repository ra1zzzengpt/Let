"""Small terminal presentation layer; plain text works in logs and narrow TTYs."""
import os
import shutil
import sys

LOGO = r'''
       ▄████▄
      ██▀  ▀▓▓    ██      ██████  ████████
      ██    ▒▓▓   ██      ██         ██
      ██     ▒▓▓  ██      █████      ██
      ██      ▒▓▓ ██      ██         ██
      ▀████████▓▀ ██████  ██████     ██
'''.strip('\n')


def styled(text, code='1'):
    if sys.stdout.isatty() and 'NO_COLOR' not in os.environ and os.environ.get('TERM') != 'dumb':
        return f'\033[{code}m{text}\033[0m'
    return text


def banner():
    width = min(68, shutil.get_terminal_size((80, 24)).columns)
    print()
    print(styled(LOGO if width >= 44 else '    L E T', '1;37'))
    print('\n    Make yourself at home.')
    print('    Установщик дотсов и оформления\n')
    print(styled('  ' + '-' * max(8, width - 4), '90'))


def section(title):
    print('\n  ' + styled(title))


def step(number, title):
    section(f'[{number:02d}] {title}')
