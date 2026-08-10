"use strict";

// ----------------------------------------------------------------------------
// CoGym PWA — a mobile-first client for the CoGym coach API (same-origin /api).
// Vanilla JS, no build step, so it can be served directly by FastAPI.
// ----------------------------------------------------------------------------

const KG_TO_LB = 2.2046226;

const App = {
  state: {
    profile: null,
    view: "today",
    chat: JSON.parse(localStorage.getItem("cogym_chat") || "null"),
    seen: new Set(JSON.parse(localStorage.getItem("cogym_seen_ach") || "[]")),
  },
};

const $ = (sel) => document.querySelector(sel);
const root = () => $("#app");

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );
}

async function api(path, method = "GET", body) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch("/api" + path, opts);
  if (!resp.ok) {
    let detail = resp.statusText;
    try { detail = (await resp.json()).detail || detail; } catch (e) {}
    throw new Error(detail);
  }
  if (resp.status === 204) return null;
  return resp.json();
}

function toast(msg) {
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 2800);
}

function units() { return (App.state.profile && App.state.profile.units) || "kg"; }
// Isometric moves are logged as a timed hold (seconds), not reps/weight. Keep in
// sync with exercise_library's hold flag so manually-typed/routine planks match too.
const HOLD_MOVES = new Set(["plank"]);
// Local YYYY-MM-DD (matches the server's local workout dates; avoids UTC off-by-one).
function isoLocal(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function fmtWeight(kg) {
  if (!kg) return "—";
  return units() === "lb" ? `${Math.round(kg * KG_TO_LB)} lb` : `${(+kg).toLocaleString()} kg`;
}

function spinner() { return `<div class="spinner"></div>`; }

// --- Exercise how-to guides (GIF + instructions + muscles) ---
const GUIDE_ALIASES = {
  "pull ups": "pullups", "pull-ups": "pullups", "chin ups": "pullups",
  "pushups": "push ups", "push-ups": "push ups", "press ups": "push ups",
  "ohp": "overhead press", "military press": "overhead press", "shoulder press": "dumbbell shoulder press",
  "rdl": "romanian deadlift", "romanian deadlifts": "romanian deadlift",
  "db row": "dumbbell row", "bent over row": "barbell row", "bent-over row": "barbell row",
  "tricep pushdown": "cable tricep pushdown", "pushdown": "cable tricep pushdown",
  "lat pulldowns": "lat pulldown", "dips": "tricep dips", "lunge": "walking lunge",
  "lunges": "walking lunge", "calf raises": "calf raise", "bicep curl": "dumbbell curl",
  "lateral raises": "lateral raise", "side lateral raise": "lateral raise",
};

function guideFor(name) {
  const g = App.state.guides || {};
  const k = (name || "").trim().toLowerCase();
  if (g[k]) return g[k];
  if (GUIDE_ALIASES[k] && g[GUIDE_ALIASES[k]]) return g[GUIDE_ALIASES[k]];
  for (const key in g) { if (k && (k === key || k.includes(key) || key.includes(k))) return g[key]; }
  return null;
}
function hasGuide(name) { return !!guideFor(name); }

function openGuide(name) {
  const g = guideFor(name);
  if (!g) return toast("No demo for this one yet — coming soon.");
  const chips = [
    ...(g.primary || []).map((m) => `<span class="mchip mp">${esc(m)}</span>`),
    ...(g.secondary || []).map((m) => `<span class="mchip">${esc(m)}</span>`),
  ].join("");
  const steps = (g.instructions || []).map((s) => `<li>${esc(s)}</li>`).join("");
  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `
    <div class="modal">
      <button class="modal-close" aria-label="Close">✕</button>
      <img class="guide-gif" src="${g.gif}" alt="${esc(name)} demonstration" loading="lazy"/>
      <h3 class="guide-title">${esc(name)}</h3>
      ${chips ? `<div class="mchips">${chips}</div>` : ""}
      <div id="guide-hist"></div>
      <div class="muted" style="font-size:.7rem;letter-spacing:1px;margin:12px 0 4px">HOW TO</div>
      <ol class="guide-steps">${steps || "<li>Focus on controlled reps and full range of motion.</li>"}</ol>
      <button class="btn btn-sm" id="guide-add" style="margin-top:6px">➕ Start a session with this</button>
      <div class="muted" style="font-size:.66rem;margin-top:10px">Demo: Free Exercise DB (public domain)</div>
    </div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };
  el.querySelector("#guide-add").onclick = () => {
    close();
    openSession([{ name: (name || "").toLowerCase(), sets: 3, reps: 10 }], name);
  };

  // Your-progress section (SDT competence): best e1RM + trend for this lift.
  (async () => {
    try {
      const m = await api("/metrics/" + encodeURIComponent((name || "").toLowerCase()));
      const e1 = (m || []).map((r) => r.estimated_1rm || 0).filter(Boolean);
      const host = el.querySelector("#guide-hist");
      if (!host) return;
      if (e1.length) {
        const best = Math.max(...e1);
        host.innerHTML = `<div class="muted" style="font-size:.7rem;letter-spacing:1px;margin:14px 0 2px">YOUR PROGRESS</div>
          <div style="display:flex;justify-content:space-between;font-size:.85rem"><span class="muted">Best est. 1RM</span><span style="color:var(--green)">${fmtWeight(best)}</span></div>
          ${e1.length > 1 ? sparkline(e1) : ""}`;
      } else {
        // Bodyweight move (no external load) → show a rep PR so calisthenics progress is visible.
        const bs = await api("/exercises/best-set/" + encodeURIComponent((name || "").toLowerCase()));
        if (bs && bs.reps) {
          host.innerHTML = `<div class="muted" style="font-size:.7rem;letter-spacing:1px;margin:14px 0 2px">YOUR PROGRESS</div>
            <div style="display:flex;justify-content:space-between;font-size:.85rem"><span class="muted">Best set</span><span style="color:var(--green)">${bs.reps} reps${bs.weight ? " · " + fmtWeight(bs.weight) : ""}</span></div>`;
        }
      }
    } catch (e) { /* history is best-effort */ }
  })();
}

// --- Rest timer (the #1 in-gym ask) ---
function beep() {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const a = new Ctx();
    const o = a.createOscillator(), g = a.createGain();
    o.connect(g); g.connect(a.destination);
    o.frequency.value = 880; o.type = "sine";
    g.gain.setValueAtTime(0.25, a.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, a.currentTime + 0.45);
    o.start(); o.stop(a.currentTime + 0.46);
  } catch (e) { /* audio not available */ }
}

function notifyRestDone() {
  try {
    if ("Notification" in window && Notification.permission === "granted") {
      new Notification("Rest over 💪", { body: "Hit your next set.", icon: "/static/icons/icon-192.png", tag: "cogym-rest" });
    }
  } catch (e) { /* notifications optional */ }
}

function startRest(sec) {
  // Ask once so the alert can fire even with the screen off / app backgrounded.
  try {
    if ("Notification" in window && Notification.permission === "default") Notification.requestPermission();
  } catch (e) { /* ignore */ }
  clearInterval(App.state.restInterval);
  let rem = sec;
  App.state.restRemaining = rem;
  const disp = $("#rest-time");
  const tick = () => {
    App.state.restRemaining = rem;
    const m = Math.floor(rem / 60), s = rem % 60;
    if (disp) disp.textContent = `${m}:${String(s).padStart(2, "0")}`;
    if (rem <= 0) {
      clearInterval(App.state.restInterval); App.state.restInterval = null;
      if (disp) { disp.textContent = "GO 💪"; disp.classList.add("rest-done"); }
      beep();
      if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
      notifyRestDone();
      toast("Rest over — hit your next set! 💪");
      return;
    }
    rem--;
  };
  if (disp) disp.classList.remove("rest-done");
  tick();
  App.state.restInterval = setInterval(tick, 1000);
}

// Generic name-entry modal (used by Save-as-routine).
function openNameModal(title, placeholder, onSave) {
  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `<div class="modal">
      <button class="modal-close">✕</button>
      <h3 class="guide-title" style="text-transform:none">${esc(title)}</h3>
      <div style="display:flex;gap:8px;margin-top:6px">
        <input id="name-input" placeholder="${esc(placeholder)}" maxlength="60" style="flex:1"/>
        <button class="btn btn-sm" id="name-save" style="width:auto;margin-top:0;padding:0 18px">Save</button>
      </div><div style="height:8px"></div></div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };
  const save = () => {
    const v = el.querySelector("#name-input").value.trim();
    if (!v) return;
    close();
    onSave(v);
  };
  el.querySelector("#name-save").onclick = save;
  el.querySelector("#name-input").addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });
  el.querySelector("#name-input").focus();
}

// --- Plate calculator (in-gym staple) ---
function openPlateCalc(total) {
  const u = units();
  const bar = u === "lb" ? 45 : 20;
  const plates = u === "lb" ? [45, 35, 25, 10, 5, 2.5] : [25, 20, 15, 10, 5, 2.5, 1.25];
  let body = "";
  if (!total || total <= bar) {
    body = `<p class="muted">Just the empty bar (${bar}${u})${total ? "" : " — or a bodyweight/machine lift"}.</p>`;
  } else {
    let per = (total - bar) / 2;
    const used = [];
    for (const p of plates) { while (per >= p - 1e-9) { used.push(p); per -= p; } }
    const chips = used.map((p) => `<span class="plate-chip">${p}</span>`).join("") || '<span class="muted">—</span>';
    const leftover = per > 0.05 ? `<div class="muted" style="font-size:.76rem;margin-top:8px">Closest loadable — ${(per).toFixed(2)}${u}/side short of exact.</div>` : "";
    body = `<p class="muted" style="font-size:.85rem;margin:0 0 10px">${bar}${u} bar + per side:</p>
            <div class="plate-row">${chips}</div>${leftover}`;
  }
  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `<div class="modal" style="text-align:center">
      <button class="modal-close">✕</button>
      <h3 class="guide-title" style="text-transform:none">🏋️ ${total ? total + " " + u : "Plate math"}</h3>
      ${body}
      <div style="height:8px"></div>
    </div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };
}

// Swap an exercise for a same-muscle alternative (autonomy + "no free rack").
async function openSwap(i) {
  const ex = App.state.session[i];
  if (!ex) return;
  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `<div class="modal">
      <button class="modal-close">✕</button>
      <h3 class="guide-title" style="text-transform:none">⇄ Swap ${esc(ex.name)}</h3>
      <p class="muted" style="font-size:.82rem;margin:2px 0 10px">Same muscles, your equipment. Tap one to substitute.</p>
      <div id="swap-list" class="muted" style="font-size:.85rem">Finding alternatives…</div>
    </div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };
  try {
    const res = await api("/exercises/alternatives/" + encodeURIComponent((ex.name || "").toLowerCase()));
    const alts = (res && res.alternatives) || [];
    const host = el.querySelector("#swap-list");
    if (!alts.length) { host.textContent = "No close alternatives for your equipment."; return; }
    host.classList.remove("muted");
    host.innerHTML = alts.map((n) => `<button class="btn btn-ghost btn-sm swap-pick" data-n="${esc(n)}" style="text-align:left">${esc(n)}</button>`).join("");
    host.querySelectorAll(".swap-pick").forEach((b) => {
      b.onclick = () => {
        const row = App.state.session[i];
        row.name = b.dataset.n;
        row.hold = HOLD_MOVES.has(b.dataset.n);
        // The old lift's load doesn't carry to a different movement — clear it so a
        // 60kg bench doesn't become a nonsensical 60kg of push-ups. Reps stay as a target.
        row.sets.forEach((s) => { s.weight = 0; s.rpe = 0; s.done = false; });
        close();
        renderSessRows();
        loadLastPerf();  // refresh last-time hints for the new lift
        toast(`Swapped to ${b.dataset.n}`);
      };
    });
  } catch (e) { el.querySelector("#swap-list").textContent = e.message; }
}

