#!/usr/bin/env python3
"""
THE ANCHOR'S HEARTH
A game about living with ADHD and AuDHD.

This is not a productivity app.
This is not a self-help tool.
This is a story about what it actually feels like.
"""

import random
import json
import os
import sys
import textwrap
import time

# ─────────────────────────────────────────────
#  ANSI COLOR SYSTEM
# ─────────────────────────────────────────────

# We use a small palette. Nothing garish.
# The game is muted. Color is for signal, not decoration.

RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
ITALIC = "\033[3m"

# Foreground colors
BLACK   = "\033[30m"
RED     = "\033[31m"
GREEN   = "\033[32m"
YELLOW  = "\033[33m"
BLUE    = "\033[34m"
MAGENTA = "\033[35m"
CYAN    = "\033[36m"
WHITE   = "\033[37m"

# Bright variants
BRED    = "\033[91m"
BGREEN  = "\033[92m"
BYELLOW = "\033[93m"
BBLUE   = "\033[94m"
BMAGENTA= "\033[95m"
BCYAN   = "\033[96m"
BWHITE  = "\033[97m"

def c(text, *codes):
    """Wrap text in ANSI codes."""
    return "".join(codes) + str(text) + RESET

def money_color(amount):
    if amount < 200:   return c(f"${amount}", BRED, BOLD)
    if amount < 600:   return c(f"${amount}", YELLOW)
    return c(f"${amount}", BGREEN)

def burnout_color(b):
    filled = '█' * int(b)
    partial = '▓' if b != int(b) else ''
    empty  = '░' * (10 - int(b) - (1 if partial else 0))
    bar = filled + partial + empty
    if b >= 8:   return c(bar, BRED, BOLD)
    if b >= 5:   return c(bar, YELLOW)
    return c(bar, GREEN)

def focus_bar(f):
    filled = '◉' * f
    empty  = '○' * (10 - f)
    bar = filled + empty
    if f <= 2:   return c(bar, BRED)
    if f <= 4:   return c(bar, YELLOW)
    if f >= 8:   return c(bar, BGREEN, BOLD)
    return c(bar, CYAN)

def urgency_mark(urgency, overdue):
    if overdue:            return c('!!!', BRED, BOLD)
    if urgency >= 3:       return c('!! ', BRED)
    if urgency == 2:       return c('!  ', YELLOW)
    return c('·  ', DIM)

# ─────────────────────────────────────────────
#  TERMINAL UTILITIES
# ─────────────────────────────────────────────

WIDTH = 72

def clear():
    os.system('cls' if os.name == 'nt' else 'clear')

def wrap(text, indent=0):
    # Strip ANSI for width calc — textwrap doesn't know about them
    prefix = ' ' * indent
    return textwrap.fill(text, width=WIDTH, initial_indent=prefix,
                         subsequent_indent=prefix)

def pr(text='', indent=0, color=None):
    if not text:
        print()
        return
    if color:
        text = c(text, color)
    # textwrap mangles ANSI codes so we print directly for colored text
    if '\033' in str(text):
        print(' ' * indent + str(text))
    else:
        print(wrap(str(text), indent))

def slow(text, codes=(), delay=0.025):
    prefix = "".join(codes)
    suffix = RESET if codes else ""
    for ch in prefix + text + suffix:
        print(ch, end='', flush=True)
        time.sleep(delay)
    print()

def hr(char='─', color=DIM):
    print(c(char * WIDTH, color))

def section(title, color=BWHITE):
    """A section divider with title."""
    print()
    hr('─')
    print(c(f"  {title}", color, BOLD))
    hr('─')

def header(title):
    """Full-width bold header — used only at day start after clear()."""
    hr('═', CYAN)
    print(c(title.center(WIDTH), BWHITE, BOLD))
    hr('═', CYAN)

def choose(prompt, options, allow_cancel=False):
    """Present numbered choices. Screen is NOT cleared. Output stays visible."""
    print()
    if prompt:
        pr(c(prompt, BWHITE))
    for i, opt in enumerate(options, 1):
        print(f"  {c(f'[{i}]', CYAN)} {opt}")
    if allow_cancel:
        print(f"  {c('[0]', DIM)} Never mind")
    while True:
        raw = input(f"\n{c('>', CYAN)} ").strip()
        if allow_cancel and raw == '0':
            return -1
        if raw.isdigit():
            n = int(raw)
            if 1 <= n <= len(options):
                return n - 1
        pr(c("(Pick a number from the list.)", DIM))

def press_enter(msg="── press enter ──"):
    input(f"\n{c(msg, DIM)}")

def yesno(prompt):
    pr(c(prompt, BWHITE) + c(" (y/n)", DIM))
    while True:
        r = input(f"{c('>', CYAN)} ").strip().lower()
        if r in ('y', 'yes'): return True
        if r in ('n', 'no'):  return False
        pr(c("(y or n)", DIM))

# ─────────────────────────────────────────────
#  NARRATIVE OUTPUT  (never clears screen)
# ─────────────────────────────────────────────

def narrate(text, pause=0.3):
    """Print a narrative line. Screen stays put."""
    print()
    # Wrap and print with slight dim/italic to distinguish from UI
    wrapped = wrap(text, indent=2)
    print(c(wrapped, ITALIC))
    time.sleep(pause)

def narrate_slow(text):
    """Sentence-by-sentence slow reveal."""
    print()
    for sentence in text.split('. '):
        s = sentence.strip()
        if s:
            slow("  " + s + ".", (ITALIC,), delay=0.022)
            time.sleep(0.15)

def event(tag, text, tag_color=CYAN):
    """A labeled event line: [TAG] text"""
    print()
    print(f"  {c(f'[{tag}]', tag_color, BOLD)} {c(text, ITALIC)}")

def warn(text):
    event("!", text, BRED)

def good(text):
    event("✓", text, BGREEN)

def log(state, text):
    entry = f"Day {state['day']}: {text}"
    state['journal'].append(entry)
    if len(state['journal']) > 200:
        state['journal'] = state['journal'][-200:]

# ─────────────────────────────────────────────
#  GAME STATE
# ─────────────────────────────────────────────

SAVE_FILE = "anchors_hearth_save.json"

def new_game():
    return {
        "day": 1,
        "week": 1,
        "player_name": "Alex",
        "player_type": "adhd",
        "focus": 6,
        "momentum": 0,
        "burnout": 0,
        "hyperfocus_active": False,
        "hyperfocus_subject": None,
        "hyperfocus_days_remaining": 0,
        "money": 240,
        "rent_due_in": 14,
        "rent_amount": 850,
        "last_paid_rent": -1,
        "overdue_bills": [],
        "work_missed_days": 0,
        "work_relationship": 5,
        "job": "office job",
        "relationships": {
            "Sam":      {"type": "partner",   "closeness": 7, "last_seen": 0, "needs_attention": False, "note": "They worry about you sometimes."},
            "Jordan":   {"type": "friend",    "closeness": 6, "last_seen": 0, "needs_attention": False, "note": "Makes you laugh. Doesn't push."},
            "Mom":      {"type": "family",    "closeness": 5, "last_seen": 3, "needs_attention": True,  "note": "Loves you. Doesn't always understand."},
            "Dr. Reyes":{"type": "therapist", "closeness": 4, "last_seen": 7, "needs_attention": False, "note": "Monthly appointments. Helps when you go."},
        },
        "projects": {},
        "obligations": [],
        "journal": [],
        "flags": {},
        "sensory_state": 0,
        "medication": False,
        "medication_days_remaining": 0,
        "anchors": [],
        "achievements": [],
        "stats": {
            "days_survived": 0,
            "projects_finished": 0,
            "bills_paid_on_time": 0,
            "bills_paid_late": 0,
            "bills_missed": 0,
            "hyperfocus_episodes": 0,
            "burnout_crashes": 0,
            "good_days": 0,
            "hard_days": 0,
            "relationships_deepened": 0,
            "relationships_lost": 0,
        }
    }

