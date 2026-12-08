// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Sona Education contributors
// Sona Education for Android and Windows. Same lessons as the Linux version.
"use strict";
const $ = id => document.getElementById(id);
const native = window.AppNative || null;
const LEVELS = ["Young learners (about ages 5 to 8)", "Middle learners (about ages 9 to 13)", "Advanced learners (ages 14 and up, including adults)"];

// ---- Saving -------------------------------------------------------------
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { tell("Could not save. The storage for this app may be full."); } }
};
const readerOn = () => !!(native && native.isScreenReaderOn && native.isScreenReaderOn());
const newUser = () => ({ settings: { level: 1, speech: null, rate: 1, size: "", theme: "", echo: true }, quizzes: {}, practice: {}, lessons: {} });
let users = store.get("users", []), user = null, me = newUser();
function loadUser(name) {
  user = name;
  const d = newUser(), s = name ? store.get("user:" + name, {}) : {};
  me = { ...d, ...s, settings: { ...d.settings, ...(s.settings || {}) } };
  if (name) store.set("last", name);
  applyLooks();
}
const save = () => { if (user) store.set("user:" + user, me); };
function record(name, score, total) {
  const pct = total ? Math.round(100 * score / total) : 0, old = me.quizzes[name];
  if (!old || pct >= old.percent) me.quizzes[name] = { score, total, percent: pct };
  save();
}
function practiced(name, right) {
  const p = me.practice[name] = me.practice[name] || { correct: 0, total: 0 };
  p.total++; if (right) p.correct++; save();
}
function applyLooks() {
  document.body.className = me.settings.theme;
  document.documentElement.className = me.settings.size;
}

// ---- Speaking -----------------------------------------------------------
const speechOn = () => me.settings.speech === null ? !readerOn() : me.settings.speech;
function voice(text) {
  if (native && native.speak) { native.speak(text, me.settings.rate, true); return; }
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text); u.lang = "en-US"; u.rate = me.settings.rate; speechSynthesis.speak(u);
}
function hush() { if (native && native.stop) native.stop(); else if (window.speechSynthesis) speechSynthesis.cancel(); }
// say: the built-in voice only (a screen reader reads the page by itself).
function say(text) { if (speechOn()) voice(text); }
// tell: an important message, also put in the live region for screen readers.
let flip = false, tellTimer = 0;
function tell(text) {
  flip = !flip; clearTimeout(tellTimer);
  $("status").textContent = "";
  // A moment later, so it is heard after any change of focus.
  tellTimer = setTimeout(() => { $("status").textContent = text + (flip ? " " : ""); }, 120);
  say(text);
}

// ---- Building pages -----------------------------------------------------
function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k.startsWith("aria-") || k === "role") e.setAttribute(k, v);
    else e[k] = v;
  }
  e.append(...kids); return e;
}
const para = t => el("p", { textContent: t });
function button(text, fn, hint) {
  const b = el("button", { type: "button", onclick: () => fn() }, text);
  if (hint) b.append(el("small", { textContent: hint }));
  return b;
}
let goBack = null;
// Show a page. Focus goes to its heading, so screen readers start at the top.
function page(title, back, kids, spoken) {
  hush(); goBack = back; clearTimeout(tellTimer); $("status").textContent = "";
  const h = el("h1", { textContent: title, tabIndex: -1 }), m = $("main");
  m.textContent = "";
  m.append(h, ...kids);
  if (back) m.append(button("Back", back));
  document.title = title + " - Sona Education";
  scrollTo(0, 0); h.focus();
  say(title + ". " + (spoken || ""));
}
window.appBack = () => { if (goBack) { goBack(); return true; } return false; };
window.appPause = hush;
addEventListener("keydown", e => { if (e.key === "Escape" && goBack) { e.preventDefault(); goBack(); } });
const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const pick = a => a[Math.floor(Math.random() * a.length)];
const rnd = (a, b) => a + Math.floor(Math.random() * (b - a + 1));
const L = i => "ABCDEFGH"[i];
function mix(q) { const right = q.c[q.a], c = shuffle(q.c); return { ...q, c, a: c.indexOf(right) }; }
const sample = (pool, n) => shuffle(pool).slice(0, n).map(mix);
function options(legend, name, items, value, fn) {
  const f = el("fieldset", {}, el("legend", { textContent: legend }));
  for (const [v, t] of items)
    f.append(el("label", { className: "opt" }, el("input", { type: "radio", name, value: String(v), checked: v === value, onchange: () => fn(v) }), t));
  return f;
}
function shareText(title, text) {
  if (native && (native.share || native.saveText)) (native.saveText ? native.saveText(title, text) : native.share(title, text));
  else {
    const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: title + ".txt" });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
}
const shareWord = native && native.share ? "Share" : "Save";