// --- Warm-up ramp (advisory; doesn't pollute working-set metrics) ---
function roundTo(x, step) { return Math.round(x / step) * step; }

function openWarmup(workingDisplay) {
  const u = units();
  const step = u === "lb" ? 5 : 2.5;
  const bar = u === "lb" ? 45 : 20;
  let body;
  if (!workingDisplay || workingDisplay <= bar) {
    body = `<p class="muted">Enter your working weight first and I'll build a warm-up ramp.</p>`;
  } else {
    const ramp = [
      [bar, 5, "empty bar"],
      [Math.max(bar, roundTo(workingDisplay * 0.5, step)), 5, "50%"],
      [Math.max(bar, roundTo(workingDisplay * 0.7, step)), 3, "70%"],
      [Math.max(bar, roundTo(workingDisplay * 0.85, step)), 2, "85%"],
    ];
    const rows = ramp.map((r) => `<div class="warm-row"><span>${r[0]} ${u} × ${r[1]}</span><span class="muted">${r[2]}</span></div>`).join("");
    body = `${rows}<div class="warm-row work"><span>${workingDisplay} ${u} × work</span><span class="muted">working sets</span></div>
            <div class="muted" style="font-size:.74rem;margin-top:8px">Rest 60–90s between warm-ups, longer before your first working set.</div>`;
  }
  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `<div class="modal">
      <button class="modal-close">✕</button>
      <h3 class="guide-title" style="text-transform:none">🔥 Warm-up ramp</h3>
      ${body}<div style="height:8px"></div></div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };
}

// Best estimated 1RM across the current working sets (live competence feedback).
function e1rmHint(ex) {
  const f = units() === "lb" ? KG_TO_LB : 1;
  let best = 0;
  for (const s of ex.sets) {
    const w = (parseFloat(s.weight) || 0) / f, r = parseInt(s.reps) || 0;
    if (w > 0 && r > 0) best = Math.max(best, w * (1 + r / 30));
  }
  if (best <= 0) return "";
  return `<div class="e1rm-hint">Est. 1RM this session: <b>${fmtWeight(Math.round(best * 10) / 10)}</b></div>`;
}

// Wire any element carrying data-guide to open its demo.
function bindGuides(scope) {
  (scope || document).querySelectorAll("[data-guide]").forEach((el) => {
    el.onclick = (ev) => { ev.stopPropagation(); openGuide(el.dataset.guide); };
  });
}

// ----------------------------------------------------------------------------
// Boot
// ----------------------------------------------------------------------------
async function boot() {
  // Exercise how-to guides (GIFs + instructions). Best-effort; app works without.
  try {
    App.state.guides = await (await fetch("/static/exercises/index.json")).json();
  } catch (e) {
    App.state.guides = {};
  }
  try {
    App.state.bodymap = await (await fetch("/static/bodymap.json")).json();
  } catch (e) {
    App.state.bodymap = null;
  }
  try {
    App.state.profile = await api("/profile");
  } catch (e) {
    root().innerHTML = `<div class="card"><h3>Can't reach the server</h3>
      <p class="muted">${esc(e.message)}</p>
      <p class="muted">Make sure the CoGym backend is running.</p></div>`;
    return;
  }
  if (!App.state.profile.onboarded) {
    $("#bottom-nav").classList.add("hidden");
    renderOnboarding();
  } else {
    $("#bottom-nav").classList.remove("hidden");
    setupNav();
    switchView("today");
  }
}

function setupNav() {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.onclick = () => switchView(btn.dataset.view);
  });
  // Settings gear lives in the re-rendered header — delegate once.
  if (!App.state._settingsBound) {
    document.addEventListener("click", (e) => {
      if (e.target.closest("#settings-btn")) openSettings();
    });
    App.state._settingsBound = true;
  }
}

function openSettings() {
  const p = App.state.profile || {};
  const sel = {
    goal: p.goal || "general_fitness", level: p.experience_level || "beginner",
    style: p.preferred_style || "full_body", freq: p.training_frequency || 3,
    units: p.units || "kg", equip: new Set(p.equipment || ["bodyweight"]),
  };
  const grid = (id, opts, cur, cols) =>
    `<div class="choice-grid" id="${id}"${cols ? ` style="grid-template-columns:${cols}"` : ""}>` +
    opts.map(([k, l]) => `<div class="choice ${k === cur ? "sel" : ""}" data-k="${k}">${l}</div>`).join("") + `</div>`;

  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `<div class="modal">
      <button class="modal-close">✕</button>
      <h3 class="guide-title" style="text-transform:none">⚙ Settings</h3>
      <label>Name</label><input id="set-name" value="${esc(p.name || "")}" maxlength="40"/>
      <label>Main goal</label>${grid("set-goal", GOALS, sel.goal)}
      <label>Experience</label>${grid("set-level", LEVELS, sel.level, "1fr 1fr 1fr")}
      <label>Training split</label>${grid("set-style", STYLES, sel.style, "1fr")}
      <label>Days per week: <span id="set-freq-val" style="color:var(--green)">${sel.freq}</span></label>
      <input id="set-freq" type="range" min="1" max="7" value="${sel.freq}"/>
      <label>Units</label>${grid("set-units", [["kg", "kg"], ["lb", "lb"]], sel.units)}
      <label>Equipment</label>
      <div class="chip-row" id="set-equip">${EQUIP.map((e) => `<div class="chip ${sel.equip.has(e) ? "sel" : ""}" data-k="${e}">${e}</div>`).join("")}</div>
      <button class="btn" id="set-save" style="margin-top:16px">Save</button>
      <div class="card" style="border-color:var(--gold);margin-top:14px">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="color:var(--gold);font-weight:700">⭐ CoGym Pro</span>
          <button class="btn btn-sm" id="set-pro" style="width:auto;margin-top:0;padding:0 14px">${p.is_premium ? "Turn off (demo)" : "Start free trial"}</button>
        </div>
        <div class="muted" style="font-size:.8rem;margin-top:6px">Unlimited AI coaching, adaptive programs & deeper analytics.</div>
      </div>
      <button class="btn btn-ghost btn-sm" id="set-export" style="margin-top:12px">⬇ Export my data (CSV)</button>
      <div style="height:8px"></div>
    </div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };

  const single = (id, key) => el.querySelectorAll(`#${id} .choice`).forEach((c) => {
    c.onclick = () => { el.querySelectorAll(`#${id} .choice`).forEach((x) => x.classList.remove("sel")); c.classList.add("sel"); sel[key] = c.dataset.k; };
  });
  single("set-goal", "goal"); single("set-level", "level"); single("set-style", "style"); single("set-units", "units");
  el.querySelectorAll("#set-equip .chip").forEach((c) => {
    c.onclick = () => { const k = c.dataset.k; if (sel.equip.has(k)) { sel.equip.delete(k); c.classList.remove("sel"); } else { sel.equip.add(k); c.classList.add("sel"); } };
  });
  el.querySelector("#set-freq").oninput = (e) => { sel.freq = +e.target.value; el.querySelector("#set-freq-val").textContent = sel.freq; };

  el.querySelector("#set-save").onclick = async () => {
    const equip = [...sel.equip];
    try {
      App.state.profile = await api("/profile", "PUT", {
        name: el.querySelector("#set-name").value.trim(), goal: sel.goal,
        experience_level: sel.level, preferred_style: sel.style, training_frequency: sel.freq,
        units: sel.units, equipment: equip.length ? equip : ["bodyweight"],
      });
      close(); toast("Saved — your coach will adapt."); switchView(App.state.view);
    } catch (e) { toast(e.message); }
  };
  el.querySelector("#set-pro").onclick = async () => {
    try { App.state.profile = await api("/profile/premium", "POST", { is_premium: !p.is_premium }); close(); switchView(App.state.view); if (!p.is_premium) toast("Welcome to Pro! (demo)"); }
    catch (e) { toast(e.message); }
  };
  el.querySelector("#set-export").onclick = () => {
    const a = document.createElement("a");
    a.href = "/api/export.csv"; a.download = "cogym_export.csv";
    document.body.appendChild(a); a.click(); a.remove();
    toast("Exporting your data ⬇");
  };
}

function switchView(view) {
  if (App.state.restInterval) { clearInterval(App.state.restInterval); App.state.restInterval = null; }
  App.state.view = view;
  document.querySelectorAll(".nav-btn").forEach((b) =>
    b.classList.toggle("active", b.dataset.view === view)
  );
  window.scrollTo(0, 0);
  if (view === "today") renderToday();
  else if (view === "log") renderLog();
  else if (view === "explore") renderExplore();
  else if (view === "progress") renderProgress();
  else if (view === "coach") renderCoach();
}

const LOGO_SVG = `<svg class="logo-mark" viewBox="0 0 100 100" aria-hidden="true">
  <g fill="#19D981">
    <rect x="34" y="43" width="32" height="14" rx="7"/>
    <rect x="22" y="31" width="11" height="38" rx="4"/>
    <rect x="67" y="31" width="11" height="38" rx="4"/>
    <rect x="11" y="37" width="9" height="26" rx="3"/>
    <rect x="80" y="37" width="9" height="26" rx="3"/>
  </g></svg>`;

function header() {
  const p = App.state.profile;
  const pro = p.is_premium ? `<span class="pill pill-pro">PRO</span>` : "";
  return `<div class="app-header">
    <div class="brand-lockup">${LOGO_SVG}<div class="brand">CO<span>GYM</span></div></div>
    <div style="display:flex;align-items:center;gap:8px">${pro}<button class="icon-btn" id="settings-btn" title="Settings">⚙</button></div>
  </div>`;
}

// ----------------------------------------------------------------------------
// Onboarding
// ----------------------------------------------------------------------------
const GOALS = [
  ["build_muscle", "💪 Build muscle"],
  ["lose_fat", "🔥 Lose fat"],
  ["get_stronger", "🏋️ Get stronger"],
  ["general_fitness", "⚡ General fitness"],
];
const LEVELS = [["beginner", "Beginner"], ["intermediate", "Intermediate"], ["advanced", "Advanced"]];
const STYLES = [["full_body", "Full body"], ["upper_lower", "Upper / Lower"], ["push_pull_legs", "Push / Pull / Legs"]];
const EQUIP = ["barbell", "dumbbell", "machine", "bodyweight", "kettlebell", "bands"];

