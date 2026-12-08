# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Typing tutor: spoken key echo, guided lessons, a typing test and a quiz."""

import random
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from ..common import (QuizView, Section, alert_label, body_label,
                      button_row, make_button, make_readable, sample_questions, set_a11y)
from ..content_typing import (KEY_NAMES, LESSONS, QUESTIONS,
                              TEST_SENTENCES)


def key_name(char):
    if char in KEY_NAMES:
        return KEY_NAMES[char]
    if char.isupper():
        return "capital " + char
    return char


def spoken_target(mode, text):
    if mode == "words":
        return text
    return ", ".join(key_name(c) for c in text)


class TypingView(Gtk.Box):
    """Type a target text. Each correct key is spoken; mistakes are rejected
    and the expected key is announced."""

    def __init__(self, section, title, mode, text, lesson_index=None,
                 is_test=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx
        self.title = title
        self.mode = mode
        self.target = text
        self.lesson_index = lesson_index
        self.is_test = is_test
        self.guard = False
        self.previous_length = 0
        self.keystrokes = 0
        self.errors = 0
        self.start_time = None
        self.done = False

        self.title_label = body_label(title, focusable=True)
        self.target_label = Gtk.Label(xalign=0)
        self.target_label.set_markup(
            "<span font_family='monospace' size='x-large'><b>%s</b></span>"
            % GLib.markup_escape_text(text))
        self.target_label.set_line_wrap(True)
        self.target_label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        make_readable(self.target_label)
        set_a11y(self.target_label, "Text to type: " + text)
        self.entry = Gtk.Entry()
        self.entry.set_width_chars(20)
        set_a11y(self.entry, "Type here",
                 "Type the text shown. Each correct key is spoken.")
        self.entry.connect("changed", self.on_changed)
        label = Gtk.Label.new_with_mnemonic("_Type here:")
        label.set_mnemonic_widget(self.entry)
        self.status = alert_label()

        buttons = button_row()
        buttons.pack_start(make_button(
            "_Hear the text", self.hear_target,
            "Hear the text you need to type"), False, False, 0)
        buttons.pack_start(make_button(
            "Hear next _key", self.hear_next,
            "Hear which key to press next"), False, False, 0)
        buttons.pack_start(make_button("_Restart", self.restart),
                           False, False, 0)
        self.next_btn = make_button("Next _lesson", self.next_lesson)
        self.next_btn.set_no_show_all(True)
        self.retry_btn = make_button("Try _again", self.restart)
        self.retry_btn.set_no_show_all(True)
        self.exit_btn = make_button("Back to _menu",
                                    lambda *_: section.back())
        self.exit_btn.set_no_show_all(True)
        for b in (self.next_btn, self.retry_btn, self.exit_btn):
            buttons.pack_start(b, False, False, 0)

        for w in (self.title_label, self.target_label, label, self.entry,
                  self.status, buttons):
            self.pack_start(w, False, False, 0)
        self.intro()

    # -- speaking -----------------------------------------------------------
    def intro(self):
        what = "Typing test." if self.is_test else "Typing lesson."
        self.status.set_text("Type the text above. Press Alt H to hear it, "
                             "or Alt K to hear the next key.")
        self.ctx.tell("%s %s Type: %s. Start typing when you are ready." % (
            what, self.title, spoken_target(self.mode, self.target)))

    def hear_target(self, *_):
        self.ctx.speaker.say(spoken_target(self.mode, self.target),
                             force=True)
        self.entry.grab_focus()

    def hear_next(self, *_):
        typed = len(self.entry.get_text())
        if typed >= len(self.target):
            self.ctx.speaker.say("You have typed everything.", force=True)
        else:
            self.ctx.speaker.say("Next key: " + key_name(self.target[typed]),
                                 force=True)
        self.entry.grab_focus()

    # -- typing logic -------------------------------------------------------
    def correct_prefix_length(self, text):
        n = 0
        while n < len(text) and n < len(self.target) \
                and text[n] == self.target[n]:
            n += 1
        return n

    def on_changed(self, entry):
        if self.guard or self.done:
            return
        text = entry.get_text()
        added = len(text) - self.previous_length
        if added > 0 and self.start_time is None:
            self.start_time = time.monotonic()
        if added > 0:
            self.keystrokes += added
        good = self.correct_prefix_length(text)
        if good < len(text):
            # A wrong key (or text pasted past the target): reject it.
            self.errors += 1
            expected = self.target[good] if good < len(self.target) else None
            self.guard = True
            entry.set_text(self.target[:good])
            entry.set_position(-1)
            self.guard = False
            self.previous_length = good
            if expected is not None:
                message = "Wrong. Type %s." % key_name(expected)
            else:
                message = "That is the end of the text."
            self.status.set_text(message)
            self.ctx.tell(message)
            return
        self.previous_length = len(text)
        if added > 0:
            if self.ctx.settings.get("echo_keys"):
                self.ctx.speaker.say_char(key_name(text[-1]))
        elif added < 0:
            self.ctx.speaker.say_char("backspace", char_mode=False)
        if len(text) == len(self.target):
            self.complete()

    def complete(self):
        self.done = True
        elapsed = max(time.monotonic() - (self.start_time or time.monotonic()),
                      1.0)
        words = len(self.target) / 5.0
        wpm = round(words / (elapsed / 60.0))
        accuracy = round(100 * (self.keystrokes - self.errors) /
                         max(self.keystrokes, 1))
        accuracy = max(0, min(100, accuracy))
        message = ("Finished! You typed at %d words per minute with %d "
                   "percent accuracy, and made %d mistakes." %
                   (wpm, accuracy, self.errors))
        if accuracy >= 90:
            message += " Great accuracy!"
        else:
            message += " Try again and go a little slower to improve accuracy."
        if self.is_test:
            self.ctx.progress.record("Typing: Typing test", accuracy, 100)
        elif self.lesson_index is not None:
            self.ctx.progress.complete_lesson(self.title, accuracy)
        self.status.set_text(message)
        self.title_label.grab_focus()
        self.retry_btn.show()
        self.exit_btn.show()
        if self.lesson_index is not None and \
                self.lesson_index + 1 < len(LESSONS):
            self.next_btn.show()
        self.ctx.tell(message)

    def restart(self, *_):
        view = TypingView(self.section, self.title, self.mode, self.target,
                          self.lesson_index, self.is_test)
        self.section.open_activity(view, view.entry)

    def next_lesson(self, *_):
        self.section.open_lesson(self.lesson_index + 1)


class TypingSection(Section):
    key = "typing"
    title = "Typing"
    intro = ("Learn to touch type with spoken keys. Choose a lesson, "
             "the typing test, or the quiz.")

    def __init__(self, ctx):
        super().__init__(ctx)
        items = []
        for i, (name, _mode, _text) in enumerate(LESSONS):
            label = "Lesson %d: %s" % (i + 1, name)
            items.append((label.replace("_", "__"),
                          lambda i=i: self.open_lesson(i),
                          "Guided typing lesson with spoken keys"))
        items.append(("Typing _test", self.open_test,
                      "Type a sentence and get your speed and accuracy"))
        items.append(("_Quiz: typing knowledge", self.open_quiz,
                      "Questions about touch typing"))
        self.set_menu(self.intro, items)

    def open_lesson(self, index):
        name, mode, text = LESSONS[index]
        view = TypingView(self, "Lesson %d: %s" % (index + 1, name), mode,
                          text, lesson_index=index)
        self.open_activity(view, view.entry)

    def open_test(self):
        text = random.choice(TEST_SENTENCES[self.ctx.level])
        view = TypingView(self, "Typing test", "words", text, is_test=True)
        self.open_activity(view, view.entry)

    def open_quiz(self):
        self.open_activity(QuizView(
            self, "Typing quiz", lambda: sample_questions(QUESTIONS, 8)))
