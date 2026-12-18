"""
Face / checkerboard delay task (Florent Meyniel's design) - PsychoPy skeleton.

Run structure (one run):
  96 trial slots in random order:
    - 72 F/C trials: delta = t_face - t_checker in {-800,-300,-100,+100,+300,+800} ms, 12 each
    - 12 F/F trials and 12 C/C trials, inter-stimulus delay drawn from {100, 300, 800} ms
      6 of each show two different stimuli of the same category (two different faces / two
      different checkerboards); the other 6 are catch trials: the SAME stimulus repeated -> participant
      presses a button (any button). Participants never respond in F/C trials.
  Responses are scored per trial: presses between the trial's 2nd stimulus and the next trial's
  1st stimulus (no fixed response window).
  Checkerboards are bow-ties (two polar-checkerboard wedges meeting at the centre), in several
  variants (check size x contrast phase).
  Each slot lasts D ~ U(3.8, 5.3) s (from first stimulus of a trial to first stimulus of the next).
  Each stimulus is shown for ~50 ms. The fixation cross is shown between stimuli only.

All timing is done in screen FRAMES (120 Hz -> 1 frame = 8.33 ms).
The run starts at the first scanner trigger (TTL converted to a key press).

Usage:
  python delay_task.py            # normal run (waits for the scanner trigger)
  python delay_task.py --preview  # shows every checkerboard variant and a few faces, no trigger
  python delay_task.py --hz 60    # test on a 60 Hz screen (all timings converted to 60 Hz frames)
  python delay_task.py --screen 1 # show the task on screen 1 (the list of screens is printed at the start)
"""

import csv
import gc
import glob
import os
import sys
import time
import zlib

import numpy as np
import pyglet
from psychopy import core, event, gui, logging, monitors, visual
from psychopy.tools.monitorunittools import deg2pix

# =============================================================================
# PARAMETERS - check every TODO before using this on the scanner
# =============================================================================

# --- Display ---
REFRESH_HZ = 120                  # ISEULT display (confirmed)
if "--hz" in sys.argv:            # e.g. "--hz 60" to test on a 60 Hz laptop without editing this file
    REFRESH_HZ = int(sys.argv[sys.argv.index("--hz") + 1])
SCREEN_INDEX = 0                  # which screen shows the task, if several are connected (0 = first one)
if "--screen" in sys.argv:        # e.g. "--screen 1" to change it without editing this file
    SCREEN_INDEX = int(sys.argv[sys.argv.index("--screen") + 1])
SCREEN_RES = (1920, 1080)         # TODO: resolution of the scanner display (pixels)
SCREEN_WIDTH_CM = 60.0            # TODO: physical width of the screen (cm)
VIEW_DIST_CM = 100.0              # TODO: eye-to-screen distance, via the mirror (cm)
FULLSCREEN = True
BG_COLOR = [0, 0, 0]              # mid-gray in PsychoPy rgb space (-1..1)

# --- Keys ---
TRIGGER_KEY = "t"                 # key sent by the scanner TTL (confirmed); 1st trigger comes after the dummy scans
RESPONSE_KEYS = None              # None: ANY key other than the trigger / quit key counts as a response
                                  # (any button of the response box). Or a list, e.g. ["1", "2"], to restrict
QUIT_KEY = "escape"

# --- Design ---
DELAYS_MS = [100, 300, 800]       # |delta| for F/C trials; ISI for F/F and C/C trials
N_REP_FC = 12                     # repeats per signed F/C condition (6 conditions -> 72 trials)
N_SAME_CAT = 12                   # F/F trials and C/C trials per run (ISI balanced over DELAYS_MS)
N_CATCH_FF = 6                    # TODO: catch trials among the F/F trials (same face twice); the others: 2 different faces
N_CATCH_CC = 6                    # TODO: catch trials among the C/C trials (identical checkerboard twice); others: 2 different
D_RANGE_S = (3.8, 5.3)            # slot duration, uniform
STIM_MS = 50                      # stimulus duration (converted to frames below)
LEAD_IN_S = 0.0                   # blank time after the 1st trigger (0: the 1st trigger already comes after the dummy scans)
TAIL_S = 0.0                      # blank time after the last slot (e.g. 10-15 s to let the BOLD return)

# --- Faces ---
HERE = os.path.dirname(os.path.abspath(__file__))
FACE_DIR = os.path.join(HERE, "stimuli", "faces_radiate")  # RADIATE NC faces from prepare_faces.py (109 x 276x276 png)
FACE_SIZE_DEG = 8.0               # TODO: size of the whole image (deg); the oval face fills ~96% of its height