def save_game(state):
    with open(SAVE_FILE, 'w') as f:
        json.dump(state, f, indent=2)
    good("Game saved.")

def load_game():
    if not os.path.exists(SAVE_FILE):
        return None
    try:
        with open(SAVE_FILE) as f:
            return json.load(f)
    except Exception:
        return None

# ─────────────────────────────────────────────
#  FOCUS & BURNOUT
# ─────────────────────────────────────────────

def focus_description(state):
    f = state['focus']
    b = state['burnout']
    if b >= 10:
        return c("You are crashed. Nothing feels possible.", BRED)
    if b >= 8:
        return c("Everything costs more than it should.", YELLOW)
    if state['hyperfocus_active']:
        return c(f"Locked in: {state['hyperfocus_subject']}.", BMAGENTA)
    pairs = [
        (range(0,2),  (RED,),    "Brain is static. You can barely make a cup of tea."),
        (range(2,4),  (YELLOW,), "Foggy. Simple things feel slow and wrong."),
        (range(4,6),  (WHITE,),  "Manageable. One or two things if you're careful."),
        (range(6,8),  (CYAN,),   "Okay today. Not great, not terrible."),
        (range(8,10), (BGREEN,), "Surprisingly good. Ride it."),
        (range(10,11),(BGREEN,BOLD), "Sharp. You almost feel like you imagine other people feel."),
    ]
    for r, codes, desc in pairs:
        if f in r:
            return c(desc, *codes)
    return "Unknown."

def roll_focus(state):
    base = 5
    base += state['momentum'] * 0.4
    base -= state['burnout'] * 0.6
    if state['medication'] and state['medication_days_remaining'] > 0:
        base += 2.5
        state['medication_days_remaining'] -= 1
        if state['medication_days_remaining'] == 0:
            warn("Medication ran out. You should get a refill soon.")
            log(state, "Medication ran out.")
    base += random.gauss(0, 2)
    state['focus'] = max(0, min(10, round(base)))

def spend_focus(state, amount, label=""):
    if state['focus'] < amount:
        return False
    state['focus'] = max(0, state['focus'] - amount)
    if label:
        log(state, f"Spent focus on: {label}")
    return True

def gain_burnout(state, amount, reason=""):
    old = round(state['burnout'], 1)
    state['burnout'] = min(10, state['burnout'] + amount)
    if reason:
        log(state, f"Burnout +{amount} ({reason}): now {round(state['burnout'],1)}")
    if state['burnout'] >= 10 and old < 10:
        trigger_burnout_crash(state)

def reduce_burnout(state, amount, reason=""):
    old = state['burnout']
    state['burnout'] = max(0, state['burnout'] - amount)
    if reason and old != state['burnout']:
        log(state, f"Burnout -{amount} ({reason}): now {round(state['burnout'],1)}")

def trigger_burnout_crash(state):
    state['burnout'] = 10
    state['focus'] = 0
    state['stats']['burnout_crashes'] += 1
    # This one gets a clear — it's a dramatic moment
    clear()
    print()
    slow("  You hit a wall.", (BRED, BOLD))
    print()
    narrate_slow(
        "It doesn't announce itself. One day you just can't. "
        "The emails pile up. The phone feels heavy. "
        "Getting dressed feels like a research project. "
        "You cancel everything and lie on the floor, "
        "sometimes literally."
    )
    print()
    pr(c("  This is burnout. It happens.", DIM))
    print()
    log(state, "BURNOUT CRASH.")
    press_enter()

# ─────────────────────────────────────────────
#  HYPERFOCUS
# ─────────────────────────────────────────────

HYPERFOCUS_SUBJECTS = [
    ("medieval siege engines",          "You spend twelve hours learning how trebuchets work. You cannot stop."),
    ("a video game you played at age 9","One YouTube video leads to seventeen more."),
    ("bread baking",                    "You read forty recipes. You bake at 2am. The apartment smells incredible."),
    ("a niche programming language",    "You write 800 lines of code for a tool you will never use again."),
    ("the history of lighthouses",      "Every lighthouse has a story. You need to know all of them."),
    ("aquarium fish behavior",          "You don't own fish. This doesn't matter."),
    ("a musician's entire discography", "You listen to everything in chronological order. Twice."),
    ("urban planning theory",           "You redesign your city in your head. You look up zoning laws."),
    ("a documentary series",            "Six episodes in, it's 3am. You have work tomorrow."),
    ("the Roman aqueducts",             "Engineering. History. Drama. You tell everyone about it."),
    ("origami",                         "You fold everything you can find. Your desk is covered in cranes."),
    ("a mystery you half-remember",     "Down the rabbit hole. Two hours minimum."),
    ("celestial navigation",            "You could find north by the stars now. You feel this is important."),
]

def check_hyperfocus_trigger(state):
    if state['hyperfocus_active'] or state['burnout'] >= 8:
        return
    chance = 0.08 + (state['focus'] / 50)
    if random.random() < chance:
        trigger_hyperfocus(state)

def trigger_hyperfocus(state):
    subject, desc = random.choice(HYPERFOCUS_SUBJECTS)
    state['hyperfocus_active'] = True
    state['hyperfocus_subject'] = subject
    state['hyperfocus_days_remaining'] = random.randint(1, 4)
    state['stats']['hyperfocus_episodes'] += 1
    print()
    hr('◆', BMAGENTA)
    slow(f"  HYPERFOCUS: {subject.upper()}", (BMAGENTA, BOLD))
    hr('◆', BMAGENTA)
    narrate(desc)
    narrate(
        "Time stops being real. You're not trying to focus — "
        "you ARE focus. The problem is, you can't aim it."
    )
    log(state, f"Hyperfocus triggered: {subject}")

def advance_hyperfocus(state):
    if not state['hyperfocus_active']:
        return
    state['hyperfocus_days_remaining'] -= 1
    if state['hyperfocus_days_remaining'] <= 0:
        subject = state['hyperfocus_subject']
        state['hyperfocus_active'] = False
        state['hyperfocus_subject'] = None
        state['hyperfocus_days_remaining'] = 0
        narrate(f"The hyperfocus on {subject} fades. You surface, blinking, into your actual life.")
        gain_burnout(state, 1, "hyperfocus aftermath")
        log(state, f"Hyperfocus ended: {subject}")

# ─────────────────────────────────────────────
#  SENSORY STATE (AuDHD)
# ─────────────────────────────────────────────

SENSORY_EVENTS = [
    "The fluorescent lights at the office flicker all afternoon.",
    "Someone at work is wearing very strong cologne.",
    "The HVAC unit is making a high-pitched whine you can't stop hearing.",
    "Your clothes feel wrong today. Nothing to be done about it.",
    "There's construction outside. The sound cuts through everything.",
    "A car alarm goes off twice an hour. All day.",
    "The meeting room has an uncomfortable chair you can't adjust.",
    "Someone keeps tapping their pen during the entire meeting.",
]

