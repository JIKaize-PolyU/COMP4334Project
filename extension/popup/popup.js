/**
 * Popup logic: service status indicator, last scan summary, enable toggle,
 * rescan trigger. Fails soft when the local service is offline.
 */
(function () {
  "use strict";

  const statusDot = document.getElementById("status-dot");
  const statusText = document.getElementById("status-text");
  const offlineNote = document.getElementById("offline-note");
  const flaggedCount = document.getElementById("flagged-count");
  const highestRisk = document.getElementById("highest-risk");
  const rescanBtn = document.getElementById("rescan-btn");
  const enabledToggle = document.getElementById("enabled-toggle");

  /** Refresh the online/offline indicator via the service worker. */
  async function refreshStatus() {
    let health = null;
    try {
      health = await chrome.runtime.sendMessage({ type: "uhd:health" });
    } catch (error) {
      health = null; // service worker itself unreachable
    }
    const online = Boolean(health && health.online);
    statusDot.className = "dot " + (online ? "online" : "offline");
    statusText.textContent = online ? "service online" : "service offline";
    offlineNote.style.display = online ? "none" : "block";
  }

  /** Show the last scan summary stored by the content script. */
  async function refreshSummary() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const key = `uhd:summary:${tab && tab.id}`;
    const data = await chrome.storage.local.get(key);
    const summary = data[key] || { scanned: 0, flagged: 0, highest: "low" };
    flaggedCount.textContent = summary.flagged;
    highestRisk.textContent = summary.highest;
    highestRisk.className = "badge badge-" + summary.highest;
  }

  chrome.storage.onChanged.addListener((_changes, area) => {
    if (area === "local") refreshSummary();
  });

  /** Ask the active tab to rescan. */
  async function rescan() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.id) {
      chrome.tabs.sendMessage(tab.id, { type: "uhd:rescan" }).catch(() => {});
    }
    setTimeout(refreshSummary, 800);
  }

  rescanBtn.addEventListener("click", rescan);

  // Add the current site to the whitelist and stop scanning it.
  const whitelistBtn = document.getElementById("whitelist-btn");
  whitelistBtn.addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.url) return;
    let host;
    try {
      host = new URL(tab.url).host; // includes the port
    } catch (_) {
      return;
    }
    if (!host) return;
    const data = await chrome.storage.sync.get({
      siteWhitelist: ["127.0.0.1:8000", "localhost:8000"],
    });
    if (!data.siteWhitelist.includes(host)) {
      data.siteWhitelist.push(host);
      await chrome.storage.sync.set({ siteWhitelist: data.siteWhitelist });
    }
    whitelistBtn.textContent = "Site excluded";
    setTimeout(() => (whitelistBtn.textContent = "Don’t scan this site"), 1600);
    rescan(); // collector now clears highlights and skips the site
  });

  chrome.storage.sync.get({ enabled: true }, (data) => {
    enabledToggle.checked = data.enabled;
  });
  enabledToggle.addEventListener("change", () => {
    chrome.storage.sync.set({ enabled: enabledToggle.checked }, rescan);
  });

  refreshStatus();
  refreshSummary();
})();
