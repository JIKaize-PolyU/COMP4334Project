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

  // Leaf-level inline/block elements whose visible text may be a bare URL
  // or domain (e.g. a spoofed brand header), per the Proposal's
  // "visible URLs" scope. Anchors are already covered above.
  const TEXT_URL_SELECTORS = "span, p, li, td, h1, h2, h3, h4, h5, h6";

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

    document.querySelectorAll(TEXT_URL_SELECTORS).forEach((el) => {
      // Leaf elements only: a parent's text duplicates its children's.
      if (el.children.length > 0) return;
      if (el.closest("a")) return; // anchor text handled above
      const text = (el.textContent || "").trim();
      if (text && text.length <= 100 && URL_LIKE.test(text) && !seen.has(text)) {
        seen.add(text);
        items.push({ node: el, kind: "visible-url", text });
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

  /** Run one scan pass and hand results to the highlighter. Never throws:
      any failure is logged so the Errors page stays clean and pages are
      never broken by the extension. */
  async function scanPage() {
    try {
      // collector.js executes before highlighter.js (manifest order), so the
      // first await below is what lets the highlighter register itself; never
      // touch window.UhdHighlighter synchronously at the top of this function.
      const enabled = await window.UhdSettings.isEnabled();
      if (!window.UhdHighlighter) return;
      window.UhdHighlighter.clear();
      await chrome.runtime.sendMessage({
        type: "uhd:summary", summary: { scanned: 0, flagged: 0, highest: "low" },
      });
      if (!enabled) return;

      // Site whitelist: trusted origins (e.g. the admin backend itself)
      // are never scanned.
      const whitelist = await window.UhdSettings.getSiteWhitelist();
      const host = window.location.host; // includes the port
      const hostname = window.location.hostname;
      if (whitelist.includes(host) || whitelist.includes(hostname)) return;

      const items = collectCandidates();
      if (!items.length) return;

      const results = await chrome.runtime.sendMessage({
        type: "uhd:analyze",
        texts: items.map((item) => item.text),
      });
      if (!results || results.offline || !Array.isArray(results.results)) {
        return;
      }

      const minRisk = await window.UhdSettings.getMinRisk();
      window.UhdHighlighter.apply(items, results.results, minRisk);
    } catch (error) {
      // Service worker unreachable or page race; popup shows state instead.
      console.warn("[uhd] scan skipped:", error);
    }
  }

  // Rescan on demand (popup button) or when options change.
  chrome.runtime.onMessage.addListener((message) => {
    if (message && message.type === "uhd:rescan") {
      scanPage().catch(() => {});
    }
  });

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "sync" && ["enabled", "minRisk", "siteWhitelist", "serverUrl"].some((key) => key in changes)) {
      scanPage().catch(() => {});
    }
  });

  // Pages that swap DOM content dynamically (e.g. the demo phishing email
  // with its switchable variant) can request a rescan with a window event.
  window.addEventListener("uhd:rescan-request", () => {
    scanPage().catch(() => {});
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
    async getSiteWhitelist() {
      // Default: never scan the admin backend itself.
      const data = await chrome.storage.sync.get({
        siteWhitelist: ["127.0.0.1:8000", "localhost:8000"],
      });
      return data.siteWhitelist;
    },
  };

  scanPage().catch(() => {});
})();
