# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Sona Education main window and application."""

import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__
from .accounts import UserStore
from .common import (LEVELS, Progress, Settings, announce, body_label, fit_rows,
                     heading, make_button, scroll_to_focus, set_a11y)
from .sections.history import HistorySection
from .sections.login import LoginSection
from .sections.math_app import MathSection
from .sections.reading import ReadingSection
from .sections.science import ScienceSection
from .sections.settings import KEYBOARD_HELP, ProgressSection, SettingsSection
from .sections.spelling import SpellingSection
from .sections.typing_tutor import TypingSection
from .sections.writing import WritingSection
from .speech import Speaker

APP_ID = "org.sona.Education"

HOME_ITEMS = [
    ("writing", "_Writing", "Write stories and essays with prompts and tips"),
    ("math", "_Math", "Practice arithmetic and take math quizzes"),
    ("reading", "_Reading", "Read passages and answer questions about them"),
    ("spelling", "Spe_lling", "Hear words and spell them"),
    ("typing", "_Typing", "Learn to touch type with spoken keys"),
    ("science", "S_cience", "Biology, chemistry, physics, and more"),
    ("history", "_History", "Native American, American, and world history, "
     "with study guides and quizzes"),
    ("progress", "My _Progress", "See your saved scores"),
    ("settings", "S_ettings", "Level, speech, text size, and colors"),
]

BASE_CSS = """
*:focus { outline: 3px solid #0b57d0; outline-offset: 2px; }
radio, check { min-width: 1.1em; min-height: 1.1em; margin-right: 8px; }
radiobutton, checkbutton { padding: 4px; }
label:focus { box-shadow: 0 0 0 3px #0b57d0; }
"""

# (background, text, button background, accent for borders/buttons, focus)
THEME_COLORS = {
    "dark": ("#000000", "#ffffff", "#1a1a1a", "#ffff00", "#00ffff"),
    "light": ("#ffffff", "#000000", "#ffffff", "#000000", "#0000ff"),
    "yellow": ("#000000", "#ffff00", "#000000", "#ffff00", "#ffffff"),
}

CONTRAST_CSS = """
window, .background, box, grid, stack, scrolledwindow, viewport, frame,
frame > border {{ background-color: {bg}; color: {fg}; }}
label, radiobutton, checkbutton, frame > label {{ color: {fg}; }}
button {{ background-image: none; background-color: {btn}; color: {fg};
         border: 2px solid {accent}; }}
button:hover {{ background-color: {accent}; color: {bg}; }}
entry, textview, textview text {{ background-color: {bg}; color: {fg};
         caret-color: {fg}; border: 2px solid {accent}; }}
label:focus {{ box-shadow: 0 0 0 3px {focus}; }}
label selection, textview text selection {{ background-color: {fg};
         color: {bg}; }}
scale trough {{ background-color: {accent}; }}
scale slider {{ background-color: {fg}; border: 2px solid {accent}; }}
button:disabled, radiobutton:disabled, label:disabled {{ color: {fg}; }}
*:focus {{ outline: 4px solid {focus}; outline-offset: 2px; }}
"""


