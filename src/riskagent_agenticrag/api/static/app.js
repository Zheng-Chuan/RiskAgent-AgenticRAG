"use strict";

(() => {
  const PASSKEY_STORAGE_KEY = "riskagent_visitor_passkey";

  const state = {
    passkey: sessionStorage.getItem(PASSKEY_STORAGE_KEY) || "",
    loading: false,
    loadingTimer: null,
    history: [], // [{role: "user"|"assistant", content: string}]
    lastResponse: null,
    activeSelection: null,
  };

  const els = {
    healthPill: document.getElementById("health-pill"),
    healthText: document.getElementById("health-text"),
    passkeyBtn: document.getElementById("passkey-btn"),
    passkeyBtnLabel: document.getElementById("passkey-btn-label"),
    passkeyBar: document.getElementById("passkey-bar"),
    passkeyForm: document.getElementById("passkey-form"),
    passkeyInput: document.getElementById("passkey-input"),
    passkeyClearBtn: document.getElementById("passkey-clear-btn"),
    passkeyCloseBtn: document.getElementById("passkey-close-btn"),
    maxRoundsSelect: document.getElementById("max-rounds-select"),
    chatModeToggle: document.getElementById("chat-mode-toggle"),
    modeIndicator: document.getElementById("mode-indicator"),
    resetSessionBtn: document.getElementById("reset-session-btn"),
    queryForm: document.getElementById("query-form"),
    questionInput: document.getElementById("question-input"),
    clearBtn: document.getElementById("clear-btn"),
    submitBtn: document.getElementById("submit-btn"),
    submitBtnText: document.getElementById("submit-btn-text"),
    loadingPanel: document.getElementById("loading-panel"),
    errorBanner: document.getElementById("error-banner"),
    errorTitle: document.getElementById("error-title"),
    errorMessage: document.getElementById("error-message"),
    errorUnlockBtn: document.getElementById("error-unlock-btn"),
    historyStrip: document.getElementById("history-strip"),
    historyCount: document.getElementById("history-count"),
    historyList: document.getElementById("history-list"),
    emptyState: document.getElementById("empty-state"),
    resultsWorkspace: document.getElementById("results-workspace"),
    responseStatusPill: document.getElementById("response-status-pill"),
    requestIdPill: document.getElementById("request-id-pill"),
    latencyPill: document.getElementById("latency-pill"),
    tokenPill: document.getElementById("token-pill"),
    gateRefusal: document.getElementById("gate-refusal"),
    gateEvidence: document.getElementById("gate-evidence"),
    gateNumeric: document.getElementById("gate-numeric"),
    failureCallout: document.getElementById("failure-callout"),
    failureCategory: document.getElementById("failure-category"),
    failureMessage: document.getElementById("failure-message"),
    answerBody: document.getElementById("answer-body"),
    claimsCountBadge: document.getElementById("claims-count-badge"),
    claimsList: document.getElementById("claims-list"),
    citationsCountBadge: document.getElementById("citations-count-badge"),
    citationsList: document.getElementById("citations-list"),
    evidenceCountBadge: document.getElementById("evidence-count-badge"),
    evidenceList: document.getElementById("evidence-list"),
    roundsCountBadge: document.getElementById("rounds-count-badge"),
    decisionsCountBadge: document.getElementById("decisions-count-badge"),
    roundsList: document.getElementById("rounds-list"),
    decisionLogList: document.getElementById("decision-log-list"),
  };

  function escapeHtml(raw) {
    return String(raw ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatInlineMarkdown(escapedLine) {
    let html = escapedLine;
    // Inline code
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    // Bold
    html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    // Highlight inline [source=... chunk_id=...] citation tags safely
    html = html.replace(
      /\[source=([^\]]*?)\s+chunk_id=([^\]]*?)\]/g,
      (_, src, cid) =>
        `<button type="button" class="inline-cite-btn" data-chunk-id="${cid}" title="${src}">[${cid}]</button>`
    );
    return html;
  }

  function renderSafeMarkdown(text) {
    const raw = String(text ?? "").trim();
    if (!raw) {
      return '<p class="muted-text">（无回答内容）</p>';
    }
    const escaped = escapeHtml(raw);
    const lines = escaped.split(/\r?\n/);
    const chunks = [];
    let listItems = [];

    const flushList = () => {
      if (listItems.length > 0) {
        chunks.push(`<ul>${listItems.join("")}</ul>`);
        listItems = [];
      }
    };

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) {
        flushList();
        continue;
      }
      if (/^###\s+/.test(trimmed)) {
        flushList();
        chunks.push(`<h4>${formatInlineMarkdown(trimmed.replace(/^###\s+/, ""))}</h4>`);
      } else if (/^##\s+/.test(trimmed)) {
        flushList();
        chunks.push(`<h3>${formatInlineMarkdown(trimmed.replace(/^##\s+/, ""))}</h3>`);
      } else if (/^#\s+/.test(trimmed)) {
        flushList();
        chunks.push(`<h2>${formatInlineMarkdown(trimmed.replace(/^#\s+/, ""))}</h2>`);
      } else if (/^[-*]\s+/.test(trimmed)) {
        listItems.push(`<li>${formatInlineMarkdown(trimmed.replace(/^[-*]\s+/, ""))}</li>`);
      } else {
        flushList();
        chunks.push(`<p>${formatInlineMarkdown(trimmed)}</p>`);
      }
    }
    flushList();
    return chunks.join("");
  }

  function updatePasskeyUI() {
    if (state.passkey) {
      els.passkeyBtn.classList.add("unlocked");
      els.passkeyBtnLabel.textContent = "Unlocked";
      els.passkeyInput.value = state.passkey;
    } else {
      els.passkeyBtn.classList.remove("unlocked");
      els.passkeyBtnLabel.textContent = "Passkey";
      els.passkeyInput.value = "";
    }
  }

  function showPasskeyBar(show, promptMessage) {
    if (show) {
      els.passkeyBar.classList.remove("hidden");
      if (promptMessage) {
        document.getElementById("passkey-bar-desc").textContent = promptMessage;
      }
      els.passkeyInput.focus();
    } else {
      els.passkeyBar.classList.add("hidden");
    }
  }

  async function checkHealth() {
    els.healthPill.className = "status-pill status-checking";
    els.healthText.textContent = "Checking...";
    try {
      const resp = await fetch("./healthz", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      if (data && data.status === "ok") {
        els.healthPill.className = "status-pill status-ok";
        els.healthText.textContent = "API Healthy";
      } else {
        els.healthPill.className = "status-pill status-down";
        els.healthText.textContent = "Degraded";
      }
    } catch {
      els.healthPill.className = "status-pill status-down";
      els.healthText.textContent = "Unreachable";
    }
  }

  function setLoading(isLoading) {
    state.loading = isLoading;
    els.submitBtn.disabled = isLoading;
    els.submitBtnText.textContent = isLoading ? "检索与校验中..." : "执行证据链检索";
    if (state.loadingTimer) {
      clearInterval(state.loadingTimer);
      state.loadingTimer = null;
    }
    const stepEls = Array.from(els.loadingPanel.querySelectorAll(".load-step"));
    if (isLoading) {
      els.loadingPanel.classList.remove("hidden");
      let activeIdx = 0;
      const paintSteps = () => {
        stepEls.forEach((el, idx) => {
          el.classList.toggle("done", idx < activeIdx);
          el.classList.toggle("active", idx === activeIdx);
        });
      };
      paintSteps();
      state.loadingTimer = setInterval(() => {
        if (activeIdx < stepEls.length - 1) {
          activeIdx += 1;
          paintSteps();
        }
      }, 2800);
    } else {
      els.loadingPanel.classList.add("hidden");
      stepEls.forEach((el) => el.classList.remove("active", "done"));
    }
  }

  function showError(title, message, showUnlock = false) {
    els.errorTitle.textContent = title;
    els.errorMessage.textContent = message;
    els.errorUnlockBtn.classList.toggle("hidden", !showUnlock);
    els.errorBanner.classList.remove("hidden");
  }

  function hideError() {
    els.errorBanner.classList.add("hidden");
  }

  function updateModeIndicator() {
    const isChat = els.chatModeToggle.checked;
    els.modeIndicator.textContent = isChat
      ? "Multi-Turn Chat Mode (./v1/chat)"
      : "Single-Turn Evidence Mode (./v1/ask)";
    els.resetSessionBtn.classList.toggle("hidden", !isChat && state.history.length === 0);
    renderHistoryStrip();
  }

  function renderHistoryStrip() {
    const hasHistory = state.history.length > 0;
    els.historyStrip.classList.toggle("hidden", !hasHistory);
    if (!hasHistory) {
      els.historyList.innerHTML = "";
      return;
    }
    const turns = Math.ceil(state.history.length / 2);
    els.historyCount.textContent = `${turns} 轮对话`;
    els.historyList.innerHTML = state.history
      .map(
        (m) =>
          `<div class="history-item" title="${escapeHtml(m.content)}"><strong>${
            m.role === "user" ? "Q:" : "A:"
          }</strong> ${escapeHtml(m.content.slice(0, 90))}</div>`
      )
      .join("");
  }

  function applyGateBadge(el, outcome) {
    const val = String(outcome || "skipped").toLowerCase();
    el.classList.remove("gate-pass", "gate-fail", "gate-skipped");
    if (val === "pass") {
      el.classList.add("gate-pass");
      el.querySelector(".gate-state").textContent = "PASS";
    } else if (val === "fail") {
      el.classList.add("gate-fail");
      el.querySelector(".gate-state").textContent = "FAIL";
    } else {
      el.classList.add("gate-skipped");
      el.querySelector(".gate-state").textContent = "SKIPPED";
    }
  }

  function highlightEvidenceIds(evidenceIds, sourceTriggerEl) {
    document.querySelectorAll(".claim-item.active, .citation-item.active").forEach((el) => {
      el.classList.remove("active");
    });
    if (sourceTriggerEl) {
      sourceTriggerEl.classList.add("active");
    }
    const idSet = new Set((evidenceIds || []).map((id) => String(id)));
    const cards = Array.from(els.evidenceList.querySelectorAll(".evidence-card"));
    let firstMatch = null;
    cards.forEach((card) => {
      const evId = card.getAttribute("data-evidence-id");
      const matched = idSet.has(evId);
      card.classList.toggle("highlighted", matched);
      if (matched && !firstMatch) {
        firstMatch = card;
      }
    });
    if (firstMatch) {
      firstMatch.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function findEvidenceIdsByChunkId(chunkId) {
    if (!state.lastResponse) return [];
    const evSet = Array.isArray(state.lastResponse.evidence_set)
      ? state.lastResponse.evidence_set
      : [];
    return evSet
      .filter((ev) => String(ev.chunk_id || "") === String(chunkId || ""))
      .map((ev) => String(ev.evidence_id || ""));
  }

  function renderResponse(data) {
    state.lastResponse = data;
    els.emptyState.classList.add("hidden");
    els.resultsWorkspace.classList.remove("hidden");

    const debug = data.debug && typeof data.debug === "object" ? data.debug : {};

    // Status & Request ID
    const statusVal = String(data.status || "ok").toLowerCase();
    els.responseStatusPill.textContent = statusVal.toUpperCase();
    els.responseStatusPill.className = `meta-pill ${
      statusVal === "ok" ? "status-ok" : "status-failed"
    }`;
    els.requestIdPill.textContent = data.request_id ? `req:${data.request_id.slice(0, 12)}` : "";

    // Latency & Token pills
    const lat = debug.latency_ms;
    els.latencyPill.textContent =
      typeof lat === "number" ? `${Math.round(lat).toLocaleString()} ms` : "-- ms";

    const tu = debug.token_usage;
    if (tu && typeof tu === "object") {
      const promptT = Number(tu.prompt_tokens || 0);
      const compT = Number(tu.completion_tokens || 0);
      els.tokenPill.textContent = `${(promptT + compT).toLocaleString()} tokens (${promptT}↑ / ${compT}↓)`;
    } else {
      els.tokenPill.textContent = "-- tokens";
    }

    // Three Gate Badges
    const gates = debug.gates && typeof debug.gates === "object" ? debug.gates : {};
    applyGateBadge(els.gateRefusal, gates.refusal || (statusVal === "ok" ? "pass" : "fail"));
    applyGateBadge(els.gateEvidence, gates.evidence || (statusVal === "ok" ? "pass" : "skipped"));
    applyGateBadge(els.gateNumeric, gates.numeric || (statusVal === "ok" ? "pass" : "skipped"));

    // Failure reason
    if (data.failure_reason && typeof data.failure_reason === "object") {
      els.failureCallout.classList.remove("hidden");
      els.failureCategory.textContent = `Gate Intercept: ${
        data.failure_reason.category || "validation_failed"
      }`;
      els.failureMessage.textContent = data.failure_reason.message || "";
    } else {
      els.failureCallout.classList.add("hidden");
    }

    // Safe Markdown Answer
    els.answerBody.innerHTML = renderSafeMarkdown(data.answer || "");
    els.answerBody.querySelectorAll(".inline-cite-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cid = btn.getAttribute("data-chunk-id");
        const matchedEvIds = findEvidenceIdsByChunkId(cid);
        highlightEvidenceIds(matchedEvIds, null);
      });
    });

    // Claims
    const claims = Array.isArray(data.claims) ? data.claims : [];
    els.claimsCountBadge.textContent = `${claims.length} claims`;
    if (claims.length === 0) {
      els.claimsList.innerHTML = '<div class="muted-text">暂无结构化 Claim 记录。</div>';
    } else {
      els.claimsList.innerHTML = claims
        .map((cl, idx) => {
          const cid = escapeHtml(cl.claim_id || `cl_${idx}`);
          const evIds = Array.isArray(cl.evidence_ids) ? cl.evidence_ids : [];
          const evBadges = evIds
            .map((eid) => `<span class="ev-mini-tag">${escapeHtml(eid)}</span>`)
            .join("");
          return `
            <button type="button" class="claim-item" data-ev-ids="${escapeHtml(evIds.join(","))}">
              <div class="claim-top">
                <span class="id-tag">${cid}</span>
                <div class="ev-link-tags">${evBadges || '<span class="ev-mini-tag">unlinked</span>'}</div>
              </div>
              <p class="claim-text">${escapeHtml(cl.statement || cl.claim || "")}</p>
            </button>
          `;
        })
        .join("");
      els.claimsList.querySelectorAll(".claim-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          const ids = (btn.getAttribute("data-ev-ids") || "")
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean);
          highlightEvidenceIds(ids, btn);
        });
      });
    }

    // Citations
    const citations = Array.isArray(data.citations) ? data.citations : [];
    els.citationsCountBadge.textContent = `${citations.length} citations`;
    if (citations.length === 0) {
      els.citationsList.innerHTML = '<div class="muted-text">无引用条目。</div>';
    } else {
      els.citationsList.innerHTML = citations
        .map((c, idx) => {
          const chunkId = String(c.chunk_id || "");
          const locParts = [];
          if (c.section_path) locParts.push(String(c.section_path));
          if (Number(c.page) > 0) locParts.push(`p.${c.page}`);
          if (Number(c.start_line) > 0) {
            locParts.push(`L${c.start_line}${Number(c.end_line) >= Number(c.start_line) ? "-" + c.end_line : ""}`);
          }
          return `
            <button type="button" class="citation-item" data-chunk-id="${escapeHtml(chunkId)}">
              <div class="claim-top">
                <span class="id-tag">cite_${idx}</span>
                <span class="ev-mini-tag">${escapeHtml(chunkId || "no-chunk-id")}</span>
              </div>
              <p class="claim-text"><strong>${escapeHtml(c.source || "Unknown Source")}</strong>${
            locParts.length ? ` · <span class="muted-text">${escapeHtml(locParts.join(" · "))}</span>` : ""
          }</p>
            </button>
          `;
        })
        .join("");
      els.citationsList.querySelectorAll(".citation-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          const cid = btn.getAttribute("data-chunk-id");
          const evIds = findEvidenceIdsByChunkId(cid);
          highlightEvidenceIds(evIds, btn);
        });
      });
    }

    // Evidence Set
    const evidenceSet = Array.isArray(data.evidence_set) ? data.evidence_set : [];
    els.evidenceCountBadge.textContent = `${evidenceSet.length} chunks`;
    if (evidenceSet.length === 0) {
      els.evidenceList.innerHTML = '<div class="muted-text">无检索证据片段。</div>';
    } else {
      els.evidenceList.innerHTML = evidenceSet
        .map((ev, idx) => {
          const evId = escapeHtml(ev.evidence_id || `ev_${idx}`);
          const src = escapeHtml(ev.source || "Unknown source");
          const section = ev.section_path ? `<span class="meta-chip">${escapeHtml(ev.section_path)}</span>` : "";
          const pageChip = Number(ev.page) > 0 ? `<span class="meta-chip">page ${Number(ev.page)}</span>` : "";
          const lineChip =
            Number(ev.start_line) > 0
              ? `<span class="meta-chip">lines ${Number(ev.start_line)}-${Number(ev.end_line || ev.start_line)}</span>`
              : "";
          const chunkChip = ev.chunk_id ? `<span class="meta-chip">${escapeHtml(ev.chunk_id)}</span>` : "";
          const bodyText = escapeHtml(ev.text || ev.snippet || "");
          return `
            <article class="evidence-card" data-evidence-id="${evId}" data-chunk-id="${escapeHtml(ev.chunk_id || "")}">
              <div class="evidence-meta-top">
                <span class="evidence-source">${src}</span>
                <span class="id-tag">${evId}</span>
              </div>
              <div class="evidence-submeta">
                ${section}${pageChip}${lineChip}${chunkChip}
              </div>
              <pre class="evidence-snippet">${bodyText}</pre>
            </article>
          `;
        })
        .join("");
    }

    // Trace: debug.self_rag.rounds & decision_log
    const selfRag = debug.self_rag && typeof debug.self_rag === "object" ? debug.self_rag : {};
    const rounds = Array.isArray(selfRag.rounds) ? selfRag.rounds : [];
    els.roundsCountBadge.textContent = `${rounds.length} rounds`;
    if (rounds.length === 0) {
      els.roundsList.innerHTML = '<div class="muted-text">无 Self-RAG 轮次数据。</div>';
    } else {
      els.roundsList.innerHTML = rounds
        .map((r, idx) => {
          const grade = r.grade && typeof r.grade === "object" ? r.grade : r;
          const tier = String(grade.crag_tier || "unknown").toLowerCase();
          const tierCls =
            tier === "sufficient"
              ? "tier-sufficient"
              : tier === "irrelevant"
              ? "tier-irrelevant"
              : "tier-insufficient";
          const topIsrel =
            typeof grade.top_isrel === "number" ? grade.top_isrel.toFixed(3) : String(grade.top_isrel ?? "--");
          const suffText = grade.sufficient === true ? "sufficient=true" : "sufficient=false";
          return `
            <div class="round-row">
              <div class="round-head">
                <div>
                  <span class="id-tag">Round ${escapeHtml(r.round ?? idx + 1)}</span>
                  <span class="meta-chip">${suffText}</span>
                  <span class="meta-chip">top_isrel=${escapeHtml(topIsrel)}</span>
                </div>
                <span class="tier-badge ${tierCls}">${escapeHtml(tier.toUpperCase())}</span>
              </div>
              <div><strong>Query:</strong> <span class="mono">${escapeHtml(r.query || "")}</span></div>
              <div class="muted-text"><strong>Reason:</strong> ${escapeHtml(grade.reason || "N/A")}</div>
            </div>
          `;
        })
        .join("");
    }

    const decisionLog = Array.isArray(data.decision_log) ? data.decision_log : [];
    els.decisionsCountBadge.textContent = `${decisionLog.length} steps`;
    if (decisionLog.length === 0) {
      els.decisionLogList.innerHTML = '<div class="muted-text">无决策日志。</div>';
    } else {
      els.decisionLogList.innerHTML = decisionLog
        .map(
          (d, idx) => `
            <div class="decision-row">
              <div class="decision-head">
                <div>
                  <span class="id-tag">${escapeHtml(d.step_id || `step_${idx}`)}</span>
                  <span class="meta-chip">${escapeHtml(d.agent || "Agent")}</span>
                </div>
                <span class="meta-chip">chosen: ${escapeHtml(d.chosen ?? "")}</span>
              </div>
              <div class="muted-text">${escapeHtml(d.rationale || "")}</div>
            </div>
          `
        )
        .join("");
    }
  }

  async function submitQuestion(questionText) {
    const question = String(questionText || "").trim();
    if (!question || state.loading) return;

    hideError();
    setLoading(true);

    const maxRounds = Number(els.maxRoundsSelect.value || 2);
    const useChat = els.chatModeToggle.checked;
    const headers = { "Content-Type": "application/json" };
    if (state.passkey) {
      headers["X-API-Key"] = state.passkey;
    }

    const endpoint = useChat ? "./v1/chat" : "./v1/ask";
    const payload = useChat
      ? {
          messages: [...state.history, { role: "user", content: question }],
          max_rounds: maxRounds,
        }
      : {
          question,
          max_rounds: maxRounds,
        };

    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers,
        body: JSON.stringify(payload),
      });

      const body = await resp.json().catch(() => ({}));

      if (resp.status === 401) {
        showError(
          "未授权访问 (401 Unauthorized)",
          "当前服务端启用了 API Passkey 保护，请点击右上角 Passkey 或下方按钮输入密钥后重试。",
          true
        );
        showPasskeyBar(true, "服务端返回 401：请输入有效的 Visitor Passkey (X-API-Key)。");
        return;
      }

      if (!resp.ok) {
        const errMsg =
          (body && body.error && body.error.message) ||
          body.detail ||
          `HTTP ${resp.status}`;
        showError(`请求错误 (${resp.status})`, String(errMsg), false);
        return;
      }

      if (useChat) {
        state.history.push({ role: "user", content: question });
        state.history.push({ role: "assistant", content: String(body.answer || "") });
        els.resetSessionBtn.classList.remove("hidden");
        renderHistoryStrip();
      }

      renderResponse(body);
    } catch (err) {
      showError("网络请求异常", String(err && err.message ? err.message : err), false);
    } finally {
      setLoading(false);
    }
  }

  // Event Bindings
  els.healthPill.addEventListener("click", checkHealth);

  els.passkeyBtn.addEventListener("click", () => {
    const isHidden = els.passkeyBar.classList.contains("hidden");
    showPasskeyBar(isHidden);
  });

  els.passkeyCloseBtn.addEventListener("click", () => showPasskeyBar(false));

  els.passkeyClearBtn.addEventListener("click", () => {
    state.passkey = "";
    sessionStorage.removeItem(PASSKEY_STORAGE_KEY);
    updatePasskeyUI();
  });

  els.passkeyForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = String(els.passkeyInput.value || "").trim();
    state.passkey = val;
    if (val) {
      sessionStorage.setItem(PASSKEY_STORAGE_KEY, val);
    } else {
      sessionStorage.removeItem(PASSKEY_STORAGE_KEY);
    }
    updatePasskeyUI();
    showPasskeyBar(false);
    hideError();
  });

  els.errorUnlockBtn.addEventListener("click", () => showPasskeyBar(true));

  els.chatModeToggle.addEventListener("change", updateModeIndicator);

  els.resetSessionBtn.addEventListener("click", () => {
    state.history = [];
    updateModeIndicator();
  });

  els.clearBtn.addEventListener("click", () => {
    els.questionInput.value = "";
    els.questionInput.focus();
  });

  els.queryForm.addEventListener("submit", (e) => {
    e.preventDefault();
    submitQuestion(els.questionInput.value);
  });

  els.questionInput.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      submitQuestion(els.questionInput.value);
    }
  });

  document.querySelectorAll(".preset-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const q = chip.getAttribute("data-question") || "";
      els.questionInput.value = q;
      submitQuestion(q);
    });
  });

  // Init
  updatePasskeyUI();
  updateModeIndicator();
  checkHealth();
})();
