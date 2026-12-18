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

- Each stimulus is shown for 50 ms (6 frames at 120 Hz). A white fixation cross is shown between stimuli only (not on the faces or checkerboards).
- Every trial uses a new face (90 faces per run). Checkerboards are bow-ties: two polar-checkerboard wedges (55° wide, radius 0–6°, their tips meeting at the centre), left and right of the centre, in 4 variants (2 check sizes × 2 contrast phases).
- **Catch = the same stimulus shown twice, not the same category.** Of the 12 F/F trials, 6 show two different faces and 6 are catch trials (the same face twice); likewise for C/C (6 catch trials show the identical checkerboard twice). Currently 6 F/F + 6 C/C catch trials per run (number to confirm).
- The participant presses a button only on catch trials; **any button counts** (one hand is enough). No response in F/C trials.
- **No fixed response window**: a press counts for a trial if it comes after the trial's 2nd stimulus and before the next trial's 1st stimulus. `delay_task.py` scores this itself (columns `n_presses` and `outcome` = hit / miss / false_alarm / correct_rejection in the `events` log; each press is labelled in the `responses` log).
- Presses only serve to keep attention; they are not used in the Δ analysis.
- The run starts at the first scanner trigger and lasts about 430–440 s.

## Installation

```bash
python3 -m venv ~/venvs/psychopy
~/venvs/psychopy/bin/pip install psychopy
source ~/venvs/psychopy/bin/activate
```

Tested with PsychoPy 2026.2.5 and Python 3.10 on Linux.

### Face images (not included in this repository)

The faces are the neutral, closed-mouth (`*_NC`) black-and-white photos of the RADIATE face set (Conley et al., 2018, *Psychiatry Research*), downloaded as "RADIATE BMPS" from https://abcdstudy.org/scientists/abcd-fmri-tasks-and-tools/. They are not redistributed here. Put `RADIATE_BMP.zip` in this folder and run:

```bash
python prepare_faces.py
```

For each of the 109 models, it aligns the face to the average face (shift + scale), applies one oval mask that removes the white wall and scarf, sets the mean luminance to the background gray and the RMS contrast to `CONTRAST` (0.43, the same as the checkerboard), and saves a 276×276 PNG to `stimuli/faces_radiate/`. Check images (average face with the oval, all faces in a grid) go to `stimuli/faces_radiate_check/`. One run needs 90 faces.

## Usage

```bash
python delay_task.py --preview         # show every checkerboard variant and 5 faces (no trigger)
python delay_task.py                   # real run at 120 Hz: waits for the scanner trigger
python delay_task.py --hz 60           # same, on a 60 Hz screen (for testing on a laptop)
python delay_task.py --screen 1        # show the task on screen 1 (if several screens are connected)
python check_logs.py                   # check the logs of the latest run
python check_logs.py data/sub-01_run-1 # latest run of subject 01, run 1
python key_test.py                     # print the key names sent by the response box / trigger
```

### Check the stimulus computer first (Ubuntu)

1. **Session type**: run `echo $XDG_SESSION_TYPE`. It should print `x11`. If it prints `wayland`, log out, choose "Ubuntu on Xorg" on the login screen (gear icon) and log in again. Under Wayland the script runs, but frames may be dropped and the logged onset times may not match what is really on the screen.
2. **Resolution and refresh rate**: run `xrandr`. Each connected screen is listed, and the mode in use is marked with `*`, for example `1920x1080  120.00*+`.
   - The resolution must match `SCREEN_RES`.
   - The refresh rate must be 120 Hz (`REFRESH_HZ`). If the screen supports it but is not using it: `xrandr --output <name> --mode 1920x1080 --rate 120`, where `<name>` is the output name shown by `xrandr` (e.g. `DP-1`).
3. **Several screens**: at the start, `delay_task.py` prints the connected screens and their numbers. If the task appears on the wrong one, use `--screen <number>` or change `SCREEN_INDEX`. These numbers can differ from the order shown by `xrandr`.
4. **Sizes**: set `SCREEN_WIDTH_CM` and `VIEW_DIST_CM` to the real values, then look at the stimuli with `python delay_task.py --preview`.
5. **Warnings**: the terminal must not show `WARNING: expected 120 Hz` (wrong refresh rate) or `WARNING: SCREEN_RES is ...` (wrong resolution).

### During a run

1. A dialog asks for `subject`, `run` and `seed` (leave `seed` empty: it is then derived from subject + run, so the same subject/run always gives the same sequence).
2. The screen shows the fixation cross and waits for the first trigger (`t`). The first trigger defines t = 0.
3. Later triggers and button presses are logged and printed in the terminal.
4. `Esc` aborts the run; the logs are still saved.
5. To avoid random stalls (dropped frames), Python garbage collection is turned off during the run and the process asks for real-time priority (`core.rush`). The terminal prints `High priority: on`, or `refused` if the Linux user lacks the permission (the run still works, at normal priority). Other things that cause dropped frames: a Wayland session on Ubuntu (see above), a laptop on battery or power-saving mode, other programs running, vsync disabled in the graphics driver.

