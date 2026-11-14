/* Shared helpers for the admin pages: fetch wrapper, toast, and the
   simplified variant-table rendering used by the dashboard quick test.

   Presentation contract (mirrors the extension's hover card): show which
   pipeline stage caught the string, which characters triggered it, what
   ASCII they imitate, and a short explanation -- nothing else. */

/** Escape user-controlled text before inserting into HTML. */
function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

/** Show a transient toast message. */
function showToast(message, isError) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.toggle("error", Boolean(isError));
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 2600);
}

/** Thin fetch wrapper with JSON handling and error surfacing. */
async function apiFetch(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Local-Token": document.querySelector('meta[name="local-api-token"]').content,
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch (_) { /* keep default detail */ }
    throw new Error(detail);
  }
  return response.json();
}

/** Render a risk level as a colored badge. */
function riskBadge(risk) {
  const label = escapeHtml(risk);
  return `<span class="badge badge-${label}">${label}</span>`;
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
  if (rule.startsWith("user_rule_")) return "User rule " + rule.slice(10) + " (L4)";
  return rule;
}

/** Render the analyzed text with triggering characters highlighted. */
function renderMarkedText(result) {
  const marked = new Set();
  for (const row of result.variants || []) marked.add(row.position);
  let out = "";
  for (let i = 0; i < result.normalized.length; i++) {
    const ch = escapeHtml(result.normalized[i]);
    out += marked.has(i) ? `<mark>${ch}</mark>` : ch;
  }
  return out;
}

/** Render the variant table: one row per suspicious character. */
function renderVariantTable(result) {
  const rows = (result.variants || []).map((row) => `<tr>
    <td class="mono">${row.position}</td>
    <td class="mono variant-char">${escapeHtml(row.char)}</td>
    <td class="mono">${escapeHtml(row.code_point)}</td>
    <td>${escapeHtml(row.unicode_name)}</td>
    <td class="mono">${escapeHtml(row.imitates || "—")}</td>
    <td>${row.caught_by.map((r) => escapeHtml(ruleLabel(r))).join("<br>")}</td>
  </tr>`).join("");
  return `<table class="data-table variant-table">
    <thead><tr>
      <th>Pos</th><th>Char</th><th>Code point</th><th>Unicode name</th>
      <th>Imitates (ASCII)</th><th>Caught by</th>
    </tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

/** Rules that carry no character positions; shown as a note line. */
function renderOtherSignals(result) {
  const others = (result.findings || [])
    .filter((f) => !f.positions || f.positions.length === 0)
    .map((f) => escapeHtml(ruleLabel(f.rule)));
  if (!others.length) return "";
  return `<p class="muted">Other signals: ${others.join(" · ")}</p>`;
}

/** Render one analysis result block (dashboard quick test).

   Blocklist hits (L4) get a direct "whole string is malicious" treatment;
   homoglyph findings get the per-character variant table. */
function renderResult(result) {
  const blockHit = (result.findings || []).find((f) => f.layer === "regex_rule");

  if (blockHit) {
    return `<div class="result-block">
      <div class="result-head">
        ${riskBadge(result.risk)}
        <span class="mono result-text"><mark>${escapeHtml(result.normalized)}</mark></span>
        <span class="muted">known malicious address</span>
      </div>
      <p class="muted">Caught by ${escapeHtml(ruleLabel(blockHit.rule))}: ${escapeHtml(blockHit.evidence)}</p>
    </div>`;
  }

  const isClean = result.risk === "low" && !(result.variants || []).length;
  return `<div class="result-block">
    <div class="result-head">
      ${riskBadge(result.risk)}
      <span class="mono result-text">${renderMarkedText(result)}</span>
      ${result.matched_trusted_name
        ? `<span class="muted">impersonates <strong class="mono">${escapeHtml(result.matched_trusted_name)}</strong></span>`
        : ""}
    </div>
    ${isClean
      ? '<p class="muted">No suspicious characters detected.</p>'
      : renderVariantTable(result) + renderOtherSignals(result)}
  </div>`;
}