function renderOnboarding() {
  const sel = { goal: "build_muscle", level: "beginner", style: "full_body", freq: 3, units: "kg",
                equip: new Set(["barbell", "dumbbell", "bodyweight"]) };

  root().innerHTML = `
    <div class="ob-hero">
      <div class="ob-logo">${LOGO_SVG}</div>
      <h1>Welcome to CoGym</h1>
      <div class="tag">YOUR AI FITNESS COACH</div>
    </div>
    <p class="muted center" style="margin:8px 0 4px">30 seconds and your coach builds your plan. You can change it anytime.</p>

    <div class="card">
      <label>What should we call you?</label>
      <input id="ob-name" placeholder="e.g. Yahia" maxlength="40" />

      <label>Main goal</label>
      <div class="choice-grid" id="ob-goal">
        ${GOALS.map(([k, l]) => `<div class="choice ${k === sel.goal ? "sel" : ""}" data-k="${k}">${l}</div>`).join("")}
      </div>

      <label>Experience</label>
      <div class="choice-grid" id="ob-level" style="grid-template-columns:1fr 1fr 1fr">
        ${LEVELS.map(([k, l]) => `<div class="choice ${k === sel.level ? "sel" : ""}" data-k="${k}">${l}</div>`).join("")}
      </div>

      <label>Training split</label>
      <div class="choice-grid" id="ob-style" style="grid-template-columns:1fr">
        ${STYLES.map(([k, l]) => `<div class="choice ${k === sel.style ? "sel" : ""}" data-k="${k}">${l}</div>`).join("")}
      </div>

      <label>Days per week: <span id="ob-freq-val" style="color:var(--green)">3</span></label>
      <input id="ob-freq" type="range" min="1" max="7" value="3" />

      <label>Units</label>
      <div class="choice-grid" id="ob-units">
        <div class="choice sel" data-k="kg">kg</div>
        <div class="choice" data-k="lb">lb</div>
      </div>

      <label>Equipment you have</label>
      <div class="chip-row" id="ob-equip">
        ${EQUIP.map((e) => `<div class="chip ${sel.equip.has(e) ? "sel" : ""}" data-k="${e}">${e}</div>`).join("")}
      </div>

      <button class="btn" id="ob-submit" style="margin-top:18px">🚀 Build my plan</button>
    </div>`;

  const pickSingle = (id, key) => {
    $(id).querySelectorAll(".choice").forEach((c) => {
      c.onclick = () => {
        $(id).querySelectorAll(".choice").forEach((x) => x.classList.remove("sel"));
        c.classList.add("sel");
        sel[key] = c.dataset.k;
      };
    });
  };
  pickSingle("#ob-goal", "goal");
  pickSingle("#ob-level", "level");
  pickSingle("#ob-style", "style");
  pickSingle("#ob-units", "units");

  $("#ob-equip").querySelectorAll(".chip").forEach((c) => {
    c.onclick = () => {
      const k = c.dataset.k;
      if (sel.equip.has(k)) { sel.equip.delete(k); c.classList.remove("sel"); }
      else { sel.equip.add(k); c.classList.add("sel"); }
    };
  });

  $("#ob-freq").oninput = (e) => { sel.freq = +e.target.value; $("#ob-freq-val").textContent = sel.freq; };

  $("#ob-submit").onclick = async () => {
    $("#ob-submit").disabled = true;
    $("#ob-submit").textContent = "Building…";
    const equip = [...sel.equip];
    try {
      App.state.profile = await api("/profile/onboard", "POST", {
        name: ($("#ob-name").value || "").trim(),
        goal: sel.goal, experience_level: sel.level, preferred_style: sel.style,
        training_frequency: sel.freq, units: sel.units,
        equipment: equip.length ? equip : ["bodyweight"],
      });
      $("#bottom-nav").classList.remove("hidden");
      setupNav();
      switchView("today");
    } catch (e) {
      toast("Couldn't save: " + e.message);
      $("#ob-submit").disabled = false;
      $("#ob-submit").textContent = "🚀 Build my plan";
    }
  };
}

// ----------------------------------------------------------------------------
// TODAY
// ----------------------------------------------------------------------------
const READY = {
  fresh: ["#19D981", "FRESH"], ready: ["#5AA9FF", "READY"],
  fatigued: ["#FF7A45", "FATIGUED"], rest: ["#FFC93C", "RECOVER"],
  deload: ["#FFC93C", "DELOAD"],
};

// Common lift words -> library exercise key (for goal progress matching).
const LIFT_ALIASES = {
  bench: "bench press", squat: "squat", deadlift: "deadlift",
  overhead: "overhead press", ohp: "overhead press",
};

// Progress for a measurable strength goal vs best e1RM. Handles fixed targets
// ("Deadlift 100kg") and bodyweight-relative ones ("Bench bodyweight",
// "Squat 2× bodyweight") when bodyweight is known. Returns null unless a known
// lift + a resolvable target are both clear.
function goalProgress(title, bests, bodyweightKg, repBests) {
  const t = (title || "").toLowerCase();
  // Rep goal (e.g. "pullups 15 reps") — track best logged reps vs target.
  const repM = t.match(/(\d+)\s*reps?\b/);
  if (repM && repBests) {
    let rk = null;
    for (const k of Object.keys(repBests)) { if (t.includes(k)) { rk = k; break; } }
    const tgt = parseInt(repM[1]);
    if (rk && tgt > 0) {
      const best = repBests[rk] || 0;
      return { pct: Math.min(100, Math.round((best / tgt) * 100)), bestReps: best, tgtReps: tgt, isReps: true };
    }
  }
  if (!bests) return null;
  let key = null;
  for (const k of Object.keys(bests)) { if (t.includes(k)) { key = k; break; } }
  if (!key) for (const w of Object.keys(LIFT_ALIASES)) {
    if (t.includes(w) && bests[LIFT_ALIASES[w]] != null) { key = LIFT_ALIASES[w]; break; }
  }
  if (!key) return null;
  const bestKg = bests[key];
  let tgtKg;
  if (t.includes("bodyweight") || t.includes("body weight")) {
    if (!bodyweightKg) return null;  // can't resolve without a logged bodyweight
    const mult = t.match(/(\d+(?:\.\d+)?)\s*[x×]/);
    tgtKg = bodyweightKg * (mult ? parseFloat(mult[1]) : 1);
  } else {
    const m = t.match(/(\d+(?:\.\d+)?)\s*(kg|lb)?/);
    if (!m) return null;
    const num = parseFloat(m[1]);
    tgtKg = m[2] === "lb" ? num / KG_TO_LB : (m[2] === "kg" ? num : (units() === "lb" ? num / KG_TO_LB : num));
  }
  if (tgtKg <= 0) return null;
  return { pct: Math.min(100, Math.round((bestKg / tgtKg) * 100)), bestKg, tgtKg };
}

