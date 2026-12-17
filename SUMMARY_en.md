# delay_task: status summary

Updated: 2026-12-14
Purpose: face / checkerboard delay task (Florent Meyniel's design) to test the temporal resolution of 4D SPARKLING. Chaithya and Zaineb plan to test EPI + SPARKLING on ISEULT on **2026-12-21**; this script is a preliminary version for that session. The official version is being written by Rose and reviewed by Florent (expected in January); this version must stay consistent with hers.

---

## 1. Files

| File | Role |
|---|---|
| `delay_task.py` | Stimulus script (PsychoPy) |
| `prepare_faces.py` | Builds the face images from `RADIATE_BMP.zip` (align, oval mask, match luminance and contrast) |
| `stimuli/faces_radiate/` | Face images: RADIATE neutral closed-mouth faces, 109 grayscale 276×276 png |
| `check_logs.py` | Checks the logs after a run: stimulus timing, per-trial timing table, triggers, catch trials |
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
- Each trial uses a new face; one run uses 90 faces, none repeated.

### Catch trials
- **Catch = the same stimulus shown twice, not the same category.** Of the 12 F/F trials, 6 show two different faces and 6 are catch trials (the same face twice); likewise for C/C (6 catch trials show the identical checkerboard twice). Currently 6 F/F + 6 C/C catch trials per run (number to confirm).
- The participant presses a button only on catch trials; **any button counts** (one hand is enough). No response in F/C trials.
- **No fixed response window**: a press counts for a trial if it comes after the trial's 2nd stimulus and before the next trial's 1st stimulus. `delay_task.py` scores this itself (columns `n_presses` and `outcome` = hit / miss / false_alarm / correct_rejection in the `events` log; each press is labelled in the `responses` log).
- Button presses only serve to keep attention; they are not used in the Δ analysis.

### Stimuli
- **Checkerboards: bow-tie** (two wedges, left and right of fixation, as requested after the Florent meeting). Shape taken from an example image: each wedge is 55° wide, centred on the horizontal meridian, from the centre (the two tips meet) to 6°; checks are polar (rings × sectors); the left wedge mirrors the right one. Phase variation is kept: two contrast phases (normal / black-white inverted). Check size: currently two sizes, see open question 2. Drawn as an image with numpy (PsychoPy's RadialStim needs an extra plugin).
- Faces: RADIATE (Conley et al., 2018), neutral closed mouth, aligned, oval mask, preloaded; `FACE_SIZE_DEG = 8°` (the oval face fills almost the whole image).
- Luminance and contrast: faces and checkerboard have the same mean (the background gray) and the same RMS contrast, 0.43 (`CONTRAST` in `prepare_faces.py` = `CHECKER_CONTRAST` in `delay_task.py`).
- White fixation cross between stimuli only: it is not drawn on the faces or on the checkerboards.

### Timing
- All timing is in screen frames: at 120 Hz, 50 ms = 6 frames; 100 / 300 / 800 ms = 12 / 36 / 96 frames.
- The refresh rate is measured at start-up; a warning is printed if it does not match the setting.
- The run starts at the first scanner trigger (`t`), t = 0; all later triggers are logged.
- For testing: `--hz 60` runs on a 60 Hz laptop without editing the file; `--preview` shows every checkerboard variant and 5 faces.

### Logs (CSV files in `data/`)
Three files per run; the file names contain the start time, so a rerun never overwrites a log.
- `events`: one row per stimulus: planned onset, actual onset and offset (screen flips relative to T0), duration, and the trial's response result (`n_presses`, `outcome`). Written even if the run is aborted with Esc. This is the file for the GLM.
- `responses`: one row per button press, with the trial it belongs to, its stimuli, and hit / false_alarm.
- `triggers`: time of every scanner trigger (one per volume), relative to T0.
- Random seed: can be entered in the dialog; if left empty it is derived deterministically from subject + run number, so runs are reproducible.

### Checkerboard variants and C/C trials
- 4 bow-tie variants (2 check sizes × 2 phases), logged as `bowtie_0` … `bowtie_3`:

  | Variant | Check size (ring width × checks across the 55° wedge) | Phase |
  |---|---|---|
  | 0 | 1° × 6 | normal |
  | 1 | 1° × 6 | inverted |
  | 2 | 0.5° × 12 | normal |
  | 3 | 0.5° × 12 | inverted |

- Each checkerboard presentation uses a randomly drawn variant.
- C/C catch trials: one variant shown twice. Other C/C trials: two different variants.
- If only one check size is kept (open question 2), only the variants "normal" and "inverted" remain.

### Tests done
- Run in PsychoPy 2026.2.5 on a 60 Hz screen (windowed, simulated triggers and presses): no dropped frames; measured delay between the two stimuli within 0.5 ms of the design; trial duration D within 0.3 ms of the plan; 3 frames per stimulus (60 Hz).
- First 18 s of a real fullscreen run, aborted with Esc during the 5th trial: 1090 frames, no dropped frames.
- Full design checked at 120 Hz over 200 random seeds (no window): trial counts, condition balance, bow-tie checkerboards (4 variants all used), 90 distinct faces, minimum 12 frames between stimuli, identical stimuli if and only if catch (6 F/F + 6 C/C).
- Simulated run with planned presses: hits, misses, false alarms and presses between the two stimuli of a trial all scored correctly.
- Short simulated run with the horizontal-only version (60 Hz, windowed): no dropped frames, delay error < 1 ms.
- Bow-tie version: 10 s windowed at 60 Hz switching bow-ties and faces every 3 frames: no dropped frames (max interval 17.3 ms).
- **Not done yet**: a complete 7-minute run; a run on the 120 Hz stimulus PC.

---

## 3. Confirmed

| Item | Decision |
|---|---|
| ISEULT display refresh rate | 120 Hz |
| Scanner trigger key | `t` |
| Timing of the first trigger | After the dummy scans |
| Checkerboard shape | Bow-tie: two wedges, left and right of fixation |
| Checkerboard phase | Two phases (normal / inverted) kept |
| Catch trials | Same stimulus (not same category) shown twice; only a few F/F and C/C trials. None in F/C trials (Florent) |
| Responses | Any button counts, one hand is enough; no response window: a press between the catch trial's 2nd stimulus and the next stimulus (Florent) |
| A new face on every trial | Yes, faces must differ across trials |
| Fixation cross | White, between stimuli only (not on faces or checkerboards) |
| Trigger timestamp precision | Frame-level (≈ 8 ms at 120 Hz) is enough |

---

## 4. To be confirmed

| # | Question | Current setting | Who / where |
|---|---|---|---|
| 1 | **Face image dataset**, and **should the F/F catch trial show the same face twice?** | RADIATE neutral closed-mouth faces (proposed after Florent rejected fLoc), aligned and masked by `prepare_faces.py`. F/F catch = the same face image shown twice | Florent / Rose |
| 2 | **Size of the face images and of the checkerboard** (including check size, and whether to keep two check sizes or use one) | Face 8°; bow-tie wedges 55° wide, radius 0–6°; rings 1° (6 sectors) and 0.5° (12 sectors) | Florent / Rose |
| 3 | **How to verify the actual time on the screen** (not only the logs). The logs give the time at which the frame was sent to the screen, not when the pixels actually changed | Not done yet. Options: a photodiode taped on a screen corner with a small patch flashing with each stimulus, recorded together with the triggers; or a high-speed camera filming the screen | Stimulus room (ISEULT), with Chaithya / Zaineb |
| 4 | **Blank before and after the run** | 0 s before the first trial (the first trigger already comes after the dummy scans); 0 s after the last trial (10–15 s usually recommended to let the BOLD return) | Florent / Rose, and the scan duration with Chaithya / Zaineb |

All design choices should match Rose's version.

---

## 5. Practical checks at ISEULT before the session

| Check | How |
|---|---|
| Response box sends key presses | Run `python key_test.py` and press each button. Any key is accepted (`RESPONSE_KEYS = None`), so this only checks that the buttons arrive as key presses and do not send `t` |
| A trigger at every TR | With `key_test.py`, let the scanner run a few TRs and check that `t` arrives once per TR |
| Screen resolution, physical screen width, eye-to-screen distance via the mirror | Ask the scanner staff / measure; set `SCREEN_RES`, `SCREEN_WIDTH_CM`, `VIEW_DIST_CM` |
| Stimuli fully visible through the mirror | Run `python delay_task.py --preview` and look from the participant's position |
| Timing at 120 Hz | Without a participant, run a full run (without `--hz`), then `python check_logs.py`: 0 dropped frames, stimulus duration ≈ 50 ms, delay error < 1 ms |
| Scan long enough | Acquisition time ≥ run length (≈ 430–440 s; the exact value can be computed in advance from subject and run number) + blank at the end |
| PsychoPy on the stimulus PC | Installed and working |

---

## 6. Next steps

1. Run a complete 7-minute run on the laptop (`python delay_task.py --hz 60`) and check it with `python check_logs.py`.
2. Send the questions in section 4 to Florent and Rose.
3. Before the 21st, do the checks in section 5 at ISEULT and a full run without a participant.
