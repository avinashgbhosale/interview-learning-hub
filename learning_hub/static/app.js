"use strict";

// ---------------------------------------------------------------- helpers
const view = document.getElementById("view");

function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key in el && key !== "list") el[key] = value;
    else el.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return el;
}

// Replace an element's content; accepts nodes, strings and nested arrays of them.
function fill(el, ...children) {
  el.replaceChildren(...children.flat(Infinity)
    .filter((child) => child !== null && child !== undefined && child !== false)
    .map((child) => (child.nodeType ? child : document.createTextNode(String(child)))));
}

async function api(path, options = {}) {
  const init = { method: options.method || "GET", headers: {} };
  if (options.body !== undefined) {
    init.method = options.method || "POST";
    if (options.raw) init.body = options.body;
    else {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    }
  }
  const response = await fetch(path, init);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    let detail = data && data.detail;
    if (Array.isArray(detail)) detail = detail.map((d) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return data;
}

const list = (items) => h("ul", { class: "clean" }, items.map((i) => h("li", {}, i)));
const tag = (text, kind) => h("span", { class: `tag ${kind || ""}` }, text);
const bar = (ratio) => h("div", { class: "bar" }, h("span", { style: `width:${Math.round(Math.max(0, Math.min(1, ratio)) * 100)}%` }));
const crumbs = (...parts) =>
  h("div", { class: "crumbs" }, parts.map((p, i) => [i ? " / " : "", p.href ? h("a", { href: p.href }, p.text) : p.text]));
const notice = (kind, ...content) => h("div", { class: `notice ${kind}`, role: kind === "bad" ? "alert" : "status" }, content);
const spinner = (text) => h("span", { class: "muted" }, h("span", { class: "spinner" }), " ", text || "Working…");
const field = (label, control) => h("label", { class: "field" }, label, control);
const percent = (value) => (value === null || value === undefined ? "–" : `${Math.round(value * 100)}%`);

function select(options, value, attrs) {
  return h("select", attrs || {}, options.map((o) => {
    const [id, label] = Array.isArray(o) ? o : [o, o];
    return h("option", { value: id, selected: id === value }, label);
  }));
}

/** Run an async action from a button: disable it, show progress in `target`, surface errors. */
async function run(button, target, work, busyText) {
  button.disabled = true;
  fill(target, spinner(busyText));
  try {
    const result = await work();
    fill(target, ...[result].flat().filter(Boolean));
  } catch (error) {
    fill(target, notice("bad", error.message));
  } finally {
    button.disabled = false;
  }
}

function studiedToggle(kind, item) {
  const box = h("input", { type: "checkbox", checked: item.done });
  box.addEventListener("change", async () => {
    try {
      await api(`/api/study/${kind}/${item.id}?done=${box.checked}`, { method: "POST" });
    } catch (error) {
      box.checked = !box.checked;
      alert(error.message);
    }
  });
  return h("label", { class: "row small" }, box, "Mark as studied");
}

// ------------------------------------------------------------------ router
const routes = [];
const route = (pattern, handler) => routes.push([new RegExp(`^${pattern}$`), handler]);
let cleanup = null;

async function render() {
  const path = location.hash.replace(/^#/, "") || "/";
  if (cleanup) { cleanup(); cleanup = null; }
  const section = path.split("/")[1] || "";
  for (const link of document.querySelectorAll("#nav a")) {
    const active = link.dataset.section === section;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  }
  for (const [pattern, handler] of routes) {
    const match = path.match(pattern);
    if (!match) continue;
    fill(view, spinner("Loading…"));
    try {
      const content = await handler(...match.slice(1).map((part) => (part === undefined ? "" : decodeURIComponent(part))));
      if ((location.hash.replace(/^#/, "") || "/") !== path) return; // navigated away meanwhile
      fill(view, content);
      window.scrollTo(0, 0);
    } catch (error) {
      fill(view, notice("bad", error.message), h("a", { href: "#/" }, "Back to dashboard"));
    }
    return;
  }
  fill(view, h("h1", {}, "Page not found"), h("a", { href: "#/" }, "Back to dashboard"));
}
window.addEventListener("hashchange", render);

// --------------------------------------------------------------- dashboard
route("/", async () => {
  const o = await api("/api/overview");
  const d = o.dsa, s = o.sysdesign, a = o.ai;
  const mocks = s.mock ? s.mock.taken : 0;
  const card = (href, title, stat, sub, ratio) =>
    h("a", { class: "card", href }, h("h3", {}, title), h("div", { class: "stat" }, stat), h("p", { class: "muted small" }, sub), ratio === undefined ? null : bar(ratio));
  return [
    h("h1", {}, "Dashboard"),
    h("p", { class: "muted" }, "Practise problems, study system design, and build RAG, agents and evals hands-on."),
    h("div", { class: "grid" },
      card("#/dsa", "DSA problems solved", `${d.solved} / ${d.total}`, `${d.attempts} submissions`, d.solved / d.total),
      card("#/dsa/review", "Reviews due today", d.due_reviews, "Spaced repetition queue"),
      card("#/design", "System design studied", `${s.concepts_done + s.cases_done} / ${s.concepts + s.cases}`,
        `${s.concepts} concepts, ${s.cases} case studies, ${mocks} mock interview${mocks === 1 ? "" : "s"} taken`, (s.concepts_done + s.cases_done) / (s.concepts + s.cases)),
      card("#/ai", "AI lessons studied", `${a.lessons_done} / ${a.lessons}`, `Model provider: ${a.provider}`, a.lessons_done / a.lessons)),
    h("h2", {}, "DSA progress by topic"),
    h("div", { class: "panel" }, Object.entries(d.by_topic).map(([topic, v]) =>
      h("div", { class: "metric" }, h("a", { href: `#/dsa?topic=${encodeURIComponent(topic)}` }, topic), bar(v.solved / v.total), h("span", { class: "muted" }, `${v.solved}/${v.total}`)))),
    h("h2", {}, "Suggested routine"),
    h("div", { class: "panel" }, list([
      "Clear the review queue first, then solve one or two new problems.",
      "Read one system design concept and take its quiz; once a week run a timed mock interview.",
      "Work through the AI lessons in order, changing one setting at a time in each lab.",
    ])),
  ];
});

// --------------------------------------------------------------------- DSA
const dsaTabs = (active) => h("div", { class: "tabs" },
  h("a", { href: "#/dsa", class: active === "problems" ? "active" : "" }, "Problems"),
  h("a", { href: "#/dsa/review", class: active === "review" ? "active" : "" }, "Review queue"));

route("/dsa(?:\\?topic=(.*))?", async (initialTopic) => {
  const data = await api("/api/dsa/problems");
  const state = { topic: initialTopic || "", difficulty: "", status: "" };
  const body = h("tbody");
  const count = h("span", { class: "muted small" });
  const draw = () => {
    const rows = data.problems.filter((p) =>
      (!state.topic || p.topic === state.topic) && (!state.difficulty || p.difficulty === state.difficulty) &&
      (!state.status || (state.status === "solved" ? p.solved : state.status === "attempted" ? p.attempts && !p.solved : !p.attempts)));
    count.textContent = `${rows.length} of ${data.problems.length} problems`;
    fill(body, ...rows.map((p) => h("tr", {},
      h("td", {}, h("a", { href: `#/dsa/p/${p.id}` }, p.title)),
      h("td", {}, p.topic),
      h("td", {}, tag(p.difficulty, p.difficulty)),
      h("td", {}, p.solved ? tag("Solved", "good") : p.attempts ? tag("Attempted", "warn") : tag("New")),
      h("td", { class: "num" }, p.attempts))));
    if (!rows.length) body.append(h("tr", {}, h("td", { colSpan: 5, class: "muted" }, "No problems match these filters.")));
  };
  const filter = (key, label, options) => {
    const control = select([["", `All ${label}`], ...options], state[key], { "aria-label": label });
    control.addEventListener("change", () => { state[key] = control.value; draw(); });
    return control;
  };
  draw();
  return [
    h("h1", {}, "DSA practice"), dsaTabs("problems"),
    h("div", { class: "row", style: "margin-bottom:12px" },
      filter("topic", "topics", data.topics), filter("difficulty", "difficulties", data.difficulties),
      filter("status", "statuses", [["new", "New"], ["attempted", "Attempted"], ["solved", "Solved"]]), count),
    h("div", { class: "panel tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Problem", "Topic", "Difficulty", "Status"].map((t) => h("th", {}, t)), h("th", { class: "num" }, "Attempts"))), body)),
  ];
});

route("/dsa/p/([^/]+)", async (id) => {
  const p = await api(`/api/dsa/problems/${id}`);
  const editor = h("textarea", { class: "code", spellcheck: false, "aria-label": "Your solution", value: p.last_code || p.starter });
  editor.addEventListener("keydown", (event) => {
    if (event.key === "Tab" && !event.shiftKey) {
      event.preventDefault();
      editor.setRangeText("    ", editor.selectionStart, editor.selectionEnd, "end");
    }
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) submit.click();
  });
  const results = h("div", { "aria-live": "polite" });
  const status = h("span", {}, p.solved ? tag("Solved", "good") : null);
  const submit = h("button", { class: "primary" }, "Run tests");
  submit.addEventListener("click", () => run(submit, results, async () => {
    const r = await api(`/api/dsa/problems/${id}/submit`, { body: { code: editor.value } });
    if (r.passed) fill(status, tag("Solved", "good"));
    const out = [notice(r.passed ? "good" : "bad",
      r.passed ? `All ${r.total} tests passed in ${r.seconds}s. Added to your review queue.`
        : r.error ? `${r.status === "timeout" ? "Time limit exceeded" : "Your code raised an error"}.` : `${r.passed_count} of ${r.total} tests passed.`)];
    if (r.error) out.push(h("pre", {}, r.error));
    for (const c of r.cases.filter((c) => !c.passed || c.index === 1).slice(0, 4)) {
      out.push(h("div", { class: "chunk" },
        h("div", { class: "row" }, h("strong", {}, `Test ${c.index}`), tag(c.passed ? "Passed" : "Failed", c.passed ? "good" : "bad"), c.index > 1 ? h("span", { class: "muted small" }, "hidden test") : null),
        c.index === 1 ? h("pre", { style: "margin-top:8px" }, `input:    ${JSON.stringify(c.args)}\nexpected: ${JSON.stringify(c.expected)}` + ("actual" in c ? `\nactual:   ${JSON.stringify(c.actual)}` : "")) : null,
        c.error ? h("pre", { style: "margin-top:8px" }, c.error) : null,
        c.stdout ? h("pre", { style: "margin-top:8px" }, `stdout:\n${c.stdout}`) : null));
    }
    return out;
  }, "Running tests…"));

  const config = await aiConfig();
  const provider = providerPicker(config);
  const coachOut = h("div", { "aria-live": "polite" });
  let hintsGiven = 0;
  const section = (title, items) => (items && items.length ? [h("h4", {}, title), list(items)] : null);
  const review = h("button", {}, "Review my code");
  review.addEventListener("click", () => run(review, coachOut, async () => {
    const r = await api(`/api/dsa/problems/${id}/review`, { body: { code: editor.value, provider: provider.value } });
    if (!r.parsed) return [h("p", { style: "white-space:pre-wrap" }, r.summary), h("p", { class: "muted small" }, r.model)];
    return [
      h("p", {}, r.summary),
      h("table", {}, h("tbody", {},
        h("tr", {}, h("th", {}, "Time"), h("td", {}, r.time || "–")),
        h("tr", {}, h("th", {}, "Space"), h("td", {}, r.space || "–")))),
      section("Issues", r.issues), section("Suggestions", r.suggestions),
      h("p", { class: "muted small" }, `Reviewed by ${r.model}. The review does not count as an attempt.`),
    ];
  }, "Running and reviewing…"));
  const hintButton = h("button", {}, "Hint for my code");
  hintButton.addEventListener("click", () => run(hintButton, coachOut, async () => {
    const r = await api(`/api/dsa/problems/${id}/hint`, { body: { code: editor.value, given: hintsGiven, provider: provider.value } });
    hintsGiven = r.given;
    return [notice("info", r.hint), h("p", { class: "muted small" }, `Hint ${r.given} from ${r.model}.`)];
  }, "Thinking…"));

  const solution = h("div");
  const reveal = h("button", {}, p.solution_viewed ? "Show solution" : "Reveal solution");
  reveal.addEventListener("click", () => run(reveal, solution, async () => {
    const s = await api(`/api/dsa/problems/${id}/solution`);
    reveal.hidden = true;
    return [h("pre", {}, s.solution), h("p", {}, h("strong", {}, "Complexity: "), s.complexity)];
  }));
  const reset = h("button", {}, "Reset code");
  reset.addEventListener("click", () => { if (confirm("Replace your code with the starter template?")) editor.value = p.starter; });

  return [
    crumbs({ href: "#/dsa", text: "DSA" }, { text: p.topic }),
    h("div", { class: "row" }, h("h1", {}, p.title), tag(p.difficulty, p.difficulty), status),
    h("div", { class: "split", style: "margin-top:14px" },
      h("div", {},
        h("div", { class: "panel" },
          h("p", { style: "white-space:pre-wrap" }, p.statement),
          h("h3", {}, "Example"),
          h("pre", {}, `${p.function}(${p.example.args.map((a) => JSON.stringify(a)).join(", ")})\n→ ${JSON.stringify(p.example.expected)}`),
          h("p", { class: "muted small" }, `${p.test_count} tests; only the first is shown.`)),
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Hints"),
          p.hints.map((hint, i) => h("details", {}, h("summary", {}, `Hint ${i + 1}`), h("p", {}, hint)))),
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Solution"),
          h("p", { class: "muted small" }, "Revealing the solution schedules the next review sooner."), reveal, solution)),
      h("div", {},
        h("div", { class: "panel" }, editor,
          h("div", { class: "row spread", style: "margin-top:10px" }, h("div", { class: "row" }, submit, reset), h("span", { class: "muted small" }, "Ctrl+Enter to run"))),
        results,
        h("div", { class: "panel", id: "coach" }, h("h3", { style: "margin-top:0" }, "AI coach"),
          h("p", { class: "muted small" }, "Get a review of the code in the editor (complexity, issues, suggestions) or a hint that does not give the answer away."),
          h("div", { class: "row" }, review, hintButton, field("Model", provider)),
          h("div", { style: "margin-top:10px" }, coachOut)))),
  ];
});