class Home(Gtk.Box):
    def __init__(self, ctx):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.ctx = ctx
        self.set_border_width(24)
        self.pack_start(heading("Sona Education"), False, False, 0)
        self.user_label = body_label(focusable=True)
        self.pack_start(self.user_label, False, False, 0)
        self.pack_start(body_label(
            "Learning for everyone, for blind and sighted learners of all "
            "ages. Use Tab and Shift Tab to move between buttons, Enter to "
            "choose, and Escape to go back."), False, False, 0)
        self.level_label = body_label()
        self.pack_start(self.level_label, False, False, 0)

        grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        grid.set_column_homogeneous(True)
        self.buttons = []
        for i, (key, label, tip) in enumerate(HOME_ITEMS):
            button = make_button(label, lambda _b, k=key: ctx.open_section(k),
                                 tip)
            button.set_size_request(-1, 64)
            grid.attach(button, i % 2, i // 2, 1, 1)
            self.buttons.append(button)
        row = (len(HOME_ITEMS) + 1) // 2
        sign_out = make_button("Sign _out", lambda *_: ctx.sign_out(),
                               "Save your progress and switch user")
        quit_btn = make_button("_Quit", lambda *_: ctx.quit_app(),
                               "Save and close Sona Education. "
                               "Shortcut: Control Q")
        for col, b in enumerate((sign_out, quit_btn)):
            b.set_size_request(-1, 64)
            grid.attach(b, col, row, 1, 1)
        self.pack_start(grid, False, False, 0)
        self.pack_start(body_label(
            "Sona Education %s. Free software under the GNU GPL version 3 "
            "or later." % __version__), False, False, 0)

    def on_show(self):
        ctx = self.ctx
        if ctx.user:
            who = "Signed in as %s. Your progress is saved every time you " \
                  "exit." % ctx.user
        else:
            who = "Guest mode. Your progress is not saved."
        self.user_label.set_text(who)
        set_a11y(self.user_label, who)
        self.level_label.set_text("Current level: %s. Change it in Settings."
                                  % LEVELS[ctx.level])
        self.buttons[0].grab_focus()
        if ctx.settings.get("announce_pages"):
            ctx.say("Sona Education home. %s Choose an activity: writing, "
                    "math, reading, spelling, typing, science, "
                    "history, my progress, "
                    "or settings." % who)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Sona Education")
        self.set_default_size(960, 720)
        self.store = UserStore()
        self.user = None
        # Use the last learner's saved settings (voice, text size, colors) on
        # the sign in page so it is already accessible to them.
        last = self.store.last_user
        self.settings = Settings(self.store.user_dir(last) if last else None)
        self.progress = Progress(None)
        self.speaker = Speaker()
        self._apply_speaker_settings()
        self._css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self._css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.apply_style()

        self.stack = Gtk.Stack()
        self.add(self.stack)
        self.last_message = ""
        Gtk.Settings.get_default().set_property(
            "gtk-label-select-on-focus", False)
        self.home = Home(self)
        self.sections = {}
        holder = Gtk.ScrolledWindow()
        holder.add(self.home)
        scroll_to_focus(holder, self.home)
        self.stack.add_named(holder, "home")
        for cls in (LoginSection, WritingSection, MathSection, ReadingSection,
                    SpellingSection, TypingSection, ScienceSection,
                    HistorySection,
                    ProgressSection, SettingsSection):
            section = cls(self)
            self.sections[cls.key] = section
            self.stack.add_named(section, cls.key)
        self.stack.set_visible_child_name("login")
        self.connect("key-press-event", self.on_key)
        self.connect("delete-event", self.on_delete)
        self.show_all()
        GLib.idle_add(self.start)

    def start(self):
        self.open_section("login")
        return False

    def _apply_speaker_settings(self):
        self.speaker.enabled = self.settings.get("speech")
        self.speaker.rate = self.settings.get("rate")

    # -- accounts -------------------------------------------------------------
    def user_label(self):
        return self.user if self.user else "guest (progress is not saved)"

    def create_profile(self, name, pin):
        self.store.create(name, pin)
        self.sign_in(name)

    def sign_in(self, name):
        if name:
            folder = self.store.user_dir(name)
            self.settings = Settings(folder)
            self.progress = Progress(folder)
            self.store.remember(name)
            self.user = self.store.find(name)["name"]
        else:
            self.settings = Settings(None)
            self.progress = Progress(None)
            self.user = None
        self._apply_speaker_settings()
        self.apply_style()
        self.go_home()
        if self.user:
            self.speaker.say("Welcome, %s." % self.user, interrupt=False)

    def sign_out(self):
        self.flush()
        self.user = None
        self.sections["writing"].guest_draft = ""
        self.progress = Progress(None)
        self.open_section("login")

    def flush(self):
        """Write settings and progress to disk. Called after every change
        and again whenever the learner exits or signs out."""
        self.settings.save()
        self.progress.save()

    def quit_app(self):
        self.flush()
        self.get_application().quit()

    def on_delete(self, *_):
        self.flush()
        return False

    # -- context API used by sections ------------------------------------------
    @property
    def level(self):
        return self.settings.get("level")

    def set_level(self, index):
        self.settings.set("level", index)

    def say(self, text):
        """Speak with the built-in voice. Screen readers read the page itself,
        so this is silent when spoken feedback is off."""
        self.last_message = text
        self.speaker.say(text)

    def tell(self, text):
        """Say something important that a screen reader would not notice by
        itself, such as whether an answer was right."""
        self.last_message = text
        if self.speaker.enabled and self.speaker.available:
            self.speaker.say(text)
        else:
            # Just after the focus has moved, so it is not talked over.
            GLib.timeout_add(150, self._announce, text)

    def _announce(self, text):
        announce(self, text)
        return False

    def change_text_size(self, step):
        sizes = [16, 22, 30]
        now = self.settings.get("text_size")
        index = sizes.index(now) if now in sizes else 0
        index = max(0, min(len(sizes) - 1, index + step))
        self.settings.set("text_size", sizes[index])
        self.apply_style()
        self.tell("%s text size." % ("Normal", "Large", "Extra large")[index])

    def go_home(self):
        self.speaker.stop()
        self.set_title("Sona Education")
        self.stack.set_visible_child_name("home")
        self.home.on_show()

    def open_section(self, key):
        self.speaker.stop()
        section = self.sections[key]
        self.set_title("%s - Sona Education" % section.title)
        self.stack.set_visible_child_name(key)
        section.on_show()

    def apply_style(self):
        fit_rows(self.settings.get("text_size"))
        css = BASE_CSS + "* { font-size: %dpx; }\n" % self.settings.get(
            "text_size")
        colors = THEME_COLORS.get(self.settings.get("theme"))
        if colors:
            bg, fg, btn, accent, focus = colors
            css += CONTRAST_CSS.format(bg=bg, fg=fg, btn=btn, accent=accent,
                                       focus=focus)
        self._css.load_from_data(css.encode("utf-8"))

    def on_key(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            name = self.stack.get_visible_child_name()
            if name != "home":
                self.sections[name].back()
            return True
        if event.keyval == Gdk.KEY_F1:
            self.tell(KEYBOARD_HELP)
            return True
        if event.keyval == Gdk.KEY_F5:
            self.tell(self.last_message)
            return True
        if event.state & Gdk.ModifierType.CONTROL_MASK:
            if event.keyval in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
                self.change_text_size(1)
                return True
            if event.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                self.change_text_size(-1)
                return True
            # In a text box Control Home means "go to the start".
            if event.keyval == Gdk.KEY_Home and not isinstance(
                    self.get_focus(), (Gtk.Entry, Gtk.TextView)):
                if self.stack.get_visible_child_name() != "login":
                    self.go_home()
                return True
        return False


class SonaApplication(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", self.on_quit)
        self.add_action(quit_action)
        self.set_accels_for_action("app.quit", ["<Primary>q"])

    def on_quit(self, *_):
        for window in self.get_windows():
            if hasattr(window, "flush"):
                window.flush()
        self.quit()

    def do_shutdown(self):
        # Last chance to save, e.g. when the session ends.
        for window in self.get_windows():
            if hasattr(window, "flush"):
                window.flush()
        Gtk.Application.do_shutdown(self)

    def do_activate(self):
        windows = self.get_windows()
        if windows:
            windows[0].present()
        else:
            Window(self).present()


def main():
    GLib.set_prgname("sona-education")
    GLib.set_application_name("Sona Education")
    return SonaApplication().run(sys.argv)
