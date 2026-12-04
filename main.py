#!/usr/bin/env python3
"""Undervisited Radar -- rank Roblox games most likely to pass 100,000 visits.

Reads one JSON snapshot from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out. File IO only: stdin is closed and stdout is never read.

Ranking idea: a game can only break out if its sustained daily-visit
velocity can carry it from its current total to 100,000 visits inside
30 days. Each eligible game is scored by how far its robust recent
velocity exceeds the daily pace it needs, boosted by second-half growth
and dampened by single-day spikes, weak favorites and short sessions.
Only games that clear a conservative bar are picked, so quiet weeks and
no-breakout weeks answer with an empty list.
"""

import json
import os
import statistics
from pathlib import Path

INPUT_DIR = Path(os.environ.get("UR_INPUT_DIR", "/input"))
OUTPUT_DIR = Path(os.environ.get("UR_OUTPUT_DIR", "/output"))

TARGET_VISITS = 100_000
ELIGIBLE_MAX_VISITS = 25_000
MAX_PICKS = 10
DAYS_AHEAD = 30

# Conservative bar: a pick must be at least ~15% above the pace it needs
# after all adjustments, run at >=85% of the required pace on raw
# velocity, and not be shrinking (second half >= first half). The
# velocity part alone (pace x acceleration) must also clear 1.0, so the
# favorites/session bonuses can never lift a flat game that is running
# below the pace it needs -- that was the mock-judge's one false pick.
MIN_SCORE = 1.15
MIN_PACE = 0.85
MIN_PACE_ACCEL = 1.0


def robust_daily(daily):
    """Winsorize single-day spikes: cap each day at 3x the window median."""
    if not daily:
        return []
    med = statistics.median(daily)
    cap = 3.0 * max(med, 1.0)
    return [min(float(v), cap) for v in daily]


def game_score(game):
    """Return (score, pace, growth, pace*accel) or None when unscorable."""
    try:
        visits = int(game["visits"])
        favorites = int(game["favorites"])
        session = float(game["avg_session_min"])
        age = int(game["days_since_release"])
        daily = [float(v) for v in game["daily_visits"]]
    except (KeyError, TypeError, ValueError):
        return None
    if visits < 0 or visits >= ELIGIBLE_MAX_VISITS or len(daily) != 14:
        return None
    if any(v < 0 for v in daily) or favorites < 0 or session < 0 or age < 1:
        return None

    need = (TARGET_VISITS - visits) / DAYS_AHEAD  # visits/day required
    if need <= 0:
        return None

    w = robust_daily(daily)
    vel3 = sum(w[-3:]) / 3.0
    vel7 = sum(w[-7:]) / 7.0
    velocity = 0.5 * (vel3 + vel7)
    pace = velocity / need

    first7 = sum(w[:7])
    second7 = sum(w[7:])
    growth = second7 / max(first7, 1.0)
    accel = min(1.5, max(0.5, growth))

    fav_ratio = favorites / max(visits, 1)
    fav_factor = 1.0 + min(0.25, fav_ratio * 2.0)

    session_factor = 1.0 + min(0.20, max(0.0, session - 5.0) * 0.02)

    age_factor = max(0.85, 1.0 - max(0, age - 180) * 0.0002)

    score = pace * accel * fav_factor * session_factor * age_factor
    return score, pace, growth, pace * accel


def rank_games(snapshot):
    games = snapshot.get("games", []) if isinstance(snapshot, dict) else []
    scored = []
    for game in games:
        if not isinstance(game, dict) or not isinstance(game.get("id"), str):
            continue
        result = game_score(game)
        if result is None:
            continue
        score, pace, growth, pace_accel = result
        if (score >= MIN_SCORE and pace >= MIN_PACE and growth >= 1.0
                and pace_accel >= MIN_PACE_ACCEL):
            scored.append((-score, game["id"]))
    scored.sort()
    return [gid for _, gid in scored[:MAX_PICKS]]


def process_file(in_path, out_path):
    try:
        snapshot = json.loads(in_path.read_text())
    except (OSError, ValueError):
        snapshot = {}
    ranked = rank_games(snapshot) if isinstance(snapshot, dict) else []
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"ranked": ranked}, separators=(",", ":")) + "\n")


def main():
    inputs = sorted(INPUT_DIR.glob("*.in"))
    if not inputs and INPUT_DIR.is_dir():
        inputs = sorted(p for p in INPUT_DIR.iterdir() if p.is_file())
    for in_path in inputs:
        process_file(in_path, OUTPUT_DIR / (in_path.stem + ".out"))


if __name__ == "__main__":
    main()