route("/dsa/review", async () => {
  const q = await api("/api/dsa/review");
  const table = (items, due) => h("div", { class: "panel tablewrap" }, h("table", {},
    h("thead", {}, h("tr", {}, ["Problem", "Topic", "Due", "Interval", due ? "How did it go?" : ""].map((t) => h("th", {}, t)))),
    h("tbody", {}, items.map((item) => {
      const cell = h("td", {});
      if (due) cell.append(h("div", { class: "row" }, q.grades.map((grade) => {
        const button = h("button", {}, grade[0].toUpperCase() + grade.slice(1));
        button.addEventListener("click", async () => {
          try {
            await api(`/api/dsa/review/${item.id}`, { body: { grade } });
            render();
          } catch (error) { fill(cell, notice("bad", error.message)); }
        });
        return button;
      })));
      return h("tr", {}, h("td", {}, h("a", { href: `#/dsa/p/${item.id}` }, item.title)), h("td", {}, item.topic),
        h("td", {}, item.due_date), h("td", {}, `${item.interval_days} d`), cell);
    }))));
  return [
    h("h1", {}, "DSA practice"), dsaTabs("review"),
    h("p", { class: "muted" }, "Solved problems come back after growing intervals. Re-solve each one from memory, then grade yourself."),
    h("h2", {}, `Due now (${q.due.length})`),
    q.due.length ? table(q.due, true) : h("div", { class: "panel muted" }, "Nothing is due. Solve a new problem to add it to the queue."),
    q.upcoming.length ? [h("h2", {}, `Upcoming (${q.upcoming.length})`), table(q.upcoming, false)] : null,
  ];
});

