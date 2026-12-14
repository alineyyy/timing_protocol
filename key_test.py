"""Print the name PsychoPy gives to every key it receives.

Run it on the stimulus PC, then press each button of the response box (and let the scanner
send a few triggers): the names printed are what to put in RESPONSE_KEYS / TRIGGER_KEY
in delay_task.py. Press Esc to quit.

Usage:  python key_test.py
"""
from psychopy import core, event, visual

win = visual.Window(size=(900, 300), fullscr=False, color=[0, 0, 0], units="pix")
msg = visual.TextStim(win, text="Press the response-box buttons (Esc to quit)", height=24)
last = visual.TextStim(win, text="", pos=(0, -60), height=32, color="yellow")
clock = core.Clock()
print("Press keys / buttons in the PsychoPy window (it must have the focus). Esc to quit.")
while True:
    for key, t in event.getKeys(timeStamped=clock):
        print(f"{t:9.3f} s   key name: '{key}'")
        last.text = f"last key: '{key}'"
        if key == "escape":
            win.close()
            core.quit()
    msg.draw()
    last.draw()
    win.flip()
