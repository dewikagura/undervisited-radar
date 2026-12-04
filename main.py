#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100k visits.

Reads one snapshot (/input/<id>.in) and writes a ranked shortlist
(/output/<id>.out). Standard library only, no network, deterministic.

Method, derived from the competition spec and the 12 public practice
snapshots: a game can only break out by gaining roughly 75k visits
in 30 days, so the ranking keys on sustained, smooth growth rather
than on level. For each eligible game it measures recent velocity
against the pace the game still needs, a winsorised log-trend over
the last week, and a spike filter that rejects one-day wonders.
Favourites share and session length act as mild quality multipliers,
and a conservative 30-day projection (growth capped at 12%/day)
turns those into one score. The whole platform's drift -- median
daily visits of established games, second week over first -- decides
the list: a viral week gets up to 10 picks, other weeks at most 5,
and a week whose platform is shrinking gets an empty list, because
an empty list is the only answer that scores on a week where
nothing breaks out.
"""

import glob
import json
import math
import os
import sys

ELIGIBLE_MAX = 25000
TARGET = 100000
DAYS = 30
MAX_PICKS = 10
STRICT = (0.15, 0.06, 1.5)   # pace, log-slope, spike
LOOSE = (0.08, 0.02, 1.7)


def median(values):
    vals = sorted(values)
    if not vals:
        return 0.0
    return float(vals[len(vals) // 2])


def series(game):
    """14 daily counts, oldest first; short series are left-padded with 0."""
    days = [safe_int(x) for x in (game.get("daily_visits") or [])]
    if len(days) < 14:
        days = [0] * (14 - len(days)) + days
    return days[-14:]


def log_slope(days):
    """Daily growth rate from a winsorised log-linear fit on the last 7 days."""
    nonzero = [x for x in days if x > 0]
    if not nonzero:
        return 0.0
    cap = 3.0 * median(nonzero)
    clipped = [min(float(x), cap) for x in days]
    pts = [(i, math.log(max(1.0, x)))
           for i, x in enumerate(clipped[-7:]) if x > 0]
    if len(pts) < 2:
        return 0.0
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    if den <= 0:
        return 0.0
    return sum((p[0] - mx) * (p[1] - my) for p in pts) / den


def safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def game_features(game):
    days = series(game)
    visits = safe_int(game.get("visits"))
    need = TARGET - visits
    required = need / float(DAYS)
    last3 = sum(days[-3:]) / 3.0
    fav = safe_float(game.get("favorites")) / max(1, visits)
    sess = safe_float(game.get("avg_session_min"))
    slope = log_slope(days)
    spike = (max(days) / last3) if last3 > 0 else 0.0
    pace = last3 / required if required > 0 else 0.0
    base = median(days[-3:])
    if base <= 0:
        base = last3
    growth = min(0.12, max(0.0, slope))
    total = float(visits)
    value = base
    for _ in range(DAYS):
        value *= 1.0 + growth
        total += value
    quality = (0.7 + min(0.6, fav * 4.0)) * (0.8 + min(0.5, sess / 60.0))
    score = (total / max(1.0, float(need))) * quality
    return {"id": game.get("id"), "pace": pace, "slope": slope,
            "spike": spike, "score": score}


def platform_drift(games):
    """Median daily visits of established games, second week / first week.

    Returns None when too few established games exist to read the drift
    (e.g. the tiny brief example), so no week-kind call is made there.
    """
    established = [g for g in games if safe_int(g.get("visits")) >= ELIGIBLE_MAX]
    if len(established) < 20:
        return None
    first, second = [], []
    for day in range(14):
        vals = sorted(series(g)[day] for g in established)
        target = first if day < 7 else second
        target.append(vals[len(vals) // 2] if vals else 0)
    return (sum(second) / 7.0) / max(1e-9, sum(first) / 7.0)


def passes(feat, gate):
    return (feat["pace"] >= gate[0] and feat["slope"] >= gate[1]
            and feat["spike"] <= gate[2])


def rank(games):
    drift = platform_drift(games)
    if drift is not None and drift < 1.00:
        return []
    scored = []
    for game in games:
        if not isinstance(game, dict) or not game.get("id"):
            continue
        if safe_int(game.get("visits")) >= ELIGIBLE_MAX:
            continue
        scored.append(game_features(game))
    strong = [f for f in scored if passes(f, STRICT)]
    pool = strong if strong else [f for f in scored if passes(f, LOOSE)]
    pool.sort(key=lambda f: (-f["score"], f["id"]))
    cap = MAX_PICKS if (drift is not None and drift >= 1.20) else 5
    return [f["id"] for f in pool[:cap]]


def resolve_paths(argv):
    if len(argv) >= 3:
        return argv[1], argv[2]
    if len(argv) >= 2:
        inp = argv[1]
        return inp, os.path.join(
            "/output", os.path.basename(inp).replace(".in", ".out"))
    found = sorted(glob.glob("/input/*.in"))
    if not found:
        raise SystemExit("no input file found under /input")
    inp = found[0]
    stem = os.path.splitext(os.path.basename(inp))[0]
    return inp, os.path.join("/output", stem + ".out")


def main():
    in_path, out_path = resolve_paths(sys.argv)
    with open(in_path, "r", encoding="utf-8") as handle:
        snap = json.load(handle)
    picks = rank(snap.get("games", []))
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": picks}) + "\n")


if __name__ == "__main__":
    main()