// ----------------------------------------------------------- system design
route("/design", async () => {
  const [concepts, cases, framework] = await Promise.all(
    [api("/api/sysdesign/concepts"), api("/api/sysdesign/cases"), api("/api/sysdesign/framework")]);
  return [
    h("h1", {}, "System design"),
    h("p", { class: "muted" }, "Learn the building blocks, study worked designs, then practise under a timer."),
    h("div", { class: "row", style: "margin:10px 0" }, h("a", { class: "btn", href: "#/design/estimator" }, "Open the estimation calculator")),
    h("h2", {}, "The interview framework"),
    h("div", { class: "panel" }, framework.map((f) => h("div", { class: "phase" }, h("strong", {}, `${f.title} `), h("span", { class: "muted small" }, `${f.minutes} min`), h("div", { class: "small" }, f.prompt)))),
    h("h2", {}, `Concepts (${concepts.length})`),
    h("div", { class: "grid" }, concepts.map((c) => h("a", { class: "card", href: `#/design/concept/${c.id}` },
      h("h3", {}, c.title), h("p", { class: "muted small" }, c.summary),
      h("div", { class: "row" }, c.done ? tag("Studied", "good") : null, c.best_quiz !== null && c.best_quiz !== undefined ? tag(`Quiz ${percent(c.best_quiz)}`, "accent") : null)))),
    h("h2", {}, `Case studies (${cases.length})`),
    h("div", { class: "grid" }, cases.map((c) => h("div", { class: "card" },
      h("div", { class: "row spread" }, h("h3", {}, h("a", { href: `#/design/case/${c.id}` }, c.title)), tag(c.difficulty, c.difficulty)),
      h("p", { class: "muted small" }, c.prompt),
      h("div", { class: "row" }, h("a", { href: `#/design/case/${c.id}` }, "Read"), h("a", { href: `#/design/mock/${c.id}` }, "Mock interview"), c.done ? tag("Studied", "good") : null)))),
  ];
});

route("/design/concept/([^/]+)", async (id) => {
  const c = await api(`/api/sysdesign/concepts/${id}`);
  const answers = c.quiz.map(() => null);
  const result = h("div", { "aria-live": "polite" });
  const questions = c.quiz.map((q, qi) => h("fieldset", { style: "border:0;padding:0;margin:0 0 14px" },
    h("legend", { style: "font-weight:600;margin-bottom:6px" }, `${qi + 1}. ${q.question}`),
    q.options.map((option, oi) => {
      const radio = h("input", { type: "radio", name: `q${qi}` });
      radio.addEventListener("change", () => { answers[qi] = oi; });
      return h("label", { class: "option" }, radio, option);
    }),
    h("div", { class: "why small" })));
  const grade = h("button", { class: "primary" }, "Check answers");
  grade.addEventListener("click", () => run(grade, result, async () => {
    const r = await api(`/api/sysdesign/concepts/${id}/quiz`, { body: { answers } });
    r.detail.forEach((d, qi) => {
      questions[qi].querySelectorAll(".option").forEach((el, oi) => {
        el.classList.toggle("right", oi === d.answer);
        el.classList.toggle("wrong", oi === d.chosen && !d.correct);
      });
      questions[qi].querySelector(".why").textContent = d.why;
    });
    return notice(r.score === r.total ? "good" : "warn", `You scored ${r.score} of ${r.total}.`);
  }));
  return [
    crumbs({ href: "#/design", text: "System design" }, { text: "Concept" }),
    h("div", { class: "row spread" }, h("h1", {}, c.title), studiedToggle("concept", c)),
    h("p", {}, c.summary),
    h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Key points"), list(c.points), h("h3", {}, "Trade-offs"), list(c.tradeoffs)),
    notice("info", h("strong", {}, "Interview tip: "), c.interview_tip),
    h("h2", {}, "Quiz"),
    h("div", { class: "panel" }, questions, grade, h("div", { style: "margin-top:10px" }, result)),
  ];
});

