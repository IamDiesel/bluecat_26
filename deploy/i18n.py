"""Übersetzungen (i18n) für Oberfläche, Server-Meldungen und Protokolle.

Grundidee: **Deutsch ist die Quellsprache.** Jeder Text steht im Code auf Deutsch; die Kataloge
``deploy/i18n/<sprache>.json`` bilden den deutschen Text auf die Übersetzung ab::

    {"_meta": {"code": "en", "name": "English"},
     "Kalibrieren": "Calibrate",
     "{n} Dateien nach {node} übertragen": "Transferred {n} files to {node}"}

Platzhalter in geschweiften Klammern stehen in beiden Texten gleich. Fehlt eine Übersetzung, bleibt
der deutsche Text stehen. **Neue Sprache:** ``en.json`` nach ``<code>.json`` kopieren, ``_meta``
anpassen und die Werte übersetzen (``python3 i18n.py missing <code>`` listet, was noch fehlt).

Server und Protokolle arbeiten intern immer deutsch. Übersetzt wird erst bei der Ausgabe:
:func:`tr_text` erkennt eine fertige deutsche Meldung – auch mit eingesetzten Werten, z. B.
„12 Dateien nach ron übertragen“ – anhand der Kataloge und liefert sie in der gewünschten Sprache.
So lassen sich auch Ausgaben fremder Prozesse (Pi-Installationsskript, Tracker) übersetzen, und ein
Sprachwechsel in der Oberfläche übersetzt sogar ältere Protokolle.
"""
from __future__ import annotations

import json
import locale
import os
import re
import sys
import threading
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
I18N_DIR = os.path.join(HERE, "i18n")
SOURCE_LANG = "de"
LANG_ENV = "TRILOLA_LANG"

_local = threading.local()
_cache: Dict[str, Tuple[float, dict]] = {}
_cache_lock = threading.Lock()
_PH = re.compile(r"\{([^{}\s][^{}]*)\}")


# ---------------------------------------------------------------------------
# Kataloge
# ---------------------------------------------------------------------------
def _path(code: str) -> str:
    return os.path.join(I18N_DIR, f"{code}.json")


def catalog(code: str) -> dict:
    """Katalog einer Sprache (ohne ``_meta``); wird neu gelesen, wenn sich die Datei ändert."""
    if not code or not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,4})?", code):
        return {}
    path = _path(code)
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {}
    with _cache_lock:
        hit = _cache.get(code)
        if hit and hit[0] == mtime:
            return hit[1]
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    cat = {k: v for k, v in data.items() if not k.startswith("_") and isinstance(v, str) and v}
    with _cache_lock:
        _cache[code] = (mtime, cat)
    _patterns.cache_clear()
    _tr_text_cached.cache_clear()
    return cat


def languages() -> List[dict]:
    """Verfügbare Sprachen: [{"code": "de", "name": "Deutsch"}, …] – Quellsprache zuerst."""
    out = []
    try:
        names = sorted(n for n in os.listdir(I18N_DIR) if n.endswith(".json"))
    except OSError:
        names = []
    for name in names:
        code = name[:-5]
        try:
            with open(_path(code), encoding="utf-8") as handle:
                meta = (json.load(handle) or {}).get("_meta") or {}
        except (OSError, ValueError):
            continue
        out.append({"code": code, "name": str(meta.get("name") or code)})
    if not any(lang["code"] == SOURCE_LANG for lang in out):
        out.append({"code": SOURCE_LANG, "name": "Deutsch"})
    out.sort(key=lambda lang: (lang["code"] != SOURCE_LANG, lang["code"]))
    return out


def normalize(code: Optional[str]) -> str:
    """„en-US“, „EN“, „en_GB.UTF-8“ → „en“, wenn es die Sprache gibt; sonst die Quellsprache."""
    if not code:
        return SOURCE_LANG
    code = str(code).strip().replace("_", "-").split(".")[0].split(",")[0].split(";")[0]
    available = {lang["code"] for lang in languages()}
    for candidate in (code, code.lower(), code.split("-")[0].lower()):
        if candidate in available:
            return candidate
    return SOURCE_LANG


