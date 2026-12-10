"""Wenige hörende Sensoren (Halsband am Rand/draußen): die Schätzung darf nicht ans andere Ende springen."""

import math

import numpy as np

from core.floorplan import FloorPlan
from core.pf_engine import ParticleEngine

# längliche Wohnung, „oben“ y ≈ 0, „unten“ y ≈ −850 (cm)
SENSORS = {
    "nord_a": (0.0, 0.0), "nord_b": (-220.0, 10.0), "mitte_a": (-210.0, -210.0), "mitte_b": (-90.0, -500.0),
    "sued_a": (80.0, -610.0), "sued_b": (-70.0, -610.0), "sued_c": (0.0, -815.0), "sued_d": (-220.0, -860.0),
}
TX, N = -65.0, 2.5
OLD = {"PF_SILENT_INTERVAL_SEC": 0.0, "PF_OBSTRUCTION_DB": 0.0, "PF_OUTSIDE_LOSS_DB": 0.0}  # Verhalten bis 2.5.2


def make_engine(seed=1, tx=TX, n=N, **params):
    engine = ParticleEngine(dict({"RANDOM_SEED": seed}, **params), FloorPlan())
    engine.setup_sensors({sid: {"pos": list(pos), "tx_power": tx, "n_factor": n, "name": sid}
                          for sid, pos in SENSORS.items()})
    return engine


def level(sid, pos, extra=0.0, tx=TX, n=N):
    d = math.hypot(pos[0] - SENSORS[sid][0], pos[1] - SENSORS[sid][1])
    return tx - 10.0 * n * math.log10(max(d, 30.0) / 100.0) - extra


def walk_out_south(engine, seed=1, wall_db=14.0, until=240.0, tx=TX, n=N):
    """Erst im südlichen Zimmer, dann durch die Außenwand nach Süden hinaus. Sensoren melden wie die
    echte Firmware: Sichtung alle 2 s, „nicht gesehen“ nach 10 s und dann alle 15 s."""
    rng = np.random.default_rng(seed)
    present = {sid: False for sid in SENSORS}
    last_seen = {sid: None for sid in SENSORS}
    last_absent = {sid: -1e9 for sid in SENSORS}
    track = []
    t = 0.0
    while t <= until:
        y = -750.0 if t < 30 else max(-750.0 - (t - 30.0) * 25.0, -1350.0)
        pos = (-100.0, y)
        outside = y < -1050.0
        for k, sid in enumerate(SENSORS):
            if int(t * 2) % 4 != k % 4:
                continue
            rssi = level(sid, pos, wall_db if outside else 0.0, tx, n) + rng.normal(0.0, 3.0)
            node = engine.sensors[sid]
            if rssi > -97.0:
                node.apply_reading(rssi, t, True, sample_count=3)
                present[sid], last_seen[sid] = True, t
            elif (present[sid] and t - last_seen[sid] >= 10.0) or (not present[sid] and t - last_absent[sid] >= 15.0):
                node.apply_reading(-120.0, t, False)
                present[sid], last_absent[sid] = False, t
        result = engine.process_tick(t)
        if t >= 80.0 and result.y_cm is not None:
            track.append(result.y_cm)
        t += 0.5
    return np.array(track)


# zwei Kalibrierungen: flacher und steiler Pfadverlust (bei steilem ist das Signal draußen nicht „schwach“,
# sondern nur schwächer als erwartet – dann hilft allein die Außenwand im Modell)
CALIBRATIONS = [(-65.0, 2.5), (-52.0, 3.9)]


def test_cat_leaving_south_is_not_shown_at_the_north_end():
    for tx, n in CALIBRATIONS:
        for wall_db in (8.0, 14.0, 18.0):
            for seed in (1, 2):
                ys = walk_out_south(make_engine(seed, tx, n), seed, wall_db, tx=tx, n=n)
                where = f"tx {tx}, n {n}, Wand {wall_db} dB, seed {seed}"
                assert len(ys) > 20, where
                assert np.median(ys) < -700.0, f"{where}: Median y = {np.median(ys):.0f}"
                assert np.mean(ys > -300.0) < 0.1, where


