/**
 * Content collector: extracts strings worth analyzing from the page DOM.
 *
 * Three candidate classes, matching the Proposal scope:
 *   - link targets:   href of every anchor
 *   - visible URLs:   anchor text that looks like a URL/domain
 *   - usernames:      elements carrying common username markers
 *
 * The collector sends texts to the background service worker (which talks
 * to the local detection service) and hands matching DOM nodes to the
 * highlighter. All detection logic lives in the Python core; this script
 * only collects and renders.
 */
(function () {
  "use strict";

  // Guard against double injection.
  if (window.__uhdCollectorLoaded) return;
  window.__uhdCollectorLoaded = true;

  const USERNAME_SELECTORS = [
    ".username",
    "[class*='user-name']",
    "[class*='user_name']",
    "[data-username]",
    "[itemprop='author']",
    "[class*='author']",
    "[class*='handle']",
  ].join(", ");

  const URL_LIKE = /^(https?:\/\/|www\.)|\b[\w-]+\.(com|net|org|io|edu|gov|hk|example|app|dev|me|tv|us)\b/i;

  /** Collect candidate nodes. Returns [{node, kind, text}]. */
  function collectCandidates() {
    const items = [];
    const seen = new Set();

    document.querySelectorAll("a[href]").forEach((anchor) => {
      const href = anchor.href;
      if (href && !seen.has(href)) {
        seen.add(href);
        items.push({ node: anchor, kind: "link-target", text: href });
      }
      const visible = anchor.textContent.trim();
      if (visible && URL_LIKE.test(visible) && !seen.has(visible)) {
        seen.add(visible);
        items.push({ node: anchor, kind: "visible-url", text: visible });
      }
    });

    document.querySelectorAll(USERNAME_SELECTORS).forEach((el) => {
      const text = (el.textContent || "").trim();
      if (text && text.length <= 64 && !seen.has(text)) {
        seen.add(text);
        items.push({ node: el, kind: "username", text });
      }
    });

    return items;
  }

  /** Run one scan pass and hand results to the highlighter. */
  async function scanPage() {
    // collector.js executes before highlighter.js (manifest order), so the
    // first await below is what lets the highlighter register itself; never
    // touch window.UhdHighlighter synchronously at the top of this function.
    const enabled = await window.UhdSettings.isEnabled();
    if (!window.UhdHighlighter) return;
    window.UhdHighlighter.clear();
    if (!enabled) return;

    const items = collectCandidates();
    if (!items.length) return;

    let results;
    try {
      results = await chrome.runtime.sendMessage({
        type: "uhd:analyze",
        texts: items.map((item) => item.text),
      });
    } catch (error) {
      // Service worker unreachable; popup shows offline state instead.
      console.warn("[uhd] analyze message failed:", error);
      return;
    }
    if (!results || results.offline || !Array.isArray(results.results)) {
      return;
    }

    const minRisk = await window.UhdSettings.getMinRisk();
    window.UhdHighlighter.apply(items, results.results, minRisk);
  }

  // Rescan on demand (popup button) or when options change.
  chrome.runtime.onMessage.addListener((message) => {
    if (message && message.type === "uhd:rescan") {
      scanPage();
    }
  });

  // Expose a tiny settings shim read by the highlighter; populated by
  // highlighter.js loading order (collector runs first).
  window.UhdSettings = window.UhdSettings || {
    async isEnabled() {
      const data = await chrome.storage.sync.get({ enabled: true });
      return data.enabled;
    },
    async getMinRisk() {
      const data = await chrome.storage.sync.get({ minRisk: "medium" });
      return data.minRisk;
    },
  };

  scanPage();
})();
