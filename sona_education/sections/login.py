# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026  Sona Education contributors
"""Sign-in page: choose a profile, enter a PIN, or create a new profile."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..accounts import MIN_PIN
from ..common import (PageSection, alert_label, body_label, button_row, make_button,
                      set_a11y)


def _entry(name, description, secret=False):
    entry = Gtk.Entry()
    entry.set_width_chars(24)
    if secret:
        entry.set_visibility(False)
        entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
    set_a11y(entry, name, description)
    return entry


def _field(text, entry):
    """A label with a mnemonic that jumps to the entry, above the entry."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    label = Gtk.Label.new_with_mnemonic(text)
    label.set_xalign(0)
    label.set_mnemonic_widget(entry)
    box.pack_start(label, False, False, 0)
    box.pack_start(entry, False, False, 0)
    return box


class LoginSection(PageSection):
    key = "login"
    title = "Sign In"

    def __init__(self, ctx):
        super().__init__(ctx)
        # There is nowhere to go "back" to before signing in.
        self.back_button.set_no_show_all(True)
        self.back_button.hide()
        self.view = "chooser"
        self.pin_attempts = 0

    # -- helpers --------------------------------------------------------------
    def clear(self):
        for child in self.menu_box.get_children():
            self.menu_box.remove(child)

    def add(self, widget):
        self.menu_box.pack_start(widget, False, False, 0)

    def finish_view(self, focus, spoken):
        self.menu_box.show_all()
        focus.grab_focus()
        self.ctx.say(spoken)

    # -- views ----------------------------------------------------------------
    def build(self):
        self.show_chooser()

    def on_show(self):
        self.show_chooser()
        self.stack.set_visible_child_name("menu")

    def back(self):
        if self.view != "chooser":
            self.show_chooser()
        else:
            self.ctx.say("Choose a profile, create one, or continue as guest "
                         "to begin.")

    def show_chooser(self):
        self.view = "chooser"
        store = self.ctx.store
        self.clear()
        intro = ("Welcome to Sona Education. Sign in so your progress and "
                 "settings are saved every time you exit.")
        if store.users:
            intro += " Choose your profile."
        else:
            intro += " Create a profile to begin."
        self.add(body_label(intro, focusable=True))
        focus = None
        last = store.last_user
        for user in store.users:
            name = user["name"]
            lock = " (PIN protected)" if user.get("hash") else ""
            button = make_button(
                "Sign in as %s" % name.replace("_", "__"), None,
                "Sign in as %s%s" % (name, lock))
            button.connect("clicked", lambda _b, n=name: self.choose(n))
            set_a11y(button, "Sign in as %s%s" % (name, lock))
            self.add(button)
            if name == last or focus is None and not last:
                focus = button
        create = make_button("_Create a new profile",
                             lambda *_: self.show_create(),
                             "Make a new profile with an optional PIN")
        guest = make_button("Continue as _guest",
                            lambda *_: self.ctx.sign_in(None),
                            "Use the app without saving progress")
        quit_btn = make_button("_Quit", lambda *_: self.ctx.quit_app())
        for b in (create, guest, quit_btn):
            self.add(b)
        focus = focus or create
        names = ", ".join(u["name"] for u in store.users)
        spoken = intro + (" Profiles: %s." % names if names else "")
        spoken += " Use Tab to move between buttons and Enter to choose."
        self.finish_view(focus, spoken)

    def choose(self, name):
        if self.ctx.store.has_pin(name):
            self.show_pin(name)
        else:
            self.ctx.sign_in(name)

    def show_pin(self, name):
        self.view = "pin"
        self.pin_attempts = 0
        self.clear()
        self.add(body_label("Enter the PIN for %s." % name, focusable=True))
        entry = _entry("PIN", "Type your PIN and press Enter", secret=True)
        self.add(_field("_PIN:", entry))
        message = alert_label()
        self.add(message)

        def submit(*_):
            if self.ctx.store.verify(name, entry.get_text()):
                self.ctx.sign_in(name)
                return
            self.pin_attempts += 1
            entry.set_text("")
            text = "That PIN is not correct. Please try again."
            message.set_text(text)
            self.ctx.tell(text)
            entry.grab_focus()

        entry.connect("activate", submit)
        row = button_row()
        row.pack_start(make_button("_Sign in", submit), False, False, 0)
        row.pack_start(make_button("_Back", lambda *_: self.show_chooser()),
                       False, False, 0)
        self.add(row)
        self.finish_view(entry, "Enter the PIN for %s, then press Enter. "
                         "Press Escape to go back." % name)

    def show_create(self):
        self.view = "create"
        self.clear()
        self.add(body_label(
            "Create a profile. A PIN is optional; leave both PIN boxes empty "
            "for no PIN. A PIN needs at least %d characters." % MIN_PIN,
            focusable=True))
        name = _entry("Profile name", "Type your name")
        pin = _entry("PIN, optional", "Optional. At least %d characters" %
                     MIN_PIN, secret=True)
        pin2 = _entry("Confirm PIN", "Type the same PIN again", secret=True)
        self.add(_field("Your _name:", name))
        self.add(_field("PIN (_optional):", pin))
        self.add(_field("Con_firm PIN:", pin2))
        message = alert_label()
        self.add(message)

        def submit(*_):
            error = self.ctx.store.validate_new(
                name.get_text(), pin.get_text(), pin2.get_text())
            if error:
                message.set_text(error)
                self.ctx.tell(error)
                name.grab_focus()
                return
            self.ctx.create_profile(name.get_text().strip(), pin.get_text())

        name.connect("activate", lambda *_: pin.grab_focus())
        pin.connect("activate", lambda *_: pin2.grab_focus())
        pin2.connect("activate", submit)
        row = button_row()
        row.pack_start(make_button("Create profile and sign _in", submit),
                       False, False, 0)
        row.pack_start(make_button("_Cancel",
                                   lambda *_: self.show_chooser()),
                       False, False, 0)
        self.add(row)
        self.finish_view(name, "Create a profile. Type your name, then press "
                         "Tab or Enter. The PIN is optional.")
