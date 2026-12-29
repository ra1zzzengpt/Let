"""Private local transcript. All operations run on the chat's serial worker."""
import base64
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3

import ai_chat


def path():
    state = os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state'
    return Path(state) / 'homelet/ai-chat.sqlite3'


@contextmanager
def _database():
    target = path()
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd = os.open(target, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    db = sqlite3.connect(target, timeout=3)
    try:
        with db:
            db.execute('PRAGMA trusted_schema = OFF')
            db.execute('CREATE TABLE IF NOT EXISTS turns ('
                       'id INTEGER PRIMARY KEY, question TEXT NOT NULL, image BLOB, answer TEXT NOT NULL)')
            yield db
    finally:
        db.close()


def append(question, image, answer):
    # Never store arbitrary API request objects, paths, or credentials.
    jpeg = base64.b64decode(image.removeprefix(ai_chat.IMAGE_PREFIX), validate=True) if image else None
    with _database() as db:
        db.execute('INSERT INTO turns(question, image, answer) VALUES (?, ?, ?)', (question, jpeg, answer))


def page(before=None):
    """Return one chronological page and the cursor for earlier turns, if any."""
    if not path().exists():
        return [], None
    with _database() as db:
        rows = db.execute('SELECT id, question, image, answer FROM turns WHERE id < ? '
                          'ORDER BY id DESC LIMIT ?', (before or 2**63 - 1, ai_chat.MAX_TURNS)).fetchall()
        rows.reverse()
        cursor = None
        if rows and db.execute('SELECT 1 FROM turns WHERE id < ? LIMIT 1', (rows[0][0],)).fetchone():
            cursor = rows[0][0]
    return [(question, image, answer) for _, question, image, answer in rows], cursor


def clear():
    # This file contains only chat history. No connection survives a worker job.
    path().unlink(missing_ok=True)