// ---- Quizzes and lessons ------------------------------------------------
function quiz(subject, title, make, back) {
  const qs = make(); let i = 0, score = 0;
  function show() {
    const q = qs[i]; let chosen = null, done = false;
    const f = options("Question " + (i + 1) + " of " + qs.length + ". " + q.q, "answer", q.c.map((c, n) => [n, L(n) + ". " + c]), null, n => { chosen = n; });
    const check = button("Submit answer", submit);
    const result = para(""); result.hidden = true;
    const next = button(i + 1 < qs.length ? "Next question" : "See my results", () => { i++; i < qs.length ? show() : finish(); });
    next.hidden = true;
    function submit() {
      if (done) return;
      if (chosen === null) { tell("Please choose an answer first."); return; }
      done = true;
      const ok = chosen === q.a; if (ok) score++;
      const m = (ok ? "Correct! " : "Not quite. The correct answer is " + L(q.a) + ": " + q.c[q.a] + ". ") + q.e;
      f.disabled = true; check.hidden = true; result.hidden = false; next.hidden = false;
      result.textContent = m; next.focus(); tell(m);
    }
    f.addEventListener("keydown", e => {
      if (e.ctrlKey || e.altKey || e.metaKey || done) return;
      if (e.key === "Enter") { e.preventDefault(); submit(); return; }
      let n = "12345678".indexOf(e.key); if (n < 0) n = "abcdefgh".indexOf(e.key.toLowerCase());
      if (e.key.length === 1 && n >= 0 && n < q.c.length) { const r = f.querySelectorAll("input")[n]; r.checked = true; r.focus(); chosen = n; }
    });
    page(title, back, [f, check, result, next], "Question " + (i + 1) + " of " + qs.length + ". " + q.q + " " + q.c.map((c, n) => L(n) + ": " + c + ".").join(" "));
  }
  function finish() {
    const pct = Math.round(100 * score / qs.length);
    record(subject + ": " + title, score, qs.length);
    const t = "You scored " + score + " out of " + qs.length + ", which is " + pct + " percent. " + (pct >= 90 ? "Excellent work!" : pct >= 70 ? "Good job! Keep practicing." : "Keep learning and try again. You can do it!");
    page(title + " finished", back, [para(t), button("Try again", () => quiz(subject, title, make, back))], t);
  }
  show();
}
function lessons(list, back, extra) {
  let i = 0;
  (function show() {
    const [t, x] = list[i], kids = [para(x)];
    if (list.length > 1) kids.unshift(para("Page " + (i + 1) + " of " + list.length));
    kids.push(button("Read aloud", () => voice(t + ". " + x)), button("Stop reading", hush));
    if (i + 1 < list.length) kids.push(button("Next", () => { i++; show(); }));
    if (i > 0) kids.push(button("Previous", () => { i--; show(); }));
    if (extra) kids.push(button(extra[0], extra[1]));
    page(t, back, kids);
  })();
}

