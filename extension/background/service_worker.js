/**
 * Background service worker: the only component that talks to the local
 * detection service. Content scripts send raw texts; the worker batches
 * them into one POST and returns the analysis results.
 *
 * Failure policy: network errors and timeouts resolve to
 * { offline: true } so pages are never broken when the service is down.
 */

const DEFAULT_SERVER_URL = "http://127.0.0.1:8000";
const ANALYZE_TIMEOUT_MS = 3000;
const MAX_TEXTS_PER_BATCH = 200;

async function getServerUrl() {
  const data = await chrome.storage.sync.get({
    serverUrl: DEFAULT_SERVER_URL,
  });
  return data.serverUrl.replace(/\/+$/, "");
}

/** POST texts to the analyze endpoint with a hard timeout. */
async function analyzeTexts(texts) {
  const serverUrl = await getServerUrl();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ANALYZE_TIMEOUT_MS);
  try {
    const response = await fetch(`${serverUrl}/api/v1/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texts: texts.slice(0, MAX_TEXTS_PER_BATCH) }),
      signal: controller.signal,
    });
    if (!response.ok) {
      return { offline: true, reason: `HTTP ${response.status}` };
    }
    return await response.json();
  } catch (error) {
    return { offline: true, reason: String(error) };
  } finally {
    clearTimeout(timer);
  }
}

/** Health check used by the popup status indicator. */
async function checkHealth() {
  const serverUrl = await getServerUrl();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ANALYZE_TIMEOUT_MS);
  try {
    const response = await fetch(`${serverUrl}/api/v1/health`, {
      signal: controller.signal,
    });
    if (!response.ok) return { online: false };
    return { online: true, ...(await response.json()) };
  } catch (error) {
    return { online: false, reason: String(error) };
  } finally {
    clearTimeout(timer);
  }
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || typeof message !== "object") return false;
  if (message.type === "uhd:analyze") {
    analyzeTexts(message.texts || []).then(sendResponse);
    return true; // async response
  }
  if (message.type === "uhd:health") {
    checkHealth().then(sendResponse);
    return true;
  }
  return false;
});
