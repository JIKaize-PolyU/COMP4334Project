/* Shared helpers for the admin pages: fetch wrapper, toast, badge rendering. */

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
    headers: { "Content-Type": "application/json" },
    ...options,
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

/** Render findings of one analysis result as a list. */
function renderFindings(findings) {
  if (!findings.length) {
    return '<p class="muted">No findings.</p>';
  }
  return findings
    .map(
      (f) => `<div class="finding-item">
        <strong>${escapeHtml(f.rule)}</strong>
        <span class="muted">[${escapeHtml(f.layer)}]</span>
        ${f.positions.length ? `<span class="muted"> positions: ${f.positions.join(", ")}</span>` : ""}
        <div>${escapeHtml(f.evidence)}</div>
      </div>`
    )
    .join("");
}

/** Render one analysis result block (used by the dashboard quick test). */
function renderResult(result) {
  return `<div class="result-block">
    <div class="result-head">
      <span class="mono">${escapeHtml(result.text)}</span>
      ${riskBadge(result.risk)}
      ${result.matched_trusted_name
        ? `<span class="muted">impersonates <strong>${escapeHtml(result.matched_trusted_name)}</strong></span>`
        : ""}
    </div>
    <div class="muted">normalized: <span class="mono">${escapeHtml(result.normalized)}</span>
      ${result.skeleton ? ` &middot; skeleton: <span class="mono">${escapeHtml(result.skeleton)}</span>` : ""}
      ${result.scripts.length ? ` &middot; scripts: ${escapeHtml(result.scripts.join(", "))}` : ""}
    </div>
    ${renderFindings(result.findings)}
  </div>`;
}
