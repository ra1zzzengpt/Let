"""Persistent state, settings, notes, tasks, sketches and safe math for Let Quick Actions."""
import ast
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import uuid

TABS = ('notes', 'draw', 'tasks', 'calc')
EDGES = ('left', 'right')
DRAW_TOOLS = ('pen', 'marker', 'line', 'arrow', 'rect', 'oval', 'eraser')
GRID_MODES = ('dots', 'grid', 'plain')

DEFAULTS = {
    'enabled': True,
    'edge': 'right',
    'width': 412,
    'height_percent': 68,
    'trigger_height': 148,
    'trigger_width': 5,
    'hover_delay_ms': 160,
    'hide_delay_ms': 360,
    'disable_fullscreen': True,
    'show_edge_indicator': True,
    'active_tab': 'notes',
    'draw_grid': 'dots',
}

HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')
MAX_NOTES = 50
MAX_NOTE_CHARS = 200_000
MAX_TASKS = 200
MAX_PAGES = 16
MAX_STROKES = 600
MAX_POINTS = 4000
MAX_HISTORY = 40


def state_root():
    return Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'homelet'


def store_dir():
    return state_root() / 'quick-actions'


def _path(name):
    return store_dir() / name


def _atomic_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.qa-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _read_json(path):
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _int(value, low, high, default):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return max(low, min(high, int(round(number))))


def normalize_settings(raw):
    source = raw if isinstance(raw, dict) else {}
    result = dict(DEFAULTS)
    for key in ('enabled', 'disable_fullscreen', 'show_edge_indicator'):
        if key in source:
            result[key] = bool(source[key])
    result['edge'] = source.get('edge') if source.get('edge') in EDGES else DEFAULTS['edge']
    result['active_tab'] = source.get('active_tab') if source.get('active_tab') in TABS else DEFAULTS['active_tab']
    result['draw_grid'] = source.get('draw_grid') if source.get('draw_grid') in GRID_MODES else DEFAULTS['draw_grid']
    result['width'] = _int(source.get('width'), 320, 620, DEFAULTS['width'])
    result['height_percent'] = _int(source.get('height_percent'), 40, 92, DEFAULTS['height_percent'])
    result['trigger_height'] = _int(source.get('trigger_height'), 64, 360, DEFAULTS['trigger_height'])
    result['trigger_width'] = _int(source.get('trigger_width'), 2, 14, DEFAULTS['trigger_width'])
    result['hover_delay_ms'] = _int(source.get('hover_delay_ms'), 0, 800, DEFAULTS['hover_delay_ms'])
    result['hide_delay_ms'] = _int(source.get('hide_delay_ms'), 100, 2000, DEFAULTS['hide_delay_ms'])
    return result


def load_settings():
    return normalize_settings(_read_json(_path('settings.json')))


def save_settings(values):
    normalized = normalize_settings(values)
    _atomic_json(_path('settings.json'), normalized)
    return normalized


def update_settings(**changes):
    current = load_settings()
    current.update(changes)
    return save_settings(current)


# --- Notes ---

def _new_note(body=''):
    return {
        'id': uuid.uuid4().hex[:12],
        'body': str(body)[:MAX_NOTE_CHARS],
        'updated': time.time(),
    }


def note_title(note, fallback='New note'):
    body = str((note or {}).get('body') or '')
    for line in body.splitlines():
        clean = ' '.join(line.lstrip('#*-•[]() ').split())
        if clean:
            return clean[:26] + ('…' if len(clean) > 26 else '')
    return fallback


def note_stats(body):
    text = str(body or '')
    chars = len(text)
    words = len(text.split()) if text.strip() else 0
    lines = text.count('\n') + 1 if text else 0
    return lines, words, chars


def normalize_notes(raw):
    source = raw if isinstance(raw, dict) else {}
    items = []
    seen = set()
    for row in (source.get('items') or [])[:MAX_NOTES]:
        if not isinstance(row, dict):
            continue
        ident = str(row.get('id') or '').strip() or uuid.uuid4().hex[:12]
        if ident in seen:
            continue
        seen.add(ident)
        body = str(row.get('body') or '')[:MAX_NOTE_CHARS]
        try:
            updated = float(row.get('updated') or 0)
            if not math.isfinite(updated):
                updated = 0.0
        except (TypeError, ValueError):
            updated = 0.0
        items.append({'id': ident, 'body': body, 'updated': updated})
    if not items:
        items.append(_new_note())
    active = str(source.get('active') or '')
    if active not in {row['id'] for row in items}:
        active = items[0]['id']
    return {'active': active, 'items': items}


def load_notes():
    return normalize_notes(_read_json(_path('notes.json')))