# --- Checkerboards (bow-tie: two wedges on the horizontal meridian, left and right of fixation) ---
BOWTIE_INNER_DEG = 0.0            # TODO: inner radius of the wedges (deg); 0 = the two wedges meet at the centre
BOWTIE_OUTER_DEG = 6.0            # TODO: outer radius of the wedges (deg)
WEDGE_ANGLE_DEG = 55.0            # TODO: angular width of each wedge (deg), centred on the horizontal meridian
FREQ_OPTIONS = [(1.0, 6), (0.5, 12)]  # check-size variants: (ring width in deg, number of checks across the wedge angle);
                                     # checks are about square at the outer edge (example image: ~0.5 deg rings)
PHASE_OPTIONS = [0.0, 0.5]        # phase variants (cycles); 0.5 = contrast-inverted checkerboard
CHECKER_CONTRAST = 0.43           # RMS contrast of the checkerboard (1 = black/white); = CONTRAST in prepare_faces.py
CENTRAL_HOLE_DEG = 0.0            # >0: blank central disc (diameter, deg) to avoid overlap with the face
ORIENTATIONS = ["bowtie"]          # one shape; variants are logged as bowtie_0 ... bowtie_3

OUT_DIR = os.path.join(HERE, "data")

# =============================================================================
# DESIGN
# =============================================================================

FRAME_S = 1.0 / REFRESH_HZ


def ms_to_frames(ms):
    frames = ms / 1000.0 * REFRESH_HZ
    if abs(frames - round(frames)) > 1e-6:
        raise ValueError(f"{ms} ms is not a whole number of frames at {REFRESH_HZ} Hz")
    return int(round(frames))


STIM_FRAMES = ms_to_frames(STIM_MS)   # 6 frames at 120 Hz, 3 frames at 60 Hz


def balanced_isis(n, rng):
    isis = [DELAYS_MS[i % len(DELAYS_MS)] for i in range(n)]
    rng.shuffle(isis)
    return isis


def n_faces_needed():
    """FC trials need 1 face, non-catch FF trials 2, catch FF trials 1."""
    n_fc = 2 * len(DELAYS_MS) * N_REP_FC
    return n_fc + 2 * (N_SAME_CAT - N_CATCH_FF) + N_CATCH_FF


def make_trials(rng):
    """One dict per trial slot, in presentation order."""
    trials = []
    for d in DELAYS_MS:
        for sign in (-1, +1):
            # checkerboard orientation balanced within each signed F/C condition (only one for now)
            oris = [ORIENTATIONS[i % len(ORIENTATIONS)] for i in range(N_REP_FC)]
            for ori in oris:
                trials.append({"type": "FC", "delta_ms": sign * d, "catch": False, "fc_ori": ori})
    for cat, n_catch in (("FF", N_CATCH_FF), ("CC", N_CATCH_CC)):
        isis = balanced_isis(N_SAME_CAT, rng)
        catch_idx = set(rng.choice(N_SAME_CAT, size=n_catch, replace=False).tolist())
        for i, isi in enumerate(isis):
            trials.append({"type": cat, "delta_ms": isi, "catch": i in catch_idx, "fc_ori": ""})
    rng.shuffle(trials)

    lead = int(round(LEAD_IN_S * REFRESH_HZ))
    start = lead
    for i, t in enumerate(trials):
        t["trial"] = i
        t["slot_frames"] = int(round(rng.uniform(*D_RANGE_S) * REFRESH_HZ))
        t["start_frame"] = start
        start += t["slot_frames"]
    total_frames = start + int(round(TAIL_S * REFRESH_HZ))
    return trials, total_frames


