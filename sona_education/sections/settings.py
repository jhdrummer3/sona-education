# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Settings and progress pages.

Settings are arranged in labelled groups. Each group is a GTK frame, which
screen readers announce by name when focus enters it, and every control
explains itself both on screen and to assistive technology. Every change is
applied and saved immediately and confirmed by speech.
"""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..common import (LEVELS, THEMES, PageSection, body_label, button_row, make_button,
                      set_a11y, set_group)

TEXT_SIZES = [("_Normal text", 16), ("_Large text", 22),
              ("E_xtra large text", 30)]
SIZE_NAMES = {16: "Normal", 22: "Large", 30: "Extra large"}

KEYBOARD_HELP = (
    "Keyboard help. Tab moves to the next control and Shift Tab moves back. "
    "Enter or Space presses a button. Arrow keys change a choice in a group "
    "of options. Escape goes back one step. Control Q quits. Hold Alt and "
    "press the underlined letter on any button to jump straight to it. "
    "F1 gives this help on any page. F5 repeats the last message. Control "
    "Home goes to the main menu. Control plus and Control minus change the "
    "text size. In a quiz, press 1 to 4 or A to D to choose an answer, then "
    "Enter to submit it.")


def group(title, description=None):
    """A named group of related controls. Returns (frame, inner box)."""
    frame = Gtk.Frame(label=title)
    frame.set_label_align(0.02, 0.5)
    set_a11y(frame, title, description)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_border_width(12)
    frame.add(box)
    return frame, box


class SettingsSection(PageSection):
    key = "settings"
    title = "Settings"
    first_focus = None

    def build(self):
        ctx = self.ctx
        settings = ctx.settings
        for child in self.menu_box.get_children():
            self.menu_box.remove(child)
        box = self.menu_box
        box.set_spacing(14)

        box.pack_start(body_label(
            "Every change is saved automatically for %s and spoken so you "
            "know it worked. Use Tab to move between groups." %
            ctx.user_label(), focusable=True), False, False, 0)
        first = None

        # ---- Learner level ------------------------------------------------
        frame, inner = group("Learner level",
                             "Choose the difficulty of the lessons")
        inner.pack_start(body_label(
            "This changes the math problems, reading passages, spelling "
            "words, writing prompts, and typing tests."), False, False, 0)
        radio_group = None
        for i, name in enumerate(LEVELS):
            radio = (Gtk.RadioButton.new_with_label(None, name)
                     if radio_group is None else
                     Gtk.RadioButton.new_with_label_from_widget(radio_group,
                                                                name))
            radio_group = radio_group or radio
            radio.set_active(i == ctx.level)
            radio.connect("toggled", self.on_level, i)
            inner.pack_start(radio, False, False, 0)
            if i == ctx.level:
                first = radio
        box.pack_start(frame, False, False, 0)

        # ---- Sound and speech ---------------------------------------------
        frame, inner = group("Sound and speech",
                             "Spoken feedback and voice speed")
        speech = Gtk.CheckButton.new_with_mnemonic("Spoken _feedback")
        speech.set_active(settings.get("speech"))
        speech.set_tooltip_text("Speak questions, answers, and results aloud")
        set_a11y(speech, "Spoken feedback",
                 "Speaks questions, answers and results aloud")
        speech.connect("toggled", self.on_speech)
        inner.pack_start(speech, False, False, 0)
        inner.pack_start(body_label(
            "Turn this off if you use a screen reader such as Linda or Orca, which "
            "already reads the screen. Read aloud buttons always work."),
            False, False, 0)

        scale_label = Gtk.Label.new_with_mnemonic("Voice spee_d:")
        scale_label.set_xalign(0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,
                                         -50, 50, 10)
        scale.set_value(settings.get("rate"))
        scale.set_draw_value(True)
        scale.add_mark(0, Gtk.PositionType.BOTTOM, "Normal")
        scale.add_mark(-50, Gtk.PositionType.BOTTOM, "Slow")
        scale.add_mark(50, Gtk.PositionType.BOTTOM, "Fast")
        scale_label.set_mnemonic_widget(scale)
        set_a11y(scale, "Voice speed",
                 "Left arrow is slower, right arrow is faster. Zero is normal.")
        scale.connect("value-changed", self.on_rate)
        inner.pack_start(scale_label, False, False, 0)
        inner.pack_start(scale, False, False, 0)
        inner.pack_start(make_button(
            "_Test the voice", lambda *_: ctx.speaker.say(
                "This is how Sona Education sounds.", force=True),
            "Hear a sample sentence at the current speed"), False, False, 0)

        echo = Gtk.CheckButton.new_with_mnemonic("_Echo each key in the "
                                                 "typing tutor")
        echo.set_active(settings.get("echo_keys"))
        set_a11y(echo, "Echo each key in the typing tutor",
                 "Speaks every correct key as you type it")
        echo.connect("toggled", self.on_echo)
        inner.pack_start(echo, False, False, 0)

        announce = Gtk.CheckButton.new_with_mnemonic(
            "_Announce each page when it opens")
        announce.set_active(settings.get("announce_pages"))
        set_a11y(announce, "Announce each page when it opens",
                 "Speaks the page name and instructions when you open a page")
        announce.connect("toggled", self.on_announce)
        inner.pack_start(announce, False, False, 0)
        box.pack_start(frame, False, False, 0)

        # ---- Looks --------------------------------------------------------
        frame, inner = group("Text size and colors",
                             "Make the screen easier to see")
        inner.pack_start(body_label("Text size:"), False, False, 0)
        sizes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        set_group(sizes, "Text size")
        inner.pack_start(sizes, False, False, 0)
        radio_group = None
        current = settings.get("text_size")
        for label, size in TEXT_SIZES:
            radio = (Gtk.RadioButton.new_with_mnemonic(None, label)
                     if radio_group is None else
                     Gtk.RadioButton.new_with_mnemonic_from_widget(
                         radio_group, label))
            radio_group = radio_group or radio
            radio.set_active(size == current)
            radio.connect("toggled", self.on_size, size)
            sizes.pack_start(radio, False, False, 0)
        inner.pack_start(body_label("Colors:"), False, False, 0)
        colors = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        set_group(colors, "Colors")
        inner.pack_start(colors, False, False, 0)
        radio_group = None
        current_theme = settings.get("theme")
        for key, label in THEMES:
            radio = (Gtk.RadioButton.new_with_mnemonic(None, label)
                     if radio_group is None else
                     Gtk.RadioButton.new_with_mnemonic_from_widget(
                         radio_group, label))
            radio_group = radio_group or radio
            radio.set_active(key == current_theme)
            radio.connect("toggled", self.on_theme, key, label)
            colors.pack_start(radio, False, False, 0)
        box.pack_start(frame, False, False, 0)

        # ---- Account and help ---------------------------------------------
        frame, inner = group("Account and help")
        inner.pack_start(body_label(
            "Signed in as %s." % ctx.user_label()), False, False, 0)
        row = button_row()
        row.pack_start(make_button(
            "Keyboard _help", lambda *_: self.show_help(),
            "Hear how to use the keyboard"), False, False, 0)
        row.pack_start(make_button(
            "_Reset settings", self.on_reset,
            "Put sound, text size, and colors back to normal"),
            False, False, 0)
        row.pack_start(make_button(
            "Sign _out", lambda *_: ctx.sign_out(),
            "Save everything and return to the sign in page"),
            False, False, 0)
        inner.pack_start(row, False, False, 0)
        self.help_label = body_label("", focusable=True)
        inner.pack_start(self.help_label, False, False, 0)
        box.pack_start(frame, False, False, 0)

        box.show_all()
        self.first_focus = first

    def on_show(self):
        super().on_show()
        if self.first_focus is not None:
            self.first_focus.grab_focus()
        self.ctx.say("Settings. Groups: learner level, sound and speech, "
                     "text size and colors, account and help.")

    # -- callbacks ------------------------------------------------------------
    def on_level(self, radio, index):
        if radio.get_active():
            self.ctx.set_level(index)
            self.ctx.say("Level set to %s." % LEVELS[index])

    def on_speech(self, button):
        on = button.get_active()
        self.ctx.settings.set("speech", on)
        self.ctx.speaker.enabled = on
        if on:
            self.ctx.say("Spoken feedback is on.")

    def on_rate(self, scale):
        rate = int(scale.get_value())
        self.ctx.settings.set("rate", rate)
        self.ctx.speaker.rate = rate
        self.ctx.speaker.say("This is the voice speed.", force=True)

    def on_echo(self, button):
        self.ctx.settings.set("echo_keys", button.get_active())
        self.ctx.say("Typing key echo is %s." %
                     ("on" if button.get_active() else "off"))

    def on_announce(self, button):
        self.ctx.settings.set("announce_pages", button.get_active())
        self.ctx.say("Page announcements are %s." %
                     ("on" if button.get_active() else "off"))

    def on_size(self, radio, size):
        if radio.get_active():
            self.ctx.settings.set("text_size", size)
            self.ctx.apply_style()
            self.ctx.say("%s text size." % SIZE_NAMES[size])

    def on_theme(self, radio, key, label):
        if radio.get_active():
            self.ctx.settings.set("theme", key)
            self.ctx.apply_style()
            self.ctx.say(label.replace("_", "") + " colors.")

    def show_help(self):
        self.help_label.set_text(KEYBOARD_HELP)
        self.help_label.grab_focus()
        self.ctx.speaker.say(KEYBOARD_HELP, force=True)

    def on_reset(self, *_):
        self.ctx.settings.reset()
        self.ctx.speaker.enabled = self.ctx.settings.get("speech")
        self.ctx.speaker.rate = self.ctx.settings.get("rate")
        self.ctx.apply_style()
        self.build()
        self.first_focus.grab_focus()
        self.ctx.tell("Settings are back to normal.")


class ProgressSection(PageSection):
    key = "progress"
    title = "My Progress"
    first_focus = None

    def build(self):
        ctx = self.ctx
        progress = ctx.progress
        for child in self.menu_box.get_children():
            self.menu_box.remove(child)
        box = self.menu_box
        box.set_spacing(14)
        self.first_focus = None
        spoken = []

        def note(text):
            label = body_label(text, focusable=True)
            if self.first_focus is None:
                self.first_focus = label
            spoken.append(text)
            return label

        if not ctx.user:
            box.pack_start(note(
                "You are a guest, so progress is not saved. Sign out and "
                "create a profile to keep your scores."), False, False, 0)
        else:
            box.pack_start(note("Progress for %s. It is saved every time you "
                                "exit." % ctx.user), False, False, 0)
        if progress.is_empty():
            box.pack_start(note(
                "Nothing here yet. Take a quiz or practice in any subject "
                "and your results will appear here."), False, False, 0)
        else:
            def block(title, lines):
                if not lines:
                    return
                frame, inner = group(title)
                for text in lines:
                    inner.pack_start(note(text), False, False, 0)
                box.pack_start(frame, False, False, 0)

            block("Best quiz and test scores", [
                "%s: %d out of %d (%d percent)" % (
                    name, e["score"], e["total"], e["percent"])
                for name, e in sorted(progress.quizzes.items())])
            block("Practice totals", [
                "%s: %d correct out of %d" % (name, e["correct"], e["total"])
                for name, e in sorted(progress.practice.items())])
            block("Typing lessons finished", [
                "%s: best accuracy %d percent" % (name, acc)
                for name, acc in sorted(progress.lessons.items())])
        box.show_all()
        self.summary = " ".join(spoken)

    def on_show(self):
        super().on_show()
        if self.first_focus is not None:
            self.first_focus.grab_focus()
        self.ctx.say("My progress. " + self.summary)
