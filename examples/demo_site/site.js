/**
 * Demo-site interactivity.
 *
 * Attack links keep their real (homoglyph) hrefs so the extension can
 * detect them, but the spoof domains do not actually resolve. This script
 * intercepts clicks on annotated attack items and routes them to the local
 * per-case explanation pages instead.
 */
(function () {
  "use strict";

  document.addEventListener("click", (event) => {
    const link = event.target.closest
      ? event.target.closest("a[data-case]")
      : null;
    if (!link) return;
    event.preventDefault();
    window.location.href = "case-" + link.dataset.case + ".html";
  });
})();