route("/design/case/([^/]+)", async (id) => {
  const c = await api(`/api/sysdesign/cases/${id}`);
  const section = (title, ...content) => h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, title), content);
  return [
    crumbs({ href: "#/design", text: "System design" }, { text: "Case study" }),
    h("div", { class: "row spread" }, h("div", { class: "row" }, h("h1", {}, c.title), tag(c.difficulty, c.difficulty)), studiedToggle("case", c)),
    h("p", {}, c.prompt),
    h("div", { class: "row", style: "margin-bottom:14px" }, h("a", { class: "btn", href: `#/design/mock/${c.id}` }, "Start a mock interview"),
      h("a", { class: "btn", href: `#/design/interview/${c.id}` }, "Practise with the AI interviewer"),
      c.concepts.map((k) => h("a", { class: "tag accent", href: `#/design/concept/${k.id}` }, k.title))),
    section("1. Requirements", h("strong", {}, "Functional"), list(c.requirements.functional), h("strong", {}, "Non-functional"), list(c.requirements.non_functional)),
    section("2. Estimates", list(c.estimates)),
    section("3. API", h("pre", {}, c.api.join("\n"))),
    section("4. Data model", h("pre", {}, c.data_model.join("\n"))),
    section("5. High-level design", list(c.high_level), h("pre", { class: "diagram" }, c.diagram)),
    section("6. Deep dives", c.deep_dives.map((d) => [h("strong", {}, d.title), h("p", {}, d.body)])),
    section("7. Trade-offs", list(c.tradeoffs)),
    section("Follow-up questions", list(c.follow_ups)),
  ];
});

route("/design/mock/([^/]+)", async (id) => {
  const m = await api(`/api/sysdesign/cases/${id}/mock`);
  const total = m.total_minutes * 60;
  let elapsed = 0, timer = null;
  const clock = h("div", { class: "timer", role: "timer" });
  const phases = m.phases.map((p) => h("div", { class: "phase" }, h("strong", {}, `${p.title} `), h("span", { class: "muted small" }, `${p.minutes} min`), h("div", { class: "small" }, p.prompt)));
  const tick = () => {
    const left = Math.max(0, total - elapsed);
    clock.textContent = `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`;
    let edge = 0;
    m.phases.forEach((p, i) => {
      const start = edge; edge += p.minutes * 60;
      phases[i].classList.toggle("now", timer !== null && elapsed >= start && elapsed < edge);
      phases[i].classList.toggle("past", elapsed >= edge);
    });
  };
  const toggle = h("button", { class: "primary" }, "Start");
  const stop = () => { clearInterval(timer); timer = null; toggle.textContent = "Resume"; tick(); };
  toggle.addEventListener("click", () => {
    if (timer) return stop();
    toggle.textContent = "Pause";
    timer = setInterval(() => { elapsed += 1; if (elapsed >= total) stop(); tick(); }, 1000);
    tick();
  });
  const reset = h("button", {}, "Reset");
  reset.addEventListener("click", () => { clearInterval(timer); timer = null; elapsed = 0; toggle.textContent = "Start"; tick(); });
  cleanup = () => clearInterval(timer);
  tick();

  const boxes = m.checklist.map((item) => { const box = h("input", { type: "checkbox" }); return [box, h("label", { class: "check" }, box, item)]; });
  const result = h("div", { "aria-live": "polite" });
  const score = h("button", { class: "primary" }, "Score my interview");
  score.addEventListener("click", () => run(score, result, async () => {
    const covered = boxes.map(([box], i) => (box.checked ? i : -1)).filter((i) => i >= 0);
    const r = await api(`/api/sysdesign/cases/${id}/mock`, { body: { covered } });
    return [notice(r.verdict === "Strong" ? "good" : "warn", `${r.verdict}: ${r.score} of ${r.total} points covered.`),
      r.missed.length ? [h("strong", {}, "Revisit"), list(r.missed)] : null,
      h("a", { href: `#/design/case/${id}` }, "Compare with the worked design")];
  }));
  return [
    crumbs({ href: "#/design", text: "System design" }, { href: `#/design/case/${id}`, text: m.title }, { text: "Mock interview" }),
    h("h1", {}, `Mock interview: ${m.title}`),
    notice("info", m.prompt),
    h("div", { class: "split" },
      h("div", {},
        h("div", { class: "panel" }, h("div", { class: "row spread" }, clock, h("div", { class: "row" }, toggle, reset)),
          h("p", { class: "muted small" }, `${m.total_minutes} minutes. Talk out loud and sketch on paper; do not open the worked design yet.`)),
        h("div", { class: "panel" }, phases)),
      h("div", {},
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Afterwards: what did you cover?"), boxes.map(([, label]) => label),
          h("div", { style: "margin-top:10px" }, score), h("div", { style: "margin-top:10px" }, result)),
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Follow-ups an interviewer may ask"), list(m.follow_ups)))),
  ];
});

route("/design/interview/([^/]+)", async (id) => {
  const [m, config] = await Promise.all([api(`/api/sysdesign/cases/${id}/mock`), aiConfig()]);
  const provider = providerPicker(config);
  const history = [];
  let maxTurns = 12;
  const log = h("div", { class: "chat", role: "log", "aria-live": "polite" });
  const status = h("div", { "aria-live": "polite" });
  const feedback = h("div", { "aria-live": "polite" });
  const answer = h("textarea", { rows: 5, placeholder: "Type your answer. Ctrl+Enter to send.", "aria-label": "Your answer", maxlength: 6000, disabled: true });
  const send = h("button", { class: "primary", disabled: true }, "Send answer");
  const finish = h("button", { disabled: true }, "End interview and get feedback");
  const start = h("button", { class: "primary" }, "Start interview");
  const counter = h("span", { class: "muted small" });
  const bubble = (turn) => h("div", { class: `bubble ${turn.role}` },
    h("div", { class: "small muted" }, turn.role === "interviewer" ? "Interviewer" : "You"), h("p", {}, turn.text));
  const push = (role, text) => {
    const turn = { role, text };
    history.push(turn);
    log.append(bubble(turn));
    log.scrollTop = log.scrollHeight;
    updateCounter();
  };
  const updateCounter = () => {
    const answered = history.filter((t) => t.role === "candidate").length;
    counter.textContent = `${answered} of up to ${maxTurns} answers`;
    finish.disabled = answered === 0;
  };
  const mockNote = notice("info", "Running on the offline mock model: it walks through the phases in order and grades by keywords and answer length. Pick a real model (set NVIDIA_API_KEY or OPENAI_API_KEY and restart) for an interviewer that reacts to what you say.");
  const syncNote = () => { mockNote.hidden = provider.value !== "mock"; };
  provider.addEventListener("change", syncNote);
  syncNote();
  const ask = async () => {
    answer.disabled = send.disabled = true;
    fill(status, spinner("The interviewer is thinking…"));
    try {
      const r = await api(`/api/sysdesign/cases/${id}/interview`, { body: { history, provider: provider.value } });
      maxTurns = r.max_turns;
      push("interviewer", r.message);
      fill(status);
      if (r.done) return finish.click();
      answer.disabled = send.disabled = false;
      answer.focus();
    } catch (error) {
      // Hand the unanswered turn back so the learner can edit it, retry, or end the interview.
      const last = history[history.length - 1];
      if (last && last.role === "candidate") {
        history.pop();
        log.lastChild.remove();
        answer.value = last.text;
        updateCounter();
      }
      answer.disabled = send.disabled = false;
      if (!history.length) start.hidden = false;
      fill(status, notice("bad", `${error.message} ${history.length ? "Your answer is back in the box: edit it or send it again." : "Press Start interview to try again."}`));
    }
  };
  start.addEventListener("click", () => { start.hidden = true; provider.disabled = true; ask(); });
  send.addEventListener("click", () => {
    const text = answer.value.trim();
    if (!text) return fill(status, notice("warn", "Write an answer first."));
    if (text.length > 6000) return fill(status, notice("warn", `Answers can be at most 6,000 characters; this one is ${text.length}.`));
    answer.value = "";
    push("candidate", text);
    ask();
  });
  answer.addEventListener("keydown", (event) => { if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) send.click(); });
  finish.addEventListener("click", async () => {
    answer.disabled = send.disabled = true;
    fill(status);
    let graded = false;
    await run(finish, feedback, async () => {
      const r = await api(`/api/sysdesign/cases/${id}/interview/feedback`, { body: { history, provider: provider.value } });
      graded = true;
      if (!r.parsed) return [h("h2", {}, "Feedback"), notice("warn", "The model did not return structured feedback, so nothing was saved. Its reply is below."), h("p", { style: "white-space:pre-wrap" }, r.summary)];
      const section = (title, items) => (items.length ? [h("h3", {}, title), list(items)] : null);
      return [
        h("h2", {}, "Feedback"),
        notice(r.overall >= 4 ? "good" : "warn", `${r.verdict} (${r.overall} of 5). ${r.score} of ${r.total} checklist points covered.`),
        h("p", {}, r.summary),
        h("div", { class: "panel tablewrap" }, h("table", {},
          h("thead", {}, h("tr", {}, ["Phase", "Score", "Comment"].map((t) => h("th", {}, t)))),
          h("tbody", {}, r.phases.map((p) => h("tr", {}, h("td", {}, p.title), h("td", {}, `${p.score} / 5`), h("td", {}, p.comment)))))),
        section("Strengths", r.strengths), section("Improve next time", r.improvements),
        section("Checklist points you covered", r.covered), section("Checklist points you missed", r.missed),
        h("p", {}, h("a", { href: `#/design/case/${id}` }, "Compare with the worked design")),
        h("p", { class: "muted small" }, `Graded by ${r.model}. Saved to your mock interview history.`),
      ];
    }, "Writing feedback…");
    if (graded) finish.hidden = send.hidden = answer.hidden = true;
    else answer.disabled = send.disabled = history[history.length - 1].role !== "interviewer";
  });
  return [
    crumbs({ href: "#/design", text: "System design" }, { href: `#/design/case/${id}`, text: m.title }, { text: "AI interviewer" }),
    h("h1", {}, `AI interviewer: ${m.title}`),
    mockNote,
    h("div", { class: "split" },
      h("div", {},
        h("div", { class: "panel" }, log, status, answer,
          h("div", { class: "row spread", style: "margin-top:10px" }, h("div", { class: "row" }, start, send, finish), counter))),
      h("div", {},
        h("div", { class: "panel" }, field("Model", provider),
          h("p", { class: "muted small" }, "The interviewer asks one question at a time and will not give the answer away. End the interview at any point to get feedback per phase.")),
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Phases"),
          m.phases.map((p) => h("div", { class: "phase" }, h("strong", {}, `${p.title} `), h("span", { class: "muted small" }, `${p.minutes} min`)))))),
    feedback,
  ];
});

