"""Summarise the logs of one delay_task run.

Usage:  python check_logs.py                 # newest run in data/
        python check_logs.py data/sub-test_run-1_seed-123   # a given run (prefix, without _events.csv)
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RESP_WINDOW_S = (0.15, 2.5)       # a press this long after the 2nd stimulus of a catch trial counts as a hit

if len(sys.argv) > 1:
    prefix = sys.argv[1]
else:
    prefix = max(glob.glob(os.path.join(HERE, "data", "*_events.csv")), key=os.path.getmtime)[:-len("_events.csv")]
print("Run:", os.path.basename(prefix))


def load(name):
    f = f"{prefix}_{name}.csv"
    return pd.read_csv(f) if os.path.exists(f) else pd.DataFrame()


ev, fr, tg, rs = load("events"), load("frames"), load("triggers"), load("responses")

# --- frames ---
iv = fr.interval_ms.dropna()
frame_ms = iv.median()
print(f"\nFrames: {len(fr)}  median interval {frame_ms:.3f} ms (= {1000 / frame_ms:.2f} Hz)  "
      f"min {iv.min():.2f}  max {iv.max():.2f} ms")
print(f"Dropped frames (interval > 1.5 frame): {(iv > 1.5 * frame_ms).sum()}")

# --- stimulus timing ---
shown = ev.dropna(subset=["onset_s"])
err = (shown.onset_s - shown.planned_onset_s) * 1000
print(f"\nStimuli shown: {len(shown)} / {len(ev)}")
print(f"Onset - planned (ms): min {err.min():.2f}  median {err.median():.2f}  max {err.max():.2f}")
p = shown.pivot(index="trial", columns="order", values="onset_s").dropna()
meta = shown[shown.order == 1].set_index("trial").loc[p.index]
lag_err = (p[2] - p[1]) * 1000 - meta.delta_ms.abs()
print(f"Within-trial lag - nominal |delta| (ms): max |error| {lag_err.abs().max():.2f}")
dur = fr[fr.shown.notna()].groupby("trial").size() / 2          # frames per stimulus
print(f"Frames per stimulus: {sorted(dur.unique().tolist())}")

# --- per-trial timing table ---
frame_s = (ev.planned_onset_s / ev.frame).dropna().median()        # nominal frame duration used by the run
trials = load("trials").set_index("trial")
first = shown[shown.order == 1].set_index("trial")
second = shown[shown.order == 2].set_index("trial")
tt = pd.DataFrame({
    "type": trials.type,
    "catch": trials["catch"],
    "first": first.kind.reindex(trials.index).str[0].str.upper() + "->" + second.kind.reindex(trials.index).str[0].str.upper(),
    "delta_ms": trials.delta_ms,                                    # FC: t_face - t_checker
    "onset1_s": first.onset_s.reindex(trials.index),
    "onset2_s": second.onset_s.reindex(trials.index),
})
tt["lag_ms"] = (tt.onset2_s - tt.onset1_s) * 1000                   # measured stimulus 1 -> stimulus 2
tt["lag_err_ms"] = tt.lag_ms - tt.delta_ms.abs()
tt["D_planned_s"] = trials.slot_frames * frame_s
tt["D_s"] = tt.onset1_s.shift(-1) - tt.onset1_s                     # measured: to the next trial's 1st stimulus
tt["D_err_ms"] = (tt.D_s - tt.D_planned_s) * 1000
tt = tt.dropna(subset=["onset1_s"])
tt.to_csv(f"{prefix}_trial_timing.csv", float_format="%.4f")
with pd.option_context("display.max_rows", None, "display.width", 200):
    print("\nPer-trial timing (lag = stim2 - stim1; D = this trial's 1st stim -> next trial's 1st stim):")
    print(tt.round({"onset1_s": 3, "onset2_s": 3, "lag_ms": 1, "lag_err_ms": 2,
                    "D_planned_s": 3, "D_s": 3, "D_err_ms": 2}).to_string())
lo, hi = 3.8 - frame_s / 2, 5.3 + frame_s / 2                       # D is rounded to the nearest frame
D = tt.D_s.dropna()
print(f"\nD measured: min {D.min():.3f}  mean {D.mean():.3f}  max {D.max():.3f} s;  "
      f"outside [3.8, 5.3] s: {((D < lo) | (D > hi)).sum()} / {len(D)}")
print(f"D error vs planned: max |error| {tt.D_err_ms.abs().max():.2f} ms")
print(f"Lag error vs |delta|: max |error| {tt.lag_err_ms.abs().max():.2f} ms")
print("Trials per condition:", tt.groupby(["type", "delta_ms"]).size().to_dict())
print(f"Table saved to {os.path.basename(prefix)}_trial_timing.csv")

# --- triggers ---
if len(tg) > 1:
    tr = np.diff(tg.time_s)
    print(f"\nTriggers: {len(tg)}  TR median {np.median(tr):.3f} s  min {tr.min():.3f}  max {tr.max():.3f}")
else:
    print(f"\nTriggers: {len(tg)}")

# --- catch trials / responses ---
catch = shown[(shown.catch) & (shown.order == 2)]
rt = rs.time_s.values if len(rs) else np.array([])
used = np.zeros(len(rt), bool)
print(f"\nCatch trials: {len(catch)}")
for _, c in catch.iterrows():
    d = rt - c.onset_s
    ok = np.where((d >= RESP_WINDOW_S[0]) & (d <= RESP_WINDOW_S[1]))[0]
    used[ok] = True
    res = f"HIT  RT {d[ok[0]]:.3f} s" if len(ok) else "MISS"
    print(f"  trial {c.trial:3d} {c.type} ({c.stim}) at {c.onset_s:7.2f} s -> {res}")
print(f"Presses: {len(rt)}, false alarms (outside any catch window): {(~used).sum()}")
