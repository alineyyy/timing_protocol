# delay_task

Face / checkerboard delay task (Florent Meyniel's design) for testing the temporal resolution of 4D SPARKLING fMRI. Written in PsychoPy. All timing is frame-locked (120 Hz display by default).

This is a preliminary version for the first test at ISEULT. Current status, decisions and open questions: see [SUMMARY_en.md](SUMMARY_en.md).

## Design in short

One run = 96 trials in random order, each lasting D ~ U(3.8, 5.3) s (from the first stimulus of a trial to the first stimulus of the next):

| Trials | Count | Delay between the two stimuli |
|---|---|---|
| Face / Checkerboard (F/C) | 72 | Δ = t_face − t_checker ∈ {−800, −300, −100, +100, +300, +800} ms, 12 each |
| Face / Face (F/F) | 12 | 100 / 300 / 800 ms, 4 each |
| Checkerboard / Checkerboard (C/C) | 12 | 100 / 300 / 800 ms, 4 each |

- Each stimulus is shown for 50 ms (6 frames at 120 Hz). A white fixation cross is always on screen.
- Every trial uses a new face (84 faces per run). Checkerboards are horizontal rectangles (12° × 3°) in 4 variants (2 check sizes × 2 contrast phases).
- **Catch trials**: all F/F and C/C trials are catch trials: the same stimulus is shown twice (the same face, or the identical checkerboard) and the participant presses a button. No response in F/C trials. Presses only serve to keep attention.
- The run starts at the first scanner trigger and lasts about 430–440 s.

## Installation

```bash
python3 -m venv ~/venvs/psychopy
~/venvs/psychopy/bin/pip install psychopy
source ~/venvs/psychopy/bin/activate
```

Tested with PsychoPy 2026.2.5 and Python 3.10 on Linux.

### Face images (not included in this repository)

The face images are the adult faces of the fLoc stimulus set (Stigliani, Weiner & Grill-Spector, 2015, *J Neurosci*), from https://github.com/VPNL/fLoc. They are not redistributed here. To download them into `stimuli/faces/`, run from this folder:

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/VPNL/fLoc.git /tmp/fLoc
git -C /tmp/fLoc sparse-checkout set stimuli/adult
mkdir -p stimuli/faces && cp /tmp/fLoc/stimuli/adult/*.jpg stimuli/faces/
```

This gives 144 grayscale 1024×1024 images; one run needs 84. Any folder of `.png` / `.jpg` images works (set `FACE_DIR`).

## Usage

```bash
python delay_task.py --preview         # show every checkerboard variant and 5 faces (no trigger)
python delay_task.py                   # real run at 120 Hz: waits for the scanner trigger
python delay_task.py --hz 60           # same, on a 60 Hz screen (for testing on a laptop)
python check_logs.py                   # check the logs of the latest run
python key_test.py                     # print the key names sent by the response box / trigger
```

### During a run

1. A dialog asks for `subject`, `run` and `seed` (leave `seed` empty: it is then derived from subject + run, so the same subject/run always gives the same sequence).
2. The screen shows the fixation cross and waits for the first trigger (`t`). The first trigger defines t = 0.
3. Later triggers and button presses are logged and printed in the terminal.
4. `Esc` aborts the run; the logs are still saved.

To test without a scanner, press `t` on the keyboard to start (and every few seconds to simulate TRs), and press `1` when the same stimulus appears twice.

## Parameters to set before scanning

At the top of `delay_task.py`:

| Parameter | Meaning | Current value |
|---|---|---|
| `REFRESH_HZ` | Display refresh rate (can be overridden with `--hz`) | 120 |
| `SCREEN_RES` | Screen resolution (pixels) | (1920, 1080) — to check |
| `SCREEN_WIDTH_CM` | Physical width of the displayed image (cm) | 60 — to check |
| `VIEW_DIST_CM` | Eye-to-screen distance, via the mirror (cm) | 100 — to check |
| `TRIGGER_KEY` | Key sent by the scanner trigger | `t` |
| `RESPONSE_KEYS` | Keys sent by the response box (check with `key_test.py`) | `1`–`4` — to check |
| `FACE_SIZE_DEG` | Size of the whole face image (deg) | 4 |
| `CHECKER_LONG_DEG`, `CHECKER_SHORT_DEG` | Checkerboard rectangle (deg) | 12 × 3 |
| `CHECK_SF_OPTIONS` | Check sizes, in cycles/deg (check size = 1 / (2 × sf)) | 0.5, 1.0 (= 1°, 0.5° checks) |
| `PHASE_OPTIONS` | Contrast phases (0.5 = black/white inverted) | 0, 0.5 |
| `N_CATCH_FF`, `N_CATCH_CC` | Number of catch trials per run (= all F/F and C/C trials) | 12, 12 |
| `LEAD_IN_S`, `TAIL_S` | Blank before the first trial / after the last one (s) | 0, 0 |

Stimulus sizes are in degrees of visual angle; they are converted to pixels from `SCREEN_RES`, `SCREEN_WIDTH_CM` and `VIEW_DIST_CM`.

## Output

Each run writes CSV files to `data/`, named `sub-<subject>_run-<run>_seed-<seed>_<name>.csv`:

| File | Content |
|---|---|
| `events` | Every stimulus: trial, type, catch, Δ, order, stimulus, planned frame, planned and actual onset (s) |
| `trials` | The plan of all 96 trials (written even if the run is aborted) |
| `frames` | One row per frame: frame number, flip time, interval, what was on screen |
| `triggers` | Every trigger: number, frame, time |
| `responses` | Every button press: key, frame, time |
| `trial_timing` | Written by `check_logs.py`: measured delay between the two stimuli of each trial and its error, measured trial duration D |

All times are in seconds from the first trigger. Onsets are the times at which the frame was flipped (sent to the screen), not measured with a photodiode. Trigger and press times are precise to one frame.

`check_logs.py` reports dropped frames, onset errors, the per-trial timing table, the TR measured from the triggers, and hits / misses / false alarms for the catch trials.

## Files

| File | Role |
|---|---|
| `delay_task.py` | Stimulus script |
| `check_logs.py` | Log checks after a run |
| `key_test.py` | Shows the key names received by PsychoPy |
| `SUMMARY_en.md` | Status, decisions and open questions |
| `stimuli/faces/` | Face images (to download, see above) |
| `data/` | Logs (created automatically, not tracked) |