def assign_stimuli(trials, face_files, n_variants_per_ori, rng):
    """Attach the two stimulus events of each trial: (frame, kind, stimulus id)."""
    faces = [str(f) for f in rng.permutation(face_files)]
    oris = list(ORIENTATIONS)

    def next_face():
        if not faces:
            raise RuntimeError("Not enough face images for one run (each trial needs a new face)")
        return faces.pop()

    def checker(ori):
        return (str(ori), int(rng.integers(n_variants_per_ori)))

    all_checkers = [(str(o), k) for o in oris for k in range(n_variants_per_ori)]

    events = []
    for t in trials:
        s, lag = t["start_frame"], ms_to_frames(abs(t["delta_ms"]))
        if t["type"] == "FC":
            face, chk = next_face(), checker(t["fc_ori"])
            if t["delta_ms"] < 0:        # face first
                pair = [("face", face), ("checker", chk)]
            else:                        # checkerboard first
                pair = [("checker", chk), ("face", face)]
        elif t["type"] == "FF":
            f1 = next_face()
            f2 = f1 if t["catch"] else next_face()
            pair = [("face", f1), ("face", f2)]
        else:  # CC
            if t["catch"]:               # catch = the identical checkerboard shown twice
                c1 = all_checkers[int(rng.integers(len(all_checkers)))]
                c2 = c1
            else:                        # two different checkerboards (differ in check size and/or phase)
                a, b = rng.choice(len(all_checkers), size=2, replace=False)
                c1, c2 = all_checkers[int(a)], all_checkers[int(b)]
            pair = [("checker", c1), ("checker", c2)]
        for k, (frame, (kind, stim)) in enumerate(zip((s, s + lag), pair)):
            events.append({"trial": t["trial"], "type": t["type"], "catch": t["catch"],
                           "delta_ms": t["delta_ms"], "order": k + 1, "kind": kind,
                           "stim": stim, "frame": frame})
    return events


# =============================================================================
# STIMULI
# =============================================================================

def check_screen():
    """Print the connected screens and check SCREEN_INDEX and SCREEN_RES."""
    screens = pyglet.canvas.get_display().get_screens()    # same list and numbering as PsychoPy
    print("Screens:")
    for i, s in enumerate(screens):
        print(f"  {i}: {s.width} x {s.height}{'  <- used for the task' if i == SCREEN_INDEX else ''}")
    if not 0 <= SCREEN_INDEX < len(screens):
        sys.exit(f"Screen {SCREEN_INDEX} does not exist: choose a number from the list above")
    res = (screens[SCREEN_INDEX].width, screens[SCREEN_INDEX].height)
    if FULLSCREEN and res != tuple(SCREEN_RES):
        print(f"WARNING: SCREEN_RES is {SCREEN_RES} but this screen is {res} - stimulus sizes will be wrong")


def make_window():
    mon = monitors.Monitor("scanner_screen", width=SCREEN_WIDTH_CM, distance=VIEW_DIST_CM)
    mon.setSizePix(SCREEN_RES)
    win = visual.Window(size=SCREEN_RES, fullscr=FULLSCREEN, screen=SCREEN_INDEX, monitor=mon, units="deg",
                        color=BG_COLOR, colorSpace="rgb", allowGUI=False, waitBlanking=True)
    win.mouseVisible = False
    return win


def bowtie_image(ring_deg, n_ang, phase, ppd, supersample=4):
    """Bow-tie checkerboard as an image (values -1..1, 0 = background gray), one pixel per screen pixel.

    Checks are polar: rings of width ring_deg from BOWTIE_INNER_DEG outwards, and n_ang sectors
    across each wedge. The left wedge is the mirror image of the right one. Edges are
    anti-aliased by supersampling.
    """
    n = int(np.ceil(2 * BOWTIE_OUTER_DEG * ppd))           # image side, screen pixels
    m = n * supersample
    c = ((np.arange(m) + 0.5) / supersample - n / 2) / ppd  # pixel centres, deg from fixation
    x, y = np.meshgrid(c, -c)
    r = np.hypot(x, y)
    ang = np.degrees(np.arctan2(y, np.abs(x)))             # angle from the horizontal meridian
    half = WEDGE_ANGLE_DEG / 2
    inside = (r >= BOWTIE_INNER_DEG) & (r <= BOWTIE_OUTER_DEG) & (np.abs(ang) <= half)
    ring = np.floor((r - BOWTIE_INNER_DEG) / ring_deg).astype(int)
    sector = np.floor((ang + half) / (WEDGE_ANGLE_DEG / n_ang)).astype(int)
    sign = np.where((ring + sector + int(round(2 * phase))) % 2 == 0, 1.0, -1.0)
    img = np.where(inside, CHECKER_CONTRAST * sign, 0.0)
    return img.reshape(n, supersample, n, supersample).mean(axis=(1, 3)), n / ppd