// ---- Sign in and home ---------------------------------------------------
function signIn() {
  const last = store.get("last", null);
  loadUser(null); guestDraft = "";
  if (last) { const s = store.get("user:" + last, {}); if (s.settings) { Object.assign(me.settings, s.settings); applyLooks(); } }
  const name = el("input", { type: "text", maxLength: 30, autocomplete: "off" });
  function create() {
    const n = name.value.trim();
    if (!n) { tell("Please type a name."); name.focus(); return; }
    if (users.some(u => u.toLowerCase() === n.toLowerCase())) { tell("A profile named " + n + " already exists."); name.focus(); return; }
    users.push(n); store.set("users", users); loadUser(n); save(); home();
  }
  name.addEventListener("keydown", e => { if (e.key === "Enter") create(); });
  page("Sign in", null, [
    para("Learning for everyone, for blind and sighted learners of all ages. Choose a profile so your progress is saved."),
    ...users.map(u => button("Sign in as " + u, () => { loadUser(u); home(); })),
    button("Continue as guest", () => { loadUser(null); home(); }, "Progress is not saved"),
    el("h2", { textContent: "New profile" }), el("label", {}, "Your name", name), button("Create profile", create)
  ], "Choose a profile, continue as guest, or create a new profile.");
}
function home() {
  page("Home", signIn, [
    para((user ? "Signed in as " + user + "." : "Guest. Your progress is not saved.") + " Level: " + LEVELS[me.settings.level] + "."),
    button("History", history_, "Native American, American, and world history, with study guides and quizzes"),
    button("Reading", reading, "Read passages and answer questions"),
    button("Writing", writing, "Write stories and essays"),
    button("Math", math, "Practice arithmetic and take quizzes"),
    button("Spelling", spelling, "Hear words and spell them"),
    button("Typing", typing, "Learn to touch type, with any keyboard"),
    button("Science", science, "Biology, chemistry, physics, and more"),
    button("My progress", progress), button("Settings", settings),
    button("Switch user", signIn),
    para("Sona Education " + CONTENT.version + ". Free software under the GNU GPL, version 3 or later. It comes with no warranty. Source code: github.com/carol-weeks/sona-education")
  ], "Choose a subject.");
}

// ---- History ------------------------------------------------------------
function history_() {
  page("History", home, [para("Choose a kind of history. Each one has lessons, a study guide, and quizzes."),
    ...CONTENT.history.map(c => button(c.name, () => historyPage(c), c.desc)),
    button("Quiz: all kinds of history", () => quiz("History", "Mixed history quiz", () => sample(CONTENT.history.flatMap(c => c.qs), 10), history_))
  ], "Choose a kind of history.");
}
function review(c) {
  const out = [];
  for (const [pairs, ask] of [[c.terms, "Which word or name means this? "], [c.people, "Who is this? "], [c.dates, "When did this happen? "]])
    for (const [k, m] of pairs)
      out.push({ q: ask + m, c: [k, ...shuffle([...new Set(pairs.map(p => p[0]))].filter(x => x !== k)).slice(0, 3)], a: 0, e: k + ": " + m });
  return out;
}
function historyPage(c) {
  const here = () => historyPage(c);
  const test = () => quiz("History", c.name + " quiz", () => sample(c.qs, c.qs.length), here);
  page(c.name, history_, [para(c.desc),
    button("Lessons", () => lessons(c.lessons, here, ["Take the quiz", test])),
    button("Study guide", () => lessons(c.guide, here, ["Take the quiz", test]), "Big ideas, timeline, people and words to know"),
    button("Quiz", test), 
    button("Study guide practice quiz", () => quiz("History", c.name + " study guide quiz", () => sample(review(c), 10), here)),
    button(shareWord + " the study guide", () => shareText("Study guide - " + c.name, c.text))
  ], c.desc);
}

// ---- Science and reading ------------------------------------------------
function science() {
  page("Science", home, [...CONTENT.science.map(s => button(s.name, () => sciencePage(s), s.desc)),
    button("Quiz: mixed science", () => quiz("Science", "Mixed science quiz", () => sample(CONTENT.science.flatMap(s => s.qs), 10), science))], "Choose a subject.");
}
function sciencePage(s) {
  const here = () => sciencePage(s);
  page(s.name, science, [para(s.desc), button("Lessons", () => lessons(s.lessons, here)), button("Quiz", () => quiz("Science", s.name + " quiz", () => sample(s.qs, s.qs.length), here))], s.desc);
}
function reading() {
  const list = CONTENT.reading[me.settings.level];
  page("Reading", home, [...list.map(p => button(p.title, () => lessons([[p.title, p.text]], reading,
    ["Answer questions", () => quiz("Reading", p.title + " questions", () => sample(p.qs, p.qs.length), reading)]))),
    button("Quiz: mixed reading", () => quiz("Reading", "Mixed reading quiz", () => sample(list.flatMap(p => p.qs), 6), reading))], "Choose a passage.");
}

