"""Check the logs of one delay_task run (reads _events.csv, _responses.csv, _triggers.csv).

Usage:  python check_logs.py                       # newest run in data/
        python check_logs.py data/sub-01_run-1     # newest run whose file names start with this
        python check_logs.py data/sub-01_run-1_seed-123_2026-12-21_14h32m05   # one given run
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))

# --- find the run -------------------------------------------------------------
start = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data", "")
if start.endswith("_events.csv"):
    start = start[:-len("_events.csv")]
if os.path.exists(start + "_events.csv"):                # full name of one run
    matches = [start + "_events.csv"]
elif start.endswith(os.sep) or start.endswith("/"):      # a folder: any run in it
    matches = glob.glob(start + "*_events.csv")
else:                                                    # "sub-01_run-1" must not match "run-10"
    matches = glob.glob(start + "_*_events.csv")
if not matches:
    sys.exit(f"No log found starting with '{start}'")
prefix = max(matches, key=os.path.getmtime)[:-len("_events.csv")]   # newest matching run
print("Run:", os.path.basename(prefix))
if len(matches) > 1:
    print(f"({len(matches)} runs match; showing the newest. Give the full name to choose another one.)")


def load(name):
    f = f"{prefix}_{name}.csv"
    return pd.read_csv(f) if os.path.exists(f) else pd.DataFrame()


ev, tg, rs = load("events"), load("triggers"), load("responses")
if "duration_s" not in ev:
    sys.exit("This log was written by an older version of delay_task.py; it cannot be read by this check.")

# --- stimulus timing ----------------------------------------------------------
shown = ev.dropna(subset=["onset_s"])
err = (shown.onset_s - shown.planned_onset_s) * 1000
dur = shown.duration_s.dropna() * 1000
print(f"\nStimuli shown: {len(shown)} / {len(ev)}")
jumps = int((np.abs(np.diff(err.values)) > 4).sum())   # a dropped frame shifts all later onsets by 1 frame
print(f"Actual - planned onset (ms): first {err.iloc[0]:.2f}  last {err.iloc[-1]:.2f}  "
      f"(min {err.min():.2f}, max {err.max():.2f})")
print(f"  Sudden jumps (dropped frames): {jumps}.  A slow drift is normal: timing counts frames, and the real"
      " refresh rate is never exactly the nominal one. Use onset_s (actual) in the analysis.")
print(f"Stimulus duration (ms): min {dur.min():.2f}  max {dur.max():.2f}   (planned: 50)")

# --- per-trial table ----------------------------------------------------------
first = ev[ev.order == 1].set_index("trial")
second = ev[ev.order == 2].set_index("trial")
tt = pd.DataFrame({
    "type": first.type,
    "catch": first["catch"],
    "first": first.kind.str[0].str.upper() + "->" + second.kind.str[0].str.upper(),
    "delta_ms": first.delta_ms,                                     # FC: t_face - t_checker
    "onset1_s": first.onset_s,
    "onset2_s": second.onset_s,
})
tt["lag_ms"] = (tt.onset2_s - tt.onset1_s) * 1000                   # measured stimulus 1 -> stimulus 2
tt["lag_err_ms"] = tt.lag_ms - tt.delta_ms.abs()
tt["D_planned_s"] = first.planned_onset_s.shift(-1) - first.planned_onset_s
tt["D_s"] = tt.onset1_s.shift(-1) - tt.onset1_s                     # to the next trial's 1st stimulus
tt["D_err_ms"] = (tt.D_s - tt.D_planned_s) * 1000
tt["presses"] = first.n_presses
tt["outcome"] = first.outcome
tt = tt.dropna(subset=["onset1_s"])
with pd.option_context("display.max_rows", None, "display.width", 200):
    print("\nPer trial (lag = stim2 - stim1; D = this trial's 1st stim -> next trial's 1st stim):")
    print(tt.round({"onset1_s": 3, "onset2_s": 3, "lag_ms": 1, "lag_err_ms": 2,
                    "D_planned_s": 3, "D_s": 3, "D_err_ms": 2}).to_string())
D = tt.D_s.dropna()
print(f"\nD measured: min {D.min():.3f}  mean {D.mean():.3f}  max {D.max():.3f} s;  "
      f"outside [3.8, 5.3] s: {((D < 3.79) | (D > 5.31)).sum()} / {len(D)}")
print(f"Max |error|: lag {tt.lag_err_ms.abs().max():.2f} ms, D {tt.D_err_ms.abs().max():.2f} ms")

# --- triggers -----------------------------------------------------------------
if len(tg) > 1:
    tr = np.diff(tg.time_s)
    print(f"\nTriggers: {len(tg)}  TR median {np.median(tr):.3f} s  min {tr.min():.3f}  max {tr.max():.3f}")
else:
    print(f"\nTriggers: {len(tg)}")

# --- responses ----------------------------------------------------------------
out = tt.outcome.value_counts()
print(f"\nCatch trials: {out.get('hit', 0)} hit(s), {out.get('miss', 0)} miss(es)   "
      f"False alarms: {out.get('false_alarm', 0)} trial(s)")
if len(rs):
    with pd.option_context("display.width", 200):
        print("Presses:")
        print(rs.to_string(index=False))

# --- dropped frames by trial --------------------------------------------------
# A dropped frame delays every later stimulus by one frame: it shows as a jump in
# (actual - planned onset) between two consecutive stimuli. If the stimulus before the jump
# lasted longer than planned, the frame was dropped while that stimulus was on screen.
hz = 60 if np.allclose(ev.planned_onset_s * 60, np.round(ev.planned_onset_s * 60), atol=1e-3) else 120
frame_ms = 1000 / hz
planned_dur = round(50 / frame_ms) * frame_ms
s, e = shown.reset_index(drop=True), err.reset_index(drop=True)
found = {}
for i in range(1, len(s)):
    jump = e[i] - e[i - 1]
    if jump > frame_ms / 2:
        a, b = s.loc[i - 1], s.loc[i]
        if a.duration_s * 1000 > planned_dur + frame_ms / 2:
            where = f"during stimulus {a.order} ({a.kind}): it lasted {a.duration_s * 1000:.0f} ms"
        elif a.trial == b.trial:
            where = "between stimulus 1 and 2 (fixation only)"
        else:
            where = "after stimulus 2, before the next trial (fixation only)"
        n, w = found.get(int(a.trial), (0, []))
        found[int(a.trial)] = (n + int(round(jump / frame_ms)), w + [where])
if "dropped_frames" in ev:                     # counted from every frame by delay_task.py
    per_trial = first.dropped_frames[first.dropped_frames > 0]
    found = {int(t): (int(n), found.get(int(t), (0, ["after the last stimulus (fixation only)"]))[1])
             for t, n in per_trial.items()}
print(f"\nDropped frames by trial ({hz} Hz, 1 frame = {frame_ms:.1f} ms):")
for t, (n, where) in sorted(found.items()):
    print(f"  trial {t}: {n} frame(s) ({n * frame_ms:.1f} ms), {'; '.join(where)}")
if not found:
    print("  none")