def make_checkers(win):
    """Pre-build every checkerboard variant: {shape: [list of drawables]}."""
    ppd = deg2pix(1.0, win.monitor)                        # PsychoPy's own deg -> pixel factor
    n_rings = [(BOWTIE_OUTER_DEG - BOWTIE_INNER_DEG) / ring for ring, _ in FREQ_OPTIONS]
    for ring, nr in zip(FREQ_OPTIONS, n_rings):
        if abs(nr - round(nr)) > 1e-6:
            print(f"WARNING: ring width {ring[0]} deg gives {nr:.2f} rings: partial ring at the outer edge")
    variants = {}
    for shape in ORIENTATIONS:
        variants[shape] = []
        for ring_deg, n_ang in FREQ_OPTIONS:
            for ph in PHASE_OPTIONS:
                img, size_deg = bowtie_image(ring_deg, n_ang, ph, ppd)
                stim = visual.ImageStim(win, image=img, size=size_deg, interpolate=False)
                variants[shape].append([stim])
    return variants


def draw_checker(variants, stim, hole):
    ori, idx = stim
    for w in variants[ori][idx]:
        w.draw()
    if hole is not None:
        hole.draw()


def make_fixation(win):
    return visual.ShapeStim(win, vertices=((0, -0.25), (0, 0.25), (0, 0), (-0.25, 0), (0.25, 0)),
                            closeShape=False, lineWidth=2, lineColor="white")


# =============================================================================
# RUN
# =============================================================================

def check_refresh(win):
    rate = win.getActualFrameRate(nIdentical=20, nMaxFrames=240, nWarmUpFrames=20)
    print(f"Measured refresh rate: {rate}")
    if rate is None or abs(rate - REFRESH_HZ) > 2:
        print(f"WARNING: expected {REFRESH_HZ} Hz - timing will be wrong")


def preview(win, variants, face_files, hole, fixation):
    for ori in variants:
        for idx in range(len(variants[ori])):
            draw_checker(variants, (ori, idx), hole)   # no fixation cross on the stimuli
            win.flip()
            core.wait(1.0)
    for f in face_files[:5]:
        visual.ImageStim(win, image=f, size=FACE_SIZE_DEG).draw()
        win.flip()
        core.wait(1.0)


def run(win, events, total_frames, variants, face_stims, hole, fixation, out_prefix):
    by_frame = {}                    # frame -> index of the stimulus on screen
    end_frame = {}                   # first frame after a stimulus -> its index (stimulus offset)
    for i, ev in enumerate(events):
        for f in range(ev["frame"], ev["frame"] + STIM_FRAMES):
            by_frame[f] = i
        end_frame[ev["frame"] + STIM_FRAMES] = i

    fixation.draw()
    win.flip()
    print("Waiting for the scanner trigger...")
    event.clearEvents()
    event.waitKeys(keyList=[TRIGGER_KEY])
    clock = core.Clock()             # t = 0 at the first trigger
    # win.flip() returns logging.defaultClock time, a different timebase from clock: store the offset
    flip_t0 = logging.defaultClock.getTime() - clock.getTime()

    flips = []                       # flip time of every frame (only used to count dropped frames)
    responses = []
    triggers = [{"n": 1, "time_s": 0.0}]   # the 1st trigger defines t = 0
    print("TR   1  t =    0.000 s")
    aborted = False
    # Avoid random stalls during the run: no Python garbage collection (memory is freed at the
    # end) and real-time priority (on Linux this needs permission; if refused, a warning is logged
    # and the run goes on at normal priority)
    gc.collect()
    gc.disable()
    rushed = core.rush(True)
    print(f"High priority: {'on' if rushed else 'refused (normal priority)'}")
    try:
        for f in range(total_frames):
            i = by_frame.get(f)
            if i is not None:
                ev = events[i]
                if ev["kind"] == "face":
                    face_stims[ev["stim"]].draw()
                else:
                    draw_checker(variants, ev["stim"], hole)
            else:
                fixation.draw()      # fixation cross only between stimuli, never on a face or checkerboard
            t_flip = win.flip() - flip_t0
            flips.append(t_flip)
            if i is not None and f == events[i]["frame"]:
                events[i]["onset_s"] = t_flip           # stimulus appears on this flip
            if f in end_frame:
                events[end_frame[f]]["offset_s"] = t_flip   # and disappears on this one

            # keys are dispatched during win.flip(), so their time is quantised to this frame
            key_list = None if RESPONSE_KEYS is None else RESPONSE_KEYS + [TRIGGER_KEY, QUIT_KEY]
            for key, t in event.getKeys(keyList=key_list, timeStamped=clock):
                if key == QUIT_KEY:
                    aborted = True
                elif key == TRIGGER_KEY:
                    triggers.append({"n": len(triggers) + 1, "time_s": t})
                    print(f"TR {len(triggers):3d}  t = {t:8.3f} s")
                else:
                    responses.append({"key": key, "time_s": t})
                    print(f"key {key}    t = {t:8.3f} s")
            if aborted:
                break
    finally:                         # keep the logs even if something crashes mid-run
        core.rush(False)
        gc.enable()
        save_logs(out_prefix, events, responses, triggers, flips, aborted)


