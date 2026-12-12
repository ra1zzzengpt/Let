#!/usr/bin/env python3
"""Mullvad's local CLI, with no account credentials or public IP probes."""
import html
import json
import os
import re
import subprocess


def run(*args):
    try:
        result = subprocess.run(['mullvad', *args], capture_output=True, text=True,
                                timeout=12, env=dict(os.environ, LC_ALL='C', LANGUAGE='en'))
    except FileNotFoundError:
        raise RuntimeError('Install Mullvad VPN and sign in with its app or CLI.') from None
    if result.returncode:
        raise RuntimeError('Mullvad could not complete the request. Check the daemon and account in the Mullvad app.')
    return result.stdout


def status():
    # CLI can prefix JSON with a logged-out/revoked warning. Only parse JSON lines.
    for line in run('status', '--json').splitlines():
        try:
            data = json.loads(line)
            if isinstance(data, dict) and 'state' in data:
                return data
        except ValueError:
            continue
    raise ValueError('Mullvad returned an unsupported status response.')


def render(data):
    state = data.get('state', 'unknown')
    details = data.get('details')
    details = details if isinstance(details, dict) else {}
    location = details.get('location') or {}
    country = str(location.get('country') or 'Connected')
    if state == 'connected':
        text, message = '  ' + country, 'Connected · ' + country
        if location.get('city'): message += ' · ' + str(location['city'])
    elif state == 'disconnected' and details.get('locked_down'):
        text, message, state = '', 'Disconnected · Lockdown blocks internet access', 'blocked'
    elif state == 'disconnected':
        text, message = '', 'VPN disconnected · Click to connect'
    elif state in ('connecting', 'disconnecting'):
        text, message = '󰔟', state.capitalize() + '…'
    elif state == 'error':
        text, message = '󰅙', 'Mullvad tunnel error · Open controls'
    else:
        text, message, state = '󰅙', 'Mullvad status unavailable', 'unavailable'
    return {'text': text, 'class': state, 'tooltip': html.escape(message), 'alt': state}


def countries():
    rows = []
    for line in run('relay', 'list').splitlines():
        match = re.fullmatch(r'([^\s].*?) \(([a-z]{2})\)\s*', line)
        if match: rows.append((match[2], match[1]))
    return sorted(set(rows), key=lambda row: row[1])


def action(name, country=None):
    if name == 'country':
        if not isinstance(country, str) or not re.fullmatch('[a-z]{2}', country):
            raise ValueError('Choose a country first.')
        run('relay', 'set', 'location', country)
        run('connect')
    elif name in ('connect', 'disconnect', 'reconnect'):
        run(name)
    else:
        raise ValueError('Unknown VPN action')


if __name__ == '__main__':
    try:
        result = render(status())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        result = {'text': '󰅙', 'class': 'unavailable', 'tooltip': html.escape(str(error))}
    print(json.dumps(result, ensure_ascii=False))