async function renderToday() {
  root().innerHTML = header() + spinner();
  let plan, insights, achievements, goals, routines, bests, recentWorkouts, bwLatest, goalSug, repBests;
  try {
    [plan, insights, achievements, goals, routines, bests, recentWorkouts, bwLatest, goalSug, repBests] = await Promise.all([
      api("/coach/today"), api("/coach/insights"), api("/achievements"), api("/goals"), api("/routines"),
      api("/exercises/bests"), api("/workouts"), api("/body/latest"), api("/coach/suggest-goal").catch(() => null),
      api("/exercises/rep-bests").catch(() => ({})),
    ]);
  } catch (e) {
    root().innerHTML = header() + `<div class="card error">Couldn't load your coach: ${esc(e.message)}</div>`;
    return;
  }

  celebrate(achievements);
  celebratePRs(insights.prs_this_week || []);
  celebrateGoals(goals || [], bests, bwLatest && bwLatest.weight_kg, repBests);

  const [rc, rl] = READY[plan.readiness] || ["#888", plan.readiness.toUpperCase()];
  let html = header();

  html += `<div class="card coach-hero">
    <div class="coach-row">
      <div class="coach-focus">${esc(plan.focus)}</div>
      <span class="badge-ready" style="color:${rc};border-color:${rc};background:${rc}1a">${rl}</span>
    </div>
    <div class="coach-headline">${esc(plan.headline)}</div>
    <div class="coach-sub">${esc(plan.subtitle)}</div>
    ${insights.block_label ? `<div class="coach-block" style="color:${insights.block_phase === "deload" ? "var(--gold)" : "var(--green)"}">📆 ${esc(insights.block_label)}</div>` : ""}
    <div class="coach-readiness">💡 ${esc(plan.readiness_note)}</div>
  </div>`;

  if (plan.exercises && plan.exercises.length) {
    const totalSets = plan.exercises.reduce((a, e) => a + (e.sets || 0), 0);
    const estMin = Math.round(totalSets * 3.5);  // ~3.5 min/set incl. rest
    html += `<div class="section-title">Today's Session <span class="muted" style="font-size:.68rem;font-weight:400">— tap ▶ to see how</span></div>`;
    html += `<div class="session-summary">🏋️ ${plan.exercises.length} exercises · ${totalSets} sets · ⏱ ~${estMin} min</div>`;
    plan.exercises.forEach((ex) => {
      const g = hasGuide(ex.name);
      html += `<div class="plan-item ${g ? "tappable" : ""}" ${g ? `data-guide="${esc(ex.name)}"` : ""}>
        <div class="plan-name">${esc(ex.name)}${g ? ' <span class="guide-ico">▶</span>' : ""}</div>
        <div class="plan-scheme">${ex.sets} × ${ex.reps}${ex.is_hold ? "s" : ""}${ex.target_weight ? " · " + fmtWeight(ex.target_weight) : ""}</div>
        ${ex.note ? `<div class="plan-note">${esc(ex.note)}</div>` : ""}
      </div>`;
    });
    html += `<button class="btn" id="start-workout">✅ Review &amp; log workout</button>
             <button class="btn btn-ghost" id="adjust-plan">🤖 Ask coach to adjust it</button>`;
    if ((routines || []).length) {
      html += `<div class="routine-row">` +
        routines.map((r) => `<button class="routine-chip" data-rid="${r.id}">▶ ${esc(r.name)}</button>`).join("") +
        `</div>`;
    }
  } else if (plan.already_trained) {
    html += `<div class="banner">✅ Today's session is logged. Recover well!</div>`;
    const last = (recentWorkouts || [])[0];
    if (last) {
      const exs = recentWorkouts.filter((w) => w.date === last.date).flatMap((w) => w.exercises || []);
      if (exs.length) {
        html += `<div class="section-title">Today's Session ✅</div>`;
        exs.forEach((e) => {
          const g = hasGuide(e.name);
          html += `<div class="plan-item ${g ? "tappable" : ""}" ${g ? `data-guide="${esc(e.name)}"` : ""}>
            <div class="plan-name">${esc(e.name)}${g ? ' <span class="guide-ico">▶</span>' : ""}</div>
            <div class="plan-scheme">${e.sets}×${e.reps}${e.weight ? " · " + fmtWeight(e.weight) : ""}</div>
          </div>`;
        });
      }
    }
    html += recoveryCard();
  } else {
    html += `<div class="banner">🧘 Rest day — recovery is when muscle is built. Back tomorrow!</div>`;
    html += recoveryCard();
    // Autonomy: rest is the recommendation, not a lock. If they feel good, offer a
    // genuinely lighter session instead of a dead end.
    html += `<button class="btn btn-ghost btn-sm" id="train-light" style="margin-top:10px">💪 Feeling good? Do a lighter session</button>`;
  }

  // Streak message (forgiving, fitness-appropriate) + identity reinforcement
  const atRisk = insights.week_streak_at_risk;
  html += `<div class="banner" style="${atRisk ? "border-color:var(--orange);background:rgba(255,122,69,.08)" : ""};margin-top:14px">
    ${esc(insights.streak_message || "")}</div>`;
  if (insights.deload_suggested && insights.deload_note) {
    html += `<div class="banner" style="border-color:var(--gold);background:rgba(255,201,60,.07)">${esc(insights.deload_note)}</div>`;
  }
  if (insights.plateau_note) {
    html += `<div class="banner" style="border-color:var(--orange);background:rgba(255,122,69,.07)">${esc(insights.plateau_note)}</div>`;
  }
  if (insights.identity_line) {
    html += `<div class="identity">${esc(insights.identity_line)}</div>`;
  }

  // Goals — what the user is building toward (feeds the AI coach)
  html += `<div class="section-title">🎯 Your Goals <span class="muted" style="font-size:.68rem;font-weight:400">— the coach builds toward these</span></div>`;
  html += `<div class="goals-wrap">`;
  (goals || []).forEach((g) => {
    const prog = g.done ? null : goalProgress(g.title, bests, bwLatest && bwLatest.weight_kg, repBests);
    const hit = prog && prog.pct >= 100;  // measurable goal reached but not yet logged
    const progLabel = prog && prog.isReps
      ? `${prog.bestReps} / ${prog.tgtReps} reps · ${prog.pct}%`
      : prog ? `${fmtWeight(Math.round(prog.bestKg * 10) / 10)} / ${fmtWeight(Math.round(prog.tgtKg * 10) / 10)} · ${prog.pct}%` : "";
    const progHtml = prog
      ? (hit
        ? `<div class="goal-prog goal-hit"><div class="track"><div class="fill" style="width:100%"></div></div>
           <span class="goal-prog-label">🎉 Goal smashed — tap ✅ to log it!</span></div>`
        : `<div class="goal-prog"><div class="track"><div class="fill" style="width:${prog.pct}%"></div></div>
           <span class="goal-prog-label">${progLabel}</span></div>`)
      : "";
    html += `<div class="goal-chip ${g.done ? "done" : ""} ${hit ? "hit" : ""}">
      <span class="goal-toggle" data-id="${g.id}">${g.done ? "✅" : "⭕"}</span>
      <span class="goal-text">${esc(g.title)}</span>
      <span class="goal-del" data-id="${g.id}">✕</span>
      ${progHtml}
    </div>`;
  });
  if (!(goals || []).length) {
    html += `<div class="muted" style="font-size:.84rem;margin-bottom:8px">No goals yet. Add one — like a first muscle-up or a bodyweight bench — and your coach will work it in.</div>`;
  }
  const goalSuggestion = goalSug && goalSug.suggestion;
  if (goalSuggestion && goalSuggestion.title) {
    html += `<button class="goal-add-btn" id="goal-suggest" style="border-style:dashed;color:var(--green)">💡 Goal idea: ${esc(goalSuggestion.title)} — tap to add</button>`;
  }
  html += `<button class="goal-add-btn" id="goal-add">＋ Add a goal</button></div>`;

  // Habit stats — lead with the week streak (rest-day safe)
  const goalPct = insights.weekly_goal ? Math.min(100, Math.round(insights.week_sessions / insights.weekly_goal * 100)) : 0;
  let trend = "—", tcolor = "var(--muted)";
  // Only show a trend once this week has volume — an untrained week isn't a real "drop".
  if (insights.volume_trend_pct != null && insights.week_volume > 0) {
    trend = (insights.volume_trend_pct >= 0 ? "▲ " : "▼ ") + Math.abs(insights.volume_trend_pct) + "%";
    tcolor = insights.volume_trend_pct >= 0 ? "var(--green)" : "var(--orange)";
  }
  const wkFlame = insights.week_streak > 0 ? "🔥" : "🌱";
  const volDisp = Math.round(insights.week_volume * (units() === "lb" ? KG_TO_LB : 1));
  // Weekly goal as session dots (●●○) — glanceable, game-like progress beats a
  // thin bar; progress visualization is the #1 repeat-usage driver.
  const dotN = Math.max(0, insights.weekly_goal || 0);
  const dotsFilled = Math.min(insights.week_sessions, dotN);
  let goalDots = "";
  for (let i = 0; i < dotN; i++) goalDots += `<span class="goal-dot ${i < dotsFilled ? "on" : ""}"></span>`;
  html += `<div class="section-title">Your Habit</div>
    <div class="stat-grid">
      <div class="stat"><div class="stat-big">${wkFlame} ${insights.week_streak}</div><div class="stat-label">Week Streak</div><div class="stat-sub">Best ${insights.longest_week_streak} · 🔥${insights.current_streak}d</div></div>
      <div class="stat"><div class="stat-big">${insights.week_sessions}/${insights.weekly_goal}</div><div class="stat-label">Weekly Goal</div><div class="goal-dots" title="${insights.week_sessions} of ${insights.weekly_goal} sessions this week">${goalDots || `<div class="track"><div class="fill" style="width:${goalPct}%"></div></div>`}</div></div>
      <div class="stat"><div class="stat-big" style="color:${tcolor}">${trend}</div><div class="stat-label">Vol vs Last Wk</div><div class="stat-sub">${volDisp.toLocaleString()} ${units()}</div></div>
    </div>
    <button class="btn btn-ghost btn-sm" id="share-btn" style="margin-top:10px">📤 Share my progress</button>`;

  // Weekly review
  html += `<div class="section-title">This Week with Your Coach</div>
    <div class="card review">${esc(insights.weekly_review)}</div>`;
  if (insights.prs_this_week && insights.prs_this_week.length) {
    html += `<div class="banner">📈 New PRs: <b>${insights.prs_this_week.map((p) => esc(p)).join(", ")}</b></div>`;
  }

  // Bodyweight quick log
  html += `<div class="section-title">Today's Bodyweight</div>
    <div class="card">
      <div style="display:flex;gap:8px">
        <input id="bw" type="number" step="0.1" inputmode="decimal" placeholder="Weight (${units()})" style="flex:1" />
        <button class="btn btn-sm" id="bw-save" style="width:auto;margin-top:0;padding:0 18px">Log</button>
      </div>
    </div>`;

  // Recent achievements
  if (achievements.length) {
    html += `<div class="section-title">Recent Wins</div><div class="badge-grid">`;
    achievements.slice(0, 4).forEach((a) => {
      html += `<div class="badge"><div class="badge-ico">${a.icon}</div><div class="badge-title">${esc(a.title)}</div></div>`;
    });
    html += `</div>`;
  }

  if (!App.state.profile.is_premium) {
    html += `<div class="card" style="border-color:var(--gold);margin-top:14px">
      <h4 style="color:var(--gold);font-size:1rem">⭐ CoGym Pro</h4>
      <p class="muted" style="font-size:.85rem;margin:6px 0 0">Unlimited AI coaching, adaptive programs & deeper analytics. Coming soon.</p>
    </div>`;
  }

  root().innerHTML = html;
  bindGuides();

  root().querySelectorAll(".goal-toggle").forEach((el) => {
    el.onclick = async () => {
      const g = (goals || []).find((x) => x.id === +el.dataset.id);
      try { await api(`/goals/${el.dataset.id}`, "PUT", { done: !(g && g.done) }); renderToday(); }
      catch (e) { toast(e.message); }
    };
  });
  root().querySelectorAll(".goal-del").forEach((el) => {
    el.onclick = async () => {
      try { await api(`/goals/${el.dataset.id}`, "DELETE"); renderToday(); }
      catch (e) { toast(e.message); }
    };
  });
  const ga = $("#goal-add");
  if (ga) ga.onclick = openGoalModal;
  const gs = $("#goal-suggest");
  if (gs && goalSuggestion) gs.onclick = async () => {
    gs.disabled = true;
    try {
      await api("/goals", "POST", { title: goalSuggestion.title, kind: goalSuggestion.kind || "strength" });
      toast(`Goal added: ${goalSuggestion.title} 🎯`); renderToday();
    } catch (e) { toast(e.message); gs.disabled = false; }
  };

  const sb = $("#start-workout");
  if (sb) sb.onclick = () => openSession(plan.exercises, plan.focus);
  const tl = $("#train-light");
  if (tl) tl.onclick = async () => {
    tl.disabled = true; tl.textContent = "Building a light session…";
    try {
      const light = await api("/coach/today?train=1");
      if (light.exercises && light.exercises.length) openSession(light.exercises, light.focus);
      else toast("Couldn't build a session — take the rest day 🙂");
    } catch (e) { toast(e.message); tl.disabled = false; }
  };
  const ab = $("#adjust-plan");
  if (ab) ab.onclick = () => switchView("coach");
  root().querySelectorAll(".routine-chip").forEach((c) => {
    c.onclick = () => {
      const r = (routines || []).find((x) => x.id === +c.dataset.rid);
      if (r) openSession(r.exercises.map((e) => ({ name: e.name, sets: e.sets, reps: e.reps })), r.name);
    };
  });

  $("#bw-save").onclick = async () => {
    const v = parseFloat($("#bw").value);
    if (!v || v <= 0) return toast("Enter your weight");
    const kg = units() === "lb" ? v / KG_TO_LB : v;
    try { await api("/body", "POST", { weight_kg: Math.round(kg * 100) / 100 }); toast("Weight logged 📈"); $("#bw").value = ""; }
    catch (e) { toast(e.message); }
  };

  const shareBtn = $("#share-btn");
  if (shareBtn) shareBtn.onclick = () => shareProgress(shareBtn);
}

