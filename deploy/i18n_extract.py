"""Deutsche Texte aus dem Code sammeln – Hilfe zum Pflegen der Übersetzungskataloge (deploy/i18n/*.json).

    python3 i18n_extract.py            # fehlende Einträge in en.json auflisten (JSON, Wert = "")
    python3 i18n_extract.py --all      # alle gefundenen Texte

Gefunden werden:
* in der Oberfläche (gui/index.html) alle ``t("…")``-, ``tn(…, "…", "…")``-Aufrufe und ``data-t``-Texte,
* in Python-Dateien Zeichenketten und f-Strings, die nach deutschem Klartext aussehen
  (f-String-Ausdrücke werden zu Platzhaltern: ``f"{n} Dateien"`` → ``"{n} Dateien"``),
* im Pi-Installationsskript die Ausgaben von ``echo``/``say`` (``$VAR`` → ``{VAR}``).

Python- und Skripttexte werden nicht im Code übersetzt, sondern bei der Ausgabe erkannt (i18n.tr_text).
Der Katalogschlüssel muss deshalb genau der ausgegebene deutsche Text sein – mit Platzhaltern dort,
wo zur Laufzeit Werte eingesetzt werden.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
from typing import Dict, List, Set

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

GUI_FILE = os.path.join(HERE, "gui", "index.html")
PY_FILES = [os.path.join(HERE, name) for name in ("bluecat_gui.py", "bluecat_deploy.py", "hotspots.py", "recorder.py")] + [
    os.path.join(REPO, "bt_tracker", *parts) for parts in (
        ("tracker_app.py",), ("trilola_tracker.py",), ("config_manager.py",), ("radio_map.py",),
        ("tuning.py",), ("calibration_session.py",), ("network", "mqtt_client.py"), ("core", "floorplan.py"),
        ("network", "ha_discovery.py"))]
SHELL_FILES = [os.path.join(HERE, "remote", "pi_install.sh")]

GERMAN_HINT = re.compile(r"[äöüÄÖÜß]|\b(der|die|das|und|nicht|kein|keine|ist|sind|wird|werden|bitte|mit|für|"
                         r"auf|aus|bei|nach|noch|oder|zum|zur|läuft|fehlt|gefunden|installiert|gestartet|"
                         r"Fehler|Gerät|Geräte|Sensor|Tracker|Datei|Verbindung|Einstellungen|Warnung|"
                         r"Kalibrier\w*|Karte|Grundriss|Raum|Wand|Höhe|Stockwerk|übertragen|erreichbar|"
                         r"neu|alle|jetzt|schon|nur|erst|dann|wenn|weil|über|unter|vor|seit|bis)\b")


# ---------------------------------------------------------------------------
# Oberfläche
# ---------------------------------------------------------------------------
_JS_STR = r'"((?:[^"\\\n]|\\.)*)"'


def _js_unescape(s: str) -> str:
    try:
        return json.loads('"' + s + '"')
    except ValueError:
        return s


def gui_msgids(path: str = GUI_FILE) -> Set[str]:
    with open(path, encoding="utf-8") as handle:
        src = handle.read()
    out = set()
    for m in re.finditer(r"\bt\(\s*" + _JS_STR, src):
        out.add(_js_unescape(m.group(1)))
    for m in re.finditer(r"\btc\(\s*" + _JS_STR + r"\s*,\s*" + _JS_STR, src):
        out.add(_js_unescape(m.group(1)) + "|" + _js_unescape(m.group(2)))
    for m in re.finditer(r"\btn\(\s*[^,]+?,\s*" + _JS_STR + r"\s*,\s*" + _JS_STR, src):
        out.add(_js_unescape(m.group(1)))
        out.add(_js_unescape(m.group(2)))
    for m in re.finditer(r"<([a-z0-9]+)[^>]*\sdata-t(?:\s|>|=\"\")[^>]*>([^<]+)</\1>", src):
        out.add(m.group(2).strip())
    for m in re.finditer(r'title="([^"]+)"[^>]*\sdata-t-title|data-t-title[^>]*\stitle="([^"]+)"', src):
        out.add(m.group(1) or m.group(2))
    return {s for s in out if s.strip()}


# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------
def _placeholder(expr: ast.AST, used: Dict[str, int]) -> str:
    try:
        text = ast.unparse(expr)
    except Exception:  # noqa: BLE001
        text = "x"
    name = re.sub(r"\W+", "_", text).strip("_")[:24] or "x"
    if name[0].isdigit():
        name = "v" + name
    used[name] = used.get(name, 0) + 1
    return name if used[name] == 1 else f"{name}{used[name]}"


def _joined(node: ast.JoinedStr) -> str:
    parts, used = [], {}
    for value in node.values:
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            parts.append(value.value)
        elif isinstance(value, ast.FormattedValue):
            parts.append("{" + _placeholder(value.value, used) + "}")
    return "".join(parts)


def _docstring_nodes(tree: ast.AST) -> Set[int]:
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


def looks_german(text: str) -> bool:
    literal = re.sub(r"\{[^{}]*\}", "", text)
    if sum(ch.isalpha() for ch in literal) < 4:
        return False
    if re.fullmatch(r"[\w./\\:-]+", literal.strip()):  # Bezeichner, Pfade, Topics
        return False
    return bool(GERMAN_HINT.search(literal))


OUTPUT_CALLS = {"ok", "info", "warn", "fail", "print", "log", "DeployError", "RuntimeError", "ValueError",
                "N_", "say", "write", "_log", "step"}


def _text_of(node) -> str:
    if isinstance(node, ast.JoinedStr):
        return _joined(node)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ""


def python_msgids(path: str) -> Set[str]:
    """Zeichenketten, die nach deutschem Klartext aussehen, plus alles, was an Ausgabefunktionen geht."""
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), path)
    skip = _docstring_nodes(tree)
    inner = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            for v in node.values:
                inner.add(id(v))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = getattr(func, "id", None) or getattr(func, "attr", None)
            if name in OUTPUT_CALLS and node.args:
                text = _text_of(node.args[0]).strip("\n")
                literal = re.sub(r"\{[^{}]*\}", "", text)
                if sum(ch.isalpha() for ch in literal) >= 4 and not re.fullmatch(r"[\w./\\:=-]+", literal.strip()):
                    out.add(text)
            continue
        if id(node) in skip or id(node) in inner:
            continue
        text = _text_of(node)
        if text and looks_german(text):
            out.add(text.strip("\n"))
    return out


# ---------------------------------------------------------------------------
# Shell
# ---------------------------------------------------------------------------
def shell_msgids(path: str) -> Set[str]:
    with open(path, encoding="utf-8") as handle:
        src = handle.read()
    out = set()
    for m in re.finditer(r'\b(?:echo|say|warn|info|ok|fail|log)\s+(?:-e\s+|-n\s+)*"((?:[^"\\]|\\.)*)"', src):
        text = m.group(1)
        text = re.sub(r"\$\{?(\w+)\}?", r"{\1}", text)
        text = re.sub(r"\$\([^)]*\)", "{cmd}", text)
        if looks_german(text):
            out.add(text)
    return out


def all_msgids() -> Dict[str, List[str]]:
    found: Dict[str, List[str]] = {}
    for msg in gui_msgids():
        found.setdefault(msg, []).append("gui")
    for path in PY_FILES:
        if os.path.exists(path):
            for msg in python_msgids(path):
                found.setdefault(msg, []).append(os.path.relpath(path, REPO))
    for path in SHELL_FILES:
        for msg in shell_msgids(path):
            found.setdefault(msg, []).append(os.path.relpath(path, REPO))
    return found


def main(argv):
    found = all_msgids()
    if "--all" not in argv:
        with open(os.path.join(HERE, "i18n", "en.json"), encoding="utf-8") as handle:
            have = json.load(handle)
        found = {k: v for k, v in found.items() if k not in have}
    print(json.dumps({k: "" for k in sorted(found)}, ensure_ascii=False, indent=1))
    print(f"{len(found)} Texte", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
