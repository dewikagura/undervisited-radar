[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/dewikagura/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/dewikagura/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar

An offline program that reads one JSON snapshot of Roblox game records and
writes a ranked shortlist of the games most likely to pass 100,000 total
visits within the following 30 days.

Built for make.fun's [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
bounty ($500, 15 paid places).

## How it ranks

A game can only break out if its sustained daily-visit velocity can carry it
from its current total to 100,000 visits inside 30 days, so the score is
built around that pace — not raw size:

- **Required pace.** Each eligible game (under 25,000 visits) needs
  `(100,000 − visits) / 30` visits a day. Its robust recent velocity —
  the mean of the last 3 and last 7 days of the 14-day window — is divided
  by that need to give a pace ratio.
- **Spike rejection.** Daily visits are winsorized at 3× the window median
  before any velocity is measured, so a single huge day cannot carry a
  game.
- **Growth.** The second half of the 14-day window is compared with the
  first half; a shrinking game is never picked, a growing one is boosted
  (capped at 1.5×).
- **Engagement.** Favorites-to-visits ratio, average session length and age
  since release adjust the score by small bounded factors — they can tune a
  pick, but they can never lift a flat game that runs below the pace it
  needs (the velocity part alone must clear 1.0).
- **Conservative shortlist.** Only games clearing the bar are picked, at
  most 10, strongest first. Quiet weeks and no-breakout weeks answer with
  an empty list — a wrong pick costs twice, so weak picks stay out.

No names, creators, ids or dates are used: the ranking is purely behavioral.

## Contract

- Entrypoint: `main.py` (Python 3.13, standard library only, no network).
- File IO, not stdio: reads `/input/<id>.in`, writes `/output/<id>.out`
  as `{"ranked": ["g123", ...]}`. Stdin is closed and stdout is unused.
- At most 10 ids, each once, each an eligible game (`visits < 25,000`).
- Deterministic: no randomness, ties break by game id. Runs in ~0.05 s
  per snapshot.

## Mock-judge results (synthetic snapshots, known outcomes)

| Week | Picks | True breakouts found | nDCG-style score |
| --- | --- | --- | --- |
| Quiet | 0 (empty list) | — | 1.000 |
| Viral | 5 | 5 / 5 | 1.000 |
| No-breakout | 0 (empty list) | — | 1.000 |

Also verified: eligibility filter (games at/above 25,000 visits never
picked), ≤ 10 ids, byte-identical output over two runs, empty stdout.

## License

MIT — see [LICENSE](LICENSE).