def save_notes(data):
    normalized = normalize_notes(data)
    _atomic_json(_path('notes.json'), normalized)
    return normalized


def create_note(data):
    if len(data['items']) >= MAX_NOTES:
        return data['items'][-1]
    note = _new_note()
    data['items'].insert(0, note)
    data['active'] = note['id']
    return note


def delete_note(data, note_id):
    data['items'] = [row for row in data['items'] if row['id'] != note_id]
    if not data['items']:
        data['items'].append(_new_note())
    if data['active'] == note_id or not any(r['id'] == data['active'] for r in data['items']):
        data['active'] = data['items'][0]['id']
    return data


def active_note(data):
    for row in data['items']:
        if row['id'] == data.get('active'):
            return row
    return data['items'][0]


# --- Tasks ---

def normalize_tasks(raw):
    source = raw if isinstance(raw, dict) else {}
    items = []
    seen = set()
    for row in (source.get('items') or [])[:MAX_TASKS]:
        if not isinstance(row, dict):
            continue
        text = ' '.join(str(row.get('text') or '').split())[:240]
        if not text:
            continue
        ident = str(row.get('id') or '').strip() or uuid.uuid4().hex[:12]
        if ident in seen:
            continue
        seen.add(ident)
        items.append({
            'id': ident,
            'text': text,
            'done': bool(row.get('done')),
        })
    return {'items': items}


def load_tasks():
    return normalize_tasks(_read_json(_path('tasks.json')))


def save_tasks(data):
    normalized = normalize_tasks(data)
    _atomic_json(_path('tasks.json'), normalized)
    return normalized


def add_task(data, text):
    clean = ' '.join(str(text or '').split())[:240]
    if not clean or len(data['items']) >= MAX_TASKS:
        return None
    item = {'id': uuid.uuid4().hex[:12], 'text': clean, 'done': False}
    data['items'].insert(0, item)
    return item


def toggle_task(data, task_id):
    for row in data['items']:
        if row['id'] == task_id:
            row['done'] = not row['done']
            return row['done']
    return None


def delete_task(data, task_id):
    data['items'] = [row for row in data['items'] if row['id'] != task_id]
    return data


def clear_done_tasks(data):
    data['items'] = [row for row in data['items'] if not row.get('done')]
    return data


# --- Sketches (Vector Drawings) ---

def normalize_stroke(raw):
    if not isinstance(raw, dict):
        return None
    tool = raw.get('tool')
    if tool not in DRAW_TOOLS:
        return None
    color = str(raw.get('color') or '#e3e3e3')
    if not HEX_COLOR_RE.fullmatch(color):
        color = '#e3e3e3'
    width = _int(raw.get('width'), 1, 36, 3)
    points = []
    for pair in (raw.get('points') or [])[:MAX_POINTS]:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            continue
        try:
            x, y = float(pair[0]), float(pair[1])
        except (TypeError, ValueError):
            continue
        if math.isfinite(x) and math.isfinite(y):
            points.append([round(x, 1), round(y, 1)])
    if not points:
        return None
    if tool in ('line', 'arrow', 'rect', 'oval') and len(points) > 2:
        points = [points[0], points[-1]]
    return {'tool': tool, 'color': color, 'width': width, 'points': points}


def _new_page(index=1):
    return {
        'id': uuid.uuid4().hex[:12],
        'name': f'Sketch {index}',
        'strokes': [],
    }


def normalize_sketches(raw):
    source = raw if isinstance(raw, dict) else {}
    pages = []
    seen = set()
    for index, row in enumerate((source.get('pages') or [])[:MAX_PAGES], start=1):
        if not isinstance(row, dict):
            continue
        ident = str(row.get('id') or '').strip() or uuid.uuid4().hex[:12]
        if ident in seen:
            continue
        seen.add(ident)
        name = ' '.join(str(row.get('name') or f'Sketch {index}').split())[:32] or f'Sketch {index}'
        strokes = []
        for stroke in (row.get('strokes') or [])[:MAX_STROKES]:
            cleaned = normalize_stroke(stroke)
            if cleaned is not None:
                strokes.append(cleaned)
        pages.append({'id': ident, 'name': name, 'strokes': strokes})
    if not pages:
        pages.append(_new_page(1))
    active = str(source.get('active') or '')
    if active not in {page['id'] for page in pages}:
        active = pages[0]['id']
    return {'active': active, 'pages': pages}


def load_sketches():
    return normalize_sketches(_read_json(_path('sketches.json')))


def save_sketches(data):
    normalized = normalize_sketches(data)
    _atomic_json(_path('sketches.json'), normalized)
    return normalized


