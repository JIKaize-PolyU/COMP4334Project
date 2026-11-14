/**
 * Content highlighter: marks suspicious nodes with a colored outline and
 * shows a floating warning card on hover.
 *
 * The card follows the project's shared presentation contract (mirrored by
 * the admin dashboard): the analyzed text with triggering characters
 * highlighted, the impersonation target, and a compact variant table —
 * which character triggered, the ASCII it imitates, and which pipeline
 * stages caught it.
 *
 * Highlight classes by risk level:
 *   high   -> solid red outline + light red fill
 *   medium -> amber outline
 *   low    -> dashed grey underline (below the default display threshold)
 */
(function () {
  "use strict";

  const STYLE_ID = "uhd-highlight-style";
  const CARD_ID = "uhd-warning-card";
  const MARK_ATTR = "data-uhd-risk";
  const RISK_ORDER = { low: 0, medium: 1, high: 2 };

  /** Map from marked DOM node to its analysis result. */
  const resultStore = new WeakMap();
  let listenersAttached = false;

  // Delayed-hide state: the card must survive the pointer travelling the
  // few pixels between the marked text and the card (where the Ask LLM
  // button lives), so hiding is always scheduled, never immediate.
  const HIDE_DELAY_MS = 350;
  let hideTimer = null;
  let reviewPinned = false;
  const reviewResults = new WeakMap();

  function scheduleHide() {
    clearTimeout(hideTimer);
    if (reviewPinned) return;
    hideTimer = setTimeout(hideCard, HIDE_DELAY_MS);
  }

  function cancelHide() {
    clearTimeout(hideTimer);
    hideTimer = null;
  }

  /** Inject highlight and card styles once. */
  function ensureStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = `
      [data-uhd-risk="high"] {
        outline: 2px solid #EF4444 !important;
        background: rgba(239, 68, 68, 0.18) !important;
        border-radius: 3px;
        cursor: help;
      }
      [data-uhd-risk="medium"] {
        outline: 2px solid #F59E0B !important;
        background: rgba(245, 158, 11, 0.12) !important;
        border-radius: 3px;
        cursor: help;
      }
      [data-uhd-risk="low"] {
        border-bottom: 1px dashed #64748B !important;
        cursor: help;
      }
      #uhd-warning-card {
        position: fixed;
        z-index: 2147483647;
        max-width: 420px;
        background: #1E293B;
        color: #F1F5F9;
        border: 1px solid #3B82F6;
        border-radius: 10px;
        padding: 12px 14px;
        font-family: Arial, sans-serif;
        font-size: 13px;
        line-height: 1.45;
        box-shadow: 0 8px 30px rgba(2, 6, 23, 0.55);
        display: none;
        pointer-events: auto; /* the Ask LLM button must be clickable */
      }
      #uhd-warning-card .uhd-card-actions {
        margin-top: 10px;
        padding-top: 8px;
        border-top: 1px solid rgba(148, 163, 184, 0.2);
        display: flex;
        align-items: flex-start;
        gap: 8px;
        flex-direction: column;
      }
      #uhd-warning-card .uhd-close {
        position: absolute; top: 7px; right: 8px;
        background: transparent; border: 0; color: #CBD5E1;
        font-size: 20px; cursor: pointer;
      }
      #uhd-warning-card .uhd-ask-btn {
        background: transparent;
        border: 1px solid #3B82F6;
        color: #93C5FD;
        border-radius: 7px;
        padding: 5px 14px;
        font-size: 12px;
        font-family: Arial, sans-serif;
        cursor: pointer;
        transition: background .15s ease;
      }
      #uhd-warning-card .uhd-ask-btn:hover { background: rgba(59, 130, 246, 0.15); }
      #uhd-warning-card .uhd-badge-safe { color: #22C55E; border: 1px solid #22C55E; }
      #uhd-warning-card .uhd-verdict-expl { white-space: pre-line; margin-top: 4px; }
      #uhd-warning-card .uhd-card-head {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 6px;
        font-weight: 600;
      }
      #uhd-warning-card .uhd-badge {
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: .04em;
      }
      #uhd-warning-card .uhd-badge-high { color: #EF4444; border: 1px solid #EF4444; }
      #uhd-warning-card .uhd-badge-medium { color: #F59E0B; border: 1px solid #F59E0B; }
      #uhd-warning-card .uhd-text {
        font-family: "SF Mono", Menlo, Consolas, monospace;
        font-size: 14px;
        word-break: break-all;
        margin-bottom: 6px;
      }
      #uhd-warning-card .uhd-text mark {
        background: rgba(239, 68, 68, 0.25);
        color: #FCA5A5;
        border-radius: 3px;
        padding: 0 1px;
        font-weight: 700;
      }
      #uhd-warning-card .uhd-target { color: #93C5FD; font-weight: 600; margin-bottom: 6px; }
      #uhd-warning-card table {
        width: 100%;
        border-collapse: collapse;
        font-size: 12px;
      }
      #uhd-warning-card th {
        text-align: left;
        color: #94A3B8;
        font-weight: 500;
        padding: 3px 6px 3px 0;
        border-bottom: 1px solid rgba(148, 163, 184, 0.3);
      }
      #uhd-warning-card td {
        padding: 4px 6px 4px 0;
        border-bottom: 1px solid rgba(148, 163, 184, 0.15);
        vertical-align: top;
      }
      #uhd-warning-card .uhd-char {
        color: #FCA5A5;
        font-weight: 700;
        font-family: "SF Mono", Menlo, Consolas, monospace;
      }
      #uhd-warning-card .uhd-mono { font-family: "SF Mono", Menlo, Consolas, monospace; }
      #uhd-warning-card .uhd-meta { color: #94A3B8; }
    `;
    document.documentElement.appendChild(style);
  }

  /** Friendly labels for rule names (mirror of core.models.RULE_LABELS). */
  const RULE_LABELS = {
    punycode_domain: "Punycode decoding (L1)",
    normalization_altered: "Normalization change (L1)",
    invisible_character: "Invisible character (L1)",
    mixed_scripts: "Script mixing (L2)",
    confusable_characters: "Confusable mapping (L3)",
    trusted_name_skeleton_match: "Watchlist skeleton match (L3)",
    bert_malicious: "Classifier (L5)",
  };

  function ruleLabel(rule) {
    if (RULE_LABELS[rule]) return RULE_LABELS[rule];
    if (rule.indexOf("user_rule_") === 0) return "User rule " + rule.slice(10) + " (L4)";
    return rule;
  }

  /**
   * Build a pure view-model for the hover card (no DOM; unit-testable).
   *
   * Two presentations:
   * - Blocklist hit (L4): the whole string is a known-malicious address --
   *   show it fully highlighted with the rule that fired; per-layer
   *   character findings are irrelevant and suppressed.
   * - Otherwise: marked text + per-character variant table.
   *   { risk, blocklist, rule, evidence, target, segments, rows }
   */
  function buildCardModel(result) {
    const normalized = result.normalized || "";

    const blockFinding = (result.findings || []).find((f) => f.layer === "regex_rule");
    if (blockFinding) {
      return {
        risk: result.risk,
        blocklist: true,
        rule: ruleLabel(blockFinding.rule),
        evidence: blockFinding.evidence || "",
        target: null,
        segments: [{ text: normalized, marked: true }],
        rows: [],
      };
    }

    const markedPositions = new Set();
    for (const row of result.variants || []) markedPositions.add(row.position);

    const segments = [];
    let current = { text: "", marked: false };
    for (let i = 0; i < normalized.length; i++) {
      const marked = markedPositions.has(i);
      if (marked !== current.marked && current.text) {
        segments.push(current);
        current = { text: "", marked };
      }
      current.marked = marked;
      current.text += normalized[i];
    }
    if (current.text) segments.push(current);

    const rows = (result.variants || []).map((row) => ({
      position: row.position,
      char: row.char,
      codePoint: row.code_point,
      unicodeName: row.unicode_name,
      imitates: row.imitates || "",
      caughtBy: (row.caught_by || []).map(ruleLabel),
    }));

    return {
      risk: result.risk,
      blocklist: false,
      rule: null,
      evidence: "",
      target: result.matched_trusted_name || null,
      segments,
      rows,
    };
  }

  /** Lazily create the singleton card element. */
  function ensureCard() {
    let card = document.getElementById(CARD_ID);
    if (!card) {
      card = document.createElement("div");
      card.id = CARD_ID;
      // Leaving the card (and not returning to a marked node) closes it.
      card.addEventListener("mouseenter", cancelHide);
      card.addEventListener("mouseleave", (event) => {
        const backToNode = event.relatedTarget && event.relatedTarget.closest
          ? event.relatedTarget.closest(`[${MARK_ATTR}]`)
          : null;
        if (!backToNode) scheduleHide();
      });
      document.documentElement.appendChild(card);
    }
    return card;
  }

  /** Populate and position the card next to the marked node. */
  function showCard(node, result, kind) {
    const model = buildCardModel(result);
    const card = ensureCard();
    card.textContent = "";
    const closeButton = document.createElement("button");
    closeButton.className = "uhd-close";
    closeButton.textContent = "×";
    closeButton.setAttribute("aria-label", "Close warning card");
    closeButton.addEventListener("click", hideCard);
    card.appendChild(closeButton);

    const head = document.createElement("div");
    head.className = "uhd-card-head";
    const badge = document.createElement("span");
    badge.className = `uhd-badge uhd-badge-${model.risk}`;
    badge.textContent = model.risk.toUpperCase();
    head.appendChild(badge);
    const title = document.createElement("span");
    title.textContent = model.blocklist
      ? "Known malicious address"
      : "Homoglyph warning";
    head.appendChild(title);
    card.appendChild(head);

    // Analyzed text with triggering characters highlighted.
    const textLine = document.createElement("div");
    textLine.className = "uhd-text";
    for (const segment of model.segments) {
      if (segment.marked) {
        const mark = document.createElement("mark");
        mark.textContent = segment.text;
        textLine.appendChild(mark);
      } else {
        textLine.appendChild(document.createTextNode(segment.text));
      }
    }
    card.appendChild(textLine);

    if (model.target) {
      const target = document.createElement("div");
      target.className = "uhd-target";
      target.textContent = `Impersonates: ${model.target}`;
      card.appendChild(target);
    }

    // Blocklist hit: the whole string is the threat -- say so directly
    // instead of listing per-layer character findings.
    if (model.blocklist) {
      const note = document.createElement("div");
      note.className = "uhd-meta";
      note.textContent = `${model.rule}: ${model.evidence}`;
      card.appendChild(note);
    } else if (model.rows.length) {
      const table = document.createElement("table");
      const headRow = document.createElement("tr");
      for (const label of ["Char", "Code point", "Imitates", "Caught by"]) {
        const th = document.createElement("th");
        th.textContent = label;
        headRow.appendChild(th);
      }
      table.appendChild(headRow);
      for (const row of model.rows) {
        const tr = document.createElement("tr");
        const charCell = document.createElement("td");
        charCell.className = "uhd-char";
        charCell.textContent = row.char;
        const codeCell = document.createElement("td");
        codeCell.className = "uhd-mono";
        codeCell.textContent = row.codePoint;
        const imitatesCell = document.createElement("td");
        imitatesCell.className = "uhd-mono";
        imitatesCell.textContent = row.imitates || "—";
        const caughtCell = document.createElement("td");
        caughtCell.className = "uhd-meta";
        caughtCell.textContent = row.caughtBy.join("; ");
        tr.appendChild(charCell);
        tr.appendChild(codeCell);
        tr.appendChild(imitatesCell);
        tr.appendChild(caughtCell);
        table.appendChild(tr);
      }
      card.appendChild(table);
    }

    // Manual LLM review: only ever fires on an explicit click.
    const actions = document.createElement("div");
    actions.className = "uhd-card-actions";
    const askButton = document.createElement("button");
    askButton.className = "uhd-ask-btn";
    askButton.textContent = "Ask LLM";
    askButton.addEventListener("click", () => runLlmReview(actions, node, result, kind));
    actions.appendChild(askButton);
    if (reviewResults.has(result)) renderReviewVerdict(actions, reviewResults.get(result));
    card.appendChild(actions);

    // Position below the node; flip above when there is not enough room.
    const rect = node.getBoundingClientRect();
    card.style.display = "block";
    const cardHeight = card.offsetHeight || 160;
    const below = rect.bottom + 8;
    const top = below + cardHeight > window.innerHeight
      ? Math.max(8, rect.top - cardHeight - 8)
      : below;
    card.style.top = `${top}px`;
    card.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - 440))}px`;
  }

  function hideCard() {
    reviewPinned = false;
    cancelHide();
    const card = document.getElementById(CARD_ID);
    if (card) card.style.display = "none";
  }

  /** Short context snippet around the flagged node for the LLM prompt.

      Detector-UI annotations (variant chips, "details" links, callouts)
      are stripped first: they describe the attack and would bias the
      model towards "this is a demo, hence safe". */
  function contextSnippet(node) {
    const scope = node.closest
      ? node.closest("section, article, li, td, div, p")
      : null;
    if (!scope || !scope.cloneNode) return "";
    const clone = scope.cloneNode(true);
    clone
      .querySelectorAll(".variant-note, .chip, .chip-label, .detail-link, .callout")
      .forEach((el) => el.remove());
    return (clone.textContent || "").replace(/\s+/g, " ").trim().slice(0, 300);
  }

  /** Run the manual LLM review and render the verdict inside the card. */
  async function runLlmReview(container, node, result, kind) {
    cancelHide();
    reviewPinned = true;
    container.textContent = "";
    const loading = document.createElement("span");
    loading.className = "uhd-meta";
    loading.textContent = "Reviewing with LLM...";
    container.appendChild(loading);

    let verdict = null;
    try {
      verdict = await chrome.runtime.sendMessage({
        type: "uhd:llm-review",
        request: {
          text: result.text,
          page_url: window.location.href.slice(0, 200),
          page_title: (document.title || "").slice(0, 200),
          page_kind: kind || "",
          context_snippet: contextSnippet(node),
        },
      });
    } catch (error) {
      verdict = null;
    }

    reviewResults.set(result, verdict);
    renderReviewVerdict(container, verdict);
  }

  /** Render the response without losing it when the card is reopened. */
  function renderReviewVerdict(container, verdict) {
    container.textContent = "";
    if (!verdict || verdict.error) {
      const note = document.createElement("div");
      note.className = "uhd-meta";
      note.textContent = (verdict && verdict.error) || "LLM review unavailable right now.";
      container.appendChild(note);
      return;
    }
    const badge = document.createElement("span");
    badge.className = "uhd-badge " + (verdict.dangerous ? "uhd-badge-high" : "uhd-badge-safe");
    badge.textContent = verdict.dangerous ? "DANGEROUS" : "SAFE";
    const explanation = document.createElement("div");
    explanation.className = "uhd-meta uhd-verdict-expl";
    explanation.textContent = verdict.explanation;
    container.appendChild(badge);
    container.appendChild(explanation);
  }

  /** Attach hover listeners once (event delegation covers re-scans). */
  function attachListeners() {
    if (listenersAttached) return;
    listenersAttached = true;
    document.addEventListener("mouseover", (event) => {
      if (reviewPinned) return;
      const node = event.target && event.target.closest
        ? event.target.closest(`[${MARK_ATTR}]`)
        : null;
      const entry = node ? resultStore.get(node) : null;
      if (entry) {
        cancelHide();
        showCard(node, entry.result, entry.kind);
      }
    });
    document.addEventListener("mouseout", (event) => {
      const node = event.target && event.target.closest
        ? event.target.closest(`[${MARK_ATTR}]`)
        : null;
      // The card's own mouseenter cancels the timer, so scheduling here is
      // safe even when the pointer is travelling towards the card.
      if (node && !node.contains(event.relatedTarget)) {
        scheduleHide();
      }
    });
    document.addEventListener("scroll", hideCard, true);
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") hideCard();
    });
    document.addEventListener("click", (event) => {
      const card = document.getElementById(CARD_ID);
      // The review handler replaces its button before this event bubbles.
      // composedPath still records that the click originated in the card.
      if (reviewPinned && card && !event.composedPath().includes(card)) hideCard();
    });
  }

  /** Remove all previous highlights and the card. */
  function clear() {
    document.querySelectorAll(`[${MARK_ATTR}]`).forEach((node) => {
      node.removeAttribute(MARK_ATTR);
      resultStore.delete(node);
    });
    hideCard();
  }

  /**
   * Apply highlights to collected items given per-text analysis results.
   * Only results at or above minRisk are marked; a scan summary is stored
   * for the popup to display.
   */
  function apply(items, results, minRisk) {
    ensureStyles();
    attachListeners();
    clear();

    const threshold = RISK_ORDER[minRisk] ?? RISK_ORDER.medium;
    const summary = { scanned: items.length, flagged: 0, highest: "low" };

    items.forEach((item, index) => {
      const result = results[index];
      if (!result) return;
      const level = RISK_ORDER[result.risk] ?? 0;
      if (result.risk !== "low") {
        summary.flagged += 1;
        if (level > RISK_ORDER[summary.highest]) summary.highest = result.risk;
      }
      if (level < threshold || result.risk === "low") return;

      item.node.setAttribute(MARK_ATTR, result.risk);
      resultStore.set(item.node, { result, kind: item.kind });
    });

    chrome.runtime.sendMessage({ type: "uhd:summary", summary }).catch(() => {});
  }

  window.UhdHighlighter = { apply, clear, buildCardModel };
})();