def test_old_behaviour_is_what_the_fix_addresses():
    """Ohne die Maßnahmen springt die Schätzung nach Norden – der Test oben prüft also etwas."""
    for tx, n in CALIBRATIONS:
        ys = walk_out_south(make_engine(1, tx, n, **OLD), 1, tx=tx, n=n)
        assert np.median(ys) > -300.0


def test_outside_the_sensors_means_behind_the_exterior_wall():
    engine = make_engine()
    node = engine.sensors["sued_c"]
    pts = np.array([[0.0, -700.0], [0.0, -1000.0], [0.0, -1110.0], [0.0, -1400.0], [400.0, -1400.0]])
    with_wall = engine._expected_rssi(node, pts, use_cache=False)
    engine.params["PF_OUTSIDE_LOSS_DB"] = 0.0
    free = engine._expected_rssi(node, pts, use_cache=False)
    loss = free - with_wall
    assert loss[0] == 0.0 and loss[1] == 0.0            # innen und bis 1,5 m außerhalb der Sensoren: nichts
    assert abs(loss[2] - 14.0) < 1e-9 and abs(loss[3] - 14.0) < 1e-9 and abs(loss[4] - 14.0) < 1e-9
    engine.params["PF_OUTSIDE_LOSS_DB"] = 14.0
    mid = np.array([[0.0, -1060.0]])                    # 2 m außerhalb: halber Wert, der Übergang ist stetig
    wall = engine._expected_rssi(node, mid, use_cache=False)[0]
    engine.params["PF_OUTSIDE_LOSS_DB"] = 0.0
    assert abs(engine._expected_rssi(node, mid, use_cache=False)[0] - wall - 7.0) < 1e-9


def test_silent_sensors_count_continuously_but_only_while_someone_hears():
    engine = make_engine()
    for sid in SENSORS:
        engine.sensors[sid].apply_reading(-120.0, 0.0, False)
    engine.process_tick(0.0)
    assert engine._silent_samples(5.0, set()) == []               # ohne Sichtung: kein Filter, nichts ableiten
    engine.sensors["sued_c"].apply_reading(-70.0, 5.0, True, sample_count=3)
    engine.process_tick(5.0)
    silent = {s[1] for s in engine._silent_samples(9.0, set())}
    assert silent == set(SENSORS) - {"sued_c"}                    # alle, die „nicht gesehen“ gemeldet haben
    engine.process_tick(9.0)
    assert engine._silent_samples(10.0, set()) == []              # höchstens alle PF_SILENT_INTERVAL_SEC
    assert engine._silent_samples(60.0, set()) == []              # Meldung zu alt / niemand hört mehr
    engine.params["PF_SILENT_INTERVAL_SEC"] = 0.0
    assert engine._silent_samples(12.5, set()) == []


def test_weak_level_is_weak_evidence_for_far_away():
    """Schwacher Pegel: „näher, aber abgeschattet“ kostet wenig; starker Pegel bleibt streng symmetrisch."""
    def log_ratio(rssi, **params):
        engine = make_engine(**params)
        node = engine.sensors["sued_c"]
        engine._initialize(0.0)
        engine.particles[:2, :2] = [[0.0, -1015.0], [0.0, 285.0]]   # 2 m bzw. 11 m vom Sensor
        engine.logw[:] = -math.log(engine.n)
        before = engine.logw.copy()
        engine._update(node, 0.0, rssi, True, 3)
        gain = engine.logw - before
        return gain[1] - gain[0]                                    # Vorteil „fern“ gegenüber „nah“

    weak_new = log_ratio(-93.0)
    weak_old = log_ratio(-93.0, PF_OBSTRUCTION_DB=0.0)
    assert 0.0 < weak_new < 0.6 * weak_old
    strong_new = log_ratio(-66.0)
    strong_old = log_ratio(-66.0, PF_OBSTRUCTION_DB=0.0)
    assert abs(strong_new - strong_old) < 1e-9 and strong_new < -3.0
