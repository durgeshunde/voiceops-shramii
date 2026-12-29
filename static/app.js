const $ = (q) => document.querySelector(q),
  root = $("#root"),
  drawer = $("#drawer");
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const json = (v) => "<pre>" + esc(JSON.stringify(v, null, 2)) + "</pre>";
const names = {
  pending: "Pending",
  review: "Review",
  retry: "Retry",
  blocked: "Opted out",
  urgent: "Urgent",
  backfill: "Waitlist",
  moved: "Moved",
  cancelled: "Cancelled",
  confirmed: "Confirmed",
  pass: "Passed",
  fail: "Failed",
};
const badge = (s) => '<span class="pill ' + s + '">' + names[s] + "</span>";
const button = (action, text, style = "") =>
  '<button class="' +
  style +
  '" data-action="' +
  action +
  '">' +
  text +
  "</button>";
const pages = [
  "Dispatch",
  "Call log",
  "Scenarios",
  "Databases",
  "Voice studio",
  "Inbox",
  "Failure lab",
  "Evaluation",
];
let setup,
  day,
  page = 4,
  busy = false,
  progress = "",
  results = {},
  evidence,
  timer;
const say = (msg) => {
  clearTimeout(timer);
  $("#notice").textContent = msg;
  timer = setTimeout(() => ($("#notice").textContent = ""), 4500);
};
async function api(path, payload) {
  if (hosted) {
    if (path === "setup") return DEMO.setup;
    if (path.startsWith("scenarios/"))
      return DEMO.cases[Number(path.split("/")[1])];
    if (path.endsWith("evidence")) return DEMO.evidence;
    return DEMO.day;
  }
  const response = await fetch(
    "/api/" + path,
    payload === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        },
  );
  if (!response.ok)
    throw Error(
      response.status === 409
        ? (await response.json()).detail
        : "Request failed (" +
            response.status +
            "). Refresh to check saved changes.",
    );
  return response.json();
}
const endpoint = () => "shifts/" + day.shift;
const refresh = async () => {
  day = await api(endpoint());
};
const next = () => day.visits.find((v) => v.status === "pending");
const holds = () =>
  day.visits
    .filter((v) => ["urgent", "blocked", "review", "retry"].includes(v.status))
    .sort(
      (a, b) => Number(b.status === "urgent") - Number(a.status === "urgent"),
    );
const initials = (v) =>
  '<span class="avatar">' +
  v.name
    .split(" ")
    .map((w) => w[0])
    .join("") +
  "</span>";
const title = (label, sub, actions = "") =>
  '<div class="between top"><div><h1>' +
  label +
  "</h1><p>" +
  sub +
  '</p></div><div class="actions">' +
  actions +
  "</div></div>";
const wave = () =>
  '<div aria-hidden="true" class="wave ' +
  (busy ? "live" : "") +
  '">' +
  Array.from(
    { length: 62 },
    (_, i) =>
      '<i style="height:' +
      Math.round(6 + Math.abs(Math.sin(i * 0.24) * Math.cos(i * 0.85)) * 54) +
      "px;animation-delay:-" +
      (i % 6) / 9 +
      's"></i>',
  ).join("") +
  "</div>";
