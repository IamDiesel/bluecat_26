"""Übersetzungen: Kataloge vollständig und konsistent, Erkennung fertiger Meldungen, neue Sprachen."""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import i18n  # noqa: E402
import i18n_extract as ix  # noqa: E402

PH = re.compile(r"\{([^{}]+)\}")
TAG = re.compile(r"</?(b|i|a|p|br|em|strong|small|span|code|kbd|ul|ol|li|div|h[1-6])\b[^>]*>")


def load(code):
    with open(os.path.join(i18n.I18N_DIR, f"{code}.json"), encoding="utf-8") as handle:
        return json.load(handle)


def test_catalogs_are_consistent():
    for lang in i18n.languages():
        data = load(lang["code"])
        assert data["_meta"]["code"] == lang["code"]
        for key, value in data.items():
            if key.startswith("_"):
                continue
            assert isinstance(value, str) and value.strip(), key
            assert sorted(PH.findall(key)) == sorted(PH.findall(value)), f"Platzhalter: {key!r} → {value!r}"
            assert sorted(TAG.findall(key)) == sorted(TAG.findall(value)), f"HTML: {key!r} → {value!r}"


def test_every_gui_text_is_translated():
    have = load("en")
    missing = sorted(m for m in ix.gui_msgids() if m not in have and m.strip("…. ") and len(m) > 1)
    assert not missing, "In en.json fehlen:\n" + "\n".join(missing)


def test_python_and_script_texts_are_covered():
    """Neue deutsche Ausgaben brauchen einen Katalogeintrag (oder einen Eintrag in i18n/untranslated.txt)."""
    have = load("en")
    with open(os.path.join(i18n.I18N_DIR, "untranslated.txt"), encoding="utf-8") as handle:
        skip = {line.rstrip("\n").replace("\\n", "\n").replace("\\\\", "\\") for line in handle
                if line.strip() and not line.startswith("## ")}
    missing = []
    for path in ix.PY_FILES + ix.SHELL_FILES:
        ids = ix.python_msgids(path) if path.endswith(".py") else ix.shell_msgids(path)
        for msg in ids:
            probe = msg.replace("{", "").replace("}", "")
            if msg in have or msg in skip or i18n.tr_text(probe, "en") != probe:
                continue
            missing.append(f"{os.path.basename(path)}: {msg!r}")
    assert not missing, "Ohne Übersetzung (en.json) bzw. Eintrag in untranslated.txt:\n" + "\n".join(missing)


def test_finished_messages_are_recognised():
    en = lambda text: i18n.tr_text(text, "en")  # noqa: E731
    assert en("Kalibrieren") == "Calibrate"
    assert en("OK 12 Dateien nach ron übertragen") == "OK 12 files transferred to ron"
    assert en("FEHLER Pi-Rollout unvollständig: ron, kunibert").startswith("ERROR Pi rollout incomplete: ron, kunibert")
    line = "12:03:44 Lola → X  -120.5 | Y  -400.0 cm | ±80 cm | Raum Wohnzimmer | Ruhe | Sensoren 4 | pf"
    out = en(line)
    assert out.startswith("12:03:44 ") and "resting" in out and "Wohnzimmer" in out  # Raumnamen bleiben
    assert en("etwas völlig Unbekanntes") == "etwas völlig Unbekanntes"
    assert i18n.tr_text("Kalibrieren", "de") == "Kalibrieren"
    assert i18n.tr("{n} Dateien nach {node} übertragen", "de", n=3, node="ron") == "3 Dateien nach ron übertragen"


def test_request_language_and_cli_stream():
    with i18n.use_lang("en"):
        assert i18n.get_lang() == "en" and i18n.tr_text("Kalibrieren") == "Calibrate"
    assert i18n.get_lang() == "de"
    assert i18n.normalize("en-US") == "en" and i18n.normalize("EN_gb.UTF-8") == "en" and i18n.normalize("xx") == "de"
    buf = io.StringIO()
    stream = i18n.TranslatingStream(buf, "en")
    stream.write("Kalibrieren\nnoch nicht fer")
    stream.write("tig\n")
    assert buf.getvalue().splitlines()[0] == "Calibrate"


def test_new_language_is_just_a_file(tmp_path, monkeypatch):
    for name in ("de.json", "en.json"):
        (tmp_path / name).write_text(open(os.path.join(i18n.I18N_DIR, name), encoding="utf-8").read(), encoding="utf-8")
    (tmp_path / "fr.json").write_text(json.dumps({"_meta": {"code": "fr", "name": "Français"},
                                                  "Kalibrieren": "Calibrer"}), encoding="utf-8")
    monkeypatch.setattr(i18n, "I18N_DIR", str(tmp_path))
    i18n._cache.clear()
    assert [lang["code"] for lang in i18n.languages()] == ["de", "en", "fr"]
    assert i18n.tr_text("Kalibrieren", "fr") == "Calibrer"
    assert i18n.tr_text("Karte", "fr") == "Karte"  # fehlt → Deutsch
    i18n._cache.clear()


def test_gui_sends_language_and_server_translates_errors():
    html = open(ix.GUI_FILE, encoding="utf-8").read()
    assert '"X-Lang": I18N.lang' in html and "await initI18n()" in html
    import bluecat_gui as gui
    handler = gui.make_handler(gui.App.__new__(gui.App), 8765)
    assert hasattr(handler, "_set_lang")
