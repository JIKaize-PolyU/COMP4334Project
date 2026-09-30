/**
 * Options page: persist the local service URL, the minimum risk level,
 * and the site whitelist to chrome.storage.sync, then trigger a rescan of
 * the active tab.
 */
(function () {
  "use strict";

  const DEFAULT_WHITELIST = ["127.0.0.1:8000", "localhost:8000"];

  const serverUrlInput = document.getElementById("server-url");
  const minRiskSelect = document.getElementById("min-risk");
  const whitelistInput = document.getElementById("site-whitelist");
  const saveBtn = document.getElementById("save-btn");
  const savedNote = document.getElementById("saved-note");

  chrome.storage.sync.get(
    { serverUrl: "http://127.0.0.1:8000", minRisk: "medium", siteWhitelist: DEFAULT_WHITELIST },
    (data) => {
      serverUrlInput.value = data.serverUrl;
      minRiskSelect.value = data.minRisk;
      whitelistInput.value = data.siteWhitelist.join("\n");
    }
  );

  saveBtn.addEventListener("click", async () => {
    const serverUrl = serverUrlInput.value.trim() || "http://127.0.0.1:8000";
    const siteWhitelist = whitelistInput.value
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    await chrome.storage.sync.set({
      serverUrl,
      minRisk: minRiskSelect.value,
      siteWhitelist,
    });
    savedNote.style.display = "inline";
    setTimeout(() => (savedNote.style.display = "none"), 2000);

    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.id) {
      chrome.tabs.sendMessage(tab.id, { type: "uhd:rescan" }).catch(() => {});
    }
  });
})();
