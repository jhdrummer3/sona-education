# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Writing app: free writing studio, writing tips, and a grammar quiz."""

import os
import random
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ..common import (LessonView, Section, alert_label, body_label,
                      button_row, make_button, QuizView, sample_questions, set_a11y)
from ..content_writing import GRAMMAR_QUESTIONS, PROMPTS, TIPS


class WritingStudio(Gtk.Box):
    def __init__(self, section):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.section = section
        self.ctx = section.ctx

        self.prompt_label = body_label(focusable=True)
        self.text_view = Gtk.TextView()
        self.text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.text_view.set_left_margin(8)
        self.text_view.set_right_margin(8)
        self.text_view.set_accepts_tab(False)
        set_a11y(self.text_view, "Writing area",
                 "Type your writing here. Use Tab to leave this area.")
        scroller = Gtk.ScrolledWindow()
        scroller.set_shadow_type(Gtk.ShadowType.IN)
        scroller.set_min_content_height(240)
        scroller.add(self.text_view)
        self.status = alert_label()

        buttons = button_row()
        for label, cb, tip in (
                ("_New prompt", self.new_prompt, "Get a different idea"),
                ("_Hear prompt", self.hear_prompt, "Hear the prompt"),
                ("Read my _writing", self.read_writing,
                 "Hear what you have written"),
                ("Word c_ount", self.word_count, "Count your words"),
                ("_Save", self.save, "Save your writing to your Documents"),
                ("_Clear", self.clear, "Erase your writing")):
            buttons.pack_start(make_button(label, cb, tip), False, False, 0)

        self.pack_start(self.prompt_label, False, False, 0)
        self.pack_start(scroller, True, True, 0)
        self.pack_start(buttons, False, False, 0)
        self.pack_start(self.status, False, False, 0)
        self.new_prompt(speak=False)
        self.clear_armed = False
        # Bring back unfinished writing, and keep it safe from now on.
        buf = self.text_view.get_buffer()
        buf.set_text(section.load_draft())
        buf.connect("changed", lambda *_: section.save_draft(self.text()))

    def text(self):
        buf = self.text_view.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)

    def new_prompt(self, *_, speak=True):
        self.prompt = random.choice(PROMPTS[self.ctx.level])
        self.prompt_label.set_text("Writing prompt: " + self.prompt)
        set_a11y(self.prompt_label, "Writing prompt: " + self.prompt)
        if speak:
            self.ctx.tell("Writing prompt: " + self.prompt)

    def hear_prompt(self, *_):
        self.ctx.speaker.say("Writing prompt: " + self.prompt, force=True)

    def read_writing(self, *_):
        text = self.text().strip()
        if not text:
            self.report("You have not written anything yet.")
            return
        self.ctx.speaker.say(text, force=True)

    def word_count(self, *_):
        self.clear_armed = False
        count = len(self.text().split())
        self.report("You have written %d %s." % (
            count, "word" if count == 1 else "words"))

    def clear(self, *_):
        if not self.clear_armed and self.text().strip():
            self.clear_armed = True
            self.report("Press Clear again to erase your writing.")
            return
        self.clear_armed = False
        self.text_view.get_buffer().set_text("")
        self.report("Your writing area is cleared.")
        self.text_view.grab_focus()

    def save(self, *_):
        text = self.text().strip()
        if not text:
            self.report("There is nothing to save yet.")
            return
        docs = (GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
                or os.path.expanduser("~"))
        folder = os.path.join(docs, "Sona Education")
        try:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(
                folder, time.strftime("writing-%Y%m%d-%H%M%S.txt"))
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("Prompt: %s\n\n%s\n" % (self.prompt, text))
        except OSError as err:
            self.report("Sorry, saving failed. %s" % err.strerror)
            return
        self.report("Saved to %s" % path)

    def report(self, message):
        self.status.set_text(message)
        self.ctx.tell(message)


class WritingSection(Section):
    key = "writing"
    title = "Writing"
    intro = ("Write stories, essays, and more. Choose an activity.")

    def draft_path(self):
        folder = self.ctx.settings.directory
        return os.path.join(folder, "draft.txt") if (
            folder and self.ctx.user) else None

    def load_draft(self):
        path = self.draft_path()
        if not path:
            return self.guest_draft
        try:
            with open(path, encoding="utf-8") as fh:
                return fh.read()
        except OSError:
            return ""

    def save_draft(self, text):
        path = self.draft_path()
        if not path:
            self.guest_draft = text
            return
        try:
            with open(path + ".tmp", "w", encoding="utf-8") as fh:
                fh.write(text)
            os.replace(path + ".tmp", path)
        except OSError:
            self.ctx.tell("Your writing could not be saved.")

    def __init__(self, ctx):
        super().__init__(ctx)
        self.guest_draft = ""
        self.set_menu(self.intro, [
            ("_Writing studio", self.open_studio,
             "Get a writing prompt and write your own text"),
            ("Writing _tips", self.open_tips,
             "Short lessons about better writing"),
            ("_Grammar and punctuation quiz", self.open_quiz,
             "Test your knowledge of writing"),
        ])

    def open_studio(self):
        studio = WritingStudio(self)
        self.open_activity(studio, studio.text_view)
        self.ctx.tell("Writing studio. %s. The writing area is ready." %
                     studio.prompt)

    def open_tips(self):
        self.open_activity(LessonView(self, TIPS))

    def factory(self):
        level = self.ctx.level
        pool = [q for lvl, q in GRAMMAR_QUESTIONS if lvl <= level]
        return sample_questions(pool, 8)

    def open_quiz(self):
        self.open_activity(QuizView(self, "Grammar quiz", self.factory))