def score_responses(events, responses):
    """Score the presses. No fixed response window:

    a press belongs to trial k if it comes after trial k's 2nd stimulus and before the next
    trial's 1st stimulus (end of the run for the last trial).
    - every response gets: the trial it belongs to, its stimuli, the time since the trial's
      2nd stimulus, and 'hit' (catch trial) or 'false_alarm' (any other trial). A press between
      the two stimuli of a trial is 'between_stimuli' (not scored); before the 1st trial,
      'before_first_trial'.
    - every trial (both of its rows in events) gets n_presses and an outcome: catch -> 'hit' / 'miss';
      other trials -> 'false_alarm' / 'correct_rejection'; 'not_shown' if the run was aborted before
      the trial's 2nd stimulus.
    """
    tr = {}
    for ev in events:
        d = tr.setdefault(ev["trial"], {"type": ev["type"], "catch": ev["catch"]})
        d[f"stim{ev['order']}"] = ev["stim"]
        d[f"on{ev['order']}"] = ev["onset_s"]          # "" if never shown
    ids = sorted(tr)                 # trial numbers = presentation order
    for n in ids:
        tr[n]["n"] = 0

    for r in responses:
        r.update(trial="", type="", catch="", stim1="", stim2="", since_2nd_stim_s="",
                 outcome="before_first_trial")
        started = [n for n in ids if tr[n]["on1"] != "" and tr[n]["on1"] <= r["time_s"]]
        if not started:
            continue
        n = started[-1]              # the last trial that started before the press
        d = tr[n]
        r.update(trial=n, type=d["type"], catch=d["catch"], stim1=d["stim1"], stim2=d["stim2"])
        if d["on2"] == "" or r["time_s"] < d["on2"]:
            r["outcome"] = "between_stimuli"
        else:                        # after the 2nd stimulus, before the next trial
            r["since_2nd_stim_s"] = round(r["time_s"] - d["on2"], 4)
            r["outcome"] = "hit" if d["catch"] else "false_alarm"
            d["n"] += 1

    for ev in events:
        d = tr[ev["trial"]]
        if d["on2"] == "":
            ev["n_presses"], ev["outcome"] = "", "not_shown"
        elif d["catch"]:
            ev["n_presses"], ev["outcome"] = d["n"], ("hit" if d["n"] else "miss")
        else:
            ev["n_presses"], ev["outcome"] = d["n"], ("false_alarm" if d["n"] else "correct_rejection")


