// SPDX-License-Identifier: GPL-3.0-or-later
// Presses through every page of the Android and Windows app. Needs a (hidden) display:
//   electron tests/web_smoke.js
const { app, BrowserWindow, ipcMain } = require("electron");
const path = require("path"), W = path.join(__dirname, "..", "mobile", "www");
ipcMain.on("reader", e => { e.returnValue = true; });
app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 400, height: 800, webPreferences: { preload: path.join(__dirname, "../windows/app/preload.js") } });
  const errors = [];
  win.webContents.on("console-message", e => { if (e.level === "error" || e.level === "warning") errors.push(e.message); });
  await win.loadFile(path.join(W, "index.html"));
  let out;
  try {
    out = await win.webContents.executeJavaScript(`(async () => {
      window.onerror = m => { throw new Error(m); };
      const btns = () => [...document.querySelectorAll("#main button")].filter(b => !b.hidden);
      const find = t => btns().find(b => b.firstChild.textContent === t);
      const go = t => { const b = find(t); if (!b) throw new Error("no button " + t + " on " + document.title); b.click(); };
      const ok = (c, m) => { if (!c) throw new Error(m); };
      const tick = ms => new Promise(r => setTimeout(r, ms));
      let pages = 0, quizzes = 0;
      const lum = c => { const v = c.match(/[\\d.]+/g).slice(0, 3).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
      const back = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (!/^rgba.*, 0\\)$/.test(c)) return c; } return "rgb(255,255,255)"; };
      const looks = () => { for (const e of document.querySelectorAll("#main button,#main p,#main h1,#main legend,#main label,#main input")) {
        if (!e.offsetParent) continue;
        const [x, y] = [lum(getComputedStyle(e).color), lum(back(e))].sort((m, n) => n - m);
        ok((x + .05) / (y + .05) >= 7, "low contrast " + document.title + " " + e.outerHTML.slice(0, 60));
        if (e.matches("button,label.opt,input[type=text]")) ok(e.getBoundingClientRect().height >= 48, "too small " + e.outerHTML.slice(0, 60));
      } };
      const seen = () => { pages++; ok(document.activeElement.tagName === "H1" || document.activeElement.tagName === "INPUT", "focus " + document.title + " " + document.activeElement.tagName);
        ok(document.documentElement.scrollWidth <= innerWidth + 1, "too wide: " + document.title);
        for (const i of document.querySelectorAll("input,textarea")) ok(i.closest("label"), "no label"); looks(); };
      function doQuiz() { quizzes++;
        for (let n = 0; n < 99 && find("Submit answer"); n++) {
          go("Submit answer"); ok(find("Submit answer"), "unanswered accepted");
          const r = document.querySelectorAll("fieldset input")[1]; ok(r, "choices"); r.click(); go("Submit answer");
          const b = find("Next question") || find("See my results"); ok(document.activeElement === b, "focus next"); b.click();
        }
        ok(find("Try again"), "quiz did not finish"); }
      document.querySelector("input").value = "Sam"; go("Create profile"); seen();
      go("History"); seen();
      for (const c of CONTENT.history) {
        go(c.name); seen();
        for (const what of ["Lessons", "Study guide"]) { go(what); seen(); while (find("Next")) { go("Next"); seen(); } go("Back"); }
        for (const what of ["Quiz", "Study guide practice quiz"]) { go(what); doQuiz(); go("Back"); }
        go("Back");
      }
      go("Back"); go("Science");
      for (const c of CONTENT.science) { go(c.name); go("Lessons"); seen(); go("Back"); go("Quiz"); doQuiz(); go("Back"); go("Back"); }
      go("Back"); go("Math"); go("Addition practice"); seen(); go("Check answer"); await tick(200); ok($("status").textContent.includes("whole number"), "live region: " + $("status").textContent);
      go("Back"); go("Quiz: 10 math questions"); doQuiz(); go("Back"); go("Back");
      go("Spelling"); go("Practice spelling"); seen(); go("Next word"); go("Next word"); go("Back"); go("Quiz: spell 10 words");
      for (let n = 0; n < 10; n++) { go("Next word"); go("Next word"); } ok(find("Try again"), "spelling quiz"); go("Back"); go("Back");
      go("Typing"); btns()[0].click(); { const a = document.querySelector("input"), t = document.querySelector(".target").textContent;
        a.value = "x"; a.dispatchEvent(new Event("input")); ok(a.value === "", "wrong key kept");
        for (let i = 1; i <= t.length; i++) { a.value = t.slice(0, i); a.dispatchEvent(new Event("input")); } ok(find("Next lesson"), "typing done"); }
      go("Back"); go("Back"); go("Writing"); go("Writing studio"); seen(); go("Word count"); go("Back"); go("Grammar quiz"); doQuiz(); go("Back"); go("Back");
      go("Reading"); btns()[0].click(); go("Answer questions"); doQuiz(); go("Back"); go("Back");
      go("My progress"); seen(); ok(document.querySelectorAll("li").length > 40, "progress"); go("Back");
      go("Settings"); document.querySelector("input[name=size][value=xlarge]").click(); document.querySelector("input[name=theme][value=yellow]").click(); looks();
      for (const t of ["dark", "light", "", "yellow"]) { document.querySelector("input[name=theme][value='" + t + "']").click(); looks(); } go("Back"); seen();
      ok(JSON.parse(localStorage["user:Sam"]).settings.size === "xlarge", "saved");
      return "OK: " + pages + " pages, " + quizzes + " quizzes";
    })()`);
  } catch (e) { out = "FAIL " + e.message; }
  console.log(out, errors.filter(e => !/frame-ancestors/.test(e)));
  app.exit(out.startsWith("OK") ? 0 : 1);
});
