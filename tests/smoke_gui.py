# SPDX-License-Identifier: GPL-3.0-or-later
"""GUI smoke test: opens every page of the real window and exercises it.
Needs a display. Run:  python tests/smoke_gui.py"""
import os
import sys
import tempfile
import traceback

os.environ["SONA_EDUCATION_SILENT"] = "1"
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="sona-smoke-")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from sona_education import app as sona  # noqa: E402

failures = []


def step(name, fn):
    try:
        fn()
        print("ok   ", name)
    except Exception:
        failures.append(name)
        print("FAIL ", name)
        traceback.print_exc()


def pump():
    while Gtk.events_pending():
        Gtk.main_iteration()


def run(application):
    win = sona.Window(application)
    win.speaker.enabled = False  # keep the test silent
    pump()
    login = win.sections["login"]

    step("login chooser (no users)", lambda: login.show_chooser())
    step("login create view", lambda: login.show_create())
    step("create profile", lambda: win.create_profile("Sam", "1234"))
    pump()
    assert win.user == "Sam"
    win.speaker.enabled = False
    step("sign out", win.sign_out)
    step("pin view", lambda: login.show_pin("Sam"))
    step("wrong pin stays locked",
         lambda: win.store.verify("Sam", "0000") and (_ for _ in ()).throw(
             AssertionError("wrong pin accepted")))
    step("sign in", lambda: win.sign_in("Sam"))
    win.speaker.enabled = False

    for key in ("writing", "math", "reading", "spelling", "typing",
                "science", "history", "progress", "settings"):
        step("open " + key, lambda k=key: win.open_section(k))
        pump()

    sections = win.sections
    step("writing studio", lambda: sections["writing"].open_studio())
    def draft():
        studio = sections["writing"]._activity
        studio.text_view.get_buffer().set_text("My story")
        studio.clear()
        assert studio.text() == "My story", "clear must ask first"
        win.open_section("math")
        win.open_section("writing")
        sections["writing"].open_studio()
        assert sections["writing"]._activity.text() == "My story"
    step("writing is kept", draft)
    step("writing tips", lambda: sections["writing"].open_tips())
    step("writing quiz", lambda: sections["writing"].open_quiz())
    step("math practice", lambda: sections["math"].open_practice("mixed"))
    step("math quiz", lambda: sections["math"].open_quiz())
    win.open_section("reading")
    step("reading passage", lambda: sections["reading"].open_passage(0))
    step("reading mixed quiz", lambda: sections["reading"].open_mixed())
    step("spelling practice", lambda: sections["spelling"].open_view(False))
    step("spelling quiz", lambda: sections["spelling"].open_view(True))
    step("typing lesson", lambda: sections["typing"].open_lesson(0))
    step("typing test", lambda: sections["typing"].open_test())
    step("typing quiz", lambda: sections["typing"].open_quiz())
    step("science branch", lambda: sections["science"].open_branch("Biology"))
    step("science lessons", lambda: sections["science"].open_lessons("Biology"))
    step("science quiz", lambda: sections["science"].open_quiz("Biology"))
    step("science mixed", lambda: sections["science"].open_mixed())

    # Answer a whole quiz and check progress is saved.
    def quiz_flow():
        sections["science"].open_quiz("Biology")
        view = sections["science"]._activity
        while not view.result_label.get_visible():
            pump()
            assert view.question_label.is_focus(), win.get_focus()
            assert not any(r.get_active() for r in view.radios)
            view.on_submit()  # nothing chosen yet: must ask, not mark wrong
            assert not view.answered
            view.radios[0].set_active(True)
            view.radios[0].grab_focus()
            view.on_submit()
            view.on_next()
    step("finish a quiz", quiz_flow)
    assert not win.progress.is_empty(), "quiz result not recorded"

    from sona_education.content_history import HISTORY
    history = sections["history"]
    win.open_section("history")
    for c in HISTORY:
        step("history: " + c.name, lambda c=c: history.open_category(c))
        for fn in (history.open_lessons, history.open_guide,
                   history.open_quiz, history.open_review):
            step("  " + fn.__name__, fn)
            pump()
            assert isinstance(win.get_focus(), Gtk.Label), win.get_focus()
    step("history back to category", history.back)
    assert history.category is HISTORY[-1]
    step("history back to list", history.back)
    assert history.category is None
    assert "How to Study" in win.get_focus().get_label()
    step("history mixed", history.open_mixed)

    import gi as _gi
    _gi.require_version("Atk", "1.0")
    heard = []
    acc = win.get_accessible()
    from gi.repository import Atk
    for sig in ("notification", "announcement"):
        try:
            acc.connect(sig, lambda _a, text, *_r: heard.append(text))
        except TypeError:
            pass
    win._announce("hello reader")
    assert heard == ["hello reader"], heard
    step("bigger text", lambda: win.change_text_size(1))

    # Typing: correct keys accepted, wrong key rejected.
    def typing_flow():
        sections["typing"].open_lesson(0)
        view = sections["typing"]._activity
        view.entry.set_text("f")
        view.entry.set_text("fx")
        assert view.entry.get_text() == "f", view.entry.get_text()
        assert view.errors == 1
        view.entry.set_text("")
        for i in range(1, len(view.target) + 1):
            view.entry.set_text(view.target[:i])
        assert view.done
    step("typing flow", typing_flow)

    # Settings changes apply and persist.
    settings_page = sections["settings"]
    win.open_section("settings")
    step("settings: theme dark", lambda: settings_page.on_theme(
        type("R", (), {"get_active": lambda s: True})(), "dark", "x"))
    step("settings: theme light", lambda: win.settings.set("theme", "light")
         or win.apply_style())
    step("settings: yellow", lambda: win.settings.set("theme", "yellow")
         or win.apply_style())
    step("settings: reset", lambda: settings_page.on_reset())
    step("settings: help", lambda: settings_page.show_help())
    step("progress page", lambda: win.open_section("progress"))
    step("flush", win.flush)

    # Reload from disk like a fresh start.
    from sona_education.accounts import UserStore
    from sona_education.common import Progress
    store = UserStore()
    folder = store.user_dir("Sam")
    assert not Progress(folder).is_empty(), "progress not saved to disk"
    print("progress saved to", folder)
    step("guest sign in", lambda: win.sign_in(None))
    step("guest progress page", lambda: win.open_section("progress"))
    application.quit()


class TestApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.sona.Education.Smoke")

    def do_activate(self):
        try:
            run(self)
        except Exception:
            failures.append("run")
            traceback.print_exc()
            self.quit()


TestApp().run([])
print("FAILED: %s" % failures if failures else "ALL OK")
sys.exit(1 if failures else 0)
