/**
 * Content highlighter: marks suspicious nodes with a colored outline and
 * shows a floating warning card on hover.
 *
 * The card (not a native tooltip) explains the verdict: risk level, the
 * impersonated trusted name, and per-finding details naming the exact
 * characters and rules that fired.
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
        max-width: 380px;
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
        pointer-events: none;
      }
      #uhd-warning-card .uhd-card-head {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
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
      #uhd-warning-card .uhd-target { color: #93C5FD; font-weight: 600; }
      #uhd-warning-card .uhd-finding {
        border-left: 3px solid #F59E0B;
        background: rgba(245, 158, 11, 0.08);
        border-radius: 0 6px 6px 0;
        padding: 5px 9px;
        margin-top: 6px;
      }
      #uhd-warning-card .uhd-rule { font-weight: 600; }
      #uhd-warning-card .uhd-meta { color: #94A3B8; font-size: 12px; }
    `;
    document.documentElement.appendChild(style);
  }

  /**
   * Build the card's content lines from an analysis result.
   * Pure function (no DOM) so it is trivially testable.
   */
  function buildCardLines(result) {
    const lines = [{ kind: "risk", text: result.risk.toUpperCase() }];
    if (result.matched_trusted_name) {
      lines.push({
        kind: "target",
        text: `Impersonates: ${result.matched_trusted_name}`,
      });
    }
    for (const finding of result.findings || []) {
      const where = finding.positions && finding.positions.length
        ? ` (chars: ${finding.positions.join(", ")})`
        : "";
      lines.push({
        kind: "finding",
        rule: `${finding.rule}${where}`,
        text: finding.evidence || "",
      });
    }
    if (!result.findings || !result.findings.length) {
      lines.push({ kind: "finding", rule: "no_findings", text: "No detailed findings." });
    }
    return lines;
  }

  /** Lazily create the singleton card element. */
  function ensureCard() {
    let card = document.getElementById(CARD_ID);
    if (!card) {
      card = document.createElement("div");
      card.id = CARD_ID;
      document.documentElement.appendChild(card);
    }
    return card;
  }

  /** Populate and position the card next to the marked node. */
  function showCard(node, result) {
    const card = ensureCard();
    card.textContent = "";

    const head = document.createElement("div");
    head.className = "uhd-card-head";
    const badge = document.createElement("span");
    badge.className = `uhd-badge uhd-badge-${result.risk}`;
    badge.textContent = result.risk.toUpperCase();
    head.appendChild(badge);
    const title = document.createElement("span");
    title.textContent = "Homoglyph warning";
    head.appendChild(title);
    card.appendChild(head);

    for (const line of buildCardLines(result)) {
      if (line.kind === "risk") continue; // already in the header badge
      if (line.kind === "target") {
        const target = document.createElement("div");
        target.className = "uhd-target";
        target.textContent = line.text;
        card.appendChild(target);
        continue;
      }
      const item = document.createElement("div");
      item.className = "uhd-finding";
      const rule = document.createElement("span");
      rule.className = "uhd-rule";
      rule.textContent = line.rule;
      const body = document.createElement("div");
      body.className = "uhd-meta";
      body.textContent = line.text;
      item.appendChild(rule);
      item.appendChild(body);
      card.appendChild(item);
    }

    // Position below the node; flip above when there is not enough room.
    const rect = node.getBoundingClientRect();
    card.style.display = "block";
    const cardHeight = card.offsetHeight || 140;
    const below = rect.bottom + 8;
    const top = below + cardHeight > window.innerHeight
      ? Math.max(8, rect.top - cardHeight - 8)
      : below;
    card.style.top = `${top}px`;
    card.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - 400))}px`;
  }

  function hideCard() {
    const card = document.getElementById(CARD_ID);
    if (card) card.style.display = "none";
  }

  /** Attach hover listeners once (event delegation covers re-scans). */
  function attachListeners() {
    if (listenersAttached) return;
    listenersAttached = true;
    document.addEventListener("mouseover", (event) => {
      const node = event.target && event.target.closest
        ? event.target.closest(`[${MARK_ATTR}]`)
        : null;
      if (node && resultStore.has(node)) {
        showCard(node, resultStore.get(node));
      }
    });
    document.addEventListener("mouseout", (event) => {
      const node = event.target && event.target.closest
        ? event.target.closest(`[${MARK_ATTR}]`)
        : null;
      if (node && !node.contains(event.relatedTarget)) {
        hideCard();
      }
    });
    document.addEventListener("scroll", hideCard, true);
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
      resultStore.set(item.node, result);
    });

    chrome.storage.local.set({ [`uhd:summary`]: summary });
  }

  window.UhdHighlighter = { apply, clear, buildCardLines };
})();
