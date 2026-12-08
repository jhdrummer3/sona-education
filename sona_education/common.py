# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Shared widgets and helpers: settings, progress, sections, quizzes, lessons."""

import json
import os
import random
import re
import weakref

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Atk", "1.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Atk, Gdk, GLib, Gtk  # noqa: E402

from .model import Question  # noqa: E402

LEVELS = [
    "Young learners (about ages 5 to 8)",
    "Middle learners (about ages 9 to 13)",
    "Advanced learners (ages 14 and up, including adults)",
]
LEVEL_SHORT = ["Young", "Middle", "Advanced"]


# --------------------------------------------------------------------------
# Persistence
# --------------------------------------------------------------------------
def data_dir():
    path = os.path.join(GLib.get_user_data_dir(), "sona-education")
    os.makedirs(path, exist_ok=True)
    return path


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def save_json(path, value):
    """Write atomically so a crash or power cut never corrupts saved data."""
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(value, fh, indent=2)
        os.replace(tmp, path)
    except OSError:
        pass


_READER = re.compile(r"(^|/)(linda|orca)([-.\d]*)(/|$)")


def _screen_reader_running():
    """True when Linda or Orca is running for this user. Only reads /proc, so
    it can never disturb the screen reader."""
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return False
    for pid in pids:
        try:
            if os.stat("/proc/" + pid).st_uid != os.getuid():
                continue
            with open("/proc/%s/cmdline" % pid, "rb") as fh:
                args = fh.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        # A Python program: "python3 -I -B /nix/store/x-linda-2026/..."
        for arg in args[:4]:
            if len(arg) < 300 and _READER.search(
                    re.sub(r"/nix/store/[a-z0-9]{32}-", "/", arg)):
                return True
    return False


THEMES = [
    ("standard", "_Standard colors"),
    ("dark", "High contrast: _white on black"),
    ("light", "High contrast: blac_k on white"),
    ("yellow", "High contrast: _yellow on black"),
]

DEFAULT_SETTINGS = {
    "speech": None,  # None = decide on first run (off with a screen reader)
    "rate": 0,
    "level": 1,
    "text_size": 16,
    "theme": "standard",
    "echo_keys": True,
    "announce_pages": True,
    "speech_checked": 2,
}


class Settings:
    """Per-user settings, saved to `directory` after every change.
    With directory=None nothing is written (guest mode)."""

    def __init__(self, directory=None):
        self.directory = directory
        self.values = dict(DEFAULT_SETTINGS)
        if directory:
            saved = load_json(os.path.join(directory, "settings.json"), {})
            if saved.pop("high_contrast", False) and "theme" not in saved:
                saved["theme"] = "dark"  # migrate the old on/off setting
            if saved and saved.get("speech_checked") != 2:
                # Older versions did not notice Linda, so decide again once.
                saved["speech"] = None
                saved["speech_checked"] = 2
            self.values.update(saved)
        if self.values["speech"] is None:
            # If a screen reader is running it already speaks, so avoid double speech.
            self.values["speech"] = not _screen_reader_running()

    def get(self, key):
        return self.values[key]

    def set(self, key, value):
        self.values[key] = value
        self.save()

    def reset(self):
        keep = self.values["level"]
        self.values = dict(DEFAULT_SETTINGS)
        self.values["speech"] = not _screen_reader_running()
        self.values["level"] = keep
        self.save()

    def save(self):
        if self.directory:
            save_json(os.path.join(self.directory, "settings.json"),
                      self.values)