def check_sensory_state(state):
    if state['player_type'] != 'audhd':
        return
    if state['sensory_state'] > 0:
        if random.random() < 0.4:
            state['sensory_state'] = max(0, state['sensory_state'] - 1)
            if state['sensory_state'] == 0:
                narrate("The sensory noise settles. You feel fractionally more yourself.")
        return
    if random.random() < 0.25:
        state['sensory_state'] = 1
        ev = random.choice(SENSORY_EVENTS)
        event("SENSORY", ev, YELLOW)
        narrate("It's probably nothing to most people. To you, it's a constant drain in the background.")
        state['focus'] = max(0, state['focus'] - 1)
        log(state, f"Sensory event: {ev}")
        if random.random() < 0.3:
            state['sensory_state'] = 2
            warn("It escalates. By afternoon you're running on fumes just from existing.")
            gain_burnout(state, 1, "sensory overload")

# ─────────────────────────────────────────────
#  OBLIGATIONS
# ─────────────────────────────────────────────

def add_obligation(state, text, urgency=1, days_until_due=7):
    state['obligations'].append({
        "text": text, "urgency": urgency,
        "due_in": days_until_due, "overdue": False,
    })

def tick_obligations(state):
    still = []
    for ob in state['obligations']:
        ob['due_in'] -= 1
        if ob['due_in'] <= 0 and not ob['overdue']:
            ob['overdue'] = True
            ob['urgency'] = min(3, ob['urgency'] + 1)
            warn(f"OVERDUE: {ob['text']}")
            log(state, f"Obligation overdue: {ob['text']}")
            gain_burnout(state, 0.3, "overdue obligation")
        if ob['due_in'] > -21:
            still.append(ob)
        else:
            narrate(f"'{ob['text']}' — you never did it. Life moved on.")
            log(state, f"Obligation lapsed: {ob['text']}")
    state['obligations'] = still

RANDOM_OBLIGATIONS = [
    ("Call your dentist back",                            1, 5),
    ("Reply to your cousin's email from two weeks ago",  1, 3),
    ("Submit your expense report",                        2, 7),
    ("Renew your car registration",                       2, 14),
    ("Schedule the appointment your doctor mentioned",    1, 10),
    ("RSVP to Jordan's birthday thing",                   1, 5),
    ("Fill out that insurance form",                      2, 7),
    ("Return the library book",                           1, 4),
    ("Call the pharmacy about the refill",                2, 3),
    ("Fix the leak under the sink (call landlord)",       1, 14),
    ("Reply to your manager's Slack message from yesterday", 2, 2),
    ("Pay the water bill",                                2, 7),
    ("Write a birthday card for Mom",                     1, 5),
    ("Look into that thing Sam mentioned",                1, 14),
    ("Back up your laptop",                               1, 10),
    ("Clean the bathroom (it's really time)",             1, 5),
    ("Find your missing headphones",                      1, 7),
    ("Figure out that weird charge on your statement",    1, 5),
    ("Email the contractor back",                         2, 4),
    ("Pick up your prescription",                         2, 3),
    ("Make a vet appointment for the cat",                2, 7),
    ("Apply for that grant (deadline approaching)",       3, 5),
]

def maybe_add_obligation(state):
    chance = 0.45
    if state['burnout'] > 5:  chance += 0.1
    if len(state['obligations']) > 6: chance -= 0.15
    if random.random() < chance:
        ob = random.choice(RANDOM_OBLIGATIONS)
        existing = [o['text'] for o in state['obligations']]
        if ob[0] not in existing:
            add_obligation(state, ob[0], ob[1], ob[2])
            if len(state['obligations']) <= 4:
                event("NEW", ob[0], BCYAN)

# ─────────────────────────────────────────────
#  MONEY & WORK
# ─────────────────────────────────────────────

DAILY_PAY = 95
WORK_DAYS = {1, 2, 3, 4, 5}
DAY_NAMES = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']

def get_day_of_week(state):
    return (state['day'] - 1) % 7

def is_workday(state):
    return get_day_of_week(state) in WORK_DAYS

def tick_bills(state):
    state['rent_due_in'] -= 1
    if state['rent_due_in'] == 3:
        warn(f"Rent due in 3 days. ${state['rent_amount']} owed.")
        add_obligation(state, f"Pay rent (${state['rent_amount']})", 3, 3)
    if state['rent_due_in'] <= 0:
        if state['money'] >= state['rent_amount']:
            state['money'] -= state['rent_amount']
            state['rent_due_in'] = 30
            state['stats']['bills_paid_on_time'] += 1
            good(f"Rent paid. {money_color(state['money'])} remaining.")
            log(state, f"Rent paid: ${state['rent_amount']}")
            state['obligations'] = [o for o in state['obligations']
                                     if 'Pay rent' not in o['text']]
        else:
            state['rent_due_in'] = 5
            state['stats']['bills_paid_late'] += 1
            gain_burnout(state, 2, "rent crisis")
            warn(f"Not enough for rent. Have {money_color(state['money'])}, need ${state['rent_amount']}. 5-day grace period.")
            log(state, "Rent missed — insufficient funds.")

def work_day_income(state):
    if not is_workday(state):
        return
    if state['burnout'] >= 10:
        state['work_missed_days'] += 1
        gain_burnout(state, 0.5, "guilt about missing work")
        narrate("You couldn't go in today. Sick day email. Stared at the ceiling.")
        if state['work_missed_days'] > 3:
            damage_work_relationship(state)
        return
    if state['focus'] < 2 and random.random() < 0.4:
        if yesno("You can barely function today. Call in sick?"):
            state['work_missed_days'] += 1
            narrate("You call in. You spend the day trying to recover.")
            gain_burnout(state, 0.2, "guilt spiral")
            log(state, "Called in sick.")
            return
    state['work_missed_days'] = max(0, state['work_missed_days'] - 1)
    pay = DAILY_PAY
    if state['hyperfocus_active']:
        if random.random() < 0.5:
            pay += 30
            narrate("You hyperfocused on a work problem today. More done than usual.")
            improve_work_relationship(state, 1)
        else:
            pay -= 20
            narrate("You hyperfocused on something unrelated. The day disappeared.")
    state['money'] += pay
    log(state, f"Work: +${pay}. Total: ${state['money']}")
    spend_focus(state, 2, "work")
    gain_burnout(state, 0.2, "workday")

def damage_work_relationship(state):
    state['work_relationship'] = max(0, state['work_relationship'] - 1)
    log(state, f"Work relationship: {state['work_relationship']}")
    if state['work_relationship'] <= 2:
        warn("Your manager pulled you aside. Things feel precarious.")
    if state['work_relationship'] <= 0:
        warn("You lost your job.")
        state['job'] = None
        log(state, "Lost job.")

def improve_work_relationship(state, amount=1):
    state['work_relationship'] = min(10, state['work_relationship'] + amount)

# ─────────────────────────────────────────────
#  RELATIONSHIPS
# ─────────────────────────────────────────────