// ---- Writing ------------------------------------------------------------
function writing() {
  page("Writing", home, [button("Writing studio", studio), button("Writing tips", () => lessons(CONTENT.writing.tips, writing)),
    button("Grammar quiz", () => quiz("Writing", "Grammar quiz", () => sample(CONTENT.writing.qs.filter(q => q.level <= me.settings.level), 8), writing))], "Choose an activity.");
}
let guestDraft = "";
function studio() {
  let armed = false;
  let prompt = pick(CONTENT.writing.prompts[me.settings.level]);
  // A guest's writing is kept only until they leave.
  const key = "draft:" + (user || "");
  const p = para("Writing prompt: " + prompt), t = el("textarea", { rows: 8, value: user ? store.get(key, "") : guestDraft });
  t.addEventListener("input", () => { armed = false; if (user) store.set(key, t.value); else guestDraft = t.value; });
  page("Writing studio", writing, [p, el("label", {}, "Your writing", t),
    button("New prompt", () => { prompt = pick(CONTENT.writing.prompts[me.settings.level]); p.textContent = "Writing prompt: " + prompt; tell(p.textContent); }),
    button("Read my writing", () => t.value.trim() ? voice(t.value) : tell("You have not written anything yet.")),
    button("Word count", () => { const n = (t.value.match(/\S+/g) || []).length; tell("You have written " + n + (n === 1 ? " word." : " words.")); }),
    button(shareWord + " my writing", () => t.value.trim() ? shareText("My writing", "Prompt: " + prompt + "\n\n" + t.value) : tell("There is nothing to save yet.")),
    button("Clear", () => {
      if (!armed) { armed = true; tell("Press Clear again to erase your writing."); return; }
      armed = false; t.value = ""; if (user) store.set(key, ""); else guestDraft = ""; tell("Your writing is cleared."); t.focus();
    })
  ], p.textContent);
}

// ---- Math ---------------------------------------------------------------
const OPS = { add: "Addition", sub: "Subtraction", mul: "Multiplication", div: "Division", mixed: "Mixed" };
function problem(op, lv) {
  if (op === "mixed") op = pick(["add", "sub", "mul", "div"].concat(lv === 2 ? ["percent", "square"] : []));
  if (op === "add" || op === "sub") {
    const [x, y] = [[1, 20], [10, 99], [100, 999]][lv]; let a = rnd(x, y), b = rnd(x, y);
    if (op === "add") return [a + " plus " + b, a + b];
    if (b > a) [a, b] = [b, a];
    return [a + " minus " + b, a - b];
  }
  if (op === "mul" || op === "div") {
    const a = lv === 0 ? rnd(1, 5) : lv === 1 ? rnd(2, 12) : rnd(11, 30), b = lv === 0 ? rnd(1, 10) : rnd(2, 12);
    return op === "mul" ? [a + " times " + b, a * b] : [a * b + " divided by " + b, a];
  }
  if (op === "percent") { const p = pick([10, 20, 25, 50, 75]), n = 20 * rnd(1, 15); return [p + " percent of " + n, p * n / 100]; }
  const n = rnd(2, 20); return [n + " squared", n * n];
}
function mathQ() {
  const [t, a] = problem("mixed", me.settings.level), c = new Set([a]), s = Math.max(3, Math.floor(a / 5));
  while (c.size < 4) { const x = a + pick([-1, 1]) * rnd(1, s); if (x >= 0) c.add(x); }
  return mix({ q: "What is " + t + "?", c: [...c].map(String), a: 0, e: t + " equals " + a + "." });
}
function math() {
  page("Math", home, [...Object.entries(OPS).map(([k, n]) => button(n + " practice", () => mathPractice(k))),
    button("Quiz: 10 math questions", () => quiz("Math", "Math quiz", () => Array.from({ length: 10 }, mathQ), math))], "Choose an activity.");
}
function mathPractice(op) {
  let p, done, right = 0, total = 0;
  const t = para(""), a = el("input", { type: "text", inputMode: "numeric", autocomplete: "off" });
  function next() { p = problem(op, me.settings.level); done = false; t.textContent = "What is " + p[0] + "?"; a.value = ""; a.focus(); tell(t.textContent); }
  function check() {
    if (done) { next(); return; }
    if (!/^\d+$/.test(a.value.trim())) { tell("Please type a whole number."); a.focus(); return; }
    const ok = +a.value.trim() === p[1]; done = true; total++; if (ok) right++;
    practiced("Math practice: " + OPS[op], ok);
    tell((ok ? "Correct! Great job." : "Not quite. " + p[0] + " is " + p[1] + ".") + " Press Enter or Next problem to go on.");
  }
  a.addEventListener("keydown", e => { if (e.key === "Enter") check(); });
  page(OPS[op] + " practice", math, [t, el("label", {}, "Your answer", a), button("Check answer", () => { if (!done) check(); }), button("Next problem", next),
    button("Repeat problem", () => voice(t.textContent)), button("My score", () => tell(right + " correct out of " + total + "."))]);
  next();
}