def save_logs(prefix, events, responses, triggers, flips, aborted):
    def write(name, rows, fields):
        with open(f"{prefix}_{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    for ev in events:
        ev["planned_onset_s"] = round(ev["frame"] * FRAME_S, 5)
        ev["stim"] = (os.path.basename(ev["stim"]) if isinstance(ev["stim"], str)
                      else f"{ev['stim'][0]}_{ev['stim'][1]}")
        ev.setdefault("onset_s", "")
        ev.setdefault("offset_s", "")
        ev["duration_s"] = (ev["offset_s"] - ev["onset_s"]) if "" not in (ev["onset_s"], ev["offset_s"]) else ""
    score_responses(events, responses)
    drops = find_dropped_frames(events, flips)
    for ev in events:
        ev["dropped_frames"] = sum(d["lost_frames"] for d in drops if d["trial"] == ev["trial"])

    write("events", events, ["trial", "type", "catch", "delta_ms", "order", "kind", "stim", "planned_onset_s",
                             "onset_s", "offset_s", "duration_s", "n_presses", "outcome", "dropped_frames"])
    write("responses", responses, ["key", "time_s", "trial", "type", "catch", "stim1", "stim2",
                                   "since_2nd_stim_s", "outcome"])
    write("triggers", triggers, ["n", "time_s"])

    print(f"Frames: {len(flips)}, dropped: {sum(d['lost_frames'] for d in drops)}, aborted: {aborted}")
    print(f"Triggers: {len(triggers)}" + (f", median TR {np.median(np.diff([r['time_s'] for r in triggers])):.3f} s"
                                         if len(triggers) > 1 else ""))
    trial_out = {ev["trial"]: ev["outcome"] for ev in events}
    out = list(trial_out.values())
    print(f"Catch trials: {out.count('hit')} hit(s), {out.count('miss')} miss(es); "
          f"false alarms: {out.count('false_alarm')} trial(s); presses: {len(responses)}")
    if drops:
        print("Dropped frames by trial:")
        for d in drops:
            print(f"  trial {d['trial']}: {d['lost_frames']} frame(s) ({d['lost_frames'] * FRAME_S * 1000:.1f} ms) "
                  f"at t = {d['time_s']:.3f} s, {d['where']}")
    else:
        print("Dropped frames by trial: none")


def find_dropped_frames(events, flips):
    """Every late flip: which trial it fell in, how many frames were lost, and what was on screen.

    A flip interval longer than 1.5 frames means the previous frame stayed on screen too long.
    It belongs to the trial whose 1st stimulus came last before it (from that stimulus to the
    next trial's 1st stimulus). 'during stimulus' = the frame that stayed too long showed a
    stimulus, so that stimulus lasted longer than planned; 'blank' = only the fixation cross.
    """
    starts = sorted((ev["frame"], ev["trial"]) for ev in events if ev["order"] == 1)
    on_screen = {f: ev for ev in events for f in range(ev["frame"], ev["frame"] + STIM_FRAMES)}
    drops = []
    for k, dt_s in enumerate(np.diff(flips)):
        if dt_s <= 1.5 * FRAME_S:
            continue
        started = [n for f, n in starts if f <= k]
        ev = on_screen.get(k)
        where = (f"during stimulus (trial {ev['trial']}, stimulus {ev['order']}, {ev['kind']})"
                 if ev is not None else "blank (fixation only)")
        drops.append({"trial": started[-1] if started else "before_first_trial", "time_s": flips[k],
                      "lost_frames": int(round(dt_s / FRAME_S)) - 1, "where": where})
    return drops


def main():
    is_preview = "--preview" in sys.argv
    info = {"subject": "test", "run": "1", "seed": ""}
    if not is_preview:
        dlg = gui.DlgFromDict(info, title="Delay task")
        if not dlg.OK:
            core.quit()
    seed = int(info["seed"]) if info["seed"] else zlib.crc32(f"{info['subject']}_{info['run']}".encode()) % 2**31
    rng = np.random.default_rng(seed)

    face_files = sorted(glob.glob(os.path.join(FACE_DIR, "*.png")) + glob.glob(os.path.join(FACE_DIR, "*.jpg")))
    for ms in DELAYS_MS:
        ms_to_frames(ms)                 # fail early if a delay is not a whole number of frames
    if not is_preview and len(face_files) < n_faces_needed():
        # check before opening the fullscreen window, otherwise the error is hidden behind it
        sys.exit(f"Found {len(face_files)} face images in '{FACE_DIR}', need {n_faces_needed()}")

    check_screen()
    win = make_window()
    check_refresh(win)
    fixation = make_fixation(win)
    hole = (visual.Circle(win, radius=CENTRAL_HOLE_DEG / 2.0, fillColor=BG_COLOR, lineColor=None)
            if CENTRAL_HOLE_DEG > 0 else None)
    variants = make_checkers(win)

    if is_preview:
        preview(win, variants, face_files, hole, fixation)
        win.close()
        core.quit()

    trials, total_frames = make_trials(rng)
    n_var = len(FREQ_OPTIONS) * len(PHASE_OPTIONS)
    events = assign_stimuli(trials, face_files, n_var, rng)
    used_faces = {ev["stim"] for ev in events if ev["kind"] == "face"}
    face_stims = {f: visual.ImageStim(win, image=f, size=FACE_SIZE_DEG) for f in used_faces}  # preload

    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d_%Hh%Mm%S")   # start time in the file name: a rerun never overwrites a log
    prefix = os.path.join(OUT_DIR, f"sub-{info['subject']}_run-{info['run']}_seed-{seed}_{stamp}")
    print(f"Run length: {total_frames * FRAME_S:.1f} s, {len(trials)} trials, {len(events)} stimuli")
    run(win, events, total_frames, variants, face_stims, hole, fixation, prefix)
    win.close()
    core.quit()


if __name__ == "__main__":
    main()
