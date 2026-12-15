"""Build the optional Waybar CFFI library locally; no prebuilt binaries in Git."""
from pathlib import Path
import hashlib
import shlex
import subprocess
import tempfile

SOURCE = Path(__file__).with_suffix('.c')
MODULE = 'cffi/let-motion'


def build(directory, config):
    # Waybar dlopen takes an absolute path, without $HOME or tilde expansion.
    source_id = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16]
    path = directory.resolve()/f'let-motion-{source_id}.so'
    current = config.get(MODULE, {}).get('module_path')
    if current and not Path(current).name.startswith('let-motion-'):
        return None
    if path.exists() and str(path) == current:
        return None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)/'motion.so'
            flags = subprocess.check_output(['pkg-config','--cflags','--libs','gtk+-3.0','json-glib-1.0'],
                                              timeout=8, text=True, stderr=subprocess.PIPE)
            subprocess.run(['cc','-O2','-fPIC','-shared',str(SOURCE),'-o',str(output),
                            *shlex.split(flags),'-lm'], check=True, timeout=30)
            binary = output.read_bytes()
    except (OSError, subprocess.SubprocessError):
        print('Click animations unavailable: install gcc, pkgconf, gtk3 and json-glib.')
        return None
    if path.exists() and path.read_bytes() != binary:
        raise RuntimeError(f'Local changes in {path}; not overwriting.')
    if MODULE not in config:
        config[MODULE] = {}
        right = config.setdefault('modules-right', [])
        if MODULE not in right:
            right.append(MODULE)
    config[MODULE]['module_path'] = str(path)
    return None if path.exists() else (path,binary)
