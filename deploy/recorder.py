"""Aufnahme der MQTT-Meldungen – starten, stoppen und herunterladen direkt aus der Oberfläche.

Eine Aufnahme schreibt alles mit, was unter ``bluecat/#`` über den Broker läuft: zuerst den gespeicherten
Stand (Positionen, Kalibrierwerte, Grundriss, Feintuning – „retained“), danach jede Meldung der Sensoren
und des Trackers. Damit lässt sich eine Situation später exakt nachrechnen (``bt_tracker/tools/replay.py``),
auch mit geänderten Parametern oder einem neuen Modell.

Format: eine JSON-Zeile je Meldung – ``{"t": Sekunden, "wall": Uhrzeit, "topic": …, "payload": …,
"retain": bool}`` – dasselbe wie ``RECORD_FILE`` des Trackers. Marken („Lola ist jetzt hier“) stehen als
Thema ``bluecat/trilola/mark`` dazwischen. Nach dem Stoppen wird die Datei gepackt (``.jsonl.gz``).

Die Aufnahme läuft in der Oberfläche selbst: am PC nur, solange ``rollout.bat`` offen ist; in der
Home-Assistant-App dauerhaft. Sie enthält MAC-Adressen und den Kartenbezug – nicht veröffentlichen.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import threading
import time
from typing import Callable, List, Optional

TOPIC = "bluecat/#"
MARK_TOPIC = "bluecat/trilola/mark"
SKIP_TOPICS = ("bluecat/trilola/radio_map",)          # groß und aus den Mesh-Meldungen neu berechenbar
LIVE_TOPIC = "bluecat/trilola/live"
MAX_HOURS = 24.0
MAX_BYTES = 300 * 1024 * 1024
NAME_RE = re.compile(r"^aufnahme_\d{8}-\d{6}\.jsonl(\.gz)?$")


class RecorderError(Exception):
    pass


class Recorder:
    def __init__(self, base_dir: str, connect: Callable[[], object], clock: Callable[[], float] = time.time,
                 max_hours: float = MAX_HOURS, max_bytes: int = MAX_BYTES):
        self.dir = base_dir
        self.connect = connect          # liefert einen verbundenen MQTT-Client (paho)
        self.clock = clock
        self.max_hours = max_hours
        self.max_bytes = max_bytes
        self.lock = threading.Lock()
        self.client = None
        self.handle = None
        self.name = ""
        self.since = 0.0
        self.lines = 0
        self.bytes = 0
        self.marks = 0
        self.sensors: set = set()
        self.error = ""
        self.last_stop = ""             # warum die letzte Aufnahme endete (für die Anzeige)
        self.packing = ""

    # ------------------------------------------------------------------ Status
    @property
    def active(self) -> bool:
        return self.handle is not None

    def status(self) -> dict:
        with self.lock:
            return {"active": self.active, "name": self.name if self.active else "",
                    "seconds": round(self.clock() - self.since) if self.active else 0,
                    "lines": self.lines if self.active else 0, "bytes": self.bytes if self.active else 0,
                    "marks": self.marks if self.active else 0,
                    "sensors": len(self.sensors) if self.active else 0,
                    "error": self.error, "last_stop": self.last_stop, "packing": self.packing,
                    "max_hours": self.max_hours}

    def files(self) -> List[dict]:
        try:
            names = sorted((n for n in os.listdir(self.dir) if NAME_RE.match(n)), reverse=True)
        except OSError:
            return []
        out = []
        for name in names:
            if name == self.name and self.active or name == self.packing:
                continue
            try:
                st = os.stat(os.path.join(self.dir, name))
            except OSError:
                continue
            out.append({"name": name, "bytes": st.st_size, "time": st.st_mtime})
        return out

    def path(self, name: str) -> str:
        if not NAME_RE.match(name or ""):
            raise RecorderError("Unbekannte Aufnahme")
        path = os.path.join(self.dir, name)
        if not os.path.isfile(path) or (self.active and name == self.name):
            raise RecorderError("Unbekannte Aufnahme")
        return path

    # ------------------------------------------------------------------ Bedienung
    def start(self) -> dict:
        with self.lock:
            if self.active:
                raise RecorderError("Es läuft schon eine Aufnahme")
            os.makedirs(self.dir, exist_ok=True)
            self.name = time.strftime("aufnahme_%Y%m%d-%H%M%S.jsonl", time.localtime(self.clock()))
            self.handle = open(os.path.join(self.dir, self.name), "a", encoding="utf-8", buffering=1)
            self.since = self.clock()
            self.lines = self.bytes = self.marks = 0
            self.sensors = set()
            self.error = self.last_stop = ""
        try:
            client = self.connect()
            client.on_message = self._on_message
            client.on_connect = lambda c, *args: c.subscribe(TOPIC, qos=0)   # auch nach Verbindungsabbruch
            client.subscribe(TOPIC, qos=0)
            client.loop_start()
            self.client = client
        except Exception as error:  # noqa: BLE001 – Broker nicht erreichbar o. ä.
            self._close("")
            self.error = str(error)
            raise RecorderError(f"Aufnahme nicht gestartet: {error}") from error
        return self.status()

    def stop(self, reason: str = "") -> dict:
        self._close(reason)
        return self.status()

    def mark(self, x_cm=None, y_cm=None, note: str = "") -> dict:
        """Marke in die laufende Aufnahme: wahre Position (falls bekannt) und/oder eine Notiz."""
        payload = {"note": str(note or "")[:200]}
        try:
            if x_cm is not None and y_cm is not None:
                payload.update({"x_cm": round(float(x_cm), 1), "y_cm": round(float(y_cm), 1)})
        except (TypeError, ValueError) as error:
            raise RecorderError("Ungültige Position") from error
        with self.lock:
            if not self.active:
                raise RecorderError("Es läuft keine Aufnahme")
            self._write(MARK_TOPIC, json.dumps(payload, ensure_ascii=False), False)
            self.marks += 1
        return self.status()

    def delete(self, name: str):
        os.remove(self.path(name))

    # ------------------------------------------------------------------ intern
    def _write(self, topic: str, payload: str, retain: bool):
        now = self.clock()
        line = json.dumps({"t": round(now, 3), "wall": round(now, 3), "topic": topic, "payload": payload,
                           "retain": bool(retain)}, ensure_ascii=False) + "\n"
        self.handle.write(line)
        self.lines += 1
        self.bytes += len(line.encode("utf-8"))

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        if topic in SKIP_TOPICS or topic == MARK_TOPIC:
            return
        payload = msg.payload.decode("utf-8", "replace")
        if topic == LIVE_TOPIC:          # die Aufenthaltswolke (120 Punkte je Sekunde) nicht mitschreiben
            try:
                live = json.loads(payload)
                if isinstance(live, dict) and live.pop("cloud", None) is not None:
                    payload = json.dumps(live, ensure_ascii=False)
            except ValueError:
                pass
        stop = ""
        with self.lock:
            if not self.active:
                return
            self._write(topic, payload, bool(msg.retain))
            parts = topic.split("/")
            if len(parts) == 4 and parts[2] == "sensor" and parts[3] == "state":
                self.sensors.add(parts[1])
            if self.bytes >= self.max_bytes:
                stop = "Größengrenze erreicht"
            elif self.clock() - self.since >= self.max_hours * 3600.0:
                stop = "Höchstdauer erreicht"
        if stop:  # nicht im MQTT-Thread auf dessen eigenes Ende warten
            threading.Thread(target=self._close, args=(stop,), daemon=True).start()

    def _close(self, reason: str):
        with self.lock:
            handle, self.handle = self.handle, None
            client, self.client = self.client, None
            name = self.name
            if handle is None:
                return
            self.last_stop = reason
            self.packing = name
        try:
            handle.close()
        except OSError:
            pass
        if client is not None:
            try:
                client.loop_stop()
                client.disconnect()
            except Exception:  # noqa: BLE001
                pass
        self._pack(name)

    def _pack(self, name: str):
        """Nach dem Stoppen packen (Text schrumpft auf etwa ein Zehntel); leere Aufnahmen verwerfen."""
        src = os.path.join(self.dir, name)
        try:
            if os.path.getsize(src) == 0:
                os.remove(src)
            else:
                with open(src, "rb") as raw, gzip.open(src + ".gz.part", "wb", compresslevel=6) as packed:
                    shutil.copyfileobj(raw, packed, 1 << 20)
                os.replace(src + ".gz.part", src + ".gz")
                os.remove(src)
        except OSError as error:
            self.error = str(error)
        finally:
            self.packing = ""

    def shutdown(self):
        if self.active:
            self._close("Oberfläche beendet")


def iter_records(path: str):
    """Zeilen einer Aufnahme (gepackt oder nicht) als Dicts."""
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            try:
                yield json.loads(line)
            except ValueError:
                continue
