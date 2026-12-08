# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Math app: practice by operation and a mixed quiz."""

import random

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..common import (Question, QuizView, Section, alert_label, body_label,
                      button_row, make_button, set_a11y)

OPERATIONS = [
    ("add", "_Addition"),
    ("sub", "_Subtraction"),
    ("mul", "_Multiplication"),
    ("div", "_Division"),
    ("mixed", "M_ixed practice"),
]
OP_NAMES = {"add": "Addition", "sub": "Subtraction",
            "mul": "Multiplication", "div": "Division", "mixed": "Mixed"}


def make_problem(op, level):
    """Return (display text, spoken text, integer answer)."""
    if op == "mixed":
        options = ["add", "sub", "mul", "div"]
        if level == 2:
            options += ["percent", "square"]
        op = random.choice(options)

    if op in ("add", "sub"):
        if level == 0:
            a, b = random.randint(1, 20), random.randint(1, 20)
        elif level == 1:
            a, b = random.randint(10, 99), random.randint(10, 99)
        else:
            a, b = random.randint(100, 999), random.randint(100, 999)
        if op == "add":
            return "%d + %d" % (a, b), "%d plus %d" % (a, b), a + b
        a, b = max(a, b), min(a, b)
        return "%d - %d" % (a, b), "%d minus %d" % (a, b), a - b

    if op in ("mul", "div"):
        if level == 0:
            a, b = random.randint(1, 5), random.randint(1, 10)
        elif level == 1:
            a, b = random.randint(2, 12), random.randint(2, 12)
        else:
            a, b = random.randint(11, 30), random.randint(2, 12)
        if op == "mul":
            return "%d × %d" % (a, b), "%d times %d" % (a, b), a * b
        product = a * b
        return ("%d ÷ %d" % (product, b), "%d divided by %d" % (product, b),
                a)

    if op == "percent":
        pct = random.choice([10, 20, 25, 50, 75])
        base = 20 * random.randint(1, 15)
        return ("%d%% of %d" % (pct, base), "%d percent of %d" % (pct, base),
                pct * base // 100)

    n = random.randint(2, 20)  # square
    return "%d²" % n, "%d squared" % n, n * n


def make_question(level):
    display, spoken, answer = make_problem("mixed", level)
    choices = {answer}
    spread = max(3, abs(answer) // 5)
    while len(choices) < 4:
        candidate = answer + random.choice([-1, 1]) * random.randint(1, spread)
        if candidate >= 0:
            choices.add(candidate)
    choices = list(choices)
    random.shuffle(choices)
    text = "What is %s?" % spoken
    return Question(text, [str(c) for c in choices], choices.index(answer),
                    "%s equals %d." % (spoken, answer))


class MathPractice(Gtk.Box):
    def __init__(self, section, op):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx
        self.op = op
        self.correct = 0
        self.total = 0
        self.answered = False
        self.problem = None

        self.score_label = body_label()
        self.problem_label = body_label(focusable=True)
        self.problem_label.set_markup("")
        self.entry = Gtk.Entry()
        self.entry.set_width_chars(12)
        set_a11y(self.entry, "Your answer", "Type your answer and press Enter")
        self.entry.connect("activate", self.on_enter)
        entry_label = Gtk.Label.new_with_mnemonic("Your _answer:")
        entry_label.set_mnemonic_widget(self.entry)
        row = button_row()
        row.pack_start(entry_label, False, False, 0)
        row.pack_start(self.entry, False, False, 0)
        self.feedback = alert_label()

        buttons = button_row()
        buttons.pack_start(make_button("_Check answer", self.check), False,
                           False, 0)
        buttons.pack_start(make_button("_Next problem", self.next_problem),
                           False, False, 0)
        buttons.pack_start(make_button("_Repeat problem", self.repeat),
                           False, False, 0)
        buttons.pack_start(make_button("Say my sc_ore", self.say_score),
                           False, False, 0)
        for w in (self.score_label, self.problem_label, row, self.feedback,
                  buttons):
            self.pack_start(w, False, False, 0)
        self.next_problem()

    def next_problem(self, *_):
        self.problem = make_problem(self.op, self.ctx.level)
        self.answered = False
        display, spoken, _answer = self.problem
        self.problem_label.set_markup(
            "<big><big><b>%s = ?</b></big></big>" % display.replace(
                "&", "&amp;"))
        set_a11y(self.problem_label, "What is %s?" % spoken)
        self.entry.set_text("")
        self.feedback.set_text("")
        self.update_score()
        self.entry.grab_focus()
        self.ctx.tell("What is %s?" % spoken)

    def repeat(self, *_):
        self.ctx.speaker.say("What is %s?" % self.problem[1], force=True)
        self.entry.grab_focus()

    def update_score(self):
        self.score_label.set_text("Correct: %d out of %d" % (self.correct,
                                                             self.total))

    def say_score(self, *_):
        self.ctx.speaker.say("You have %d correct out of %d." % (
            self.correct, self.total), force=True)

    def on_enter(self, *_):
        if self.answered:
            self.next_problem()
        else:
            self.check()

    def check(self, *_):
        if self.answered:
            return
        text = self.entry.get_text().strip()
        try:
            value = int(text)
        except ValueError:
            self.feedback.set_text("Please type a whole number.")
            self.ctx.tell("Please type a whole number.")
            self.entry.grab_focus()
            return
        answer = self.problem[2]
        self.answered = True
        self.total += 1
        if value == answer:
            self.correct += 1
            message = "Correct! Great job."
        else:
            message = "Not quite. %s is %d." % (self.problem[1], answer)
        self.ctx.progress.add_practice(
            "Math practice: " + OP_NAMES[self.op], int(value == answer))
        message += " Press Enter for the next problem."
        self.feedback.set_text(message)
        self.update_score()
        self.ctx.tell(message)


class MathSection(Section):
    key = "math"
    title = "Math"
    intro = "Practice math or take a quiz. Choose an activity."

    def __init__(self, ctx):
        super().__init__(ctx)
        items = []
        for op, label in OPERATIONS:
            items.append((label, lambda o=op: self.open_practice(o),
                          "Practice with unlimited problems"))
        items.append(("_Quiz: 10 math questions", self.open_quiz,
                      "A multiple choice math quiz with a score"))
        self.set_menu(self.intro, items)

    def open_practice(self, op):
        view = MathPractice(self, op)
        self.open_activity(view, view.entry)

    def open_quiz(self):
        self.open_activity(QuizView(
            self, "Math quiz",
            lambda: [make_question(self.ctx.level) for _ in range(10)]))