route("/design/estimator", async () => {
  const fields = [
    ["daily_active_users", "Daily active users", 10000000], ["writes_per_user_per_day", "Writes per user per day", 2],
    ["reads_per_user_per_day", "Reads per user per day", 20], ["avg_object_bytes", "Bytes per stored object", 1000],
    ["avg_response_bytes", "Bytes per read response", 2000], ["retention_years", "Retention (years)", 5],
    ["replication_factor", "Replication factor", 3], ["peak_factor", "Peak / average", 3],
    ["cache_hot_fraction", "Hot fraction cached (0–1)", 0.2], ["qps_per_server", "QPS per app server", 1000],
  ];
  const inputs = Object.fromEntries(fields.map(([key, , value]) => [key, h("input", { type: "number", min: 0, step: "any", value })]));
  const out = h("div", { "aria-live": "polite" });
  const go = h("button", { class: "primary", type: "submit" }, "Calculate");
  const calculate = () => run(go, out, async () => {
    const body = Object.fromEntries(Object.entries(inputs).map(([k, el]) => [k, Number(el.value)]));
    const r = await api("/api/sysdesign/estimate", { body });
    return h("table", {}, h("tbody", {}, r.summary.map((s) => h("tr", {}, h("td", {}, s.label), h("td", { class: "num" }, h("strong", {}, s.value))))));
  }, "Calculating…");
  const form = h("form", { class: "panel" }, h("div", { class: "form" }, fields.map(([key, label]) => field(label, inputs[key]))), h("div", { style: "margin-top:12px" }, go));
  form.addEventListener("submit", (event) => { event.preventDefault(); calculate(); });
  calculate();
  return [
    crumbs({ href: "#/design", text: "System design" }, { text: "Estimator" }),
    h("h1", {}, "Back-of-the-envelope estimator"),
    h("p", { class: "muted" }, "Turn a few assumptions into QPS, storage, bandwidth, cache size and server count."),
    h("div", { class: "cols" }, form, h("div", { class: "panel tablewrap" }, out)),
    notice("info", "Rule of thumb: a day has about 86,400 seconds, so 1 million requests per day is roughly 12 per second."),
  ];
});

