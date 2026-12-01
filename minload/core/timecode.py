"""Times people type ("90", "1:30", "1:02:03.5") to seconds, and back."""
import math, re

_TIME = re.compile(r'^\s*(?:(\d+):)?(?:(\d+):)?(\d+(?:[.,]\d+)?)\s*$')

def parse(text):
    """Seconds as float, None for an empty value. Raises ValueError for anything else."""
    if text is None: return None
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        if not math.isfinite(text) or text < 0: raise ValueError('Times cannot be negative.')
        return float(text)
    text = str(text).strip()
    if not text: return None
    m = _TIME.match(text)
    if not m: raise ValueError(f'"{text}" is not a time. Use seconds, m:ss or h:mm:ss.')
    a, b, c = m.groups()
    h, mnt = (int(a), int(b)) if b is not None else (0, int(a) if a is not None else 0)
    s = float(c.replace(',', '.'))
    if (a is not None and s >= 60) or (b is not None and mnt >= 60): raise ValueError(f'"{text}" is not a time. Minutes and seconds go up to 59.')
    return h * 3600 + mnt * 60 + s

def clock(seconds):
    """1:30, 1:02:03 or 0:07.5: short and unambiguous."""
    seconds = max(0.0, float(seconds)); whole = int(seconds); frac = seconds - whole
    h, rem = divmod(whole, 3600); m, s = divmod(rem, 60)
    tail = f'{s:02}' + (f'{frac:.1f}'[1:] if frac >= .05 else '')
    return f'{h}:{m:02}:{tail}' if h else f'{m}:{tail}'

def tag(seconds):
    """Filename-safe stamp: 1m30s, 1h02m03s."""
    whole = int(round(max(0.0, float(seconds)))); h, rem = divmod(whole, 3600); m, s = divmod(rem, 60)
    return f'{h}h{m:02}m{s:02}s' if h else f'{m}m{s:02}s'