RELATIONSHIP_EVENTS = {
    "partner": [
        ("Sam texts to check in. You forgot to reply to their last message.", "reply", 1, "ghost", -2),
        ("Sam wants to do something this weekend.", "make plans", 2, "decline", -1),
        ("Sam seems quiet. Something's off.", "ask what's wrong", 2, "ignore", -1),
        ("Sam brings you coffee without being asked.", None, 1, None, 0),
        ("Sam mentions they've been feeling lonely lately.", "spend time together", 2, "apologize and move on", -1),
    ],
    "friend": [
        ("Jordan sends a funny meme. It makes you actually laugh.", "send one back", 1, "heart react", 0),
        ("Jordan invites you to a thing this Friday.", "go", 2, "cancel last minute", -1),
        ("Jordan asks how you're really doing.", "tell them the truth", 2, "say 'fine'", 0),
        ("It's been weeks since you talked to Jordan.", "reach out", 1, "let it slide", -1),
        ("Jordan remembered something you mentioned and followed up.", None, 1, None, 0),
    ],
    "family": [
        ("Mom calls. You let it go to voicemail.", "call back", 1, "let it sit", -1),
        ("Mom sends an article about ADHD that's... not great.", "explain gently", 2, "ignore", 0),
        ("Mom asks about your job. It's complicated.", "give the real version", 2, "keep it vague", 0),
        ("Mom says she's proud of you. You don't know what to do with that.", "say thank you", 1, "deflect", 0),
    ],
    "therapist": [
        ("Appointment with Dr. Reyes today.", "go", 2, "reschedule", -1),
        ("Dr. Reyes emails to check in between sessions.", "reply", 1, "let it slide", 0),
        ("You realize you've been avoiding thinking about what Dr. Reyes said.", "sit with it", 2, "distract yourself", -1),
    ],
}

def tick_relationships(state):
    for name, rel in state['relationships'].items():
        rel['last_seen'] += 1
        thresh = {'partner': 4, 'friend': 10, 'family': 14, 'therapist': 28}.get(rel['type'], 10)
        if rel['last_seen'] > thresh and not rel['needs_attention']:
            rel['needs_attention'] = True
            narrate(f"You haven't really connected with {name} in a while.")
            log(state, f"Relationship drifting: {name}")
        if rel['last_seen'] > thresh * 2.5:
            rel['closeness'] = max(0, rel['closeness'] - 1)
            log(state, f"Relationship declined: {name} closeness={rel['closeness']}")
            if rel['closeness'] <= 1:
                warn(f"Something in your relationship with {name} has quietly broken.")
                state['stats']['relationships_lost'] += 1

def relationship_encounter(state):
    if not state['relationships'] or random.random() > 0.35:
        return
    name = random.choice(list(state['relationships'].keys()))
    rel  = state['relationships'][name]
    if rel['type'] not in RELATIONSHIP_EVENTS:
        return
    ev = random.choice(RELATIONSHIP_EVENTS[rel['type']])
    desc, good_choice, good_cost, bad_choice, bad_effect = ev
    print()
    hr('·', MAGENTA)
    print(f"  {c(name.upper(), BMAGENTA, BOLD)}")
    hr('·', MAGENTA)
    narrate(desc)
    if good_choice is None:
        rel['closeness'] = min(10, rel['closeness'] + good_cost)
        rel['last_seen'] = 0
        rel['needs_attention'] = False
        pr(c("  (You feel the warmth of it.)", DIM))
        return
    options = [good_choice.capitalize()]
    if bad_choice:
        options.append(bad_choice.capitalize())
    choice = choose("What do you do?", options)
    if choice == 0:
        if state['focus'] >= good_cost:
            spend_focus(state, good_cost, f"relationship: {name}")
            rel['closeness'] = min(10, rel['closeness'] + 1)
            rel['last_seen'] = 0
            rel['needs_attention'] = False
            state['stats']['relationships_deepened'] += 1
            good("It matters. You can feel it.")
            log(state, f"Positive moment with {name}")
        else:
            narrate("You meant to. You just didn't have it in you right now.")
            rel['closeness'] = max(0, rel['closeness'] + bad_effect)
            log(state, f"Failed moment with {name} (no focus)")
    elif choice == 1 and bad_choice:
        rel['closeness'] = max(0, rel['closeness'] + bad_effect)
        if bad_effect < 0:
            narrate("You take the easier path. It costs something small.")
        log(state, f"Avoided moment with {name}")

# ─────────────────────────────────────────────
#  PROJECTS
# ─────────────────────────────────────────────

STARTING_PROJECTS = [
    {"name": "Learn guitar",                   "description": "You bought a guitar eight months ago. You've played it maybe six times.", "progress": 15, "total": 100, "interest": 8, "phase": "stuck"},
    {"name": "Clean and reorganize the apartment", "description": "It's been on the list for months. You don't know where to start.",   "progress": 5,  "total": 40,  "interest": 4, "phase": "avoidance"},
]

NEW_PROJECTS = [
    {"name": "Start a blog",                     "description": "You had the idea at 11pm. It felt important.",                           "progress": 0,  "total": 60,  "interest": 7, "phase": "new"},
    {"name": "Learn to draw",                    "description": "A sketchbook. A YouTube tutorial. Then nothing.",                        "progress": 0,  "total": 80,  "interest": 8, "phase": "new"},
    {"name": "Build a budget spreadsheet",       "description": "You will get your finances under control. This time.",                   "progress": 0,  "total": 30,  "interest": 3, "phase": "new"},
    {"name": "Write something — anything",       "description": "A story, a journal, a whatever. Just write.",                            "progress": 0,  "total": 50,  "interest": 6, "phase": "new"},
    {"name": "Reorganize the kitchen",           "description": "You know exactly how it should work. Actually doing it is different.",   "progress": 0,  "total": 25,  "interest": 5, "phase": "new"},
    {"name": "Run a 5K",                         "description": "You downloaded an app. That was three weeks ago.",                       "progress": 0,  "total": 90,  "interest": 6, "phase": "new"},
    {"name": "Fix the bicycle",                  "description": "It needs a new tube. You have the tube. It's been three months.",        "progress": 0,  "total": 10,  "interest": 4, "phase": "new"},
    {"name": "Read the stack on your nightstand","description": "There are seven books. You've started four of them.",                    "progress": 10, "total": 70,  "interest": 7, "phase": "stuck"},
    {"name": "Paint the entryway",               "description": "You bought the paint. It's in the closet.",                             "progress": 0,  "total": 20,  "interest": 3, "phase": "new"},
    {"name": "Learn to cook three proper meals", "description": "Not just pasta. Real meals.",                                            "progress": 5,  "total": 30,  "interest": 6, "phase": "new"},
]

def init_projects(state):
    for p in STARTING_PROJECTS:
        state['projects'][p['name']] = dict(p)

def project_bar(p):
    pct = int(p['progress'] / p['total'] * 20)
    filled = c('█' * pct, CYAN)
    empty  = c('░' * (20 - pct), DIM)
    return f"[{filled}{empty}] {p['progress']}/{p['total']}"