// ---------------------------------------------------------- AI engineering
const aiTabs = (active) => h("div", { class: "tabs" }, [["", "Lessons"], ["/rag", "RAG lab"], ["/agent", "Agent lab"], ["/evals", "Evals lab"]].map(([path, label]) =>
  h("a", { href: `#/ai${path}`, class: active === path ? "active" : "" }, label)));

let aiConfigCache = null;
const aiConfig = async () => (aiConfigCache = aiConfigCache || (await api("/api/ai/config")));

function providerPicker(config) {
  const control = select(config.providers.map((p) => [p.id, `${p.label}${p.configured ? "" : " (no key set)"}`]), config.default_provider);
  for (const option of control.options) option.disabled = !config.providers.find((p) => p.id === option.value).configured;
  return control;
}

const providerNote = (config) => config.default_provider === "mock"
  ? notice("info", "Running on the offline mock model, which answers by copying sentences from the retrieved text. Set NVIDIA_API_KEY or OPENAI_API_KEY and restart to use a real model.")
  : null;

function configForm(config, initial) {
  const d = { ...config.defaults, ...(initial || {}) };
  const controls = {
    chunker: select(config.chunkers, d.chunker),
    chunk_size: h("input", { type: "number", min: 50, max: 4000, step: 50, value: d.chunk_size }),
    chunk_overlap: h("input", { type: "number", min: 0, max: 2000, step: 10, value: d.chunk_overlap }),
    mode: select(config.modes, d.mode),
    reranker: select(config.rerankers, d.reranker),
    top_k: h("input", { type: "number", min: 1, max: 20, value: d.top_k }),
    embedder: select(config.embedders.filter((e) => e.configured).map((e) => [e.id, e.label]), d.embedder),
  };
  const labels = { chunker: "Chunker", chunk_size: "Chunk size (chars)", chunk_overlap: "Overlap (chars)", mode: "Retrieval", reranker: "Reranker", top_k: "Top k", embedder: "Embeddings" };
  return {
    element: h("div", { class: "form" }, Object.entries(controls).map(([key, control]) => field(labels[key], control))),
    value: () => Object.fromEntries(Object.entries(controls).map(([k, el]) => [k, el.type === "number" ? Number(el.value) : el.value])),
  };
}

const hitCard = (hit, number) => h("div", { class: `chunk ${hit.cited ? "cited" : ""}` },
  h("div", { class: "row" }, h("strong", {}, `[${number}] ${hit.title}`), hit.cited ? tag("Cited", "good") : null,
    Object.entries(hit.sources || {}).map(([name, rank]) => tag(`${name} #${rank}`)), h("span", { class: "muted small" }, `score ${hit.score}`)),
  h("p", {}, hit.text));

route("/ai", async () => {
  const [lessons, config] = await Promise.all([api("/api/ai/lessons"), aiConfig()]);
  return [
    h("h1", {}, "AI engineering"), aiTabs(""), providerNote(config),
    h("div", { class: "grid" }, lessons.map((l, i) => h("a", { class: "card", href: `#/ai/lesson/${l.id}` },
      h("h3", {}, `${i + 1}. ${l.title}`), h("p", { class: "muted small" }, l.summary), l.done ? tag("Studied", "good") : null))),
    h("h2", {}, "Labs"),
    h("div", { class: "grid" },
      h("a", { class: "card", href: "#/ai/rag" }, h("h3", {}, "RAG lab"), h("p", { class: "muted small" }, "Ask questions over documents and see how chunking and retrieval settings change what is found.")),
      h("a", { class: "card", href: "#/ai/agent" }, h("h3", {}, "Agent lab"), h("p", { class: "muted small" }, "Watch a ReAct agent think, call tools and observe, step by step.")),
      h("a", { class: "card", href: "#/ai/evals" }, h("h3", {}, "Evals lab"), h("p", { class: "muted small" }, "Score configurations on a golden question set and compare them side by side."))),
  ];
});

route("/ai/lesson/([^/]+)", async (id) => {
  const l = await api(`/api/ai/lessons/${id}`);
  const lab = { rag: "/rag", agents: "/agent", evals: "/evals" }[id];
  return [
    crumbs({ href: "#/ai", text: "AI engineering" }, { text: "Lesson" }),
    h("div", { class: "row spread" }, h("h1", {}, l.title), studiedToggle("lesson", l)),
    h("p", {}, l.summary),
    l.sections.map((s) => h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, s.heading), s.body ? h("p", {}, s.body) : null, s.bullets ? list(s.bullets) : null)),
    lab ? h("p", {}, h("a", { class: "btn", href: `#/ai${lab}` }, "Try it in the lab")) : null,
    h("h2", {}, "Interview questions"),
    h("div", { class: "panel" }, l.questions.map((q) => h("details", {}, h("summary", {}, q.q), h("p", { style: "margin-top:6px" }, q.a)))),
  ];
});