def active_page(data):
    for page in data['pages']:
        if page['id'] == data.get('active'):
            return page
    return data['pages'][0]


def create_page(data):
    if len(data['pages']) >= MAX_PAGES:
        return data['pages'][-1]
    page = _new_page(len(data['pages']) + 1)
    data['pages'].append(page)
    data['active'] = page['id']
    return page


def delete_page(data, page_id):
    data['pages'] = [page for page in data['pages'] if page['id'] != page_id]
    if not data['pages']:
        data['pages'].append(_new_page(1))
    if data['active'] == page_id or not any(p['id'] == data['active'] for p in data['pages']):
        data['active'] = data['pages'][0]['id']
    return data


# --- Safe Calculator ---

_CALC_FUNCS = {
    'sqrt': math.sqrt,
    'sin': math.sin,
    'cos': math.cos,
    'tan': math.tan,
    'asin': math.asin,
    'acos': math.acos,
    'atan': math.atan,
    'log': math.log10,
    'log10': math.log10,
    'ln': math.log,
    'exp': math.exp,
    'abs': abs,
    'round': round,
    'floor': math.floor,
    'ceil': math.ceil,
    'min': min,
    'max': max,
}
_CALC_CONSTS = {
    'pi': math.pi,
    'e': math.e,
    'tau': math.tau,
}


def format_number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError('Non-finite result')
    if abs(value) < 1e-12:
        return '0'
    if abs(value) < 1e12 and abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    text = f'{value:.10g}'
    return text


def eval_expression(expression):
    """Safely evaluate a numeric expression without eval()."""
    text = str(expression or '').strip()
    if not text or len(text) > 200:
        raise ValueError('Invalid expression length')
    normalized = (
        text.replace('×', '*')
        .replace('÷', '/')
        .replace('−', '-')
        .replace('^', '**')
    )
    try:
        tree = ast.parse(normalized, mode='eval')
    except SyntaxError as exc:
        raise ValueError('Syntax error') from exc

    nodes = list(ast.walk(tree))
    if len(nodes) > 80:
        raise ValueError('Expression too complex')

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.Name):
            key = node.id.lower()
            if key in _CALC_CONSTS:
                return _CALC_CONSTS[key]
            raise ValueError(f'Unknown symbol: {node.id}')
        if isinstance(node, ast.UnaryOp):
            operand = evaluate(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +operand
            if isinstance(node.op, ast.USub):
                return -operand
            raise ValueError('Unsupported unary operator')
        if isinstance(node, ast.BinOp):
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Sub):
                result = left - right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            elif isinstance(node.op, ast.Div):
                if right == 0:
                    raise ValueError('Division by zero')
                result = left / right
            elif isinstance(node.op, ast.FloorDiv):
                if right == 0:
                    raise ValueError('Division by zero')
                result = left // right
            elif isinstance(node.op, ast.Mod):
                if right == 0:
                    raise ValueError('Division by zero')
                result = left % right
            elif isinstance(node.op, ast.Pow):
                if abs(right) > 1000 or (abs(left) > 1e6 and abs(right) > 20):
                    raise ValueError('Exponent too large')
                result = left ** right
            else:
                raise ValueError('Unsupported operator')
            if isinstance(result, complex) or not math.isfinite(result):
                raise ValueError('Math domain error')
            return float(result)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            func = _CALC_FUNCS.get(node.func.id.lower())
            if func is None or not (1 <= len(node.args) <= 4):
                raise ValueError(f'Unsupported function: {node.func.id}')
            args = [evaluate(arg) for arg in node.args]
            try:
                result = func(*args)
            except (ValueError, OverflowError, TypeError) as exc:
                raise ValueError('Math domain error') from exc
            if isinstance(result, complex) or not math.isfinite(result):
                raise ValueError('Math domain error')
            return float(result)
        raise ValueError('Unsupported syntax')

    result = evaluate(tree)
    return format_number(result)


def load_calc_history():
    raw = _read_json(_path('calc.json'))
    rows = []
    for item in (raw.get('history') or [])[:MAX_HISTORY]:
        if isinstance(item, dict) and item.get('expr') and item.get('result'):
            rows.append({
                'expr': str(item['expr'])[:200],
                'result': str(item['result'])[:64],
            })
    return rows


def save_calc_history(rows):
    cleaned = [
        {'expr': str(item['expr'])[:200], 'result': str(item['result'])[:64]}
        for item in rows[:MAX_HISTORY]
        if isinstance(item, dict) and item.get('expr') and item.get('result')
    ]
    _atomic_json(_path('calc.json'), {'history': cleaned})
    return cleaned
