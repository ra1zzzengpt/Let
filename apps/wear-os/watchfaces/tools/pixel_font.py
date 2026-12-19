#!/usr/bin/env python3
"""Build the Pixel font from the recorded Inter source; requires fonttools."""
import importlib.util
from pathlib import Path
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('fonts',ROOT.parents[1]/'android/letwidgets/tools/build_clock_fonts.py')
fonts=importlib.util.module_from_spec(spec);spec.loader.exec_module(fonts)
fonts.FACTORS=(4,)
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp);(out/'app/src/main/res/font').mkdir(parents=True)
    fonts.build(Path(sys.argv[1]),weight=380,output_root=out)
    (ROOT/'pixel/src/main/res/font/clock_display_400.ttf').write_bytes((out/'app/src/main/res/font/clock_display_400.ttf').read_bytes())