// ---- Spelling -----------------------------------------------------------
function spelling() {
  page("Spelling", home, [button("Practice spelling", () => spell(false)), button("Quiz: spell 10 words", () => spell(true))], "Choose an activity.");
}
function spell(test) {
  let words = shuffle(CONTENT.spelling[me.settings.level]), i = 0, right = 0, total = 0, done = false;
  const out = w => w.toUpperCase().split("").join(", ");
  const info = para(""), a = el("input", { type: "text", autocomplete: "off", spellcheck: false, autocapitalize: "off" });
  // The word is always spoken by the voice, never shown, so it stays a test.
  const hear = () => { voice("The word is: " + words[i][0] + "."); a.focus(); };
  function start() { done = false; a.value = ""; info.textContent = test ? "Word " + (total + 1) + " of 10" : "Correct so far: " + right + " of " + total; $("status").textContent = ""; a.focus(); setTimeout(hear, readerOn() ? 1500 : 200); }
  function next() {
    if (test && total >= 10) {
      record("Spelling: Spelling quiz", right, total);
      const t = "You spelled " + right + " out of " + total + " words correctly.";
      page("Spelling quiz finished", spelling, [para(t), button("Try again", () => spell(true))], t); return;
    }
    i++; if (i >= words.length) { words = shuffle(words); i = 0; }
    start();
  }
  function check(skip) {
    if (done) { next(); return; }
    const w = words[i][0], g = a.value.trim().toLowerCase();
    if (!g && !skip) { tell("Please type the word first."); a.focus(); return; }
    done = true; total++; const ok = !skip && g === w; if (ok) right++;
    if (!test && !skip) practiced("Spelling practice", ok);
    tell((ok ? "Correct! " : skip ? "Skipped. " : "Not quite. ") + w + " is spelled " + out(w) + ". Press Enter or Next word to go on.");
  }
  a.addEventListener("keydown", e => { if (e.key === "Enter") check(false); });
  page(test ? "Spelling quiz" : "Spelling practice", spelling, [info, el("label", {}, "Type the word you hear", a),
    button("Check spelling", () => { if (!done) check(false); }), button("Next word", () => done ? next() : check(true), "Skips this word if you have not answered"),
    button("Hear word again", hear), button("Hear sentence", () => { voice(words[i][1]); a.focus(); }),
    ...(test ? [] : [button("Spell it for me", () => voice(words[i][0] + " is spelled " + out(words[i][0])))])]);
  start();
}