class Progress:
    """Per-user progress: best quiz scores, practice totals, lessons done.
    Saved immediately after every change and again when the app exits."""

    def __init__(self, directory=None):
        self.directory = directory
        data = {}
        if directory:
            data = load_json(os.path.join(directory, "progress.json"), {})
        if "quizzes" not in data and "practice" not in data:
            data = {"quizzes": data}  # older flat format
        self.quizzes = data.get("quizzes", {})
        self.practice = data.get("practice", {})
        self.lessons = data.get("lessons", {})

    @property
    def entries(self):
        return self.quizzes

    def is_empty(self):
        return not (self.quizzes or self.practice or self.lessons)

    def record(self, name, score, total):
        """Keep the best result for a quiz or test."""
        old = self.quizzes.get(name)
        pct = round(100 * score / total) if total else 0
        if old is None or pct >= old["percent"]:
            self.quizzes[name] = {"score": score, "total": total,
                                  "percent": pct}
        self.save()

    def add_practice(self, name, correct, total=1):
        """Add to running practice totals (math and spelling practice)."""
        entry = self.practice.setdefault(name, {"correct": 0, "total": 0})
        entry["correct"] += correct
        entry["total"] += total
        self.save()

    def complete_lesson(self, name, accuracy):
        old = self.lessons.get(name, 0)
        self.lessons[name] = max(old, accuracy)
        self.save()

    def save(self):
        if self.directory:
            save_json(os.path.join(self.directory, "progress.json"),
                      {"quizzes": self.quizzes, "practice": self.practice,
                       "lessons": self.lessons})


# --------------------------------------------------------------------------
# Small widget helpers
# --------------------------------------------------------------------------
def set_a11y(widget, name=None, description=None):
    acc = widget.get_accessible()
    if acc is None:
        return
    if name:
        acc.set_name(name)
    if description:
        acc.set_description(description)


_rows = weakref.WeakSet()
_rows_vertical = False


def button_row():
    """A row of buttons that becomes a column when the text is large."""
    row = Gtk.Box(spacing=8)
    _rows.add(row)
    _turn(row)
    return row


def _turn(row):
    row.set_orientation(Gtk.Orientation.VERTICAL if _rows_vertical
                        else Gtk.Orientation.HORIZONTAL)


def fit_rows(text_size):
    global _rows_vertical
    _rows_vertical = text_size >= 22
    for row in list(_rows):
        _turn(row)


def set_group(box, name):
    """Name a group of controls, so readers say it when focus enters."""
    acc = box.get_accessible()
    acc.set_role(Atk.Role.PANEL)
    acc.set_name(name)


def make_button(label, callback=None, tooltip=None):
    button = Gtk.Button.new_with_mnemonic(label)
    if isinstance(button.get_child(), Gtk.Label):
        button.get_child().set_line_wrap(True)
        button.get_child().set_justify(Gtk.Justification.CENTER)
    if callback:
        button.connect("clicked", callback)
    if tooltip:
        button.set_tooltip_text(tooltip)
        set_a11y(button, description=tooltip)
    return button


def heading(text):
    label = Gtk.Label(xalign=0)
    label.set_markup("<b><big><big>%s</big></big></b>"
                     % GLib.markup_escape_text(text))
    label.set_line_wrap(True)
    label.get_accessible().set_role(Atk.Role.HEADING)
    set_a11y(label, text)
    return label


def make_readable(label):
    """Let the keyboard reach a label. GTK only gives a label the focus when
    it is selectable; then readers can also review it letter by letter."""
    label.set_selectable(True)
    label.set_can_focus(True)


def scroll_to_focus(scroller, box):
    """Keep the focused control on screen, which matters with large text."""
    box.set_focus_vadjustment(scroller.get_vadjustment())
    box.set_focus_hadjustment(scroller.get_hadjustment())


def announce(widget, text):
    """Ask the screen reader (Linda or Orca) to say something."""
    acc = widget.get_accessible()
    for signal, args in (("notification", (text, Atk.Live.ASSERTIVE))
                         if hasattr(Atk, "Live") else ("", ()),
                         ("announcement", (text,))):
        try:
            if signal:
                acc.emit(signal, *args)
                return
        except (TypeError, AttributeError):
            continue


def body_label(text="", focusable=False):
    label = Gtk.Label(label=text, xalign=0)
    label.set_line_wrap(True)
    label.set_max_width_chars(80)
    if focusable:
        make_readable(label)
    return label


def alert_label():
    """A message label. Reachable with Tab so it can be read again; pages
    announce new messages themselves with ctx.tell()."""
    return body_label("", focusable=True)