# ---------------------------------------------------------------------------
# Aktuelle Sprache (je Thread: jede HTTP-Anfrage bringt ihre eigene mit)
# ---------------------------------------------------------------------------
def default_lang() -> str:
    """Sprache für die Kommandozeile: TRILOLA_LANG, sonst die Sprache des Systems."""
    env = os.environ.get(LANG_ENV)
    if env:
        return normalize(env)
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(name) and os.environ[name] not in ("C", "POSIX", "C.UTF-8"):
            return normalize(os.environ[name])
    try:
        loc = locale.getlocale()[0] or ""
    except (ValueError, TypeError):
        loc = ""
    if not loc and sys.platform == "win32":
        try:
            import ctypes  # noqa: PLC0415
            import locale as _l  # noqa: PLC0415
            loc = _l.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        except Exception:  # noqa: BLE001
            loc = ""
    # Windows liefert z. B. „German_Germany“ – auf den Sprachcode abbilden
    words = {"german": "de", "deutsch": "de", "english": "en"}
    low = loc.lower()
    for word, code in words.items():
        if low.startswith(word):
            return normalize(code)
    return normalize(loc) if loc else SOURCE_LANG


def set_lang(code: Optional[str]):
    _local.lang = normalize(code) if code else None


def get_lang() -> str:
    return getattr(_local, "lang", None) or SOURCE_LANG


class use_lang:
    """``with use_lang("en"): …`` – Sprache vorübergehend für diesen Thread setzen."""

    def __init__(self, code):
        self.code = code

    def __enter__(self):
        self.prev = getattr(_local, "lang", None)
        set_lang(self.code)
        return self

    def __exit__(self, *exc):
        _local.lang = self.prev


# ---------------------------------------------------------------------------
# Übersetzen
# ---------------------------------------------------------------------------
def N_(msg: str) -> str:
    """Markiert einen Text für den Katalog, ohne ihn schon hier zu übersetzen (Konstanten)."""
    return msg


def fill(text: str, values: dict) -> str:
    if not values:
        return text
    return _PH.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text)


def tr(msg: str, lang: Optional[str] = None, **values) -> str:
    """Übersetzt einen deutschen Quelltext (mit Platzhaltern ``{name}``) und setzt Werte ein."""
    lang = lang or get_lang()
    text = msg
    if lang != SOURCE_LANG:
        text = catalog(lang).get(msg) or msg
    return fill(text, values)


@lru_cache(maxsize=16)
def _patterns(lang: str):
    """Kataloge mit Platzhaltern als reguläre Ausdrücke, nach erstem Wort vorsortiert."""
    index: Dict[str, list] = {}
    for src, dst in catalog(lang).items():
        if "{" not in src:
            continue
        parts = _PH.split(src)            # [literal, name, literal, name, …, literal]
        literals, names = parts[0::2], parts[1::2]
        letters = sum(ch.isalpha() for ch in "".join(literals))
        if letters < 4 or not names:
            continue                      # „{a}: {b}“ o. ä. würde alles treffen
        rx = "".join(re.escape(lit) + ("(.+?)" if k < len(names) else "")
                     for k, lit in enumerate(literals))
        try:
            compiled = re.compile("^" + rx + "$", re.S)
        except re.error:
            continue
        head = literals[0].split()[0] if literals[0].strip() else "*"
        index.setdefault(head, []).append((len("".join(literals)), compiled, names, dst))
    for bucket in index.values():
        bucket.sort(key=lambda item: -item[0])  # die spezifischsten zuerst
    return index


# Vorsätze vor Protokollzeilen: Einrückung, Uhrzeit, [gerät], Symbole und Stufen der Kommandozeile
_PREFIX = re.compile(
    r"^(\s*(?:\d\d:\d\d(?::\d\d)?\s+)?(?:\x1b\[[0-9;]*m)?(?:\[[^\]\n]{1,40}\]\s*)*"
    r"(?:[»✔✘!•*\-–>]+\s+|OK\s+|WARNUNG\s+|FEHLER\s+|FEHLER:\s+|Hinweis:\s+)?(?:\x1b\[[0-9;]*m)?)(.*?)(\s*)$", re.S)
_PREFIX_WORDS = {"WARNUNG ": "WARNUNG ", "FEHLER ": "FEHLER ", "FEHLER: ": "FEHLER: ", "Hinweis: ": "Hinweis: "}


def _match(text: str, lang: str, depth: int) -> Optional[str]:
    cat = catalog(lang)
    hit = cat.get(text)
    if hit:
        return hit
    if depth > 2 or len(text) > 2000:
        return None
    index = _patterns(lang)
    head = text.split()[0] if text.strip() else ""
    for bucket in (index.get(head, []), index.get("*", [])):
        for _, rx, names, dst in bucket:
            m = rx.match(text)
            if not m:
                continue
            values = {}
            for name, value in zip(names, m.groups()):
                values[name] = _match(value, lang, depth + 1) or value
            return fill(dst, values)
    return None


