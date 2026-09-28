/**
 * Content highlighter: marks suspicious nodes and attaches explainable
 * tooltips naming the exact characters and the rules that fired.
 *
 * Highlight classes by risk level:
 *   high   -> solid red outline + light red fill
 *   medium -> amber outline
 *   low    -> dashed grey underline (rarely shown; below default threshold)
 */
(function () {
  "use strict";

  const STYLE_ID = "uhd-highlight-style";
  const MARK_ATTR = "data-uhd-risk";
  const RISK_ORDER = { low: 0, medium: 1, high: 2 };

  /** Inject the highlight stylesheet once. */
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
    `;
    document.documentElement.appendChild(style);
  }

  /** Build the tooltip text from an analysis result. */
  function buildTooltip(result) {
    const lines = [
      `Unicode Homoglyph Detector: risk ${result.risk.toUpperCase()}`,
    ];
    if (result.matched_trusted_name) {
      lines.push(`Impersonates: ${result.matched_trusted_name}`);
    }
    for (const finding of result.findings) {
      const where = finding.positions && finding.positions.length
        ? ` (chars: ${finding.positions.join(", ")})`
        : "";
      lines.push(`- ${finding.rule}${where}: ${finding.evidence}`);
    }
    return lines.join("\n");
  }

  /** Remove all previous highlights. */
  function clear() {
    document.querySelectorAll(`[${MARK_ATTR}]`).forEach((node) => {
      node.removeAttribute(MARK_ATTR);
      if (node.dataset.uhdTooltip) {
        node.removeAttribute("title");
        delete node.dataset.uhdTooltip;
      }
    });
  }

  /**
   * Apply highlights to collected items given per-text analysis results.
   * Only results at or above minRisk are marked; a scan summary is stored
   * for the popup to display.
   */
  function apply(items, results, minRisk) {
    ensureStyles();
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
      item.node.setAttribute("title", buildTooltip(result));
      item.node.dataset.uhdTooltip = "1";
    });

    chrome.storage.local.set({ [`uhd:summary`]: summary });
  }

  window.UhdHighlighter = { apply, clear };
})();
