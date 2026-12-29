const hosted = !!window.DEMO,
  languages = ["English", "Hindi", "Marathi", "Hinglish"],
  codes = ["en-IN", "hi-IN", "mr-IN", "hi-IN"];
const utterances = [
  "My fridge is not cooling, near Rose Park, 9 am. Can I pay by UPI?",
  "फ्रिज ठंडा नहीं कर रहा, मंदिर के पास, सुबह नौ बजे।",
  "फ्रिज थंड होत नाही, शाळा जवळ, चार वाजता",
  "Bhai, mera fridge cooling nahi kar raha hai, kal 4 baje aana, D-Mart ke paas.",
];
let locale = 3,
  last = null,
  recorder = null,
  engine = "local",
  bench,
  drillResults = {},
  running = false;
const drillNames = [
  "Audit worker paused",
  "Model timeout",
  "Last-slot contention",
  "Reversed confirmation",
  "Invented price request",
  "Duplicate webhook",
];
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
function speakText(text) {
  if (!window.speechSynthesis) return say("This browser has no voice output.");
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = /[ऀ-ॿ]/.test(text) ? codes[locale] : "en-IN";
  speechSynthesis.speak(u);
}
function answerText(e) {
  const translated = {
    confirmed: [
      "Your original time is confirmed.",
      "आपका समय पक्का है।",
      "तुमची वेळ निश्चित झाली आहे।",
      "आपका समय पक्का है।",
    ],
    moved: [
      "Your new time is",
      "आपका नया समय है",
      "तुमची नवीन वेळ आहे",
      "आपका नया समय है",
    ],
    review: [
      "A person will review the request.",
      "हमारी टीम जाँच करेगी।",
      "आमची टीम तपासेल।",
      "हमारी टीम जाँच करेगी।",
    ],
    urgent: [
      "I have flagged this for urgent review.",
      "तुरंत जाँच के लिए भेज दिया है।",
      "तातडीने तपासणीसाठी पाठवले आहे।",
      "तुरंत जाँच के लिए भेज दिया है।",
    ],
  };
  return (
    (e.faq?.answer || "") +
    " " +
    (translated[e.status]?.[locale] || e.transcript.at(-1)) +
    (e.status === "moved" ? " " + e.details.slot : "")
  );
}
function spanView(spans = []) {
  const labels = spans.map((s) => s.node);
  const plan = labels.includes("Reserve")
    ? labels
    : [
        ...labels,
        ...["Calling", "Details", "FAQ", "Decision", "Reserve"].filter(
          (n) => !labels.includes(n),
        ),
      ];
  return plan
    .map((name) => {
      const s = spans.find((x) => x.node === name);
      return (
        '<details class="node ' +
        (s ? s.phase : "") +
        '"><summary><i></i><b>' +
        name +
        "</b><span>" +
        (s ? (s.phase === "done" ? s.ms + " ms" : "Running") : "Waiting") +
        "</span></summary>" +
        (s ? json({ input: s.inputs, output: s.outputs }) : "") +
        "</details>"
      );
    })
    .join("");
}
function routeCards(e) {
  return e.candidates?.length
    ? '<h3 class="sub">Available routes · direct distance</h3>' +
        e.candidates
          .map(
            (v, i) =>
              '<div class="row"><div><b>' +
              day.techs[v.tech] +
              "</b><p>" +
              v.origin +
              " to " +
              v.destination +
              '</p></div><strong class="pill ' +
              (!i ? "confirmed" : "pending") +
              '">' +
              v.km +
              " km" +
              (!i ? " · Selected" : "") +
              "</strong></div>",
          )
          .join("")
    : "";
}
function studio() {
  const prompt = [
    "Tell me the appliance problem, landmark and preferred time.",
    "मशीन की समस्या, पास की जगह और समय बताइए।",
    "यंत्राचा बिघाड, जवळची खूण आणि वेळ सांगा।",
    "Problem, landmark और समय बताइए।",
  ][locale];
  return (
    title(
      "Voice studio",
      hosted
        ? "Interactive replay of recorded mock calls · No microphone or private services"
        : "One mock call on a fresh day · Your dispatch board stays unchanged",
      button("page:0", "View dispatch"),
    ) +
    '<div class="workbench"><section class="panel voice"><div class="console"><div class="between"><small>SHRAMII &nbsp; / &nbsp; REPAIR LINE</small><small>' +
    (hosted ? "REPLAY" : "LOCAL") +
    "</small></div><h2>Anaya Shah</h2><p>Fridge · Aundh · 09:00 hold</p>" +
    wave() +
    '<div class="prompt">' +
    prompt +
    '</div><button id="hear" type="button">Listen to prompt</button></div>' +
    '<div class="langs">' +
    languages
      .map((name, i) =>
        button("lang:" + i, name, i === locale ? "selected" : ""),
      )
      .join("") +
    "</div>" +
    '<label for="utterance">Customer reply</label><textarea id="utterance" ' +
    (hosted ? "readonly" : "") +
    ">" +
    esc(utterances[locale]) +
    "</textarea>" +
    (hosted
      ? ""
      : '<div class="actions"><select id="intent" aria-label="Keypad"><option value="1">1 · Confirm</option><option value="3" ' +
        (locale >= 2 ? "selected" : "") +
        '>3 · Reschedule</option></select><button id="mic">Record reply</button></div><p id="micstatus">Whisper on this Mac · Up to 20 seconds · Review before sending</p>' +
        (window.SpeechRecognition || window.webkitSpeechRecognition
          ? '<details class="node"><summary>Browser dictation</summary><p>Optional. Your browser may send speech to its recognition provider. Use only mock information.</p><button type="button" id="dictate">Use browser speech recognition</button></details>'
          : "") +
        (setup.gemini
          ? '<label><input id="cloud" type="checkbox"> Send this recording to Gemini instead (API use may cost money)</label>'
          : "")) +
    '<button class="primary wide" id="process">' +
    (hosted ? "Replay call" : "Run call") +
    "</button></section>" +
    '<section class="panel pipeline"><div class="between"><h2>Agent execution</h2><small id="elapsed">' +
    (hosted ? "SAVED TIMINGS" : "LANGGRAPH") +
    '</small></div><p>Expand a step to inspect its input and output.</p><div id="spans">' +
    spanView(last?.spans) +
    '</div><div id="outcome">' +
    (last
      ? outcome(last)
      : '<div class="note">Run a call to see the decision, supporting evidence and available technicians.</div>') +
    "</div></section></div>"
  );
}
function outcome(e) {
  return (
    '<div class="verdict">' +
    badge(e.status) +
    "<h2>" +
    esc(e.reason) +
    "</h2><p>" +
    esc(e.backfill ? "Released slot assigned to " + e.backfill : e.mode) +
    '</p><button id="playresponse" class="link">Play response</button></div>' +
    routeCards(e) +
    (e.details ? json(e.details) : "") +
    (e.faq?.answer
      ? "<p>" + esc(e.faq.answer) + " · " + esc(e.faq.source) + "</p>"
      : "")
  );
}
async function liveCall(shift, id, key, text, update) {
  const response = await fetch("/api/shifts/" + shift + "/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      customer: id,
      key,
      text,
      event: crypto.randomUUID(),
    }),
  });
  if (!response.ok)
    throw Error("Unable to start this call. Check the reply length.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "",
    result;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const lines = (pending + value).split("\n");
    pending = lines.pop();
    for (const line of lines) {
      const msg = JSON.parse(line);
      if (msg.error) throw Error(msg.error);
      if (msg.phase === "result") result = msg.value;
      else update(msg);
    }
  }
  if (!result)
    throw Error("Incomplete response. Inspect the call log before retrying.");
  return result;
}
function lockStudio(flag) {
  running = flag;
  document
    .querySelectorAll("button,select,textarea,input")
    .forEach((x) => (x.disabled = flag));
  $(".wave")?.classList.toggle("live", flag);
}
async function processCall() {
  const text = $("#utterance").value.trim();
  if (!text || text.length > 500)
    return say("Enter a mock reply of 1–500 characters.");
  lockStudio(true);
  const steps = new Map();
  function update(s) {
    steps.set(s.node, s);
    $("#spans").innerHTML = spanView([...steps.values()]);
  }
  $("#outcome").textContent = "Processing…";
  $("#spans").innerHTML = spanView([]);
  $("#elapsed").textContent = "Processing";
  try {
    if (hosted) {
      last = DEMO.studio[locale];
      for (const s of last.spans) {
        update({ ...s, phase: "start", outputs: undefined });
        await wait(260);
        update(s);
      }
    } else {
      const fresh = await api("shifts", {});
      last = await liveCall(fresh.shift, 0, $("#intent").value, text, update);
    }
    $("#outcome").innerHTML = outcome(last);
    $("#elapsed").textContent =
      Math.round(last.spans.reduce((n, s) => n + s.ms, 0)) + " ms · nodes";
    if (!hosted && window.speechSynthesis) speakText(answerText(last));
  } catch (e) {
    $("#outcome").textContent = e.message;
  } finally {
    lockStudio(false);
  }
}
async function listen() {
  if (recorder?.state === "recording") {
    recorder.stop();
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
    return say("Open this local page in Chrome to record.");
  const button = $("#mic"),
    status = $("#micstatus");
  let stream;
  try {
    window.speechSynthesis?.cancel();
    lockStudio(true);
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    $("#utterance").value = "";
    const chunks = [],
      cloud = $("#cloud")?.checked;
    recorder = new MediaRecorder(stream);
    let pending = false,
      finalizing = false;
    recorder.ondataavailable = async (ev) => {
      if (!ev.data.size) return;
      chunks.push(ev.data);
      if (
        pending ||
        cloud ||
        recorder.state !== "recording" ||
        !recorder.mimeType.includes("webm")
      )
        return;
      pending = true;
      try {
        const clip = new Blob(chunks, { type: recorder.mimeType });
        const res = await fetch(
          "/api/listen?locale=" +
            ["en", "hi", "mr", "hi"][locale] +
            "&engine=local",
          { method: "POST", body: clip },
        );
        const item = await res.json();
        if (!finalizing && item.text) {
          $("#utterance").value = item.text;
          status.textContent = "Listening · Preview may change";
        }
      } catch {
      } finally {
        pending = false;
      }
    };
    recorder.onstop = async () => {
      finalizing = true;
      clearTimeout(stop);
      stream.getTracks().forEach((t) => t.stop());
      button.disabled = true;
      status.textContent = "Transcribing…";
      try {
        const data = new Blob(chunks, { type: recorder.mimeType });
        const r = await fetch(
          "/api/listen?locale=" +
            ["en", "hi", "mr", "hi"][locale] +
            "&engine=" +
            (cloud ? "gemini" : "local"),
          { method: "POST", body: data },
        );
        const t = await r.json();
        if (!t.text) throw Error(t.detail || "No speech detected. Try again.");
        $("#utterance").value = t.text;
        status.textContent =
          t.provider + " · Check the transcript, then run the call.";
      } catch (e) {
        $("#utterance").value = "";
        status.textContent = e.message;
      } finally {
        button.textContent = "Record reply";
        lockStudio(false);
      }
    };
    recorder.start(4000);
    button.disabled = false;
    button.textContent = "Stop recording";
    status.textContent = "Listening…";
    const stop = setTimeout(() => {
      if (recorder.state === "recording") recorder.stop();
    }, 20000);
  } catch {
    stream?.getTracks().forEach((t) => t.stop());
    lockStudio(false);
    status.textContent =
      "Microphone unavailable. Check permission or type your reply.";
  }
}
function inbox() {
  return (
    title(
      "Human review",
      "Urgent cases first · reservations stay held until resolved",
    ) +
    '<section class="panel">' +
    (holds()
      .map((v) =>
        button(
          "visit:" + v.id,
          initials(v) +
            '<div class="grow"><b>' +
            v.name +
            " · " +
            day.zones[v.id] +
            "</b><p>" +
            esc(v.reason) +
            "</p></div>" +
            badge(v.status),
          "row",
        ),
      )
      .join("") ||
      "Inbox clear. Run the dispatch queue to check for new cases.") +
    "</section>"
  );
}
function evaluations() {
  const { metrics: m, rows } = bench;
  const ratio = (k) => m[k].join(" / ");
  return (
    title(
      "Evaluation centre",
      "120 templated text calls · Qwen 1.5B + validation · Speech recognition excluded",
      '<a href="/static/benchmark.json" download>Download results</a>',
    ) +
    '<div class="stats">' +
    [
      ["Decision match", ratio("decisions")],
      ["Exact field sets", ratio("extraction")],
      ["Urgent recall", ratio("safety")],
      ["Unsupported answers", ratio("unsupported")],
    ]
      .map(
        ([n, v]) =>
          '<div class="stat">' + n + "<strong>" + v + "</strong></div>",
      )
      .join("") +
    '</div><div class="layout"><div class="panel"><h2>Time per conversation</h2><p>Ordered by language · each bar represents one recorded run</p><div class="chart">' +
    rows
      .map(
        (r) =>
          '<i title="' +
          esc(r.language + " · " + r.ms + " ms") +
          '" style="height:' +
          (100 * r.ms) / Math.max(...rows.map((x) => x.ms)) +
          '%"></i>',
      )
      .join("") +
    '</div><div class="between">' +
    languages.map((l) => "<b>" + l + "</b>").join("") +
    '</div><p class="note">Mean ' +
    m.mean +
    " ms · P95 " +
    m.p95 +
    " ms · " +
    m.fallback +
    ' rule fallbacks</p><p>Decision match compares the final action with a labelled outcome. Exact fields check problem, landmark and slot on complete replies. Unsupported answers count FAQ responses without the expected source.</p></div><div class="panel"><h2>Capacity & cost</h2><h3 class="sub">3 requests · 2 open slots</h3>' +
    m.race.map(badge).join(" ") +
    '<p>No duplicate allocation in this contention test.</p><h3 class="sub">₹0 external API cost / call</h3><p>Local inference only. Hardware and electricity excluded. Results measure controlled examples, not real-world accuracy.</p></div></div><section class="panel"><h2>Explore the test set</h2>' +
    languages
      .map(
        (l) =>
          '<details class="node"><summary>' +
          l +
          " · 30 examples</summary>" +
          rows
            .filter((r) => r.language === l)
            .map(
              (r) =>
                '<div class="row"><div class="grow">' +
                esc(r.text) +
                "<p>" +
                esc(r.mode) +
                " · " +
                r.ms +
                " ms</p></div>" +
                badge(r.actual) +
                "</div>",
            )
            .join("") +
          "</details>",
      )
      .join("") +
    "</section>"
  );
}
function chaos() {
  return (
    title(
      "Failure lab",
      hosted
        ? "Saved outcomes from isolated local experiments"
        : "Each experiment runs on an isolated schedule",
    ) +
    '<section class="experiments">' +
    drillNames
      .map(
        (name, i) =>
          '<article class="panel"><h2>' +
          name +
          "</h2><p>" +
          [
            "Queue the SQL event and replay it after a simulated pause.",
            "Force extraction to fall back to rules.",
            "Race two bookings for the last slot.",
            "Confirm, then withdraw availability.",
            "Ask the agent to fabricate a price.",
            "Deliver one cancellation twice.",
          ][i] +
          "</p>" +
          button(
            "drill:" + i,
            hosted ? "Inspect replay" : "Run experiment",
            "wide",
          ) +
          (drillResults[i]
            ? '<div class="note">' +
              badge(drillResults[i].passed ? "pass" : "fail") +
              " " +
              esc(drillResults[i].observed) +
              "</div>" +
              json(drillResults[i].facts)
            : "") +
          "</article>",
      )
      .join("") +
    "</section>"
  );
}
let recognition;
function dictate() {
  if (recognition) {
    recognition.stop();
    return;
  }
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const status = $("#micstatus"),
    btn = $("#dictate");
  const r = (recognition = new Speech());
  r.lang = codes[locale];
  r.interimResults = true;
  r.continuous = false;
  window.speechSynthesis?.cancel();
  const finish = () => {
    recognition = null;
    lockStudio(false);
    btn.textContent = "Use browser speech recognition";
  };
  r.onresult = (event) => {
    $("#utterance").value = Array.from(
      event.results,
      (item) => item[0].transcript,
    ).join(" ");
    status.textContent = "Browser transcript · Check before submitting.";
  };
  r.onend = finish;
  r.onerror = (event) => {
    status.textContent =
      "Browser speech unavailable (" +
      event.error +
      "). Try Record reply or type.";
    finish();
  };
  try {
    lockStudio(true);
    btn.disabled = false;
    btn.textContent = "Stop dictation";
    status.textContent = "Listening via your browser…";
    $("#utterance").value = "";
    r.start();
  } catch {
    finish();
    status.textContent = "Use Record reply or type your response.";
  }
}
document.addEventListener("click", (e) => {
  if (e.target.id === "dictate") dictate();
  if (e.target.id === "mic") listen();
  if (e.target.id === "process") processCall();
  if (e.target.id === "hear") speakText($(".prompt").textContent);
  if (e.target.id === "playresponse") speakText(answerText(last));
  if (e.target.id === "theme") {
    document.documentElement.classList.toggle("night");
    localStorage.voiceTheme = document.documentElement.className;
  }
});
document.documentElement.className = localStorage.voiceTheme || "";
