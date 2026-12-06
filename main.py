"""Undervisited Radar: rank games under 25k visits by breakout likelihood.

Reads each /input/<id>.in snapshot and writes /output/<id>.out with
{"ranked": [game ids]}, likeliest breakout first, at most 10 picks.
"""
import json
import math
import statistics
import sys
from pathlib import Path

OFF = 10.0          # log offset damping small daily counts
SFMAX = 0.03        # baseline slope below which a late jump is a spike
JLMIN = 1.0         # one-day log jump that marks a spike
FADE = 0.6          # last day below this share of the peak means fading
JUMP = 4.0          # peak multiple of baseline that marks a spike
RESID = 1.1         # log residual above which a late day is dropped
BLEND = 0.3         # weight of the last-7-days slope
WF, WS = 0.7, 0.5   # quality weights: favorites share, session length
PB, PQ, PD = 0.05, 0.06, 0.3   # launch prior slope: base, quality, drift
K = 80.0            # slope shrinkage strength toward the prior
KNEG = 0.25         # shrinkage share kept when the slope is negative
PU = 0.5            # uncertainty penalty for short histories
LEVGEO = 0.85       # floor from the geometric mean of the last 3 days
CAP = 0.22          # fastest sustained daily log growth
RHO, RQ, RD = 0.97, 0.01, 0.1  # growth decay: base, quality, drift
TH, KD = -0.3, 1.0  # pick threshold and its drift adjustment
FILL_DRIFT = 0.10   # drift above which the list is filled to 10


def med(xs):
    return statistics.median(xs) if xs else 0.0


def ols(act):
    n = len(act)
    if n == 1:
        return 0.0, float(act[0])
    ys = [math.log(v + OFF) for v in act]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    den = sum((i - mx) ** 2 for i in range(n))
    s = sum((i - mx) * (y - my) for i, y in enumerate(ys)) / den if den else 0.0
    return s, max(math.exp(my - s * mx + s * (n - 1)) - OFF, 0.0)


def robust_fit(act):
    """Slope and end level, with one-day spikes neutralized."""
    n = len(act)
    s, lev = ols(act)
    if n >= 10:
        sf, _ = ols(act[:-4])
        jl = max(math.log(act[i] + OFF) - math.log(act[i - 1] + OFF)
                 for i in range(n - 3, n))
        if sf < SFMAX and jl > JLMIN:
            return max(-0.03, min(0.03, sf)), med(act[:-4]), True
    if n >= 8:
        base = med(act[:7])
        peak = max(act[-5:])
        if peak > JUMP * max(base, 1) and act[-1] < FADE * peak:
            s0, _ = ols(act[:7])
            return max(-0.03, min(0.03, s0)), base, True
        ys = [math.log(v + OFF) for v in act]
        mx = (n - 1) / 2.0
        my = sum(ys) / n
        den = sum((i - mx) ** 2 for i in range(n))
        sl = sum((i - mx) * (y - my) for i, y in enumerate(ys)) / den
        ic = my - sl * mx
        keep = [i for i in range(n)
                if not (i >= n - 6 and ys[i] - (ic + sl * i) > RESID)]
        if 6 <= len(keep) < n:
            s2, l2 = ols([act[i] for i in keep])
            return s2, l2, False
    return s, lev, False


def drift_of(games):
    rs = [math.log((sum(g["daily_visits"][7:]) + 20) /
                   (sum(g["daily_visits"][:7]) + 20))
          for g in games
          if g.get("visits", 0) >= 25000 and len(g.get("daily_visits", [])) == 14]
    return med(rs) if len(rs) >= 20 else 0.0


def score_game(g, drift):
    d = list(g.get("daily_visits", []))
    n = len(d)
    dsr = g.get("days_since_release", n)
    act = d[max(0, n - dsr):] if dsr < n else d
    if not act:
        act = [0]
    a = len(act)
    s, lev, guarded = robust_fit(act)
    if not guarded and a >= 7:
        s7, _ = ols(act[-7:])
        s = (1 - BLEND) * s + BLEND * s7
    visits = g.get("visits", 0)
    fav_adj = (g.get("favorites", 0) + 25.0) / (visits + 500.0)
    q = WF * math.log(fav_adj / 0.05) + WS * math.log(
        max(g.get("avg_session_min", 0.0), 0.5) / 12.0)
    q = max(-2.0, min(2.0, q))
    prior = PB + PQ * q + PD * drift
    if a > 5:
        prior *= 0.3
    sxx = a * (a * a - 1) / 12.0
    keff = K if s >= 0 else K * KNEG
    s = (sxx * s + keff * prior) / (sxx + keff)
    if a <= 5:
        lev = (math.exp(sum(math.log(v + OFF) for v in act) / a) - OFF
               if a > 1 else float(act[0]))
    elif not guarded:
        geo = math.exp(sum(math.log(v + OFF) for v in act[-3:]) /
                       len(act[-3:])) - OFF
        lev = max(lev, LEVGEO * geo)
    s = max(-0.06, min(CAP, s))
    rho = max(0.86, min(0.995, RHO + RQ * q + RD * drift))
    total = 0.0
    cum = 0.0
    step = s
    for _ in range(30):
        cum += step
        total += max(lev, 0.0) * math.exp(cum)
        step *= rho
    return math.log((total + 1.0) / (100000 - visits)) - PU * keff / (sxx + keff), lev


def ranked_ids(snapshot):
    games = snapshot.get("games", [])
    drift = drift_of(games)
    cand = []
    for g in games:
        if g.get("visits", 25000) >= 25000:
            continue
        sc, lev = score_game(g, drift)
        cand.append((sc, lev, str(g.get("id", ""))))
    cand.sort(key=lambda t: (-t[0], -t[1], t[2]))
    th = TH - KD * drift
    picks = [c[2] for c in cand if c[0] > th][:10]
    if drift > FILL_DRIFT:
        picks = [c[2] for c in cand[:10]]
    return picks


def run_one(in_path, out_path):
    try:
        snapshot = json.loads(in_path.read_text(encoding="utf-8-sig"))
        picks = ranked_ids(snapshot)
    except Exception:
        picks = []
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"ranked": picks}, separators=(",", ":"))
                        + "\n", encoding="utf-8")


def main(argv):
    if len(argv) >= 3:
        run_one(Path(argv[1]), Path(argv[2]))
        return
    in_dir = Path("/input") if Path("/input").is_dir() else Path("input")
    out_dir = Path("/output") if Path("/output").is_dir() else Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    for in_path in sorted(in_dir.glob("*.in")):
        run_one(in_path, out_dir / (in_path.stem + ".out"))


if __name__ == "__main__":
    main(sys.argv)