def letter(i):
    return "ABCDEFGH"[i]


# --------------------------------------------------------------------------
# Section: a page with a menu and one "activity" view at a time
# --------------------------------------------------------------------------
class Section(Gtk.Box):
    key = "section"
    title = "Section"
    intro = ""

    def __init__(self, ctx):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.ctx = ctx
        self.set_border_width(18)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.back_button = make_button(
            "_Back", lambda *_: self.back(),
            "Go back. Keyboard shortcut: Escape")
        top.pack_start(self.back_button, False, False, 0)
        top.pack_start(heading(self.title), True, True, 0)
        self.pack_start(top, False, False, 0)

        self.stack = Gtk.Stack()
        self.pack_start(self.stack, True, True, 0)

        self.menu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                spacing=10)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.add(self.menu_box)
        scroll_to_focus(scroller, self.menu_box)
        self.stack.add_named(scroller, "menu")
        self._activity = None
        self._holder = None
        self._first = None
        self._intro = self.intro

    # -- menu ---------------------------------------------------------------
    def set_menu(self, intro, items):
        """items: list of (mnemonic label, callback, tooltip)."""
        for child in self.menu_box.get_children():
            self.menu_box.remove(child)
        self._intro = intro
        self._first = None
        set_group(self.menu_box, intro or self.title)
        if intro:
            self.menu_box.pack_start(body_label(intro), False, False, 0)
        for label, callback, tip in items:
            button = make_button(label, lambda _b, cb=callback: cb(), tip)
            self.menu_box.pack_start(button, False, False, 0)
            if self._first is None:
                self._first = button
        self.menu_box.show_all()

    def show_menu(self):
        self.stack.set_visible_child_name("menu")
        if self._first is not None:
            self._first.grab_focus()
        if self.ctx.settings.get("announce_pages"):
            self.ctx.say("%s. %s" % (self.title, self._intro))

    # -- activities ---------------------------------------------------------
    def open_activity(self, widget, focus=None):
        if self._holder is not None:
            self.stack.remove(self._holder)
        self._activity = widget
        self._holder = Gtk.ScrolledWindow()
        self._holder.add(widget)
        scroll_to_focus(self._holder, widget)
        self.stack.add_named(self._holder, "activity")
        self._holder.show_all()
        self.stack.set_visible_child_name("activity")
        if focus is not None:
            focus.grab_focus()
        elif hasattr(widget, "start_focus"):
            widget.start_focus().grab_focus()

    def back(self):
        if self.stack.get_visible_child_name() == "activity":
            self.ctx.speaker.stop()
            self.show_menu()
        else:
            self.ctx.go_home()

    def on_show(self):
        self.show_menu()


class PageSection(Section):
    """A section without sub-activities (settings, progress)."""

    def back(self):
        self.ctx.go_home()

    def build(self):
        raise NotImplementedError

    def on_show(self):
        self.build()
        self.stack.set_visible_child_name("menu")
        self.ctx.say(self.title)