route("/ai/rag", async () => {
  const config = await aiConfig();
  const form = configForm(config);
  const provider = providerPicker(config);
  const question = h("input", { type: "text", style: "flex:1;min-width:220px", "aria-label": "Question", value: "How many requests per minute can a Team API key send?" });
  const out = h("div", { "aria-live": "polite" });
  const ask = h("button", { class: "primary", type: "submit" }, "Ask");
  const compare = h("button", { type: "button" }, "Compare retrievers");
  const chunks = h("button", { type: "button" }, "Preview chunks");

  const askForm = h("form", { class: "row" }, question, ask);
  askForm.addEventListener("submit", (event) => {
    event.preventDefault();
    run(ask, out, async () => {
      const r = await api("/api/ai/rag/query", { body: { question: question.value, config: form.value(), provider: provider.value } });
      return [
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Answer"), h("p", { style: "white-space:pre-wrap" }, r.answer),
          h("p", { class: "muted small" }, `${r.model} · ${r.index.chunks} chunks indexed · ${r.index.embedder}`)),
        h("h3", {}, `Retrieved context (${r.hits.length})`),
        r.hits.length ? r.hits.map((hit) => hitCard(hit, hit.number)) : h("p", { class: "muted" }, "Nothing relevant was retrieved."),
      ];
    }, "Retrieving and generating…");
  });
  compare.addEventListener("click", () => run(compare, out, async () => {
    const base = form.value();
    if (base.reranker === "llm") base.reranker = "none";
    const r = await api("/api/ai/rag/compare", { body: { question: question.value, configs: config.modes.map((mode) => ({ ...base, mode })) } });
    return [h("p", { class: "muted" }, "Same question and chunks, three retrievers. Look for chunks one finds and another misses."),
      h("div", { class: "grid", style: "grid-template-columns:repeat(auto-fit,minmax(280px,1fr))" }, r.map((c) =>
        h("div", {}, h("h3", {}, c.config.mode), c.hits.length ? c.hits.map((hit, i) => hitCard(hit, i + 1)) : h("p", { class: "muted" }, "No hits."))))];
  }, "Retrieving…"));
  chunks.addEventListener("click", () => run(chunks, out, async () => {
    const r = await api("/api/ai/rag/chunks", { body: form.value() });
    return [h("p", {}, `${r.stats.chunks} chunks from ${r.stats.documents} documents; average ${r.stats.avg_chunk_chars} characters, longest ${r.stats.max_chunk_chars}.`),
      r.chunks.map((c) => h("div", { class: "chunk" }, h("div", { class: "row" }, h("strong", {}, c.title), tag(`#${c.index}`), h("span", { class: "muted small" }, `${c.text.length} chars`)), h("p", {}, c.text)))];
  }, "Chunking…"));

  const docs = h("div");
  const docMessage = h("div", { "aria-live": "polite" });
  const loadDocs = async () => {
    const items = await api("/api/ai/documents");
    fill(docs, ...items.map((d) => {
      const remove = h("button", { class: "link small", "aria-label": `Remove ${d.title}` }, "Remove");
      remove.addEventListener("click", async () => {
        try { await api(`/api/ai/documents/${encodeURIComponent(d.id)}`, { method: "DELETE" }); await loadDocs(); }
        catch (error) { fill(docMessage, notice("bad", error.message)); }
      });
      return h("div", { class: "row spread small", style: "padding:3px 0" }, h("span", {}, d.title, " ", h("span", { class: "muted" }, `${d.characters} chars`)), remove);
    }));
    if (!items.length) docs.append(h("p", { class: "muted small" }, "No documents loaded."));
  };
  await loadDocs();
  const file = h("input", { type: "file", accept: ".txt,.md,.pdf", "aria-label": "Add a document" });
  file.addEventListener("change", async () => {
    const chosen = file.files[0];
    if (!chosen) return;
    fill(docMessage, spinner("Indexing…"));
    try {
      await api(`/api/ai/documents/${encodeURIComponent(chosen.name)}`, { method: "PUT", body: chosen, raw: true });
      fill(docMessage, notice("good", `Added ${chosen.name}.`));
      await loadDocs();
    } catch (error) { fill(docMessage, notice("bad", error.message)); }
    file.value = "";
  });

  return [
    h("h1", {}, "AI engineering"), aiTabs("/rag"), providerNote(config),
    h("div", { class: "cols" },
      h("div", {},
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Pipeline settings"), form.element,
          h("div", { style: "margin-top:10px" }, field("Model", provider)),
          h("div", { class: "row", style: "margin-top:12px" }, compare, chunks)),
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Documents"), docs,
          h("div", { style: "margin-top:10px" }, file), h("p", { class: "muted small", style: "margin-top:6px" }, "TXT, Markdown or PDF, up to 5 MB. Uploads last until the server restarts."), docMessage)),
      h("div", {}, h("div", { class: "panel" }, askForm,
        h("p", { class: "muted small", style: "margin:8px 0 0" }, "The sample documents describe a fictional cloud product: billing, rate limits, SLA, security, retention, regions, support and incidents.")), out)),
  ];
});

function traceSteps(steps) {
  return steps.map((s) => h("div", { class: `step ${s.final_answer ? "final" : s.error ? "err" : ""}` },
    h("div", { class: "row" }, h("strong", {}, `Step ${s.number}`), s.action ? tag(s.action, "accent") : null, s.error ? tag(s.error, "bad") : null,
      s.seconds !== undefined ? h("span", { class: "muted small" }, `${s.seconds}s`) : null),
    s.thought ? h("p", {}, h("em", {}, "Thought: "), s.thought) : null,
    s.action ? h("pre", {}, `${s.action}(${s.action_input || ""})`) : null,
    s.observation ? h("details", { open: s.observation.length < 400 }, h("summary", { class: "small" }, "Observation"), h("pre", {}, s.observation)) : null,
    s.final_answer ? h("p", {}, h("em", {}, "Final answer: "), s.final_answer) : null));
}

route("/ai/agent", async () => {
  const config = await aiConfig();
  const provider = providerPicker(config);
  const mode = select([["react", "ReAct (one step at a time)"], ["plan", "Plan and execute"]], "react");
  const maxSteps = h("input", { type: "number", min: 1, max: 12, value: 6 });
  const question = h("textarea", { rows: 3, "aria-label": "Task for the agent", value: "How much does the Team plan cost per member per month, and what is 49 * 12?" });
  const out = h("div", { "aria-live": "polite" });
  const go = h("button", { class: "primary" }, "Run agent");
  const examples = [
    "How much does the Team plan cost per member per month, and what is 49 * 12?",
    "How many requests per minute can a Team API key send?",
    "Use python to print the first 10 square numbers",
    "How often are databases backed up? Then compute 24 / 6",
  ];
  go.addEventListener("click", () => run(go, out, async () => {
    const r = await api("/api/ai/agent", { body: { question: question.value, mode: mode.value, max_steps: Number(maxSteps.value), provider: provider.value } });
    const head = h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Answer"), h("p", { style: "white-space:pre-wrap" }, r.answer), h("p", { class: "muted small" }, r.model));
    if (r.mode === "plan") {
      return [head, h("h3", {}, "Plan"), h("ol", {}, r.plan.map((p) => h("li", {}, p))),
        r.steps.map((s) => h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, `Task ${s.number}: ${s.task}`),
          s.stopped === "max_steps" ? notice("warn", "Stopped at the step limit.") : null, traceSteps(s.steps), h("p", {}, h("strong", {}, "Result: "), s.answer)))];
    }
    return [head, r.stopped === "max_steps" ? notice("warn", "The agent hit the step limit before answering.") : null,
      h("h3", {}, `Trace (${r.steps.length} steps, ${r.tool_calls} tool calls)`), h("div", { class: "panel" }, traceSteps(r.steps))];
  }, "The agent is working…"));
  return [
    h("h1", {}, "AI engineering"), aiTabs("/agent"), providerNote(config),
    h("div", { class: "cols" },
      h("div", {},
        h("div", { class: "panel" }, h("div", { style: "display:grid;gap:10px" }, field("Strategy", mode), field("Step limit", maxSteps), field("Model", provider))),
        h("div", { class: "panel" }, h("h3", { style: "margin-top:0" }, "Tools"), list([
          [h("code", {}, "search_docs"), " searches the RAG lab documents"],
          [h("code", {}, "calculator"), " evaluates arithmetic safely"],
          [h("code", {}, "python"), " runs a short script in a sandbox"]]))),
      h("div", {},
        h("div", { class: "panel" }, question, h("div", { class: "row", style: "margin-top:10px" }, go),
          h("p", { class: "muted small", style: "margin:10px 0 4px" }, "Examples"),
          examples.map((e) => { const b = h("button", { class: "link small", style: "display:block;text-align:left;margin-bottom:4px" }, e); b.addEventListener("click", () => { question.value = e; }); return b; })),
        out)),
  ];
});