// Growth loop: share a server-rendered progress card. Uses the Web Share API
// (with the image file) when available, else downloads / opens the PNG.
async function shareProgress(btn) {
  btn.disabled = true;
  const original = btn.textContent;
  btn.textContent = "Preparing…";
  try {
    const resp = await fetch("/api/share/card.png?t=" + Date.now());
    const blob = await resp.blob();
    const file = new File([blob], "cogym-progress.png", { type: "image/png" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      await navigator.share({
        files: [file],
        title: "My CoGym progress",
        text: "Building the habit with my CoGym AI coach 💪",
      });
    } else {
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = "cogym-progress.png";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      toast("Progress card saved 📤");
    }
  } catch (e) {
    if (e.name !== "AbortError") toast("Couldn't share: " + e.message);
  }
  btn.disabled = false;
  btn.textContent = original;
}

const GOAL_PRESETS = [
  ["skill", ["First pull-up", "First muscle-up", "L-sit", "Handstand", "Handstand push-up", "Pistol squat", "First dip"]],
  ["strength", ["Bench bodyweight", "Squat 2× bodyweight", "Deadlift 100kg", "Pull-up + 20kg", "100kg bench"]],
  ["body", ["Lose 5 kg", "Gain 5 kg muscle", "Visible abs"]],
  ["habit", ["Train 4×/week", "30-day streak"]],
];

function openGoalModal() {
  const groups = GOAL_PRESETS.map(([kind, items]) =>
    `<div class="muted" style="font-size:.66rem;letter-spacing:1px;margin:12px 0 6px">${kind.toUpperCase()}</div>
     <div class="chip-row">${items.map((t) => `<div class="chip goal-preset" data-kind="${kind}" data-title="${esc(t)}">${esc(t)}</div>`).join("")}</div>`
  ).join("");
  const el = document.createElement("div");
  el.className = "modal-overlay";
  el.innerHTML = `<div class="modal">
      <button class="modal-close">✕</button>
      <h3 class="guide-title" style="text-transform:none">🎯 Add a goal</h3>
      <p class="muted" style="font-size:.84rem;margin:0 0 8px">Pick one or type your own — your coach will work toward it.</p>
      <div style="display:flex;gap:8px">
        <input id="goal-input" placeholder="e.g. Front lever" maxlength="80" style="flex:1"/>
        <button class="btn btn-sm" id="goal-save" style="width:auto;margin-top:0;padding:0 18px">Add</button>
      </div>
      ${groups}
      <div style="height:8px"></div>
    </div>`;
  document.body.appendChild(el);
  const close = () => el.remove();
  el.querySelector(".modal-close").onclick = close;
  el.onclick = (ev) => { if (ev.target === el) close(); };
  const add = async (title, kind) => {
    if (!title.trim()) return;
    try { await api("/goals", "POST", { title: title.trim(), kind: kind || "custom" }); close(); renderToday(); toast("Goal added 🎯"); }
    catch (e) { toast(e.message); }
  };
  el.querySelector("#goal-save").onclick = () => add(el.querySelector("#goal-input").value, "custom");
  el.querySelectorAll(".goal-preset").forEach((c) => {
    c.onclick = () => add(c.dataset.title, c.dataset.kind);
  });
}

function recoveryCard() {
  const tips = [
    "💤 Sleep 7–9h — most muscle is built while you rest.",
    "🥩 Hit your protein: ~1.6–2.2 g per kg of bodyweight.",
    "💧 Hydrate — pale-yellow urine is the target.",
    "🚶 A light walk or 10-min mobility keeps blood flowing.",
    "🧘 Gently stretch whatever's tight from your last session.",
  ];
  return `<div class="section-title">Recovery</div>
    <div class="card"><div class="recovery-list">
      ${tips.map((t) => `<div class="recovery-item">${t}</div>`).join("")}
    </div></div>`;
}

function celebratePRs(prs) {
  const keys = new Set(prs.map((p) => p.toLowerCase()));
  let seen = JSON.parse(localStorage.getItem("cogym_seen_prs") || "null");
  if (seen === null) {
    // First load this device — baseline, don't spam pre-existing PRs.
    localStorage.setItem("cogym_seen_prs", JSON.stringify([...keys]));
    return;
  }
  seen = new Set(seen);
  const fresh = prs.filter((p) => !seen.has(p.toLowerCase()));
  if (fresh.length) {
    localStorage.setItem("cogym_seen_prs", JSON.stringify([...keys]));
    fresh.forEach((p, i) => setTimeout(() => toast(`🎉 NEW PR — ${p.replace(/\b\w/g, (c) => c.toUpperCase())}!`), 300 + i * 1100));
  }
}

function celebrateGoals(goals, bests, bwKg, repBests) {
  // Toast the moment a measurable goal first crosses 100% — goal achievement is
  // one of the strongest retention triggers. localStorage-baselined like PRs so
  // pre-existing hits don't spam on first load.
  const hit = (goals || [])
    .filter((g) => !g.done)
    .filter((g) => { const p = goalProgress(g.title, bests, bwKg, repBests); return p && p.pct >= 100; })
    .map((g) => g.title.toLowerCase());
  let seen = JSON.parse(localStorage.getItem("cogym_seen_goals") || "null");
  if (seen === null) { localStorage.setItem("cogym_seen_goals", JSON.stringify(hit)); return; }
  seen = new Set(seen);
  const fresh = hit.filter((t) => !seen.has(t));
  if (fresh.length) {
    localStorage.setItem("cogym_seen_goals", JSON.stringify(hit));
    fresh.forEach((t, i) => setTimeout(
      () => toast(`🎯 Goal smashed: ${t.replace(/\b\w/g, (c) => c.toUpperCase())}! Tap ✅ to log it.`), 500 + i * 1100));
  }
}

function celebrate(achievements) {
  const keys = new Set(achievements.map((a) => a.key));
  if (!App.state.seen.size && achievements.length) {
    // First run this device — set baseline, don't spam.
    App.state.seen = keys;
    localStorage.setItem("cogym_seen_ach", JSON.stringify([...keys]));
    return;
  }
  const fresh = achievements.filter((a) => !App.state.seen.has(a.key));
  if (fresh.length) {
    App.state.seen = keys;
    localStorage.setItem("cogym_seen_ach", JSON.stringify([...keys]));
    fresh.forEach((a, i) => setTimeout(() => toast(`${a.icon} ${a.title} unlocked!`), i * 900));
  }
}

// ----------------------------------------------------------------------------
// SESSION EDITOR — review & adjust the plan, then validate what you actually did.
// Embodies SDT autonomy: the plan suggests, you decide. Edit weights/reps/RPE,
// drop what you skipped, or re-suggest from your history with AI.
// ----------------------------------------------------------------------------
function openSession(planExercises, focusLabel) {
  const f = units() === "lb" ? KG_TO_LB : 1;
  App.state.session = (planExercises || []).map((ex) => {
    const kg = ex.target_weight != null ? ex.target_weight : (ex.weight != null ? ex.weight : 0);
    const w = kg ? Math.round(kg * f * 10) / 10 : 0;
    const nSets = ex.sets || 3;
    const reps = ex.reps || 10;
    const sets = [];
    for (let s = 0; s < nSets; s++) sets.push({ reps, weight: w, rpe: 0, done: false });
    return { name: ex.name || "", sets, hold: !!ex.is_hold || HOLD_MOVES.has((ex.name || "").trim().toLowerCase()) };
  });
  App.state.sessionFocus = focusLabel || "Workout";
  App.state.prReady = false;  // don't judge PRs until this session's bests snapshot loads
  renderSession();
  loadLastPerf();
}

async function loadLastPerf() {
  const names = [...new Set(App.state.session.map((x) => x.name).filter(Boolean))];
  if (!names.length) return;
  try {
    App.state.lastPerf = await api("/exercises/last", "POST", { names });
    renderSessRows();
  } catch (e) { /* hints are best-effort */ }
  // Snapshot current bests so we can celebrate a PR the instant a set is logged.
  try {
    App.state.exBests = (await api("/exercises/bests")) || {};
  } catch (e) { /* best-effort */ }
  // Also snapshot best *reps* per lift, so bodyweight moves (e1RM 0) can earn an
  // in-the-moment rep PR too — not just weighted lifts.
  App.state.exBestReps = {};
  await Promise.all(names.map(async (n) => {
    try {
      const bs = await api("/exercises/best-set/" + encodeURIComponent(n.toLowerCase()));
      if (bs && bs.reps) App.state.exBestReps[n.toLowerCase()] = bs.reps;
    } catch (e) { /* best-effort */ }
  }));
  // Snapshots are in — safe to judge PRs now (avoids a false PR if a set is
  // checked off during this async load, when bests would read as 0).
  App.state.prReady = true;
}

function renderSession() {
  let html = header();
  html += `<div class="section-title" style="margin-top:4px">Review: ${esc(App.state.sessionFocus)}</div>`;
  html += `<p class="muted" style="font-size:.85rem;margin:0 0 12px">Log what you <b>actually did</b> — adjust weights, reps & RPE, or remove anything you skipped. Nothing is saved until you log it.</p>`;
  html += `<div id="sess-rows"></div>`;
  html += `<button class="btn btn-ghost btn-sm" id="sess-add">＋ Add exercise</button>`;
  html += `<button class="btn btn-ghost btn-sm" id="sess-ai" style="margin-top:8px">🤖 Re-suggest from my history</button>`;
  html += `<button class="btn" id="sess-log" style="margin-top:16px">✅ Log what I did</button>`;
  html += `<button class="btn btn-ghost btn-sm" id="sess-save-routine">💾 Save as routine</button>`;
  html += `<button class="btn btn-ghost btn-sm" id="sess-cancel">Cancel</button>`;
  html += `<div style="height:64px"></div>`;  // spacer so the rest bar never covers controls
  // Rest timer bar (sticky above the nav)
  html += `<div class="rest-bar">
    <div class="rest-display" id="rest-time">⏱ Rest</div>
    <div class="rest-btns">
      <button data-sec="60">60s</button>
      <button data-sec="90">90s</button>
      <button data-sec="120">2m</button>
      <button id="rest-plus">+15</button>
      <button id="rest-stop">✕</button>
    </div>
  </div>`;
  root().innerHTML = html;
  renderSessRows();

  document.querySelectorAll(".rest-btns [data-sec]").forEach((b) => {
    b.onclick = () => {
      const sec = parseInt(b.dataset.sec);
      localStorage.setItem("cogym_rest", sec);  // remember preferred rest length
      startRest(sec);
    };
  });
  $("#rest-plus").onclick = () => {
    // bump a running timer by 15s, or start a fresh 15s
    startRest((App.state.restInterval ? (App.state.restRemaining || 0) : 0) + 15);
  };
  $("#rest-stop").onclick = () => {
    clearInterval(App.state.restInterval); App.state.restInterval = null;
    const d = $("#rest-time"); if (d) { d.textContent = "⏱ Rest"; d.classList.remove("rest-done"); }
  };

  $("#sess-add").onclick = () => {
    App.state.session.push({ name: "", sets: [{ reps: 10, weight: 0, rpe: 0, done: false }] });
    renderSessRows();
  };
  $("#sess-cancel").onclick = () => switchView("today");

  $("#sess-save-routine").onclick = () => {
    const ex = App.state.session
      .filter((x) => (x.name || "").trim())
      .map((x) => ({ name: x.name.trim().toLowerCase(), sets: x.sets.length, reps: parseInt(x.sets[0] && x.sets[0].reps) || 10 }));
    if (!ex.length) return toast("Add exercises first.");
    openNameModal("💾 Save as routine", "e.g. Push A", async (name) => {
      try { await api("/routines", "POST", { name, exercises: ex }); toast("Routine saved — find it on Today 💾"); }
      catch (e) { toast(e.message); }
    });
  };

  $("#sess-ai").onclick = async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true; btn.textContent = "Asking your AI coach…";
    try {
      const res = await api("/suggest", "POST");
      if (res && res.exercises && res.exercises.length) {
        const f = units() === "lb" ? KG_TO_LB : 1;
        App.state.session = res.exercises.map((x) => {
          const w = x.weight ? Math.round(x.weight * f * 10) / 10 : 0;
          const n = Math.max(1, x.sets || 3);
          const sets = [];
          for (let s = 0; s < n; s++) sets.push({ reps: x.reps || 10, weight: w, rpe: 0, done: false });
          return { name: x.name, sets };
        });
        renderSessRows();
        loadLastPerf();
        toast("Coach rebuilt your plan from your history 🤖");
      } else {
        toast("No suggestion available yet — log a few sessions first.");
      }
    } catch (err) { toast(err.message); }
    btn.disabled = false; btn.textContent = "🤖 Re-suggest from my history";
  };

  $("#sess-log").onclick = async (e) => {
    const f = units() === "lb" ? KG_TO_LB : 1;
    const exercises = App.state.session
      .filter((x) => (x.name || "").trim())
      .map((x) => ({
        name: x.name.trim().toLowerCase(),
        sets: x.sets
          .filter((s) => parseInt(s.reps) > 0)
          .map((s) => ({
            reps: Math.max(1, parseInt(s.reps) || 1),
            weight: Math.max(0, (parseFloat(s.weight) || 0) / f),
            rpe: parseFloat(s.rpe) > 0 ? parseFloat(s.rpe) : null,
          })),
      }))
      .filter((x) => x.sets.length);
    if (!exercises.length) return toast("Add at least one set, or cancel.");
    const btn = e.currentTarget;
    btn.disabled = true; btn.textContent = "Logging…";
    try {
      await api("/coach/log-detailed", "POST", { exercises });
      toast("Session logged! That's another vote cast 💪");
      switchView("today");
    } catch (err) { toast(err.message); btn.disabled = false; btn.textContent = "✅ Log what I did"; }
  };
}