def work_on_project(state):
    if not state['projects']:
        narrate("You don't have any active projects right now.")
        return
    projects = list(state['projects'].items())
    options  = [f"{name}  {project_bar(p)}" for name, p in projects]
    options.append(c("Start something new", DIM))
    choice = choose("Which project?", options, allow_cancel=True)
    if choice == -1:
        return
    if choice == len(projects):
        if len(state['projects']) >= 6:
            narrate("You already have a lot going. (You start it anyway in your head.)")
            return
        available = [p for p in NEW_PROJECTS if p['name'] not in state['projects']]
        if not available:
            narrate("You can't think of anything new right now.")
            return
        new_p = random.choice(available)
        state['projects'][new_p['name']] = dict(new_p)
        event("NEW PROJECT", new_p['name'], BCYAN)
        narrate(new_p['description'])
        log(state, f"New project: {new_p['name']}")
        return
    name, project = projects[choice]
    cost = 2 if project['interest'] >= 7 else 3
    if not spend_focus(state, cost, f"project: {name}"):
        narrate("You sit down to work on it. An hour later, you've done nothing. It's not laziness. You just couldn't get in.")
        return
    gain = random.randint(5, 15)
    if state['hyperfocus_active'] and state['hyperfocus_subject'] and name.lower() in state['hyperfocus_subject'].lower():
        gain = random.randint(20, 40)
        narrate("You're in the zone. REALLY in the zone. Hours pass.")
    elif project['interest'] >= 7:
        gain = random.randint(8, 18)
    project['progress'] = min(project['total'], project['progress'] + gain)
    project['phase'] = 'active'
    print()
    print(f"  {c(name, BOLD)}  {project_bar(project)}")
    if project['progress'] >= project['total']:
        print()
        slow(f"  You finished: {name}.", (BGREEN, BOLD))
        narrate("It feels good. Quietly, privately good.")
        state['stats']['projects_finished'] += 1
        state['achievements'].append(f"Finished: {name}")
        log(state, f"Project completed: {name}")
        del state['projects'][name]
        reduce_burnout(state, 1, "project completed")

# ─────────────────────────────────────────────
#  DAILY EVENTS
# ─────────────────────────────────────────────

MORNING_EVENTS = [
    "You woke up before your alarm and immediately forgot why that felt important.",
    "The alarm went off. You hit snooze. Three times. You know what that means.",
    "You woke up at 4am with a thought and couldn't get back to sleep.",
    "A dream left you feeling strange. You can't remember it.",
    "Morning. The light is okay today.",
    "You forgot to buy coffee. This is going to matter more than it should.",
    "You slept through two alarms. You're already behind and the day hasn't started.",
    "You woke up and lay there for twenty minutes before moving.",
    "Surprisingly: you feel okay.",
    "Your brain started at full speed the moment your eyes opened. Not in a good way.",
    "You had a good night. You almost trust it.",
    "The first thought you had was something you forgot to do last week.",
]

SMALL_VICTORIES = [
    "You replied to an email that had been sitting for six days. It took four minutes.",
    "You found the thing you lost last week. It was where you left it.",
    "You took your medication without forgetting. First time this week.",
    "You made an actual meal instead of cereal.",
    "You went to sleep before midnight.",
    "You did the one thing you'd been dreading. It took twelve minutes.",
    "You said no to something and didn't feel guilty about it. Or only a little.",
    "You called someone back the same day.",
    "You noticed the dishes needed doing and you did them and didn't make it a whole thing.",
    "You got outside for ten minutes. The air was good.",
    "You didn't lose your keys today.",
    "You remembered something you were supposed to remember.",
]

HARD_MOMENTS = [
    "You stood in the kitchen for five minutes unable to decide what to do next.",
    "You started three things and finished none of them.",
    "Someone asked you a simple question and your mind went completely blank.",
    "You lost your keys again. You always lose your keys.",
    "You spent two hours doing something that wasn't on any list.",
    "You meant to leave thirty minutes ago.",
    "You forgot an appointment. Not a crucial one. But still.",
    "You said you'd do something and then just... didn't.",
    "You read the same paragraph four times.",
    "The thing you were going to do kept not getting started.",
    "You spent the day reacting instead of doing.",
    "You knew what you needed to do. You did something else instead.",
]

INTRUSIVE_THOUGHTS = [
    "Did you leave the stove on?",
    "That thing you said at that party three years ago.",
    "What if you're actually bad at your job and everyone already knows?",
    "The thing you were supposed to do that you still haven't done.",
    "That sound the car made last week.",
    "What if something happened to someone you love and you wouldn't know?",
    "You need to do a thing. What was the thing?",
    "The feeling that you've forgotten something important.",
    "That person you should have called.",
    "Is this just who you are?",
]

def morning_scene(state):
    """Day header — this is the one place we clear the screen."""
    clear()
    day_name = DAY_NAMES[get_day_of_week(state)]
    header(f"DAY {state['day']}  ·  {day_name}  ·  Week {state['week']}")
    print()

    # Status row
    print(f"  {c('MONEY', DIM)}  {money_color(state['money'])}   "
          f"{c('RENT IN', DIM)} {c(str(state['rent_due_in'])+'d', YELLOW if state['rent_due_in'] < 5 else WHITE)}")
    burnout_text = f"({round(state['burnout'], 1)}/10)"
    print(
        f"  {c('BURNOUT', DIM)}  "
        f"{burnout_color(state['burnout'])}  "
        f"{c(burnout_text, DIM)}"
    )
    print(f"  {c('FOCUS',   DIM)}  {focus_bar(state['focus'])}  {c(f'({state['focus']}/10)', DIM)}")
    if state['job'] is None:
        print(f"  {c('WORK', DIM)}  {c('no job', BRED)}")
    elif state['work_relationship'] <= 3:
        print(f"  {c('WORK', DIM)}  {c('relationship strained', YELLOW)}")
    if state['hyperfocus_active']:
        print(f"  {c('◆ HYPERFOCUS', BMAGENTA)}  {c(state['hyperfocus_subject'], MAGENTA)}")
    if state['sensory_state'] > 0:
        label = 'OVERLOADED' if state['sensory_state'] == 2 else 'elevated'
        print(f"  {c('⚡ SENSORY', YELLOW)}  {c(label, BRED if state['sensory_state']==2 else YELLOW)}")
    if state['medication'] and state['medication_days_remaining'] <= 3:
        print(f"  {c('⚕ MEDICATION', CYAN)}  {c(f'{state['medication_days_remaining']} days left', YELLOW)}")
    print()
    hr('─', DIM)

    # Morning narrative
    narrate(random.choice(MORNING_EVENTS))

    if random.random() < 0.2:
        thought = random.choice(INTRUSIVE_THOUGHTS)
        print()
        print(c(f"  ('{thought}')", DIM, ITALIC))

def daily_small_event(state):
    if state['burnout'] >= 8:
        event("TODAY", random.choice(HARD_MOMENTS), YELLOW)
        gain_burnout(state, 0.1)
        state['stats']['hard_days'] += 1
    elif state['focus'] >= 7 and random.random() < 0.5:
        event("TODAY", random.choice(SMALL_VICTORIES), BGREEN)
        reduce_burnout(state, 0.5, "small victory")
        state['stats']['good_days'] += 1
    elif random.random() < 0.4:
        event("TODAY", random.choice(HARD_MOMENTS), DIM)
        state['stats']['hard_days'] += 1
    else:
        event("TODAY", random.choice(SMALL_VICTORIES), GREEN)
        state['stats']['good_days'] += 1

# ─────────────────────────────────────────────
#  ACTION FUNCTIONS  (no clear() inside any of these)
# ─────────────────────────────────────────────

def view_obligations(state):
    section("WHAT'S SITTING ON YOU", BWHITE)
    if not state['obligations']:
        narrate("Nothing urgent right now. Enjoy it. It won't last.")
        return
    sorted_obs = sorted(state['obligations'], key=lambda x: (-x['urgency'], x['due_in']))
    for ob in sorted_obs:
        status = c("OVERDUE", BRED, BOLD) if ob['overdue'] else c(f"due in {ob['due_in']}d", DIM)
        mark   = urgency_mark(ob['urgency'], ob['overdue'])
        print(f"  {mark} {ob['text']}  {status}")
    print()
    print(c(f"  ({len(state['obligations'])} things. There will be more.)", DIM))
    if any(o['due_in'] <= 2 for o in state['obligations']):
        warn("Some of these are very soon.")