// ---- Typing -------------------------------------------------------------
const keyName = c => CONTENT.typing.keys[c] || (c !== c.toLowerCase() ? "capital " + c : c);
function typing() {
  page("Typing", home, [para("Works with a computer keyboard, a Bluetooth keyboard, or the keyboard on the screen."),
    ...CONTENT.typing.lessons.map((l, n) => button("Lesson " + (n + 1) + ": " + l[0], () => typeLesson(n))),
    button("Typing test", () => typeText("Typing test", "words", pick(CONTENT.typing.tests[me.settings.level]), -1)),
    button("Quiz: typing knowledge", () => quiz("Typing", "Typing quiz", () => sample(CONTENT.typing.qs, 8), typing))], "Choose a lesson.");
}
function typeLesson(n) { const [t, m, x] = CONTENT.typing.lessons[n]; typeText("Lesson " + (n + 1) + ": " + t, m, x, n); }
function typeText(title, mode, target, n) {
  const spoken = mode === "words" ? target : target.split("").map(keyName).join(", ");
  const a = el("input", { type: "text", autocomplete: "off", spellcheck: false, autocapitalize: "off" });
  let good = 0, keys = 0, errors = 0, start = 0, done = false;
  a.addEventListener("input", () => {
    if (done) { a.value = target; return; }
    const v = a.value; let g = 0;
    while (g < v.length && g < target.length && v[g] === target[g]) g++;
    if (v.length > good) { if (!start) start = Date.now(); keys += v.length - good; }
    if (g < v.length) {
      errors++; a.value = target.slice(0, g); good = g;
      tell(g < target.length ? "Wrong. Type " + keyName(target[g]) + "." : "That is the end of the text.");
      return;
    }
    if (v.length > good && me.settings.echo && speechOn()) voice(keyName(v[v.length - 1]));
    good = g;
    if (g === target.length) finish();
  });
  function finish() {
    done = true;
    const min = Math.max(Date.now() - start, 1000) / 60000, wpm = Math.round(target.length / 5 / min);
    const acc = Math.max(0, Math.min(100, Math.round(100 * (keys - errors) / Math.max(keys, 1))));
    if (n < 0) record("Typing: Typing test", acc, 100);
    else { me.lessons[title] = Math.max(me.lessons[title] || 0, acc); save(); }
    const t = "You typed " + wpm + " words per minute with " + acc + " percent accuracy, and made " + errors + " mistakes.";
    const kids = [para(t), button("Try again", () => typeText(title, mode, target, n))];
    if (n >= 0 && n + 1 < CONTENT.typing.lessons.length) kids.push(button("Next lesson", () => typeLesson(n + 1)));
    page(title + " finished", typing, kids, t);
  }
  page(title, typing, [para("Type this text:"), el("p", { className: "target", textContent: target }), el("label", {}, "Type here", a),
    button("Hear the text", () => { voice(spoken); a.focus(); }),
    button("Hear next key", () => { voice(good < target.length ? "Next key: " + keyName(target[good]) : "You have typed everything."); a.focus(); })], "Type: " + spoken);
}

// ---- Progress and settings ----------------------------------------------
function progress() {
  const kids = [];
  const block = (t, lines) => { if (lines.length) kids.push(el("h2", { textContent: t }), el("ul", {}, ...lines.map(x => el("li", { textContent: x })))); };
  block("Best quiz and test scores", Object.entries(me.quizzes).sort().map(([k, e]) => k + ": " + e.score + " out of " + e.total + ", " + e.percent + " percent"));
  block("Practice totals", Object.entries(me.practice).sort().map(([k, e]) => k + ": " + e.correct + " correct out of " + e.total));
  block("Typing lessons finished", Object.entries(me.lessons).sort().map(([k, v]) => k + ": best accuracy " + v + " percent"));
  if (!kids.length) kids.push(para("Nothing here yet. Take a quiz or practice in any subject."));
  if (!user) kids.unshift(para("You are a guest, so progress is not saved."));
  page("My progress", home, kids, kids.map(k => k.textContent).join(". "));
}
function settings() {
  const s = me.settings, set = (k, v) => { s[k] = v; save(); applyLooks(); };
  const check = (k, t, on) => el("label", { className: "opt" }, el("input", { type: "checkbox", checked: on, onchange: e => { set(k, e.target.checked); if (!e.target.checked) hush(); } }), t);
  page("Settings", home, [
    options("Learner level", "level", LEVELS.map((t, i) => [i, t]), s.level, v => set("level", v)),
    el("fieldset", {}, el("legend", { textContent: "Sound and speech" }),
      check("speech", "Built-in voice. Turn this off if you use a screen reader.", speechOn()), check("echo", "Speak each key in typing lessons", s.echo)),
    options("Voice speed", "rate", [[0.7, "Slow"], [1, "Normal"], [1.5, "Fast"], [2, "Very fast"]], s.rate, v => { set("rate", v); voice("This is the voice speed."); }),
    options("Text size", "size", [["", "Normal"], ["large", "Large"], ["xlarge", "Extra large"]], s.size, v => set("size", v)),
    options("Colors", "theme", [["", "Standard"], ["dark", "White on black"], ["light", "Black on white"], ["yellow", "Yellow on black"]], s.theme, v => set("theme", v)),
    para("Changes are saved right away. In a quiz with a keyboard, press 1 to 4 to choose an answer and Enter to submit. Escape goes back.")
  ]);
}
signIn();