To test without a scanner, press `t` on the keyboard to start (and every few seconds to simulate TRs), and press any key (other than `t` / `Esc`) when the same stimulus appears twice.

## Parameters to set before scanning

At the top of `delay_task.py`:

| Parameter | Meaning | Current value |
|---|---|---|
| `REFRESH_HZ` | Display refresh rate (can be overridden with `--hz`) | 120 |
| `SCREEN_INDEX` | Which screen shows the task, if several are connected (can be overridden with `--screen`) | 0 |
| `SCREEN_RES` | Screen resolution (pixels) | (1920, 1080) — to check |
| `SCREEN_WIDTH_CM` | Physical width of the displayed image (cm) | 60 — to check |
| `VIEW_DIST_CM` | Eye-to-screen distance, via the mirror (cm) | 100 — to check |
| `TRIGGER_KEY` | Key sent by the scanner trigger | `t` |
| `RESPONSE_KEYS` | Keys counted as responses. `None` = any key other than the trigger and `Esc` (any button of the response box) | `None` |
| `FACE_SIZE_DEG` | Size of the whole face image (deg); the oval face fills almost all of it | 8 — to confirm |
| `CHECKER_CONTRAST` | RMS contrast of the checkerboard; must equal `CONTRAST` in `prepare_faces.py` (face contrast) | 0.43 |
| `BOWTIE_INNER_DEG`, `BOWTIE_OUTER_DEG` | Inner and outer radius of the two wedges (deg) | 0, 6 — to confirm |
| `WEDGE_ANGLE_DEG` | Angular width of each wedge, centred on the horizontal meridian (deg) | 55 — to confirm |
| `FREQ_OPTIONS` | Check sizes: (ring width in deg, number of checks across the wedge angle) | (1°, 6), (0.5°, 12) |
| `PHASE_OPTIONS` | Contrast phases (0.5 = black/white inverted) | 0, 0.5 |
| `N_CATCH_FF`, `N_CATCH_CC` | Number of catch trials per run (the other F/F and C/C trials show two different stimuli) | 6, 6 — to confirm |
| `LEAD_IN_S`, `TAIL_S` | Blank before the first trial / after the last one (s) | 0, 0 |

Stimulus sizes are in degrees of visual angle; they are converted to pixels from `SCREEN_RES`, `SCREEN_WIDTH_CM` and `VIEW_DIST_CM`.

## Output

Each run writes CSV files to `data/`, named `sub-<subject>_run-<run>_seed-<seed>_<date>_<time>_<name>.csv` (e.g. `sub-01_run-1_seed-123456_2026-12-21_14h32m05_events.csv`). The start time is part of the name, so running the same subject / run again never overwrites an earlier log:

| File | Content |
|---|---|
| `events` | **One row per stimulus** (192 per run; written even if the run is aborted): `trial`, `type` (FC / FF / CC), `catch`, `delta_ms`, `order` (1st / 2nd stimulus of the trial), `kind` (face / checker), `stim` (face file or checkerboard variant), `planned_onset_s`, `onset_s` (actual, from the screen flip), `offset_s`, `duration_s`, and the trial's response result: `n_presses`, `outcome` (hit / miss for catch trials, false_alarm / correct_rejection for the others, not_shown if the run was aborted before), and `dropped_frames`: frames lost during the trial (from its 1st stimulus to the next trial's 1st stimulus; 0 normally). This is the file for the GLM. |
| `responses` | **One row per button press**: `key`, `time_s`, the trial it belongs to (`trial`, `type`, `catch`, `stim1`, `stim2`), `since_2nd_stim_s`, and `outcome`: hit, false_alarm, between_stimuli (pressed between the two stimuli of a trial, not scored) or before_first_trial |
| `triggers` | Every scanner trigger: `n`, `time_s` |

All times are in seconds from the first trigger (T0). Onsets and offsets are the times of the screen flips (`win.flip()`), not measured with a photodiode. Trigger and press times are precise to one frame.

A press belongs to a trial if it comes after the trial's 2nd stimulus and before the next trial's 1st stimulus (no fixed response window).

`check_logs.py` prints: onset errors (actual − planned), stimulus durations, a per-trial table (measured delay between the two stimuli, trial duration D), the TR measured from the triggers, hits / misses / false alarms, the list of presses, and at the end the trials with dropped frames (how many, and whether during a stimulus or during the fixation-only blank). It writes no file. `delay_task.py` also prints this dropped-frame list at the end of each run.

## Files

| File | Role |
|---|---|
| `delay_task.py` | Stimulus script |
| `check_logs.py` | Log checks after a run |
| `key_test.py` | Shows the key names received by PsychoPy |
| `prepare_faces.py` | Builds the face images from `RADIATE_BMP.zip` (see above) |
| `SUMMARY_en.md` | Status, decisions and open questions |
| `stimuli/faces_radiate/` | Face images made by `prepare_faces.py` (not tracked) |
| `stimuli/faces_radiate_check/` | Check images made by `prepare_faces.py` (not tracked) |
| `data/` | Logs (created automatically, not tracked) |