# --------------------------------------------------------------------------
# Quiz
# --------------------------------------------------------------------------
class QuizView(Gtk.Box):
    """Multiple choice quiz. `factory` returns a fresh list of Questions."""

    def __init__(self, section, title, factory):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx
        self.title = title
        self.factory = factory
        self.questions = factory()
        self.index = 0
        self.score = 0
        self.answered = False
        self.radios = []

        self.progress_label = body_label()
        self.question_label = body_label(focusable=True)
        self.choice_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                  spacing=6)
        self.feedback = alert_label()
        self.submit_btn = make_button("_Submit answer", self.on_submit,
                                      "Check the selected answer")
        self.next_btn = make_button("_Next question", self.on_next)
        self.next_btn.set_no_show_all(True)
        self.result_label = alert_label()
        self.result_label.set_no_show_all(True)
        self.retry_btn = make_button("Try _again", self.on_retry,
                                     "Start this quiz again with new questions")
        self.retry_btn.set_no_show_all(True)
        self.exit_btn = make_button("Back to _menu",
                                    lambda *_: section.back())
        self.exit_btn.set_no_show_all(True)

        for widget in (self.progress_label, self.question_label,
                       self.choice_box, self.feedback, self.submit_btn,
                       self.next_btn, self.result_label, self.retry_btn,
                       self.exit_btn):
            self.pack_start(widget, False, False, 0)
        self.connect("key-press-event", self.on_key)
        self.show_question()

    def start_focus(self):
        return self.question_label

    def on_key(self, _widget, event):
        """Number keys or letters choose an answer; Enter on one submits."""
        if event.state & (Gdk.ModifierType.CONTROL_MASK |
                          Gdk.ModifierType.MOD1_MASK):
            return False
        if self.answered or not self.choice_box.get_visible():
            return False
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if any(r.is_focus() for r in self.radios):
                self.on_submit()
                return True
            return False
        char = chr(Gdk.keyval_to_unicode(event.keyval) or 0).lower()
        for keys in ("12345678", "abcdefgh"):
            index = keys.find(char) if char else -1
            if 0 <= index < len(self.radios):
                self.radios[index].set_active(True)
                self.radios[index].grab_focus()
                return True
        return False

    def show_question(self):
        q = self.questions[self.index]
        self.answered = False
        n = len(self.questions)
        self.progress_label.set_text("Question %d of %d" % (self.index + 1, n))
        self.question_label.set_text(q.text)
        set_a11y(self.question_label, q.text)
        set_group(self.choice_box, q.text)
        for child in self.choice_box.get_children():
            self.choice_box.remove(child)
        self.radios = []
        # A hidden first member, so no real answer starts out selected.
        group = self.unchosen = Gtk.RadioButton()
        for i, choice in enumerate(q.choices):
            text = "%s. %s" % (letter(i), choice)
            radio = Gtk.RadioButton.new_with_label_from_widget(group, text)
            radio.get_child().set_line_wrap(True)
            self.radios.append(radio)
            self.choice_box.pack_start(radio, False, False, 0)
        self.choice_box.show_all()
        self.feedback.set_text("")
        self.choice_box.set_sensitive(True)
        self.submit_btn.show()
        self.next_btn.hide()
        self.question_label.grab_focus()
        spoken = "Question %d of %d. %s " % (self.index + 1, n, q.text)
        spoken += " ".join("%s: %s." % (letter(i), c)
                           for i, c in enumerate(q.choices))
        self.ctx.say(spoken)

    def on_submit(self, *_):
        q = self.questions[self.index]
        chosen = None
        for i, radio in enumerate(self.radios):
            if radio.get_active():
                chosen = i
        if chosen is None:
            self.feedback.set_text("Please choose an answer first.")
            self.ctx.tell("Please choose an answer first.")
            return
        self.answered = True
        if chosen == q.answer:
            self.score += 1
            message = "Correct! " + q.explanation
        else:
            message = "Not quite. The correct answer is %s: %s. %s" % (
                letter(q.answer), q.choices[q.answer], q.explanation)
        self.feedback.set_text(message.strip())
        self.choice_box.set_sensitive(False)
        self.submit_btn.hide()
        last = self.index == len(self.questions) - 1
        self.next_btn.set_label("See my _results" if last else "_Next question")
        self.next_btn.set_use_underline(True)
        self.next_btn.show()
        self.next_btn.grab_focus()
        self.ctx.tell(message)

    def on_next(self, *_):
        if self.index + 1 < len(self.questions):
            self.index += 1
            self.show_question()
        else:
            self.finish()

    def finish(self):
        total = len(self.questions)
        pct = round(100 * self.score / total)
        if pct >= 90:
            comment = "Excellent work!"
        elif pct >= 70:
            comment = "Good job! Keep practicing."
        else:
            comment = "Keep learning and try again. You can do it!"
        text = "%s finished. You scored %d out of %d, which is %d percent. %s" % (
            self.title, self.score, total, pct, comment)
        self.ctx.progress.record("%s: %s" % (self.section.title, self.title),
                                 self.score, total)
        for widget in (self.progress_label, self.question_label,
                       self.choice_box, self.feedback, self.submit_btn,
                       self.next_btn):
            widget.hide()
        self.result_label.set_text(text)
        self.result_label.show()
        self.retry_btn.show()
        self.exit_btn.show()
        self.result_label.grab_focus()
        self.ctx.say(text)

    def on_retry(self, *_):
        view = QuizView(self.section, self.title, self.factory)
        self.section.open_activity(view)