def tackle_obligation(state):
    if not state['obligations']:
        narrate("Nothing to tackle right now.")
        return
    section("TACKLE AN OBLIGATION", BWHITE)
    sorted_obs = sorted(state['obligations'], key=lambda x: (-x['urgency'], x['due_in']))
    options = []
    for ob in sorted_obs:
        status = c("OVERDUE", BRED) if ob['overdue'] else c(f"{ob['due_in']}d", DIM)
        mark   = '!!!' if ob['urgency']>=3 else ('!!' if ob['urgency']==2 else '·')
        options.append(f"{mark} {ob['text']}  [{status}]")
    choice = choose("Which one?", options, allow_cancel=True)
    if choice == -1:
        return
    ob   = sorted_obs[choice]
    cost = 2 + ob['urgency']
    narrate(f"You sit down to: {ob['text']}")
    if not spend_focus(state, cost, ob['text']):
        narrate("You open everything you need. You sit there. Nothing happens.")
        narrate("It's not that you don't want to. Your brain just won't go.")
        gain_burnout(state, 0.3, "failed obligation")
        return
    if random.random() < 0.2:
        narrate("It was more complicated than it looked. But you did it.")
        spend_focus(state, 1, "complexity surprise")
    if ob['overdue']:
        good(f"Done (late): {ob['text']}")
        state['stats']['bills_paid_late'] += 1
    else:
        good(f"Done: {ob['text']}")
        state['stats']['bills_paid_on_time'] += 1
    state['obligations'] = [o for o in state['obligations'] if o is not ob]
    reduce_burnout(state, 0.5, "completed obligation")
    log(state, f"Obligation done: {ob['text']}")

def rest(state):
    section("REST", WHITE)
    options = [
        "Lie on the couch and stare at the ceiling",
        "Watch something comfortable",
        "Go for a walk",
        "Take a bath or shower (the long kind)",
        "Listen to music and do nothing else",
        "Nap",
    ]
    effects = [
        (1,   0.5, "You needed that. You didn't know how much."),
        (0.5, 0.2, "Comfort. Your brain gets quieter."),
        (1,   0.8, "Something about moving helps."),
        (1.5, 0.7, "The warmth helps. You feel more human."),
        (1,   0.6, "You just existed for a while. That's underrated."),
        (1,   1.0, "Sleep is real medicine."),
    ]
    choice = choose("How do you rest?", options)
    focus_gain, burnout_red, quote = effects[choice]
    state['focus'] = min(10, state['focus'] + focus_gain)
    reduce_burnout(state, burnout_red, "rest")
    good(quote)
    log(state, f"Rested: {options[choice]}")

