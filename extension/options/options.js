/**
 * Options page: persist the local service URL and the minimum risk level
 * to chrome.storage.sync, then trigger a rescan of the active tab.
 */
(function () {
  "use strict";

  const serverUrlInput = document.getElementById("server-url");
  const minRiskSelect = document.getElementById("min-risk");
  const saveBtn = document.getElementById("save-btn");
  const savedNote = document.getElementById("saved-note");

  chrome.storage.sync.get(
    { serverUrl: "http://127.0.0.1:8000", minRisk: "medium" },
    (data) => {
      serverUrlInput.value = data.serverUrl;
      minRiskSelect.value = data.minRisk;
    }
  );

  saveBtn.addEventListener("click", async () => {
    const serverUrl = serverUrlInput.value.trim() || "http://127.0.0.1:8000";
    await chrome.storage.sync.set({ serverUrl, minRisk: minRiskSelect.value });
    savedNote.style.display = "inline";
    setTimeout(() => (savedNote.style.display = "none"), 2000);

    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab && tab.id) {
      chrome.tabs.sendMessage(tab.id, { type: "uhd:rescan" }).catch(() => {});
    }
  });
})();