function lastHint(name) {
  const lp = (App.state.lastPerf || {})[name];
  if (!lp || !lp.weight) return "";
  const w = units() === "lb" ? `${Math.round(lp.weight * KG_TO_LB)} lb` : `${lp.weight}kg`;
  const rpe = lp.rpe ? ` @RPE${lp.rpe}` : "";
  return `<div class="last-hint">↩ Last time: ${w} × ${lp.reps}${rpe}</div>`;
}

function renderSessRows() {
  const u = units();
  const box = $("#sess-rows");
  if (!box) return;
  box.innerHTML = App.state.session.map((x, i) => {
    const hold = !!x.hold;  // isometric — log seconds, no weight column
    const setRows = x.sets.map((s, j) => `
      <div class="set-row ${s.done ? "set-done-row" : ""}" data-i="${i}" data-j="${j}">
        <span class="set-num">${j + 1}</span>
        <input type="number" inputmode="numeric" class="set-f" data-i="${i}" data-j="${j}" data-k="reps" value="${s.reps || ""}" min="1" placeholder="${hold ? "secs" : "reps"}">
        ${hold
          ? `<span class="set-blank">—</span>`
          : `<input type="number" inputmode="decimal" class="set-f wt" data-i="${i}" data-j="${j}" data-k="weight" value="${s.weight || ""}" step="2.5" min="0" placeholder="${u}">`}
        <input type="number" inputmode="decimal" class="set-f" data-i="${i}" data-j="${j}" data-k="rpe" value="${s.rpe || ""}" step="0.5" min="0" max="10" placeholder="rpe">
        <button class="set-done ${s.done ? "on" : ""}" data-i="${i}" data-j="${j}" title="Done">✓</button>
      </div>`).join("");
    return `
    <div class="sess-row" data-i="${i}">
      <div class="sess-top">
        <input class="s-name" data-i="${i}" value="${esc(x.name)}" title="${esc(x.name)}" placeholder="exercise name" />
        <div class="sess-btns">
          <button class="s-guide" data-i="${i}" title="How to" aria-label="How to">▶</button>
          <button class="s-swap" data-i="${i}" title="Swap exercise" aria-label="Swap for a similar exercise">⇄</button>
          ${hold ? "" : `<button class="s-wt" data-i="${i}" title="Plate math" aria-label="Plate math">🏋️</button>`}
          <button class="s-del" data-i="${i}" title="Remove" aria-label="Remove exercise">✕</button>
        </div>
      </div>
      ${lastHint(x.name)}
      <div class="set-head"><span>SET</span><span>${hold ? "SECS" : "REPS"}</span><span>${hold ? "" : u.toUpperCase()}</span><span>RPE</span><span></span></div>
      ${setRows}
      ${e1rmHint(x)}
      <div class="set-actions">
        <button class="set-add" data-i="${i}">＋ set</button>
        <button class="set-rm" data-i="${i}">－ set</button>
        ${hold ? "" : `<button class="set-warm" data-i="${i}">🔥 warm-up</button>`}
      </div>
    </div>`;
  }).join("");

  box.querySelectorAll(".s-name").forEach((inp) => {
    inp.oninput = () => { App.state.session[+inp.dataset.i].name = inp.value; };
  });
  box.querySelectorAll(".set-f").forEach((inp) => {
    inp.oninput = () => { App.state.session[+inp.dataset.i].sets[+inp.dataset.j][inp.dataset.k] = inp.value; };
  });
  box.querySelectorAll(".s-del").forEach((btn) => {
    btn.onclick = () => { App.state.session.splice(+btn.dataset.i, 1); renderSessRows(); };
  });
  box.querySelectorAll(".s-guide").forEach((btn) => {
    btn.onclick = () => openGuide(App.state.session[+btn.dataset.i].name);
  });
  box.querySelectorAll(".s-swap").forEach((btn) => {
    btn.onclick = () => openSwap(+btn.dataset.i);
  });
  box.querySelectorAll(".s-wt").forEach((btn) => {
    btn.onclick = () => {
      const ex = App.state.session[+btn.dataset.i];
      const last = ex.sets[ex.sets.length - 1];
      openPlateCalc(parseFloat(last && last.weight) || 0);
    };
  });
  box.querySelectorAll(".set-add").forEach((btn) => {
    btn.onclick = () => {
      const ex = App.state.session[+btn.dataset.i];
      const last = ex.sets[ex.sets.length - 1] || { reps: 10, weight: 0, rpe: 0 };
      ex.sets.push({ reps: last.reps, weight: last.weight, rpe: 0, done: false });
      renderSessRows();
    };
  });
  box.querySelectorAll(".set-rm").forEach((btn) => {
    btn.onclick = () => {
      const ex = App.state.session[+btn.dataset.i];
      if (ex.sets.length > 1) ex.sets.pop();
      renderSessRows();
    };
  });
  box.querySelectorAll(".set-warm").forEach((btn) => {
    btn.onclick = () => {
      const ex = App.state.session[+btn.dataset.i];
      const top = Math.max(0, ...ex.sets.map((s) => parseFloat(s.weight) || 0));
      openWarmup(top);
    };
  });
  box.querySelectorAll(".set-done").forEach((btn) => {
    btn.onclick = () => {
      const ex = App.state.session[+btn.dataset.i];
      const s = ex.sets[+btn.dataset.j];
      s.done = !s.done;
      btn.classList.toggle("on", s.done);
      const row = btn.closest(".set-row");
      row.classList.toggle("set-done-row", s.done);
      if (s.done) {
        startRest(parseInt(localStorage.getItem("cogym_rest")) || 90);  // auto-rest at preferred length
        // In-the-moment PR: did this set beat the all-time best? Only once the
        // bests snapshot has loaded — otherwise a quick check-off reads best=0
        // and falsely celebrates.
        const f = units() === "lb" ? KG_TO_LB : 1;
        const wkg = (parseFloat(s.weight) || 0) / f, reps = parseInt(s.reps) || 0;
        if (App.state.prReady && wkg > 0 && reps > 0) {
          const e1 = wkg * (1 + reps / 30);
          const key = (ex.name || "").trim().toLowerCase();
          const best = (App.state.exBests || {})[key] || 0;
          if (key && e1 > best + 0.05) {
            if (!App.state.exBests) App.state.exBests = {};
            App.state.exBests[key] = Math.round(e1 * 10) / 10;
            row.classList.add("set-pr");
            toast(`🏆 PR! ${ex.name} — ${fmtWeight(Math.round(e1 * 10) / 10)} est. 1RM`);
          }
        } else if (App.state.prReady && wkg === 0 && reps > 0) {
          // Bodyweight rep PR: beat the best logged reps for this move. Only when
          // there's a known prior best (avoids false PRs on a brand-new lift).
          const key = (ex.name || "").trim().toLowerCase();
          const bestReps = (App.state.exBestReps || {})[key] || 0;
          if (key && bestReps > 0 && reps > bestReps) {
            App.state.exBestReps[key] = reps;
            row.classList.add("set-pr");
            toast(`🏆 Rep PR! ${ex.name} — ${reps} reps`);
          }
        }
      } else {
        row.classList.remove("set-pr");
      }
    };
  });
}

// ----------------------------------------------------------------------------
// LOG
// ----------------------------------------------------------------------------
async function renderLog() {
  let html = header();
  html += `<div class="card">
    <h3 style="font-size:1.1rem">Log a workout</h3>
    <p class="muted" style="font-size:.85rem;margin:6px 0 0">Type it like you'd say it — your AI coach structures it.</p>
    <textarea id="log-text" placeholder="e.g. Bench press 4x8 at 80kg RPE 8, squats 3x5 at 120kg"></textarea>
    <button class="btn" id="log-btn">Log it</button>
  </div>
  <div class="section-title">Recent Workouts</div>
  <div id="recent">${spinner()}</div>`;
  root().innerHTML = html;

  $("#log-btn").onclick = async () => {
    const text = $("#log-text").value.trim();
    if (!text) return toast("Describe your workout first");
    const btn = $("#log-btn");
    btn.disabled = true; btn.textContent = "Parsing with AI…";
    try {
      // Parse to structured exercises, then drop into the review editor so the
      // user can fix the AI's read before it's saved — no silent bad data.
      const parsed = await api("/workouts/parse", "POST", { text });
      const exs = (parsed.exercises || []).map((e) => ({
        name: e.name, sets: e.sets, reps: e.reps, target_weight: e.weight,
      }));
      if (!exs.length) { toast("Couldn't read any exercises — try rephrasing."); }
      else { openSession(exs, "your note"); return; }  // editor handles the save ("Review: your note")
    } catch (e) { toast(e.message); }
    btn.disabled = false; btn.textContent = "Log it";
  };

  loadRecent();
}

async function loadRecent() {
  try {
    const workouts = await api("/workouts");
    if (!workouts.length) { $("#recent").innerHTML = `<p class="muted">No workouts yet. Log your first above!</p>`; return; }
    // Group by date so multiple sessions on the same day read as one day card.
    const byDate = {};
    const ids = {};
    const order = [];
    workouts.forEach((w) => {
      if (!byDate[w.date]) { byDate[w.date] = []; ids[w.date] = []; order.push(w.date); }
      byDate[w.date].push(...(w.exercises || []));
      ids[w.date].push(w.id);
    });
    // Repeat the whole most-recent *day*, not just one row (a day can hold more
    // than one logged session), and key off that day's full exercise list.
    const lastExs = byDate[order[0]] || [];
    const repeatBtn = lastExs.length
      ? `<button class="btn btn-ghost btn-sm" id="repeat-last" style="margin-bottom:12px">🔁 Repeat last workout</button>`
      : "";
    $("#recent").innerHTML = repeatBtn + order.slice(0, 10).map((date) => {
      const ex = byDate[date].map((e) => {
        const g = hasGuide(e.name);
        return `<div class="plan-item ${g ? "tappable" : ""}" style="border-left-color:var(--blue)" ${g ? `data-guide="${esc(e.name)}"` : ""}>
           <div class="plan-name">${esc(e.name)}${g ? ' <span class="guide-ico">▶</span>' : ""}</div>
           <div class="plan-scheme">${e.sets}×${e.reps} ${e.weight ? "· " + fmtWeight(e.weight) : ""}</div>
         </div>`;
      }).join("");
      const count = byDate[date].length;
      return `<div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <span style="color:var(--green);font-family:Oswald;letter-spacing:1px">${date} · ${count} exercise${count === 1 ? "" : "s"}</span>
          <button class="wk-del" data-ids="${ids[date].join(",")}" data-date="${date}" title="Delete">🗑</button>
        </div>${ex || '<p class="muted">No exercises</p>'}</div>`;
    }).join("");
    bindGuides($("#recent"));
    const rb = $("#repeat-last");
    if (rb) rb.onclick = () => openSession(
      lastExs.map((e) => ({ name: e.name, sets: e.sets, reps: e.reps, target_weight: e.weight })),
      "Repeat last",
    );
    $("#recent").querySelectorAll(".wk-del").forEach((btn) => {
      btn.onclick = async () => {
        if (!confirm(`Delete the workout from ${btn.dataset.date}? This can't be undone.`)) return;
        try {
          for (const id of btn.dataset.ids.split(",")) await api(`/workouts/${id}`, "DELETE");
          toast("Workout deleted"); loadRecent();
        } catch (e) { toast(e.message); }
      };
    });
  } catch (e) { $("#recent").innerHTML = `<p class="error">${esc(e.message)}</p>`; }
}