def connect_with_someone(state):
    if not state['relationships']:
        narrate("There's no one to reach out to right now.")
        return
    section("CONNECT", BMAGENTA)
    people  = list(state['relationships'].keys())
    options = []
    for name in people:
        rel  = state['relationships'][name]
        hbar = c('♥' * min(5, rel['closeness']//2), MAGENTA) + c('·' * (5 - min(5, rel['closeness']//2)), DIM)
        flag = c("  (needs attention)", YELLOW) if rel['needs_attention'] else ""
        options.append(f"{name} — {rel['type']}  {hbar}{flag}")
    choice = choose("Who do you reach out to?", options, allow_cancel=True)
    if choice == -1:
        return
    name = people[choice]
    rel  = state['relationships'][name]
    cost = 1 if rel['closeness'] >= 7 else 2
    if not spend_focus(state, cost, f"connect with {name}"):
        narrate(f"You meant to reach out to {name}. You opened your phone. You closed it again.")
        return
    rel['closeness'] = min(10, rel['closeness'] + 1)
    rel['last_seen']  = 0
    rel['needs_attention'] = False
    moments = {
        "partner":   [f"You and {name} sit together without agenda. It's enough.",
                      f"{name} tells you something funny. You laugh until it hurts.",
                      f"You tell {name} something true about yourself. They listen."],
        "friend":    [f"You and {name} talk for two hours about nothing important.",
                      f"{name} gets it today. Really gets it.",
                      f"You feel less alone after talking to {name}."],
        "family":    [f"It's a good call with {name}. Better than expected.",
                      f"{name} says something offhand that actually helps.",
                      f"You feel guilty about not calling more. But also glad you did."],
        "therapist": [f"The session with {name} is hard but useful.",
                      f"{name} asks a question you'll be thinking about for days.",
                      f"You leave {name}'s office feeling scraped clean. In a good way, mostly."],
    }
    moment_list = moments.get(rel['type'], [f"Time with {name} helps."])
    good(random.choice(moment_list))
    reduce_burnout(state, 0.5, f"connection with {name}")
    log(state, f"Connected with {name}")

def check_finances(state):
    section("MONEY", BGREEN)
    print(f"  Balance:   {money_color(state['money'])}")
    print(f"  Daily pay: {c('$'+str(DAILY_PAY), GREEN)} (work days)")
    rent_color = BRED if state['rent_due_in'] < 5 else YELLOW if state['rent_due_in'] < 10 else WHITE
    print(f"  Rent due:  {c('$'+str(state['rent_amount']), WHITE)} in {c(str(state['rent_due_in'])+'d', rent_color)}")
    if state['job'] is None:
        print(f"  Job:       {c('none', BRED)}")
    else:
        wr_bar = c('█' * state['work_relationship'], GREEN) + c('░' * (10 - state['work_relationship']), DIM)
        print(f"  Work rel:  {wr_bar}")
    if state['money'] < state['rent_amount']:
        warn("Not enough for rent right now.")

def view_journal(state):
    section("RECENT JOURNAL", DIM)
    if not state['journal']:
        pr(c("  Nothing yet.", DIM))
        return
    recent = state['journal'][-20:]
    for entry in recent:
        print(c(f"  {entry}", DIM))

def view_relationships(state):
    section("YOUR PEOPLE", BMAGENTA)
    for name, rel in state['relationships'].items():
        cl   = rel['closeness']
        hbar = c('♥' * min(5, cl//2), MAGENTA) + c('·' * (5 - min(5, cl//2)), DIM)
        last = c(f"seen {rel['last_seen']}d ago", DIM) if rel['last_seen'] > 0 else c("recent", GREEN)
        flag = c("  ← needs attention", YELLOW) if rel['needs_attention'] else ""
        print(f"  {c(name, BOLD)}  [{rel['type']}]  {hbar}  {last}{flag}")
        print(c(f"    {rel['note']}", DIM))
        print()

def view_projects(state):
    section("PROJECTS", BCYAN)
    if not state['projects']:
        pr(c("  Nothing in progress.", DIM))
        return
    for name, p in state['projects'].items():
        print(f"  {c(name, BOLD)}")
        print(f"  {project_bar(p)}")
        print(c(f"  {p['description']}", DIM))
        print()

def do_something_impulsive(state):
    section("DO SOMETHING IMPULSIVE", YELLOW)
    options_data = [
        ("Spend $40 on something online at 2am",              -40, 0,  1,   "You bought it. You don't regret it yet."),
        ("Reorganize your entire bookshelf for three hours",    0, -2,  0.5, "It's perfect now. Nothing else got done."),
        ("Text someone you haven't talked to in years",         0, -1,  0.5, "They responded! And now there's a conversation."),
        ("Research a trip you probably won't take",             0, -1,  0.3, "The planning is the fun part."),
        ("Watch 6 hours of something",                          0, -2,  0.5, "Worth it. Totally worth it. Probably."),
        ("Start decluttering and stop halfway",                 0, -1,  0.2, "The apartment is now in worse shape than before."),
        ("Make an elaborate list of everything you need to do", 0, -2,  0.3, "The list itself feels like progress. It's not, but it feels like it."),
        ("Spend two hours reading about a random historical event", 0, -1, 0.5, "You know a lot about the Emu War now."),
    ]
    choices = [o[0] for o in options_data]
    choice  = choose("You feel the urge to...", choices, allow_cancel=True)
    if choice == -1:
        return
    desc, money_chg, focus_chg, burnout_red, result = options_data[choice]
    state['money'] += money_chg
    state['focus'] = max(0, min(10, state['focus'] + focus_chg))
    reduce_burnout(state, burnout_red, "impulsive thing")
    narrate(result)
    log(state, f"Impulsive: {desc}")

# ─────────────────────────────────────────────
#  END OF DAY
# ─────────────────────────────────────────────

def end_of_day(state):
    print()
    hr('─', DIM)
    print(c("  — end of day —", DIM))
    hr('─', DIM)

    work_day_income(state)
    tick_obligations(state)
    maybe_add_obligation(state)
    tick_relationships(state)
    tick_bills(state)
    advance_hyperfocus(state)
    if state['player_type'] == 'audhd':
        check_sensory_state(state)

    # Momentum
    if state['focus'] >= 7:
        state['momentum'] = min(5, state['momentum'] + 0.5)
    elif state['focus'] <= 3:
        state['momentum'] = max(-5, state['momentum'] - 0.3)
    else:
        state['momentum'] *= 0.9

    state['day'] += 1
    state['stats']['days_survived'] += 1
    if state['day'] % 7 == 1:
        state['week'] += 1
        narrate(f"Another week gone. Week {state['week']}.")

    roll_focus(state)

    if random.random() < 0.3:
        relationship_encounter(state)

    check_hyperfocus_trigger(state)

    # Prompt before new day clears screen
    print()
    press_enter("── press enter for tomorrow ──")

# ─────────────────────────────────────────────
#  WEEKLY REVIEW
# ─────────────────────────────────────────────

WEEKLY_REFLECTIONS = [
    "Another week. You're still here. That's something.",
    "It wasn't what you planned. It never is.",
    "Some of it was good. Some of it was really hard.",
    "You kept going. Even when you didn't want to.",
    "The week had its moments.",
    "You survived this one too.",
    "It went the way it went. Next week is different.",
]

def weekly_review(state):
    if state['day'] % 7 != 1:
        return
    clear()
    header(f"END OF WEEK {state['week'] - 1}")
    print()
    slow("  " + random.choice(WEEKLY_REFLECTIONS), (ITALIC,))
    print()
    print(f"  {c('Projects active:', DIM)}     {len(state['projects'])}")
    print(f"  {c('Things outstanding:', DIM)}  {len(state['obligations'])}")
    print(f"  {c('Money:', DIM)}               {money_color(state['money'])}")
    print(f"  {c('Burnout:', DIM)}             {burnout_color(state['burnout'])}")
    print()
    if state['burnout'] >= 6:
        warn("This week took a lot. Rest this weekend if you can.")
    elif state['burnout'] < 3:
        good("You made it through in reasonably okay shape.")
    press_enter()

# ─────────────────────────────────────────────
#  MAIN GAME LOOP
# ─────────────────────────────────────────────

def action_menu(state):
    """The persistent action menu — printed fresh each time you pick something,
    but the screen is NOT cleared after actions. Output accumulates."""
    print()
    hr('─', DIM)
    f = state['focus']
    print(f"  {c('FOCUS', DIM)} {focus_bar(f)} {c(f'({f}/10)', DIM)}  "
          f"{c('BURNOUT', DIM)} {burnout_color(state['burnout'])}")
    hr('─', DIM)

    options = [
        f"{c('Look at',DIM)} what's piling up",
        f"Tackle {c('one obligation',YELLOW)}",
        f"Work on {c('a project',CYAN)}",
        f"Connect with {c('someone',MAGENTA)}",
        f"{c('Do something impulsive',YELLOW)}",
        f"{c('Rest',GREEN)}",
        f"Check {c('finances',BGREEN)}",
        f"View {c('relationships',MAGENTA)}",
        f"View {c('projects',CYAN)}",
        f"Read {c('journal',DIM)}",
        c("End the day",DIM),
        c("Save and quit",DIM),
    ]
    return choose("What do you do?", options)

def main_loop(state):
    while True:
        morning_scene(state)
        daily_small_event(state)

        max_actions = max(1, min(3, state['focus'] // 2))
        actions_today = 0

        while True:
            choice = action_menu(state)

            if   choice == 0:  view_obligations(state)
            elif choice == 1:  tackle_obligation(state);    actions_today += 1
            elif choice == 2:  work_on_project(state);      actions_today += 1
            elif choice == 3:  connect_with_someone(state); actions_today += 1
            elif choice == 4:  do_something_impulsive(state); actions_today += 1
            elif choice == 5:  rest(state);                 actions_today += 1
            elif choice == 6:  check_finances(state)
            elif choice == 7:  view_relationships(state)
            elif choice == 8:  view_projects(state)
            elif choice == 9:  view_journal(state)
            elif choice == 10:
                break
            elif choice == 11:
                save_game(state)
                narrate("Take care.")
                sys.exit(0)

            if state['focus'] <= 0:
                print()
                narrate("You're out of focus. The day is done whether you want it to be or not.")
                break

            if actions_today >= max_actions:
                print()
                narrate("You've done what you can. The rest of the day slides away.")
                break

        end_of_day(state)
        weekly_review(state)

        if check_game_over(state):
            break

# ─────────────────────────────────────────────
#  ENDINGS
# ─────────────────────────────────────────────

def check_game_over(state):
    if state['rent_due_in'] <= -30 and state['money'] < state['rent_amount']:
        clear()
        hr('═', BRED)
        slow("  You lost your housing.", (BRED, BOLD))
        hr('═', BRED)
        narrate_slow(
            "The eviction notice arrives on a Tuesday. "
            "It doesn't happen all at once — it happens slowly, then suddenly. "
            "You'd been managing. Or you thought you were managing."
        )
        print()
        narrate("This is one of the stories ADHD can tell. Not the only one.")
        print()
        show_stats(state)
        return True

    if state['job'] is None and state['money'] < 50:
        clear()
        hr('═', BRED)
        slow("  The money ran out.", (BRED, BOLD))
        hr('═', BRED)
        narrate_slow(
            "The savings ran out. The job is gone. "
            "You spend a day trying to figure out what to apply to. "
            "The forms feel impossible. The phone calls feel impossible. "
            "You know this isn't who you are. But it's who you are right now."
        )
        print()
        narrate("The story continues, even when the game pauses here.")
        print()
        show_stats(state)
        return True

    all_very_low = all(r['closeness'] <= 1 for r in state['relationships'].values())
    if all_very_low and state['day'] > 30:
        clear()
        hr('═', MAGENTA)
        slow("  The apartment is very quiet.", (MAGENTA, BOLD))
        hr('═', MAGENTA)
        narrate_slow(
            "You didn't mean for everyone to drift so far. "
            "Each time you meant to reach out, something got in the way. "
            "Mostly yourself."
        )
        print()
        narrate("Isolation isn't a choice. It's what happens when the gaps get too wide.")
        print()
        show_stats(state)
        return True

    return False

def show_stats(state):
    section("YOUR STORY SO FAR", BWHITE)
    s = state['stats']
    stats = [
        ("Days survived",          s['days_survived']),
        ("Projects finished",      s['projects_finished']),
        ("Good days",              s['good_days']),
        ("Hard days",              s['hard_days']),
        ("Hyperfocus episodes",    s['hyperfocus_episodes']),
        ("Burnout crashes",        s['burnout_crashes']),
        ("Bills paid on time",     s['bills_paid_on_time']),
        ("Connections deepened",   s['relationships_deepened']),
    ]
    for label, val in stats:
        print(f"  {c(label+':', DIM):<30} {c(str(val), BWHITE)}")
    if state['achievements']:
        print()
        print(c("  Things you finished:", GREEN))
        for a in state['achievements']:
            print(c(f"    · {a}", BGREEN))
    print()
    if yesno("Play again?"):
        return
    else:
        narrate("Thanks for playing. Take care of yourself.")
        sys.exit(0)

# ─────────────────────────────────────────────
#  INTRO & CHARACTER CREATION
# ─────────────────────────────────────────────

def intro():
    clear()
    hr('═', CYAN)
    print()
    slow("  THE ANCHOR'S HEARTH", (BWHITE, BOLD), delay=0.04)
    print()
    hr('═', CYAN)
    print()
    time.sleep(0.4)
    print(c("  A game about living with ADHD and AuDHD.", ITALIC))
    print()
    print(c("  Not a productivity app.", DIM))
    print(c("  Not a self-help tool.", DIM))
    print(c("  A story about what it actually feels like.", DIM))
    print()
    press_enter()

    clear()
    narrate_slow(
        "Some days are fine. Some days you lose three hours to a Wikipedia article about aqueducts. "
        "Some days you can't make a phone call that will take four minutes. "
        "You have things you want to do. You have things you need to do. "
        "You can't always tell which matters more, or when."
    )
    print()
    narrate_slow(
        "Attention is the currency here, not time. "
        "You will not be able to do everything. "
        "You will have to choose which problem gets ignored today."
    )
    print()
    press_enter()

def character_creation():
    clear()
    header("WHO ARE YOU?")
    print()
    name = input(c("  Your name: ", BWHITE)).strip() or "Alex"

    print()
    type_choice = choose(
        "How does your brain work?",
        [
            "ADHD — primarily attention and impulsivity",
            "AuDHD — ADHD and autism together (sensory sensitivities, masking, the works)",
        ]
    )
    player_type = "audhd" if type_choice == 1 else "adhd"

    if player_type == "audhd":
        narrate("AuDHD. Two neurotypes, one brain, double the interesting.")
        narrate("Sensory overload will be a factor. Masking costs energy. Some social situations will be harder.")
    else:
        narrate("ADHD. The attention goes where it wants, not always where you need it.")

    press_enter()

    clear()
    narrate("Before we begin — are you currently on medication for ADHD?")
    med_choice = choose("", [
        "Yes, and it generally helps",
        "I have a prescription but sometimes forget or run out",
        "No medication",
    ])

    state = new_game()
    state['player_name'] = name
    state['player_type'] = player_type

    if med_choice == 0:
        state['medication'] = True
        state['medication_days_remaining'] = 20
        good("Medication on board. It helps, though not as much as people expect.")
    elif med_choice == 1:
        state['medication'] = True
        state['medication_days_remaining'] = 8
        good("You have some medication. You'll need to refill it.")
    else:
        state['medication'] = False
        narrate("No medication. Everything runs on willpower and luck.")

    press_enter()

    clear()
    narrate("One more thing. Everyone has an anchor — something that helps them come back.")
    narrate("What's yours?")
    anchor_choice = choose("", [
        "A person (a partner, friend, or family member)",
        "A creative thing (music, art, writing, making stuff)",
        "A physical place (a corner, a café, a park)",
        "A routine (even a broken one)",
        "Honestly, I'm not sure yet",
    ])
    anchors = ["a person", "making things", "a place", "a routine", "something you haven't found yet"]
    state['anchors'].append(anchors[anchor_choice])
    good(f"Your anchor: {anchors[anchor_choice]}.")
    narrate("It won't solve everything. Nothing solves everything. But it helps.")

    press_enter()
    return state

def game_start_scene(state):
    clear()
    hr('═', CYAN)
    print()
    slow(f"  {state['player_name'].upper()}", (BWHITE, BOLD))
    slow(f"  7:43am on a Monday.", (DIM,))
    print()
    time.sleep(0.5)

    narrate(
        "You are awake. This is a real accomplishment because it's Monday "
        "and Monday has never not been complicated."
    )
    narrate(
        "Your phone has: two unread texts, one missed call from a number you don't recognize, "
        "and a notification from your bank that you've decided not to look at right now."
    )
    narrate("Work starts in an hour. You have not eaten. The dishes are still from Thursday.")

    choice = choose(
        "What's the first thing you do?",
        [
            "Check your phone",
            "Make coffee (if you have any)",
            "Lie there for five more minutes",
            "Just get up and start moving",
        ]
    )
    responses = [
        "The texts are from Sam and an unknown number. The unknown number left no voicemail. You will think about this for longer than you should.",
        "You're out of coffee. You forgot to buy it. You stand in the kitchen for a moment processing this.",
        "Twelve minutes later you are still lying there but you needed it.",
        "You're up. Moving. The momentum might hold if nothing interrupts it.",
    ]
    narrate(responses[choice])
    narrate("The day begins the way days begin: imperfectly, with intention.")

    init_projects(state)
    add_obligation(state, "Reply to Sam's text from yesterday",    1, 3)
    add_obligation(state, "Find out who called (no voicemail)",    1, 5)
    add_obligation(state, "Do the dishes",                          1, 4)
    add_obligation(state, "Submit last week's timesheet",           2, 2)

    press_enter()

# ─────────────────────────────────────────────
#  TITLE SCREEN
# ─────────────────────────────────────────────

def title_screen():
    clear()
    hr('═', CYAN)
    print()
    print(c("  THE ANCHOR'S HEARTH".center(WIDTH), BWHITE, BOLD))
    print()
    hr('═', CYAN)
    print()
    save_exists = os.path.exists(SAVE_FILE)
    options = ["New Game"]
    if save_exists:
        options.append("Continue")
    options.append("Quit")
    choice = choose("", options)
    if options[choice] == "New Game":
        if save_exists:
            if yesno("Start a new game? (This will overwrite your save.)"):
                os.remove(SAVE_FILE)
                return "new"
            else:
                return "continue"
        return "new"
    elif options[choice] == "Continue":
        return "continue"
    else:
        sys.exit(0)

# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

def main():
    action = title_screen()
    if action == "new":
        intro()
        state = character_creation()
        game_start_scene(state)
        roll_focus(state)
    else:
        state = load_game()
        if not state:
            pr(c("Save not found. Starting new game.", YELLOW))
            time.sleep(1.5)
            intro()
            state = character_creation()
            game_start_scene(state)
            roll_focus(state)
        else:
            good(f"Welcome back, {state['player_name']}. Day {state['day']}.")
            press_enter()
    try:
        main_loop(state)
    except KeyboardInterrupt:
        print()
        pr(c("(Interrupted.)", DIM))
        if yesno("Save before quitting?"):
            save_game(state)
        narrate("Take care.")

if __name__ == "__main__":
    main()