const METRICS = [["hit", "Hit rate"], ["recall", "Recall@k"], ["precision", "Precision@k"], ["mrr", "MRR"], ["ndcg", "nDCG"],
  ["contains", "Contains answer"], ["exact_match", "Exact match"], ["f1", "Token F1"], ["faithfulness", "Faithfulness /5"], ["relevance", "Relevance /5"]];
const metricText = (key, value) => (value === undefined ? "–" : ["faithfulness", "relevance"].includes(key) ? value.toFixed(2) : value.toFixed(3));

function metricsTable(results) {
  const used = METRICS.filter(([key]) => results.some((r) => r.metrics[key] !== undefined));
  return h("div", { class: "panel tablewrap" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, "Configuration"), used.map(([, label]) => h("th", { class: "num" }, label)))),
    h("tbody", {}, results.map((r) => h("tr", {}, h("td", {}, r.name, r.created_at ? h("div", { class: "muted small" }, `${r.created_at.replace("T", " ").slice(0, 16)} · ${r.config.model || "retrieval only"}`) : null),
      used.map(([key]) => {
        const best = Math.max(...results.map((x) => x.metrics[key] ?? -1));
        const value = r.metrics[key];
        return h("td", { class: "num" }, value !== undefined && value === best && results.length > 1 ? h("strong", {}, metricText(key, value)) : metricText(key, value));
      }))))));
}

route("/ai/evals", async () => {
  const [config, golden, history] = await Promise.all([aiConfig(), api("/api/ai/evals/golden"), api("/api/ai/evals/experiments")]);
  const provider = providerPicker(config);
  const presets = [
    { ...config.defaults }, { ...config.defaults, mode: "dense" }, { ...config.defaults, mode: "bm25" },
    { ...config.defaults, chunker: "fixed", chunk_size: 200, chunk_overlap: 0, mode: "dense" },
  ];
  const forms = [];
  const formsBox = h("div");
  const addForm = (initial) => {
    if (forms.length >= 6) return;
    const form = configForm(config, initial);
    const remove = h("button", { class: "link small", type: "button" }, "Remove");
    const box = h("div", { class: "panel" }, h("div", { class: "row spread" }, h("strong", {}, "Configuration"), remove), h("div", { style: "margin-top:8px" }, form.element));
    remove.addEventListener("click", () => { if (forms.length > 1) { forms.splice(forms.indexOf(form), 1); box.remove(); } });
    forms.push(form); formsBox.append(box);
  };
  presets.forEach(addForm);
  const add = h("button", { type: "button" }, "Add configuration");
  add.addEventListener("click", () => addForm());
  const answers = h("input", { type: "checkbox", checked: true });
  const judges = h("input", { type: "checkbox" });
  const limit = h("input", { type: "number", min: 1, max: golden.length, value: golden.length, style: "width:80px" });
  const out = h("div", { "aria-live": "polite" });
  const past = h("div");
  const drawHistory = (items) => fill(past, ...(items.length ? [metricsTable(items)] : [h("p", { class: "muted" }, "No saved runs yet.")]));
  drawHistory(history);
  const go = h("button", { class: "primary" }, "Run evaluation");
  go.addEventListener("click", () => run(go, out, async () => {
    const r = await api("/api/ai/evals/run", { body: { configs: forms.map((f) => f.value()), with_answers: answers.checked, with_judges: judges.checked, limit: Number(limit.value), provider: provider.value } });
    drawHistory(await api("/api/ai/evals/experiments"));
    const chart = h("div", { class: "panel" }, ["recall", "mrr", "contains", "f1"].filter((k) => r.results[0].metrics[k] !== undefined).map((key) => [
      h("h3", { style: "margin-top:0" }, METRICS.find(([k]) => k === key)[1]),
      r.results.map((x) => h("div", { class: "metric", style: "grid-template-columns:minmax(120px,240px) 1fr 52px" }, h("span", {}, x.name), bar(x.metrics[key]), h("span", { class: "num" }, metricText(key, x.metrics[key])))), h("div", { style: "height:10px" })]));
    const rows = r.results.map((x) => h("details", {}, h("summary", {}, `Per-question results: ${x.name}`), h("div", { class: "tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Question", "Expected", "Answer", "Evidence found", "Rank"].map((t) => h("th", {}, t)))),
      h("tbody", {}, x.rows.map((row) => h("tr", {}, h("td", {}, row.question), h("td", {}, row.reference), h("td", {}, row.answer || "–"),
        h("td", {}, tag(row.hit ? "Yes" : "No", row.hit ? "good" : "bad")), h("td", {}, row.mrr ? Math.round(1 / row.mrr) : "–"))))))));
    return [h("h2", {}, "This run"), metricsTable(r.results), chart, rows];
  }, "Running the golden set through each configuration…"));
  const clear = h("button", { class: "link small" }, "Clear saved runs");
  clear.addEventListener("click", async () => { if (confirm("Delete all saved evaluation runs?")) { await api("/api/ai/evals/experiments", { method: "DELETE" }); drawHistory([]); } });
  return [
    h("h1", {}, "AI engineering"), aiTabs("/evals"), providerNote(config),
    h("p", { class: "muted" }, `Each configuration answers ${golden.length} golden questions about the sample documents. Retrieval metrics check whether the evidence was found; answer metrics compare with the reference answer.`),
    formsBox,
    h("div", { class: "panel" }, h("div", { class: "row" }, add, field("Model", provider), field("Questions", limit),
      h("label", { class: "row small" }, answers, "Generate answers"), h("label", { class: "row small" }, judges, "LLM judges (slower)"), go)),
    out,
    h("div", { class: "row spread" }, h("h2", {}, "Saved runs"), clear), past,
    h("details", {}, h("summary", {}, `Golden dataset (${golden.length} questions)`), h("div", { class: "tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Question", "Reference answer", "Source"].map((t) => h("th", {}, t)))),
      h("tbody", {}, golden.map((g) => h("tr", {}, h("td", {}, g.question), h("td", {}, g.answer), h("td", {}, g.doc))))))),
  ];
});

render();
