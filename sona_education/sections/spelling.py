# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Spelling app: hear a word, type it, with practice and quiz modes."""

import random

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..common import (Section, alert_label, body_label, button_row, make_button,
                      set_a11y)
from ..content_spelling import WORDS


def spell_out(word):
    return ", ".join(word.upper())


class SpellingView(Gtk.Box):
    """Practice mode is endless with hints; quiz mode has 10 words."""

    QUIZ_LENGTH = 10

    def __init__(self, section, quiz):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx
        self.quiz = quiz
        words = list(WORDS[self.ctx.level])
        random.shuffle(words)
        self.queue = words
        self.position = 0
        self.correct = 0
        self.attempted = 0
        self.current = None
        self.answered = False
        self.finished = False

        self.info = body_label(focusable=True)
        self.entry = Gtk.Entry()
        self.entry.set_width_chars(24)
        set_a11y(self.entry, "Type the spelling of the word",
                 "Type the word you heard, then press Enter")
        self.entry.connect("activate", self.on_enter)
        label = Gtk.Label.new_with_mnemonic("Type the _word:")
        label.set_mnemonic_widget(self.entry)
        row = button_row()
        row.pack_start(label, False, False, 0)
        row.pack_start(self.entry, False, False, 0)
        self.feedback = alert_label()

        buttons = button_row()
        buttons.pack_start(make_button("_Check spelling", self.check),
                           False, False, 0)
        buttons.pack_start(make_button("_Hear word again", self.hear_word),
                           False, False, 0)
        buttons.pack_start(make_button("Hear _sentence", self.hear_sentence,
                                       "Hear the word used in a sentence"),
                           False, False, 0)
        self.skip_btn = make_button("S_kip word", self.skip)
        buttons.pack_start(self.skip_btn, False, False, 0)
        if not quiz:
            buttons.pack_start(make_button(
                "Spell _it for me", self.spell_for_me,
                "Hear the correct spelling letter by letter"), False, False, 0)
        self.exit_btn = make_button("Back to _menu",
                                    lambda *_: section.back())
        self.exit_btn.set_no_show_all(True)
        self.retry_btn = make_button("Try _again", self.retry)
        self.retry_btn.set_no_show_all(True)

        for w in (self.info, row, self.feedback, buttons, self.retry_btn,
                  self.exit_btn):
            self.pack_start(w, False, False, 0)
        self.row = row
        self.buttons = buttons
        self.next_word()

    def next_word(self):
        if self.quiz and self.attempted >= self.QUIZ_LENGTH:
            self.finish()
            return
        if self.position >= len(self.queue):
            random.shuffle(self.queue)
            self.position = 0
        self.current = self.queue[self.position]
        self.position += 1
        self.answered = False
        self.entry.set_text("")
        self.feedback.set_text("")
        if self.quiz:
            head = "Spelling quiz, word %d of %d." % (self.attempted + 1,
                                                      self.QUIZ_LENGTH)
        else:
            head = "Spelling practice. Correct so far: %d of %d." % (
                self.correct, self.attempted)
        self.info.set_text(head + " Listen to the word and type it.")
        set_a11y(self.info, head)
        self.entry.grab_focus()
        self.ctx.tell("%s Spell the word: %s." % (head, self.current[0]))

    def hear_word(self, *_):
        self.ctx.speaker.say("The word is: %s." % self.current[0], force=True)
        self.entry.grab_focus()

    def hear_sentence(self, *_):
        word, sentence = self.current
        self.ctx.speaker.say("%s. %s. %s." % (word, sentence, word),
                             force=True)
        self.entry.grab_focus()

    def spell_for_me(self, *_):
        self.ctx.speaker.say("%s is spelled: %s." % (
            self.current[0], spell_out(self.current[0])), force=True)

    def on_enter(self, *_):
        if self.answered:
            self.next_word()
        else:
            self.check()

    def skip(self, *_):
        if self.answered:
            self.next_word()
            return
        self.attempted += 1
        self.answered = True
        message = "Skipped. The word is %s, spelled %s. Press Enter for the " \
                  "next word." % (self.current[0], spell_out(self.current[0]))
        self.feedback.set_text(message)
        self.ctx.tell(message)

    def check(self, *_):
        if self.answered:
            return
        guess = self.entry.get_text().strip().lower()
        if not guess:
            self.ctx.tell("Please type the word first.")
            self.entry.grab_focus()
            return
        word = self.current[0]
        self.attempted += 1
        self.answered = True
        if not self.quiz:
            self.ctx.progress.add_practice("Spelling practice",
                                           int(guess == word))
        if guess == word:
            self.correct += 1
            message = "Correct! %s is spelled %s." % (word, spell_out(word))
        else:
            message = "Not quite. You typed %s. The correct spelling is %s: %s." % (
                spell_out(guess) if len(guess) < 20 else guess,
                word, spell_out(word))
        message += " Press Enter for the next word."
        self.feedback.set_text(message)
        self.ctx.tell(message)

    def finish(self):
        self.finished = True
        total = self.attempted
        pct = round(100 * self.correct / total) if total else 0
        text = "Spelling quiz finished. You spelled %d out of %d words " \
               "correctly, which is %d percent." % (self.correct, total, pct)
        self.ctx.progress.record("Spelling: Spelling quiz", self.correct,
                                 total)
        self.info.set_text(text)
        self.row.hide()
        self.buttons.hide()
        self.feedback.set_text("")
        self.retry_btn.show()
        self.exit_btn.show()
        self.info.grab_focus()
        self.ctx.tell(text)

    def retry(self, *_):
        view = SpellingView(self.section, True)
        self.section.open_activity(view, view.entry)


class SpellingSection(Section):
    key = "spelling"
    title = "Spelling"
    intro = "Listen to words and spell them. Choose an activity."

    def __init__(self, ctx):
        super().__init__(ctx)
        self.set_menu(self.intro, [
            ("_Practice spelling", lambda: self.open_view(False),
             "Endless practice with hints and spelling help"),
            ("_Quiz: spell 10 words", lambda: self.open_view(True),
             "A scored spelling test"),
        ])

    def open_view(self, quiz):
        view = SpellingView(self, quiz)
        self.open_activity(view, view.entry)