function dispatch() {
  const pending = day.visits.filter((v) => v.status === "pending").length,
    ready = day.visits.filter((v) =>
      ["confirmed", "backfill", "moved"].includes(v.status),
    ).length;
  const date = new Date(day.day + "T00:00:00").toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  return (
    title(
      "Tomorrow’s dispatch",
      date + " · Pune, India · All times IST",
      (hosted ? badgeCount("Recorded day") : button("new", "New simulation")) +
        (pending
          ? button(
              "batch",
              "▶ &nbsp; Run " + pending + " call" + (pending === 1 ? "" : "s"),
              "primary",
            )
          : ""),
    ) +
    '<section class="stats">' +
    [
      ["Calls attempted", 10 - pending, " / 10"],
      ["Ready to dispatch", ready, " / 12"],
      ["Need attention", holds().length, ""],
      ["Slots refilled", 4 - day.waiting.length, ""],
    ]
      .map(
        ([k, n, total]) =>
          '<div class="stat"><span class="muted">' +
          k +
          "</span><strong>" +
          n +
          "<em>" +
          total +
          "</em></strong></div>",
      )
      .join("") +
    "</section>" +
    '<div class="layout"><div><section class="panel"><div class="between"><h2>Technician schedule</h2><small>3 TECHNICIANS</small></div><div class="grid"><div></div>' +
    day.techs.map((t) => '<div class="tech">' + t + "</div>").join("") +
    day.times
      .map(
        (t, i) =>
          '<div class="time">' +
          t +
          "</div>" +
          day.techs
            .map((_, j) => {
              const v = day.visits.find((v) => v.slot === i && v.tech === j);
              return v
                ? button(
                    "visit:" + v.id,
                    "<b>" +
                      v.name +
                      "</b><span>" +
                      v.appliance +
                      " · " +
                      day.zones[v.id] +
                      "</span><small>" +
                      names[v.status].toUpperCase() +
                      "</small>",
                    "tile " + v.status,
                  )
                : '<div class="open">Open</div>';
            })
            .join(""),
      )
      .join("") +
    '</div><p class="muted">Select a visit to simulate a call or inspect the decision. Held slots stay reserved.</p></section>' +
    '<section class="panel"><div class="between"><h2>Waiting list · ' +
    day.waiting.length +
    '</h2><small>PRE-APPROVED · FIFO</small></div><div class="wait">' +
    day.waiting
      .map(
        (v, i) =>
          "<span>" +
          (i + 1) +
          " &nbsp; " +
          v.name +
          " · " +
          v.appliance +
          "</span>",
      )
      .join("") +
    "</div></section></div>" +
    '<aside><section class="console"><small>● &nbsp; CALL SIMULATOR</small><h2>' +
    (progress || next()?.name || "Round complete") +
    "</h2><p>" +
    (next()
      ? "Multilingual · " +
        (setup.model ? "Local model configured" : "Rules mode")
      : "All ten calls have an outcome.") +
    "</p>" +
    wave() +
    (next()
      ? button("visit:" + next().id, "Simulate next call", "light")
      : button("page:1", "Review call log", "light")) +
    "</section>" +
    '<section class="panel"><div class="between"><h2>Attention queue</h2>' +
    badgeCount(holds().length) +
    "</div>" +
    (holds()
      .map((v) =>
        button(
          "visit:" + v.id,
          '<div class="grow"><b>' +
            v.name +
            "</b><p>" +
            esc(v.reason) +
            "</p></div>" +
            badge(v.status),
          "row",
        ),
      )
      .join("") || '<p class="note">No open reviews or retries.</p>') +
    "</section></aside></div>"
  );
}
const badgeCount = (n) => '<span class="pill pending">' + n + "</span>";
function log() {
  return (
    title(
      "Call log",
      "Newest event first · " + day.events.length + " recorded events",
      button("page:0", "Back to dispatch"),
    ) +
    '<div class="panel">' +
    (day.events
      .map((e, i) => {
        const v = day.visits.find((v) => v.id === e.customer);
        return button(
          "event:" + i,
          initials(v) +
            '<div class="grow"><b>' +
            v.name +
            " · " +
            (e.operator
              ? "Manual review"
              : e.key
                ? "Key " + esc(e.key)
                : "No answer") +
            "</b><p>" +
            esc(e.reason) +
            '</p></div><span class="muted">' +
            (e.synced ? "Synced" : "Sync pending") +
            "</span>" +
            badge(e.status),
          "row",
        );
      })
      .join("") || "<p>Simulate a call to see its transcript here.</p>") +
    "</div>"
  );
}
function lab() {
  const count = Object.values(results).filter((r) => r.passed).length;
  return (
    title(
      "Scenario lab",
      "Each case uses a separate schedule. Your dispatch board stays unchanged.",
      button("all", "▶ &nbsp; Run all 8 tests", "primary"),
    ) +
    '<div class="panel"><div class="between"><h2>' +
    count +
    " of 8 passed</h2><small>" +
    esc(progress || "SELECT A CASE TO RUN OR INSPECT") +
    "</small></div>" +
    setup.cases
      .map(([name, key, text, status], i) =>
        button(
          "case:" + i,
          '<span class="avatar">0' +
            (i + 1) +
            '</span><div class="grow"><b>' +
            name +
            "</b><p>" +
            esc(text || (key ? "Press " + key : "No keypad response")) +
            '</p></div><span class="muted">Expected · ' +
            names[status] +
            "</span>" +
            (results[i] ? badge(results[i].passed ? "pass" : "fail") : "Run"),
          "row",
        ),
      )
      .join("") +
    "</div>"
  );
}
function databases() {
  if (!evidence) return "Reading database records…";
  const { rows, document: doc, history, query, selection, synced } = evidence;
  return (
    title(
      "Database inspector",
      "Database evidence for this simulation · " +
        (synced ? "Audit sync complete" : "MongoDB unavailable, events queued"),
      button("page:3", "Refresh"),
    ) +
    '<div class="panel"><h2>PostgreSQL · Tomorrow by technician</h2><pre>' +
    esc(query) +
    '</pre><div class="scroll"><table><thead><tr>' +
    Object.keys(rows[0] || {})
      .map((k) => "<th>" + k + "</th>")
      .join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (r) =>
          "<tr>" +
          Object.values(r)
            .map((v) => "<td>" + esc(v) + "</td>")
            .join("") +
          "</tr>",
      )
      .join("") +
    "</tbody></table></div></div>" +
    '<div class="panel"><h2>MongoDB · Escalation history</h2><pre>db.calls.find(' +
    esc(JSON.stringify(selection, null, 2)) +
    ")</pre>" +
    history
      .map(
        (h) =>
          "<p>" +
          esc(day.visits.find((v) => v.id === h.customer).name) +
          " · " +
          esc(h.reason) +
          "</p>",
      )
      .join("") +
    '<h3 class="sub">Saved call document</h3>' +
    (doc ? json(doc) : "<p>No synced document yet.</p>") +
    "</div>"
  );
}
function render() {
  $("#nav").innerHTML = [4, 0, 5, 1, 2, 6, 7, 3]
    .map((i) => button("page:" + i, pages[i], i === page ? "active" : ""))
    .join("");
  root.innerHTML = [
    dispatch,
    log,
    lab,
    databases,
    studio,
    inbox,
    chaos,
    evaluations,
  ][page]();
  document
    .querySelectorAll("button[data-action]")
    .forEach((b) => (b.disabled = busy));
}
function show(name, html) {
  drawer.innerHTML =
    '<div class="between"><small>VOICEOPS &nbsp; / &nbsp; SIMULATION</small>' +
    button("close", "Close ×") +
    "</div><h2>" +
    esc(name) +
    "</h2>" +
    html +
    '<p role="alert" id="err"></p>';
  drawer.showModal();
  drawer.scrollTop = 0;
}
function report(e) {
  const path = [...e.path];
  if (e.handoff && !path.includes("Human desk")) path.push("Human desk");
  return (
    '<div class="steps">' +
    path.join(" &nbsp;›&nbsp; ") +
    "</div>" +
    badge(e.status) +
    '<div class="note">' +
    esc(e.reason) +
    (e.backfill ? "<br>Released slot " + esc(e.backfill) : "") +
    "</div>" +
    "<h3>Transcript</h3>" +
    e.transcript
      .map(
        (v, i) =>
          '<div class="bubble ' +
          ([1, 3].includes(i) && !e.operator && (i === 1 || e.text)
            ? "reply"
            : "") +
          '">' +
          esc(v) +
          "</div>",
      )
      .join("") +
    (e.details
      ? "<h3>Extracted details</h3><p>" + esc(e.mode) + "</p>" + json(e.details)
      : "") +
    (e.faq?.source
      ? "<p>Grounded in FAQ · " + esc(e.faq.source) + "</p>"
      : "") +
    routeCards(e) +
    (e.spans?.length ? "<h3>Agent execution</h3>" + spanView(e.spans) : "") +
    '<p class="mono">EVENT · ' +
    esc(e.event) +
    "</p>"
  );
}
function visit(id) {
  const v = day.visits.find((v) => v.id === id),
    e = day.events.find((e) => e.customer === id);
  let html =
    "<p>" +
    v.appliance +
    " · " +
    (v.tech === null
      ? "Released"
      : day.times[v.slot] + " · " + day.techs[v.tech]) +
    "</p>";
  if (!hosted && ["pending", "retry"].includes(v.status)) {
    const [, , key, text] = setup.samples[id];
    html +=
      '<div class="note" id="menu">Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.</div>' +
      ("speechSynthesis" in window
        ? button("speak", "▷ &nbsp; Listen to prompt", "link")
        : "") +
      '<label for="key">Keypad response</label><select id="key">' +
      [
        ["1", "Confirm"],
        ["2", "Cancel"],
        ["3", "Reschedule"],
        ["7", "Invalid key"],
        ["", "No answer"],
      ]
        .map(
          ([k, n]) =>
            '<option value="' +
            k +
            '" ' +
            (key === k ? "selected" : "") +
            ">" +
            k +
            " " +
            n +
            "</option>",
        )
        .join("") +
      "</select>" +
      '<div id="details"><label for="reply">Problem, landmark and preferred time</label><textarea maxlength="500" id="reply" placeholder="Hindi or English · mock details only">' +
      esc(text) +
      "</textarea><p>Use 9 am, 11 am, 2 pm or 4 pm. Try asking about the inspection fee.</p></div>" +
      button("send:" + id, "Process call", "primary wide");
  }
  if (!hosted && holds().includes(v)) {
    html +=
      "<h3>Human review</h3><p>Verify offline before acting. " +
      (v.do_not_call ? "Do not phone this customer." : "") +
      '</p><label for="note">Resolution note</label><input id="note" maxlength="240" placeholder="Record what you verified"><div class="actions sub">' +
      button("keep:" + id, "Confirm original slot") +
      button("release:" + id, "Cancel & refill") +
      "</div>";
  }
  show(v.name, html + (e ? report(e) : "<p>" + esc(v.reason) + "</p>"));
  if ($("#key"))
    ($("#key").onchange = () =>
      ($("#details").hidden = !["1", "3"].includes($("#key").value)))();
}
async function send(id, key, text) {
  let spans = new Map();
  return liveCall(day.shift, id, key, text, (s) => {
    spans.set(s.node, s);
    if (drawer.open) {
      if (!$("#streaming"))
        drawer.insertAdjacentHTML("beforeend", '<div id="streaming"></div>');
      $("#streaming").innerHTML = spanView([...spans.values()]);
    } else if ($(".console p"))
      $(".console p").textContent =
        s.node + " · " + (s.ms !== undefined ? s.ms + " ms" : "Processing");
  });
}
async function action(cmd, id) {
  if (cmd === "lang") {
    locale = id;
    last = null;
    return;
  }
  if (cmd === "drill") {
    drillResults[id] = hosted ? DEMO.drills[id] : await api("drill/" + id, {});
    return;
  }
  if (cmd === "close") return drawer.close();
  if (cmd === "speak")
    return speechSynthesis.speak(
      new SpeechSynthesisUtterance($("#menu").textContent),
    );
  if (cmd === "visit") return visit(id);
  if (cmd === "event")
    return show(
      setup.samples[day.events[id].customer][0],
      report(day.events[id]),
    );
  if (cmd === "new")
    return show(
      "Start a new simulation?",
      "<p>Your current run stays in the databases. The board will switch to ten fresh bookings.</p>" +
        button("reset", "Start fresh", "primary wide"),
    );
  if (cmd === "reset") {
    day = await api("shifts", {});
    localStorage.shift = day.shift;
    drawer.close();
  }
  if (cmd === "page") {
    page = id;
    if (page === 3) evidence = await api(endpoint() + "/evidence");
  }
  if (cmd === "send") {
    const key = $("#key").value;
    const e = await send(
      id,
      key,
      $("#details").hidden ? "" : $("#reply").value,
    );
    await refresh();
    show(setup.samples[id][0], report(e));
  }
  if (["keep", "release"].includes(cmd)) {
    const note = $("#note").value.trim();
    if (note.length < 5)
      throw Error(
        "Enter a verified resolution note of at least five characters.",
      );
    day = await api(endpoint() + "/resolve", {
      customer: id,
      action: cmd === "keep" ? "confirmed" : "cancelled",
      note,
    });
    drawer.close();
    say("Resolution saved");
  }
  if (cmd === "batch") {
    while (next()) {
      const { id, name } = next();
      progress = "Calling " + name;
      render();
      await send(id, ...setup.samples[id].slice(2));
      await refresh();
    }
    say("Round complete · review held visits");
  }
  if (cmd === "all") {
    results = {};
    for (let i = 0; i < 8; i++) {
      progress = "Running " + (i + 1) + " / 8";
      render();
      results[i] = await api("scenarios/" + i, {});
    }
  }
  if (cmd === "case" || cmd === "rerun") {
    if (!results[id] || cmd === "rerun")
      results[id] = await api("scenarios/" + id, {});
    show(
      setup.cases[id][0],
      report(results[id]) + button("rerun:" + id, "Run again", "wide"),
    );
  }
}
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-action]");
  if (!b || busy || running) return;
  const [cmd, id] = b.dataset.action.split(":");
  busy = true;
  b.disabled = true;
  if (["send", "all", "rerun", "case", "batch"].includes(cmd))
    b.textContent = "Running…";
  try {
    await action(cmd, Number(id));
  } catch (err) {
    if (drawer.open) $("#err").textContent = err.message;
    else say(err.message);
    if (cmd === "send") b.textContent = "Process call";
  } finally {
    busy = false;
    progress = "";
    render();
  }
});
async function start() {
  bench = await (await fetch("/static/benchmark.json")).json();
  setup = await api("setup");
  if (hosted) {
    day = DEMO.day;
    render();
    return;
  }
  if (localStorage.shift) {
    try {
      day = await api("shifts/" + localStorage.shift);
    } catch {
      localStorage.removeItem("shift");
    }
  }
  if (!day) {
    day = await api("shifts", {});
    localStorage.shift = day.shift;
  }
  render();
}
start().catch((e) => (root.textContent = e.message));
