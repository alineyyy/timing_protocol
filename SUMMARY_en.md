# delay_task: status summary

Updated: 2026-12-14
Purpose: face / checkerboard delay task (Florent Meyniel's design) to test the temporal resolution of 4D SPARKLING. Chaithya and Zaineb plan to test EPI + SPARKLING on ISEULT on **2026-12-21**; this script is a preliminary version for that session. The official version is being written by Rose and reviewed by Florent (expected in January); this version must stay consistent with hers.

---

## 1. Files

| File | Role |
|---|---|
| `delay_task.py` | Stimulus script (PsychoPy) |
| `stimuli/faces/` | Face images: currently fLoc adult faces, 144 grayscale 1024×1024 jpg (from GitHub VPNL/fLoc) |
| `check_logs.py` | Checks the logs after a run: frames, stimulus timing, per-trial timing table, triggers, catch trials |
| `key_test.py` | Prints the key names sent by the response box / scanner trigger on the stimulus PC |
| `data/` | Logs of each run (created automatically) |

Copy the whole `delay_task/` folder to the stimulus PC, including `stimuli/`.

---

## 2. Design

### Trials (one run)
- 96 trials in fully random order:
  - 72 F/C trials: Δ = t_face − t_checker ∈ {−800, −300, −100, +100, +300, +800} ms, 12 each (negative = face first).
  - 12 F/F and 12 C/C trials: the delay between the two stimuli is balanced over {100, 300, 800} ms (4 each).
- Each trial lasts D ~ U(3.8, 5.3) s, from the first stimulus of the trial to the first stimulus of the next one; the second stimulus appears at +|Δ|.
- Stimulus duration 50 ms; one run lasts about 430–440 s (depends on the seed).
- Each trial uses a new face; one run uses 94 faces, none repeated.

### Catch trials
- **Any trial in which the same stimulus is shown twice is a catch trial, and the participant must press a button.** No response in any other trial (F/C trials never require a response).
  - C/C: the identical checkerboard (same check size and same phase) shown twice.
  - F/F: see open question 1 (whether the catch is the same face shown twice).
- Button presses only serve to keep attention; they are not used in the Δ analysis.
- Currently 2 F/F + 2 C/C catch trials per run.

### Stimuli
- **Checkerboards: horizontal only** (12° × 3° rectangle). Phase variation is kept: two contrast phases (normal / black-white inverted). Check size: currently two sizes (1° and 0.5°), see open question 2.
- Faces: preloaded, `FACE_SIZE_DEG = 4°` (size of the whole image; the face itself is about half of it).
- White fixation cross always drawn on top.

### Timing
- All timing is in screen frames: at 120 Hz, 50 ms = 6 frames; 100 / 300 / 800 ms = 12 / 36 / 96 frames.
- The refresh rate is measured at start-up; a warning is printed if it does not match the setting.
- The run starts at the first scanner trigger (`t`), t = 0; all later triggers are logged.
- For testing: `--hz 60` runs on a 60 Hz laptop without editing the file; `--preview` shows every checkerboard variant and 5 faces.

### Logs (CSV files in `data/`)
- `events`: planned and actual onset of every stimulus.
- `trials`: the plan of all 96 trials (written even if the run is aborted with Esc).
- `frames`: one row per frame: frame number, flip time, frame interval, what was on screen.
- `triggers` / `responses`: frame number and time of every trigger / key press; also printed live in the terminal.
- `trial_timing` (written by `check_logs.py`): measured delay between the two stimuli of each trial, its error relative to Δ, and the measured trial duration D.
- Random seed: can be entered in the dialog; if left empty it is derived deterministically from subject + run number, so runs are reproducible.

### Checkerboard variants and C/C trials
- 4 horizontal variants (2 check sizes × 2 phases), logged as `horizontal_0` … `horizontal_3`:

  | Variant | Check size | Phase |
  |---|---|---|
  | 0 | 1° | normal |
  | 1 | 1° | inverted |
  | 2 | 0.5° | normal |
  | 3 | 0.5° | inverted |

- Each checkerboard presentation uses a randomly drawn variant.
- C/C catch: the same variant shown twice. C/C non-catch: two different variants (they differ in check size and/or phase).
- If only one check size is kept (open question 2), only variants "normal" and "inverted" remain, and a non-catch C/C trial is always one normal + one inverted.

### Tests done
- Run in PsychoPy 2026.2.5 on a 60 Hz screen (windowed, simulated triggers and presses): no dropped frames; measured delay between the two stimuli within 0.5 ms of the design; trial duration D within 0.3 ms of the plan; 3 frames per stimulus (60 Hz).
- First 18 s of a real fullscreen run, aborted with Esc during the 5th trial: 1090 frames, no dropped frames.
- Full design checked at 120 Hz over 200 random seeds (no window): trial counts, condition balance, horizontal checkerboards only, no repeated faces, minimum 12 frames between stimuli, catch rules all correct (identical stimuli if and only if catch).
- Short simulated run with the horizontal-only version (60 Hz, windowed): no dropped frames, delay error < 1 ms.
- **Not done yet**: a complete 7-minute run; a run on the 120 Hz stimulus PC.

---

## 3. Confirmed

| Item | Decision |
|---|---|
| ISEULT display refresh rate | 120 Hz |
| Scanner trigger key | `t` |
| Timing of the first trigger | After the dummy scans |
| Checkerboard orientation | Horizontal only |
| Checkerboard phase | Two phases (normal / inverted) kept |
| Catch trials | Every trial with the same stimulus shown twice; participant presses a button |
| A new face on every trial | Yes, faces must differ across trials |
| Fixation cross colour | White |
| Trigger timestamp precision | Frame-level (≈ 8 ms at 120 Hz) is enough |

---

## 4. To be confirmed

| # | Question | Current setting | Who / where |
|---|---|---|---|
| 1 | **Face image dataset**, and **should the F/F catch trial show the same face twice?** | fLoc adult faces (position and viewpoint vary; faces are not always centred or frontal). Catch = the same face image shown twice | Florent / Rose |
| 2 | **Size of the face images and of the checkerboard** (including check size, and whether to keep two check sizes or use one) | Face image 4° (whole image); checkerboard 12° × 3°; checks 1° and 0.5° | Florent / Rose |
| 3 | **How to verify the actual time on the screen** (not only the logs). The logs give the time at which the frame was sent to the screen, not when the pixels actually changed | Not done yet. Options: a photodiode taped on a screen corner with a small patch flashing with each stimulus, recorded together with the triggers; or a high-speed camera filming the screen | Stimulus room (ISEULT), with Chaithya / Zaineb |
| 4 | **Blank before and after the run** | 0 s before the first trial (the first trigger already comes after the dummy scans); 0 s after the last trial (10–15 s usually recommended to let the BOLD return) | Florent / Rose, and the scan duration with Chaithya / Zaineb |

All design choices should match Rose's version.

---

## 5. Practical checks at ISEULT before the session

| Check | How |
|---|---|
| Key names sent by the response box | Run `python key_test.py` and press each button; set `RESPONSE_KEYS` accordingly |
| A trigger at every TR | With `key_test.py`, let the scanner run a few TRs and check that `t` arrives once per TR |
| Screen resolution, physical screen width, eye-to-screen distance via the mirror | Ask the scanner staff / measure; set `SCREEN_RES`, `SCREEN_WIDTH_CM`, `VIEW_DIST_CM` |
| Stimuli fully visible through the mirror | Run `python delay_task.py --preview` and look from the participant's position |
| Timing at 120 Hz | Without a participant, run a full run (without `--hz`), then `python check_logs.py`: frame interval ≈ 8.33 ms, 0 dropped frames, 6 frames per stimulus |
| Scan long enough | Acquisition time ≥ run length (≈ 430–440 s; the exact value can be computed in advance from subject and run number) + blank at the end |
| PsychoPy on the stimulus PC | Installed and working |

---

## 6. Next steps

1. Run a complete 7-minute run on the laptop (`python delay_task.py --hz 60`) and check it with `python check_logs.py`.
2. Send the questions in section 4 to Florent and Rose.
3. Before the 21st, do the checks in section 5 at ISEULT and a full run without a participant.
