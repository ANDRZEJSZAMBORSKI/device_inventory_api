from __future__ import annotations
import re


UNICODE_WHITESPACE = (
    "\u0009\u000A\u000B\u000C\u000D"
    "\u0020"
    "\u0085"
    "\u00A0"
    "\u1680"
    "\u2000\u2001\u2002\u2003\u2004\u2005"
    "\u2006\u2007\u2008\u2009\u200A"
    "\u2028\u2029"
    "\u202F"
    "\u205F"
    "\u3000"
)

WHITESPACE_PATTERN = re.compile(
    f"[{re.escape(UNICODE_WHITESPACE)}]+",
)

def normalize_text_re(text: str | None) -> str | None:
    if text is None:
        return None
    return WHITESPACE_PATTERN.sub(" ", text).strip(" ")

def normalize_text_re_split_join(text: str | None) -> str | None:
    if text is None:
        return None
    return " ".join(text.split())
