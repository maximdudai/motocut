"""Local diagnostics. Never log inputs, credentials, command lines or exception text."""
import logging
import os
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

def read_mode():
    try:
        return Path(__file__).with_name('dev.txt').read_text(encoding='utf-8-sig').strip() == '1'
    except (OSError, UnicodeError):
        return False

DEV = read_mode()

class SafeFormatter(logging.Formatter):
    def formatException(self, exc_info):
        kind, _, tb = exc_info
        frames = traceback.extract_tb(tb)
        if not DEV:
            frames = frames[-1:]
        return kind.__name__ + ' ' + ' -> '.join(
            f'{Path(f.filename).name}:{f.lineno} {f.name}' for f in frames)

def configure():
    directory = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'MotoCut'
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(directory / ('dev.log' if DEV else 'motocut.log'),
                                      maxBytes=500_000, backupCount=2, encoding='utf-8')
    except OSError:
        handler = logging.NullHandler()
    handler.setFormatter(SafeFormatter('%(asctime)s %(levelname)s %(message)s'))
    logging.basicConfig(level=logging.DEBUG if DEV else logging.WARNING, handlers=[handler])
    logging.debug('MotoCut 0.23 | Python %s | DEV', sys.version.split()[0])
