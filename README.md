# Undervisited Radar

[![make.fun bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Mishter-J/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Mishter-J/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Ranks the Roblox games under 25,000 visits most likely to pass 100,000 visits
within 30 days of a snapshot.

## How it works

For each eligible game the program fits a robust log-linear trend to its daily
visits, rejects one-day spikes that are already fading, shrinks short launch
histories toward a quality prior built from favorites share and session
length, and projects the next 30 days with decaying growth. Games are ranked
by projected visits against the visits they still need; a platform-drift
estimate from established games adjusts the bar, so quiet weeks produce short
lists and empty weeks produce none.

## Run

`main.py` (Python 3.13, standard library only) reads each `/input/<id>.in`
snapshot and writes the ranked shortlist to `/output/<id>.out`.
