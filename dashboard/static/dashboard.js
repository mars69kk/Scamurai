(() => {
  const state = {
    mode: "screener",
    calls: [],
    selectedId: null,
    firestoreConnected: false,
    allowDemoSeed: false,
    pinRequired: false,
  };

  const els = {
    btnScreener: document.getElementById("btn-screener"),
    btnHoneypot: document.getElementById("btn-honeypot"),
    btnSeed: document.getElementById("btn-seed"),
    pinWrap: document.getElementById("pin-wrap"),
    pinInput: document.getElementById("operator-pin"),
    pinStatus: document.getElementById("pin-status"),
    callCount: document.getElementById("call-count"),
    callList: document.getElementById("call-list"),
    activeTitle: document.getElementById("active-title"),
    activeBadge: document.getElementById("active-badge"),
    transcript: document.getElementById("transcript"),
    audioPlayer: document.getElementById("audio-player"),
    riskScore: document.getElementById("risk-score"),
    riskBar: document.getElementById("risk-bar"),
    scamCategory: document.getElementById("scam-category"),
    summary: document.getElementById("summary"),
    redFlags: document.getElementById("red-flags"),
    intelGrid: document.getElementById("intel-grid"),
    storagePill: document.getElementById("storage-pill"),
  };

  function badgeClass(verdict, status) {
    if (status === "live") return "badge badge-live";
    const v = String(verdict || "").toUpperCase();
    if (v === "SCAM") return "badge badge-scam";
    if (v === "SUSPICIOUS") return "badge badge-suspicious";
    if (v === "LEGIT") return "badge badge-legit";
    return "badge badge-live";
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function renderMode() {
    els.btnScreener?.setAttribute("aria-pressed", String(state.mode === "screener"));
    els.btnHoneypot?.setAttribute("aria-pressed", String(state.mode === "honeypot"));
    if (els.btnSeed) els.btnSeed.hidden = !state.allowDemoSeed;
    if (els.pinWrap) els.pinWrap.hidden = !state.pinRequired;
  }

  function renderCallList() {
    if (!els.callList) return;
    els.callCount.textContent = `${state.calls.length} ${state.calls.length === 1 ? "call" : "calls"}`;
    if (state.calls.length === 0) {
      els.callList.innerHTML = `<div class="empty">No calls logged yet.</div>`;
      return;
    }
    if (!state.selectedId || !state.calls.some((c) => c.call_id === state.selectedId)) {
      state.selectedId = state.calls[0].call_id;
    }

    els.callList.innerHTML = state.calls
      .map((c) => {
        const selected = c.call_id === state.selectedId;
        const label = c.status === "live" ? "LIVE" : (c.verdict || "ANALYZING");
        return `
          <button type="button" class="call-item" role="option" aria-selected="${selected}" data-id="${escapeHtml(c.call_id)}">
            <div class="row">
              <strong>${escapeHtml(c.caller || c.call_id.slice(0, 8))}</strong>
              <span class="${badgeClass(c.verdict, c.status)}">${escapeHtml(label)}</span>
            </div>
            <div class="row" style="font-size: 12px; opacity: 0.78;">
              <span>${escapeHtml(c.scam_category || "Analyzing...")}</span>
              <span>${Number(c.risk_score || 0)}/100</span>
            </div>
            <div style="font-size: 11px; opacity: 0.6;">
              Mode: ${escapeHtml(String(c.mode || "screener").toUpperCase())} · ${Number(c.duration_sec || 0).toFixed(1)}s
            </div>
          </button>`;
      })
      .join("");

    els.callList.querySelectorAll(".call-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedId = btn.dataset.id;
        renderCallList();
        renderDetail();
      });
    });
  }

  function renderDetail() {
    const call = state.calls.find((c) => c.call_id === state.selectedId);
    if (els.storagePill) {
      els.storagePill.textContent = state.firestoreConnected ? "FIRESTORE + GCS" : "LOCAL SYNC";
    }
    if (!call) return;

    els.activeTitle.textContent = `${call.caller || "SIP Caller"} (${call.call_id.slice(0, 12)})`;
    els.activeBadge.className = badgeClass(call.verdict, call.status);
    els.activeBadge.textContent = call.status === "live" ? "LIVE" : (call.verdict || "ANALYZING");

    const score = Math.max(0, Math.min(100, Number(call.risk_score || 0)));
    els.riskScore.textContent = String(score);
    els.riskBar.value = score;
    els.scamCategory.textContent = call.scam_category || "Analyzing...";
    els.summary.textContent = call.summary || "Live call analysis in progress...";

    const flags = Array.isArray(call.red_flags) ? call.red_flags : [];
    els.redFlags.innerHTML = flags.length
      ? flags.map((f) => `<li>${escapeHtml(f)}</li>`).join("")
      : `<li style="opacity:0.65; background:transparent;">No red flags flagged yet</li>`;

    const intel = call.extracted_intel && typeof call.extracted_intel === "object" ? Object.entries(call.extracted_intel) : [];
    els.intelGrid.innerHTML = intel.length
      ? intel
          .map(
            ([k, v]) =>
              `<div class="intel-item"><span>${escapeHtml(k.replaceAll("_", " "))}</span><strong>${escapeHtml(v)}</strong></div>`
          )
          .join("")
      : `<div class="intel-item"><span>Status</span>Waiting for caller details</div>`;

    const tx = Array.isArray(call.transcript) ? call.transcript : [];
    els.transcript.innerHTML = tx.length
      ? tx
          .map((t) => {
            const role = t.speaker === "caller" ? "caller" : "ai";
            const who = role === "caller" ? "Incoming Caller" : `Scamurai (${String(call.mode || "screener").toUpperCase()})`;
            return `<div class="msg ${role}"><div class="msg-meta">${escapeHtml(who)}</div><div>${escapeHtml(t.text)}</div></div>`;
          })
          .join("")
      : `<div class="empty">Listening for speech...</div>`;

    const desiredSrc = `/api/recordings/${encodeURIComponent(call.call_id)}.wav`;
    if (els.audioPlayer && els.audioPlayer.dataset.callId !== call.call_id) {
      els.audioPlayer.dataset.callId = call.call_id;
      els.audioPlayer.src = desiredSrc;
    }
  }

  if (els.pinInput) {
    const savedPin = sessionStorage.getItem("scamurai_pin") || "";
    if (savedPin) els.pinInput.value = savedPin;
    els.pinInput.addEventListener("input", () => {
      sessionStorage.setItem("scamurai_pin", els.pinInput.value.trim());
      els.pinInput.classList.remove("error");
      if (els.pinStatus) els.pinStatus.textContent = "";
    });
  }

  async function setPersona(mode) {
    const prevMode = state.mode;
    const pin = (els.pinInput?.value || sessionStorage.getItem("scamurai_pin") || "").trim();
    if (els.pinStatus) els.pinStatus.textContent = "";
    els.pinInput?.classList.remove("error");

    if (els.btnScreener) els.btnScreener.disabled = true;
    if (els.btnHoneypot) els.btnHoneypot.disabled = true;
    try {
      const headers = { "Content-Type": "application/json" };
      if (pin) headers["X-Operator-Pin"] = pin;
      const res = await fetch("/api/config/persona", {
        method: "POST",
        headers,
        body: JSON.stringify({ mode }),
      });
      if (res.status === 401) {
        state.mode = prevMode;
        renderMode();
        els.pinInput?.classList.add("error");
        els.pinInput?.focus();
        if (els.pinStatus) els.pinStatus.textContent = "PIN required";
        return;
      }
      if (res.ok) {
        state.mode = mode;
        renderMode();
      }
    } finally {
      if (els.btnScreener) els.btnScreener.disabled = false;
      if (els.btnHoneypot) els.btnHoneypot.disabled = false;
    }
  }

  async function seedDemoCall() {
    if (!els.btnSeed) return;
    els.btnSeed.disabled = true;
    try {
      const res = await fetch("/api/demo/seed", { method: "POST" });
      if (res.ok) {
        const created = await res.json();
        state.selectedId = created.call_id;
        await refresh();
      }
    } finally {
      els.btnSeed.disabled = false;
    }
  }

  async function refresh() {
    const res = await fetch("/api/calls");
    if (!res.ok) return;
    const data = await res.json();
    state.mode = data.mode || state.mode;
    state.calls = data.calls || [];
    if (typeof data.firestore_connected === "boolean") state.firestoreConnected = data.firestore_connected;
    if (typeof data.allow_demo_seed === "boolean") state.allowDemoSeed = data.allow_demo_seed;
    if (typeof data.pin_required === "boolean") state.pinRequired = data.pin_required;
    renderMode();
    renderCallList();
    renderDetail();
  }

  els.btnScreener?.addEventListener("click", () => setPersona("screener"));
  els.btnHoneypot?.addEventListener("click", () => setPersona("honeypot"));
  els.btnSeed?.addEventListener("click", seedDemoCall);

  refresh();

  try {
    const es = new EventSource("/api/stream");
    es.onmessage = (evt) => {
      const data = JSON.parse(evt.data);
      state.mode = data.mode || state.mode;
      state.calls = data.calls || [];
      state.firestoreConnected = Boolean(data.firestore_connected);
      if (typeof data.allow_demo_seed === "boolean") state.allowDemoSeed = data.allow_demo_seed;
      if (typeof data.pin_required === "boolean") state.pinRequired = data.pin_required;
      renderMode();
      renderCallList();
      renderDetail();
    };
  } catch {
    setInterval(refresh, 2500);
  }
})();