# --------------------------------------------------------------------------
# Lessons (text to read, with optional read aloud)
# --------------------------------------------------------------------------
class LessonView(Gtk.Box):
    """Shows one or more (title, text) lessons with read-aloud controls."""

    def __init__(self, section, lessons, extra=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx
        self.lessons = lessons
        self.index = 0

        self.counter = body_label()
        self.title_label = heading("")
        make_readable(self.title_label)
        self.text_view = Gtk.TextView()
        self.text_view.set_editable(False)
        self.text_view.set_cursor_visible(True)
        self.text_view.set_accepts_tab(False)
        self.text_view.set_wrap_mode(Gtk.WrapMode.WORD)
        self.text_view.set_left_margin(8)
        self.text_view.set_right_margin(8)
        set_a11y(self.text_view, "Lesson text")
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.set_min_content_height(220)
        scroller.add(self.text_view)

        buttons = button_row()
        self.prev_btn = make_button("_Previous", self.on_prev)
        self.next_btn = make_button("Ne_xt", self.on_next)
        read_btn = make_button("_Read aloud", self.on_read,
                               "Read the text aloud")
        stop_btn = make_button("S_top reading",
                               lambda *_: self.ctx.speaker.stop())
        for b in (self.prev_btn, self.next_btn, read_btn, stop_btn):
            buttons.pack_start(b, False, False, 0)
        if extra:
            buttons.pack_start(make_button(extra[0], lambda *_: extra[1]()),
                               False, False, 0)
        if len(lessons) == 1:
            self.prev_btn.set_no_show_all(True)
            self.next_btn.set_no_show_all(True)
            self.prev_btn.hide()
            self.next_btn.hide()
            self.counter.set_no_show_all(True)

        self.pack_start(self.counter, False, False, 0)
        self.pack_start(self.title_label, False, False, 0)
        self.pack_start(scroller, True, True, 0)
        self.pack_start(buttons, False, False, 0)
        self.show_lesson(speak=True)

    def start_focus(self):
        return self.title_label

    def show_lesson(self, speak=False):
        title, text = self.lessons[self.index]
        self.counter.set_text("Lesson %d of %d" % (self.index + 1,
                                                    len(self.lessons)))
        self.title_label.set_markup("<b><big><big>%s</big></big></b>"
                                    % GLib.markup_escape_text(title))
        set_a11y(self.title_label, title)
        buf = self.text_view.get_buffer()
        buf.set_text(text)
        buf.place_cursor(buf.get_start_iter())
        self.prev_btn.set_sensitive(self.index > 0)
        self.next_btn.set_sensitive(self.index < len(self.lessons) - 1)
        self.title_label.grab_focus()
        if speak:
            self.ctx.say("%s. Press Alt R to hear it read aloud." % title)

    def on_prev(self, *_):
        if self.index > 0:
            self.index -= 1
            self.show_lesson(speak=True)

    def on_next(self, *_):
        if self.index < len(self.lessons) - 1:
            self.index += 1
            self.show_lesson(speak=True)

    def on_read(self, *_):
        title, text = self.lessons[self.index]
        self.ctx.speaker.say("%s. %s" % (title, text), force=True)


def shuffled(question):
    """Return a copy of a question with its choices in random order."""
    correct = question.choices[question.answer]
    choices = list(question.choices)
    random.shuffle(choices)
    return Question(question.text, choices, choices.index(correct),
                    question.explanation)


def sample_questions(pool, count):
    pool = list(pool)
    random.shuffle(pool)
    return [shuffled(q) for q in pool[:count]]