// ----------------------------------------------------------------------------
// PROGRESS
// ----------------------------------------------------------------------------
function sparkline(values, color = "#19D981") {
  if (!values.length) return "";
  const w = 300, h = 70, pad = 6;
  const min = Math.min(...values), max = Math.max(...values);
  const range = max - min || 1;
  const pts = values.map((v, i) => {
    const x = pad + (i / (values.length - 1 || 1)) * (w - 2 * pad);
    const y = h - pad - ((v - min) / range) * (h - 2 * pad);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
    <polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`;
}

function calendarHTML(workouts) {
  // volume per ISO date, plus which days were trained at all. The calendar is a
  // *consistency* heatmap first: a day you trained must light up even with zero
  // logged load (bodyweight session, or weights not entered) — volume only shades
  // it darker. Otherwise calisthenics days look like rest days and the streak lies.
  const vol = {};
  const trained = {};
  workouts.forEach((w) => {
    if ((w.exercises || []).length) trained[w.date] = true;
    let v = 0;
    (w.exercises || []).forEach((e) => {
      const d = e.set_details && e.set_details.length ? e.set_details : null;
      v += d ? d.reduce((a, s) => a + s.reps * s.weight, 0) : (e.sets * e.reps * e.weight);
    });
    vol[w.date] = (vol[w.date] || 0) + v;
  });
  const max = Math.max(1, ...Object.values(vol));
  const weeks = 12;
  const today = new Date();
  // start = Monday of the week 11 weeks ago
  const start = new Date(today);
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7) - 7 * (weeks - 1));
  let cells = "";
  for (let wk = 0; wk < weeks; wk++) {
    for (let d = 0; d < 7; d++) {
      const day = new Date(start);
      day.setDate(start.getDate() + wk * 7 + d);
      const iso = isoLocal(day);
      const v = vol[iso] || 0;
      let lvl = 0;
      if (v > 0) lvl = Math.min(4, 1 + Math.floor((v / max) * 3.999));
      else if (trained[iso]) lvl = 1; // trained, no external load logged → still a green day
      const future = day > today;
      const vDisp = v
        ? " · " + Math.round(v * (units() === "lb" ? KG_TO_LB : 1)) + " " + units()
        : (trained[iso] ? " · trained" : "");
      cells += `<div class="cal-cell lvl${lvl}${future ? " cal-future" : ""}" title="${iso}${vDisp}"></div>`;
    }
  }
  return `<div class="card"><div class="cal-grid">${cells}</div>
    <div class="cal-legend"><span class="muted">less</span>
      <span class="cal-cell lvl0"></span><span class="cal-cell lvl1"></span><span class="cal-cell lvl2"></span><span class="cal-cell lvl3"></span><span class="cal-cell lvl4"></span>
      <span class="muted">more</span></div></div>`;
}

async function renderProgress() {
  root().innerHTML = header() + spinner();
  let insights, allAch, body, names, volume, workouts, bests;
  try {
    [insights, allAch, body, names, volume, workouts, bests] = await Promise.all([
      api("/coach/insights"), api("/achievements/all"), api("/body"),
      api("/exercises/names"), api("/coach/volume"), api("/workouts"), api("/exercises/bests"),
    ]);
  } catch (e) {
    root().innerHTML = header() + `<div class="card error">${esc(e.message)}</div>`;
    return;
  }

  let html = header();
  html += `<div class="stat-grid">
    <div class="stat"><div class="stat-big">${insights.total_workouts}</div><div class="stat-label">Workouts</div></div>
    <div class="stat"><div class="stat-big">🔥 ${insights.current_streak}</div><div class="stat-label">Streak</div></div>
    <div class="stat"><div class="stat-big">${insights.longest_streak}</div><div class="stat-label">Best Streak</div></div>
  </div>`;

  if (insights.next_milestone) {
    const m = insights.next_milestone;
    const pct = Math.min(100, Math.round(m.current / m.target * 100));
    html += `<div class="card"><div style="display:flex;justify-content:space-between;font-size:.85rem"><span class="muted">${esc(m.label)}</span><span style="color:var(--green)">${m.current}/${m.target}</span></div><div class="track" style="margin-top:8px"><div class="fill" style="width:${pct}%"></div></div></div>`;
  }

  // Personal Records — best estimated 1RM per lift (lifters love this)
  const prNames = Object.keys(bests || {}).sort((a, b) => bests[b] - bests[a]);
  if (prNames.length) {
    html += `<div class="section-title">Personal Records 🏆</div><div class="card pr-board">`;
    html += prNames.slice(0, 15).map((n) =>
      `<div class="pr-line"><span class="pr-name">${esc(n)}</span><span class="pr-val">${fmtWeight(bests[n])}</span></div>`
    ).join("");
    html += `</div>`;
  }

  // Training calendar — 12-week consistency heatmap (visual proof of the habit)
  html += `<div class="section-title">Training Calendar <span class="muted" style="font-size:.7rem;font-weight:400">— last 12 weeks</span></div>`;
  html += calendarHTML(workouts || []);

  // Weekly volume per muscle vs the 10-20 set landmark (real coaching = competence)
  html += `<div class="section-title">Weekly Volume by Muscle</div>`;
  const trained = volume.muscles.filter((m) => m.sets > 0);
  if (trained.length) {
    const colors = { under: "var(--blue)", optimal: "var(--green)", high: "var(--orange)" };
    const tags = { under: "build up", optimal: "optimal", high: "high" };
    html += `<div class="card">`;
    html += `<div class="muted" style="font-size:.8rem;margin-bottom:10px">Target: ${volume.optimal_low}–${volume.optimal_high} sets/muscle/week</div>`;
    trained.forEach((m) => {
      const pct = Math.min(100, Math.round(m.sets / volume.optimal_high * 100));
      const c = colors[m.status];
      html += `<div style="margin-bottom:10px">
        <div style="display:flex;justify-content:space-between;font-size:.82rem;margin-bottom:4px">
          <span style="text-transform:capitalize">${esc(m.muscle)}</span>
          <span style="color:${c}">${m.sets} sets · ${tags[m.status]}</span>
        </div>
        <div class="track"><div class="fill" style="width:${pct}%;background:${c}"></div></div>
      </div>`;
    });
    html += `<div class="muted" style="font-size:.78rem;margin-top:8px">${esc(volume.note)}</div>`;
    html += `</div>`;
  } else {
    html += `<div class="card muted">${esc(volume.note)}</div>`;
  }

  // Bodyweight
  html += `<div class="section-title">Bodyweight</div>`;
  if (body.length >= 2) {
    const f = units() === "lb" ? KG_TO_LB : 1;
    const vals = body.map((b) => b.weight_kg * f);
    const cur = vals[vals.length - 1], delta = cur - vals[0];
    html += `<div class="card">
      <div style="display:flex;justify-content:space-between;align-items:baseline">
        <div class="stat-big">${cur.toFixed(1)} <span style="font-size:.9rem;color:var(--muted)">${units()}</span></div>
        <div class="muted" style="font-size:.85rem">${delta >= 0 ? "+" : ""}${delta.toFixed(1)} ${units()} all-time</div>
      </div>
      ${sparkline(vals, "#5AA9FF")}
    </div>`;
  } else if (body.length === 1) {
    const f = units() === "lb" ? KG_TO_LB : 1;
    const cur = body[0].weight_kg * f;
    html += `<div class="card">
      <div class="stat-big">${cur.toFixed(1)} <span style="font-size:.9rem;color:var(--muted)">${units()}</span></div>
      <div class="muted" style="font-size:.82rem;margin-top:6px">First weigh-in logged 📈 Log again tomorrow and your trend line appears here.</div>
    </div>`;
  } else {
    html += `<div class="card muted">Log your bodyweight on the Today tab to see your trend.</div>`;
  }

  // Exercise progression
  html += `<div class="section-title">Exercise Progress</div>`;
  if (names.length) {
    html += `<div class="card"><select id="ex-sel">${names.map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("")}</select><div id="ex-chart" style="margin-top:10px">${spinner()}</div></div>`;
  } else {
    html += `<div class="card muted">No exercises logged yet.</div>`;
  }

  // Achievements
  const unlocked = allAch.filter((a) => a.unlocked).length;
  html += `<div class="section-title">Achievements <span class="muted" style="font-size:.75rem">(${unlocked}/${allAch.length})</span></div>
    <div class="badge-grid">${allAch.map((a) =>
      `<div class="badge ${a.unlocked ? "" : "locked"}"><div class="badge-ico">${a.icon}</div><div class="badge-title">${esc(a.title)}${a.unlocked ? "" : " 🔒"}</div></div>`
    ).join("")}</div>`;

  root().innerHTML = html;

  const sel = $("#ex-sel");
  if (sel) {
    const loadEx = async () => {
      $("#ex-chart").innerHTML = spinner();
      try {
        const metrics = await api("/metrics/" + encodeURIComponent(sel.value));
        if (!metrics.length) { $("#ex-chart").innerHTML = `<p class="muted">No data.</p>`; return; }
        const e1 = metrics.map((m) => m.estimated_1rm || 0);
        const best = Math.max(...e1);
        if (best > 0) {
          $("#ex-chart").innerHTML = `<div style="display:flex;justify-content:space-between;font-size:.85rem"><span class="muted">Est. 1RM</span><span style="color:var(--green)">Best ${fmtWeight(best)}</span></div>${sparkline(e1)}`;
        } else {
          // Bodyweight move (no external load) → e1RM is 0, so show a rep PR instead
          // of a meaningless "Best 0 kg" with a flat-zero chart.
          const bs = await api("/exercises/best-set/" + encodeURIComponent(sel.value));
          $("#ex-chart").innerHTML = bs && bs.reps
            ? `<div style="display:flex;justify-content:space-between;font-size:.85rem"><span class="muted">Best set</span><span style="color:var(--green)">${bs.reps} reps${bs.weight ? " · " + fmtWeight(bs.weight) : ""}</span></div>`
            : `<p class="muted">Logged ${metrics.length} session(s) — bodyweight move, no load to chart.</p>`;
        }
      } catch (e) { $("#ex-chart").innerHTML = `<p class="error">${esc(e.message)}</p>`; }
    };
    sel.onchange = loadEx;
    loadEx();
  }
}

// ----------------------------------------------------------------------------
// EXPLORE — pick a muscle + equipment, discover exercises (with demos)
// ----------------------------------------------------------------------------
const EQUIP_NORM = {
  barbell: "barbell", dumbbell: "dumbbell", cable: "machine", machine: "machine",
  "body only": "bodyweight", kettlebells: "kettlebell", bands: "bands",
};
function normEquip(e) { return EQUIP_NORM[e] || "bodyweight"; }

const EXPLORE_MUSCLES = ["chest", "back", "shoulders", "biceps", "triceps", "quads", "hamstrings", "glutes", "core", "calves"];
// Our labels -> substrings as they appear in the exercise DB (e.g. "quadriceps", "abdominals", "lats").
const MUSCLE_SYN = {
  chest: ["chest"], back: ["lats", "back"], shoulders: ["shoulders", "delts", "traps"],
  biceps: ["biceps"], triceps: ["triceps"], quads: ["quadriceps", "quads"],
  hamstrings: ["hamstrings"], glutes: ["glutes"], core: ["abdominals", "abs", "core"], calves: ["calves"],
};

// Interactive anatomical body map — real muscle polygons (see CREDITS.md).
function bodyMap(view, selected) {
  const bm = App.state.bodymap;
  if (!bm || !bm[view]) return `<div class="muted center">Body map unavailable.</div>`;
  // Inert (non-targetable) shapes first, then tappable muscles on top.
  const draw = (wantInert) => bm[view].map((item) => {
    const m = item.muscle;
    if (wantInert ? m : !m) return "";
    const cls = m ? `bm-region${m === selected ? " bm-sel" : ""}` : "bm-inert";
    // Muscle regions are keyboard-focusable buttons; inert shapes are hidden from a11y.
    const attr = m
      ? ` data-m="${m}" tabindex="0" role="button" aria-label="${m}${m === selected ? ", selected" : ""}"`
      : ' aria-hidden="true"';
    return item.polys.map((p) => `<polygon class="${cls}"${attr} points="${p}"/>`).join("");
  }).join("");
  return `<svg class="bodymap" viewBox="${bm.viewBox}" preserveAspectRatio="xMidYMin meet">${draw(true)}${draw(false)}</svg>`;
}

function renderExplore() {
  const guides = App.state.guides || {};
  const profile = App.state.profile || {};
  if (!App.state.exMuscle) App.state.exMuscle = "chest";
  if (!App.state.bmView) App.state.bmView = "front";
  if (!App.state.exEquip) {
    App.state.exEquip = new Set([...(profile.equipment || ["bodyweight"]), "bodyweight"]);
  }
  const muscle = App.state.exMuscle;
  const view = App.state.bmView;
  const allEquip = ["barbell", "dumbbell", "machine", "bodyweight", "kettlebell", "bands"];
  if (App.state.exBests === undefined) {
    App.state.exBests = null;  // in-flight
    api("/exercises/bests").then((b) => { App.state.exBests = b || {}; if (App.state.view === "explore") renderExplore(); })
      .catch(() => { App.state.exBests = {}; });
  }

  let html = header();
  html += `<div class="section-title" style="margin-top:0">Explore by muscle</div>`;
  html += `<p class="muted" style="font-size:.85rem;margin:0 0 6px">Tap a muscle on the body — rotate for front/back. Filter by your gear below.</p>`;

  html += `<div class="bodymap-wrap">
      <div class="bodymap-head">
        <span class="bm-view-label">${view === "front" ? "FRONT" : "BACK"}</span>
        <button class="bm-rotate" id="bm-rotate">↻ rotate</button>
      </div>
      ${bodyMap(view, muscle)}
      <div class="bm-current">Selected: <b>${muscle}</b></div>
    </div>`;

  html += `<div class="muted" style="font-size:.66rem;letter-spacing:1px;margin:12px 0 6px">EQUIPMENT</div>`;
  html += `<div class="chip-row" id="ex-equip">` +
    allEquip.map((e) => `<div class="chip ${App.state.exEquip.has(e) ? "sel" : ""}" data-e="${e}">${e}</div>`).join("") + `</div>`;

  // filter
  const syns = MUSCLE_SYN[muscle] || [muscle];
  const matches = Object.entries(guides).filter(([_, g]) => {
    const muscles = [...(g.primary || []), ...(g.secondary || [])].map((m) => m.toLowerCase());
    const inMuscle = muscles.some((mm) => syns.some((s) => mm.includes(s)));
    return inMuscle && App.state.exEquip.has(normEquip(g.equipment));
  });

  html += `<div class="section-title">${matches.length} ${muscle} exercise${matches.length === 1 ? "" : "s"}</div>`;
  html += `<div class="explore-list" id="ex-list">`;
  if (!matches.length) {
    html += `<div class="card muted">No matches for ${muscle} with that equipment. Try adding equipment above.</div>`;
  } else {
    const bests = App.state.exBests || {};
    matches.forEach(([name, g]) => {
      const best = bests[name];
      const badge = best ? `<span class="ex-pr">🏆 ${fmtWeight(best)}</span>` : "";
      html += `<div class="ex-row" data-guide="${esc(name)}">
        <img class="ex-thumb" src="${g.gif}" loading="lazy" alt="">
        <div class="ex-info">
          <div class="ex-name">${esc(name)}${badge}</div>
          <div class="ex-meta">${esc(normEquip(g.equipment))} · ${(g.primary || []).join(", ")}</div>
        </div>
        <span class="ex-go">▶</span>
      </div>`;
    });
  }
  html += `</div>`;
  root().innerHTML = html;
  bindGuides();

  root().querySelectorAll(".bm-region").forEach((r) => {
    const pick = () => { App.state.exMuscle = r.dataset.m; renderExplore(); };
    r.onclick = pick;
    r.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } };
  });
  const rot = $("#bm-rotate");
  if (rot) rot.onclick = () => { App.state.bmView = App.state.bmView === "front" ? "back" : "front"; renderExplore(); };
  root().querySelectorAll("#ex-equip .chip").forEach((c) => {
    c.onclick = () => {
      const e = c.dataset.e;
      if (App.state.exEquip.has(e)) App.state.exEquip.delete(e); else App.state.exEquip.add(e);
      renderExplore();
    };
  });
}

// ----------------------------------------------------------------------------
// COACH (chat)
// ----------------------------------------------------------------------------
const GREETING = "Hey! I'm your CoGym coach. Ask me about training, form, nutrition, or recovery — I can see your recent workouts. You can also just tell me what you trained and I'll log it. Let's get after it! 💪";

async function renderCoach() {
  if (!App.state.chat) App.state.chat = [{ role: "assistant", content: GREETING }];

  const showPrompts = App.state.chat.length <= 1;
  let PROMPTS = ["What should I train today?", "Form tips for squats", "Am I doing enough volume?", "What should I eat to build muscle?"];
  if (showPrompts) {
    // Personalize the starters to the user's actual state — today's lift and any
    // detected plateau — so the coach feels aware, not canned. Best-effort.
    try {
      const [plan, ins] = await Promise.all([api("/coach/today"), api("/coach/insights")]);
      const lift = plan && plan.exercises && plan.exercises[0] && plan.exercises[0].name;
      PROMPTS = ["What should I train today?",
        lift ? `Form tips for ${lift}` : "Form tips for the squat",
        "Am I doing enough volume?", "What should I eat to build muscle?"];
      if (ins && ins.plateau_exercise) PROMPTS.splice(2, 0, `How do I break my ${ins.plateau_exercise} plateau?`);
      PROMPTS = PROMPTS.slice(0, 4);
    } catch (e) { /* keep the static defaults */ }
  }
  const promptsHtml = showPrompts
    ? `<div class="chat-prompts">${PROMPTS.map((p) => `<button class="chat-prompt">${p}</button>`).join("")}</div>`
    : "";

  root().innerHTML = header() + `<div class="chat-wrap">
    <div class="chat-head"><span class="muted" style="font-size:.78rem;letter-spacing:1px">AI COACH</span>
      <button class="chat-clear" id="chat-clear">↺ Clear</button></div>
    <div class="chat-msgs" id="chat-msgs"></div>
    ${promptsHtml}
    <div class="chat-input-row">
      <textarea id="chat-input" placeholder="Ask your coach…" rows="1"></textarea>
      <button class="chat-send" id="chat-send" aria-label="Send">➤</button>
    </div>
  </div>`;

  renderChatMsgs();
  const clr = $("#chat-clear");
  if (clr) clr.onclick = () => {
    if (!confirm("Clear this conversation?")) return;
    App.state.chat = [{ role: "assistant", content: GREETING }];
    saveChat();
    renderCoach();
  };

  const input = $("#chat-input");
  input.oninput = () => { input.style.height = "auto"; input.style.height = Math.min(120, input.scrollHeight) + "px"; };
  const send = async (preset) => {
    const text = (preset || input.value).trim();
    if (!text) return;
    const chips = $(".chat-prompts"); if (chips) chips.remove();
    App.state.chat.push({ role: "user", content: text });
    input.value = ""; input.style.height = "auto";
    saveChat(); renderChatMsgs();
    App.state.chat.push({ role: "assistant", content: "…", pending: true });
    renderChatMsgs();
    try {
      const history = App.state.chat.filter((m) => !m.pending).slice(1, -1)
        .map((m) => ({ role: m.role, content: m.content }));
      const res = await api("/chat", "POST", { message: text, history });
      App.state.chat = App.state.chat.filter((m) => !m.pending);
      let reply = res.reply || "…";
      if (res.action_taken && res.action_taken.startsWith("workout_logged")) reply = "✅ " + reply;
      App.state.chat.push({ role: "assistant", content: reply });
    } catch (e) {
      App.state.chat = App.state.chat.filter((m) => !m.pending);
      // Don't leak raw 502/exception text into the chat — show a calm, on-brand
      // fallback and remind them the deterministic coach works without the AI.
      const rate = /429|rate|limit|quota|too many/i.test(e.message || "");
      App.state.chat.push({ role: "assistant", content: rate
        ? "I'm fielding a lot of requests right now — give me a few seconds and ask again. Meanwhile your Today plan, logging and progress all work without me. 💪"
        : "I couldn't reach the coaching engine just now. Try again in a moment — your Today plan, logging and progress keep working offline in the meantime. 💪" });
    }
    saveChat(); renderChatMsgs();
  };
  $("#chat-send").onclick = () => send();
  input.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } };
  root().querySelectorAll(".chat-prompt").forEach((b) => { b.onclick = () => send(b.textContent); });
}

// Minimal, XSS-safe markdown for coach replies (escape first, then format).
function mdLite(text) {
  let s = esc(text);
  s = s.replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>").replace(/__([^_\n]+)__/g, "<b>$1</b>");
  s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<i>$2</i>");
  s = s.replace(/^\s*[-•]\s+(.*)$/gm, "• $1");
  return s.replace(/\n/g, "<br>");
}

function renderChatMsgs() {
  const box = $("#chat-msgs");
  if (!box) return;
  box.innerHTML = App.state.chat.map((m) => {
    const body = m.pending
      ? '<span class="muted">typing…</span>'
      : (m.role === "assistant" ? mdLite(m.content) : esc(m.content));
    return `<div class="msg ${m.role}">${body}</div>`;
  }).join("");
  box.scrollTop = box.scrollHeight;
}

function saveChat() {
  localStorage.setItem("cogym_chat", JSON.stringify(App.state.chat.filter((m) => !m.pending)));
}

document.addEventListener("DOMContentLoaded", boot);