def tr_text(text, lang: Optional[str] = None):
    """Eine fertige deutsche Meldung oder Protokollzeile in die Zielsprache bringen (sonst unverändert)."""
    if not isinstance(text, str) or not text:
        return text
    lang = lang or get_lang()
    if lang == SOURCE_LANG or not catalog(lang):
        return text
    return _tr_text_cached(text, lang)


@lru_cache(maxsize=20000)
def _tr_text_cached(text: str, lang: str) -> str:
    # Erst ohne Vorsatz (Uhrzeit, „» “, „OK “ …) – sonst schluckt ein Schlüssel, der mit einem Platzhalter
    # beginnt („{id}: …“), den Vorsatz mit.
    m = _PREFIX.match(text)
    if m and (m.group(1) or m.group(3)):
        prefix, body, tail = m.group(1), m.group(2), m.group(3)
        hit = _match(body, lang, 0)
        if hit is not None:
            for word in _PREFIX_WORDS:
                if word in prefix:
                    prefix = prefix.replace(word, tr(word.strip(), lang) + word[len(word.strip()):])
            return prefix + hit + tail
    whole = _match(text, lang, 0)
    if whole is not None:
        return whole
    # mehrzeilige Meldungen zeilenweise
    if "\n" in text:
        return "\n".join(_tr_text_cached(line, lang) if line.strip() else line for line in text.split("\n"))
    return text


def tr_lines(lines: Iterable[str], lang: Optional[str] = None) -> List[str]:
    return [tr_text(line, lang) for line in lines]


def tr_fields(obj, keys: Iterable[str], lang: Optional[str] = None):
    """Kopie von obj, in der alle Werte unter den genannten Schlüsseln übersetzt sind (rekursiv)."""
    keys = set(keys)
    lang = lang or get_lang()
    if lang == SOURCE_LANG:
        return obj
    if isinstance(obj, dict):
        return {k: (tr_text(v, lang) if k in keys and isinstance(v, str)
                    else [tr_text(x, lang) if isinstance(x, str) else tr_fields(x, keys, lang) for x in v]
                    if k in keys and isinstance(v, list) else tr_fields(v, keys, lang))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [tr_fields(x, keys, lang) for x in obj]
    return obj


class TranslatingStream:
    """Für die Kommandozeile: jede ausgegebene Zeile übersetzen (Quelltexte bleiben deutsch)."""

    def __init__(self, stream, lang: str):
        self.stream = stream
        self.lang = lang
        self.buf = ""

    def write(self, data):
        self.buf += data
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            self.stream.write(tr_text(line, self.lang) + "\n")
        return len(data)

    def flush(self):
        if self.buf:
            self.stream.write(tr_text(self.buf, self.lang))
            self.buf = ""
        self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


def install_cli(lang: Optional[str] = None) -> str:
    """Kommandozeile: Ausgaben in der Sprache des Systems (oder TRILOLA_LANG). Gibt die Sprache zurück."""
    if not lang and not os.environ.get(LANG_ENV):
        try:
            if not sys.stdout.isatty():
                return SOURCE_LANG  # umgeleitet (Oberfläche, Tests, Pipes): deutsch lassen
        except (AttributeError, ValueError):
            return SOURCE_LANG
    lang = normalize(lang) if lang else default_lang()
    if lang != SOURCE_LANG:
        sys.stdout = TranslatingStream(sys.stdout, lang)
        sys.stderr = TranslatingStream(sys.stderr, lang)
    return lang


# ---------------------------------------------------------------------------
# Werkzeug: fehlende Übersetzungen einer Sprache auflisten
# ---------------------------------------------------------------------------
def _main(argv):
    if len(argv) >= 2 and argv[0] == "missing":
        ref = catalog("en")
        have = catalog(argv[1])
        missing = [k for k in ref if k not in have]
        print(json.dumps({k: ref[k] for k in missing}, ensure_ascii=False, indent=1))
        print(f"{len(missing)} von {len(ref)} Texten fehlen in {argv[1]}.json (englische Vorlage als Wert).",
              file=sys.stderr)
        return 0
    print("Aufruf: python3 i18n.py missing <sprache>")
    return 1


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
