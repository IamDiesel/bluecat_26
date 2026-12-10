"""Aufnahme: starten, mitschreiben, Marken, stoppen (gepackt), Grenzen, Dateinamen."""
import gzip
import json
import os
import sys
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import recorder as rec  # noqa: E402


class FakeClient:
    def __init__(self):
        self.subscribed, self.started, self.stopped = [], False, False
        self.on_message = self.on_connect = None

    def subscribe(self, topic, qos=0):
        self.subscribed.append(topic)

    def loop_start(self):
        self.started = True

    def loop_stop(self):
        self.stopped = True

    def disconnect(self):
        pass

    def feed(self, topic, payload, retain=False):
        self.on_message(self, None, types.SimpleNamespace(topic=topic, payload=payload.encode(), retain=retain))


def make(tmp_path, **kw):
    clock = {"t": 1_800_000_000.0}
    client = FakeClient()
    r = rec.Recorder(str(tmp_path / "recordings"), lambda: client, clock=lambda: clock["t"], **kw)
    return r, client, clock


def test_record_mark_stop_and_replay_format(tmp_path):
    r, client, clock = make(tmp_path)
    assert r.status()["active"] is False and r.files() == []
    r.start()
    assert client.subscribed == ["bluecat/#"] and client.started
    with pytest.raises(rec.RecorderError):
        r.start()
    client.feed("bluecat/config/sensors/ron/position/state", '{"x_cm": 78}', retain=True)
    clock["t"] += 1
    client.feed("bluecat/ron/sensor/state", '{"present": true, "rssi": -70}')
    client.feed("bluecat/trilola/radio_map", '{"big": 1}')                       # wird ausgelassen
    client.feed("bluecat/trilola/live", json.dumps({"state": "aktiv", "x_cm": 1, "cloud": [[1, 2]] * 50}))
    r.mark(-305, -906, "Sofa")
    st = r.status()
    assert st["active"] and st["lines"] == 4 and st["marks"] == 1 and st["sensors"] == 1
    name = st["name"]
    with pytest.raises(rec.RecorderError):
        r.path(name)                                                              # laufende Datei nicht ausliefern
    r.stop()
    assert client.stopped and r.status()["active"] is False
    files = r.files()
    assert [f["name"] for f in files] == [name + ".gz"]
    records = list(rec.iter_records(r.path(name + ".gz")))
    assert [x["topic"] for x in records] == ["bluecat/config/sensors/ron/position/state", "bluecat/ron/sensor/state",
                                             "bluecat/trilola/live", "bluecat/trilola/mark"]
    assert records[0]["retain"] is True and records[1]["t"] == records[0]["t"] + 1
    assert "cloud" not in json.loads(records[2]["payload"])
    assert json.loads(records[3]["payload"]) == {"note": "Sofa", "x_cm": -305.0, "y_cm": -906.0}
    with gzip.open(r.path(name + ".gz"), "rt", encoding="utf-8") as handle:       # Zeilenformat wie RECORD_FILE
        assert set(json.loads(handle.readline())) == {"t", "wall", "topic", "payload", "retain"}
    with pytest.raises(rec.RecorderError):
        r.mark(0, 0)
    r.delete(name + ".gz")
    assert r.files() == []


def test_limits_stop_the_recording_and_empty_ones_vanish(tmp_path):
    r, client, clock = make(tmp_path, max_hours=1.0)
    r.start()
    r.stop()
    assert r.files() == []                                                        # nichts aufgenommen → keine Datei
    r.start()
    client.feed("bluecat/ron/sensor/state", "{}")
    clock["t"] += 3601
    client.feed("bluecat/ron/sensor/state", "{}")
    for _ in range(200):
        if not r.status()["active"] and not r.status()["packing"]:
            break
        import time
        time.sleep(0.01)
    assert r.status()["last_stop"] == "Höchstdauer erreicht" and len(r.files()) == 1


def test_only_own_file_names_are_served(tmp_path):
    r, _, _ = make(tmp_path)
    os.makedirs(r.dir)
    open(os.path.join(r.dir, "fremd.txt"), "w").close()
    for bad in ("../fleet.toml", "fremd.txt", "aufnahme_20260101-000000.jsonl.gz", "", "aufnahme_x.jsonl"):
        with pytest.raises(rec.RecorderError):
            r.path(bad)


def test_start_reports_broker_problem(tmp_path):
    def broken():
        raise OSError("Broker weg")
    r = rec.Recorder(str(tmp_path / "recordings"), broken)
    with pytest.raises(rec.RecorderError, match="Broker weg"):
        r.start()
    assert r.status()["active"] is False and r.files() == []
