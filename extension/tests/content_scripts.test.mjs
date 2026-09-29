/**
 * Headless smoke test for the content scripts (collector + highlighter).
 *
 * Runs with plain Node (no dependencies):
 *   node extension/tests/content_scripts.test.mjs
 *
 * A minimal DOM/chrome API stub lets the real script files execute inside a
 * vm sandbox. Scripts are loaded in manifest order (collector BEFORE
 * highlighter) to reproduce the real timing conditions of a page load.
 */
import assert from "node:assert";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const EXTENSION_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

// ---------------------------------------------------------------------------
// DOM stubs
// ---------------------------------------------------------------------------

/** Minimal element stub recording attribute writes. */
function makeElement({ href = null, text = "" } = {}) {
  return {
    href,
    textContent: text,
    dataset: {},
    attributes: {},
    setAttribute(name, value) {
      this.attributes[name] = value;
    },
    removeAttribute(name) {
      delete this.attributes[name];
    },
  };
}

/** Fake page containing one spoof link, one benign link, two usernames. */
function makeDocument() {
  const cyrillicA = "а";
  const anchors = [
    makeElement({ href: `https://p${cyrillicA}yp${cyrillicA}l.com/login`, text: `https://p${cyrillicA}yp${cyrillicA}l.com/login` }),
    makeElement({ href: "https://octobank.example/accounts", text: "https://octobank.example/accounts" }),
  ];
  const usernames = [
    makeElement({ text: "support_octobank" }),
    makeElement({ text: "张伟" }),
  ];
  const styleNode = makeElement({});
  return {
    anchors,
    usernames,
    querySelectorAll(selector) {
      if (selector === "a[href]") return anchors;
      if (selector.includes("username") || selector.includes("author")) return usernames;
      if (selector === "[data-uhd-risk]") {
        return [...anchors, ...usernames].filter((el) => el.attributes["data-uhd-risk"]);
      }
      return [];
    },
    getElementById() {
      return null;
    },
    createElement() {
      return makeElement({});
    },
    documentElement: { appendChild() {} },
  };
}

// ---------------------------------------------------------------------------
// chrome API stub
// ---------------------------------------------------------------------------

/** Emulates the service worker + a live detection service. */
function makeChrome({ offline = false } = {}) {
  const storageLocalWrites = [];
  return {
    storageLocalWrites,
    runtime: {
      async sendMessage(message) {
        if (message.type !== "uhd:analyze") return null;
        if (offline) return { offline: true, reason: "simulated" };
        // Emulate the real service: any text containing a Cyrillic "a" is HIGH.
        return {
          results: message.texts.map((text) => {
            const spoof = text.includes("а");
            return {
              text,
              normalized: text,
              skeleton: spoof ? text.replaceAll("а", "a") : text,
              scripts: spoof ? ["Cyrillic", "Latin"] : ["Latin"],
              risk: spoof ? "high" : "low",
              findings: spoof
                ? [{ layer: "skeleton_match", rule: "trusted_name_skeleton_match", positions: [1, 4], evidence: "skeleton equals paypal.com" }]
                : [],
              matched_trusted_name: spoof ? "paypal.com" : null,
            };
          }),
        };
      },
      onMessage: { addListener() {} },
    },
    storage: {
      sync: {
        async get(defaults) {
          return { ...defaults };
        },
      },
      local: {
        async set(payload) {
          storageLocalWrites.push(payload);
        },
        async get(key) {
          return {};
        },
      },
    },
  };
}

// ---------------------------------------------------------------------------
// Harness
// ---------------------------------------------------------------------------

/** Load collector + highlighter into one sandbox and let async tasks flush. */
async function loadPage({ offline = false } = {}) {
  const document = makeDocument();
  const chrome = makeChrome({ offline });
  const sandbox = {
    window: {},
    document,
    chrome,
    console,
    setTimeout,
    URL,
  };
  vm.createContext(sandbox);
  // Manifest order matters: collector first, highlighter second.
  for (const file of ["content/collector.js", "content/highlighter.js"]) {
    const source = fs.readFileSync(path.join(EXTENSION_ROOT, file), "utf8");
    vm.runInContext(source, sandbox, { filename: file });
  }
  // Flush pending promises/microtasks triggered by the initial scanPage().
  await new Promise((resolve) => setTimeout(resolve, 50));
  return { document, chrome, sandbox };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

async function testSpoofHighlighted() {
  const { document } = await loadPage();
  const [spoofAnchor, benignAnchor] = document.anchors;
  assert.equal(
    spoofAnchor.attributes["data-uhd-risk"],
    "high",
    "spoof link must be highlighted as high risk",
  );
  assert.ok(
    spoofAnchor.attributes["title"]?.includes("trusted_name_skeleton_match"),
    "tooltip must name the fired rule",
  );
  assert.equal(
    benignAnchor.attributes["data-uhd-risk"],
    undefined,
    "benign link must not be highlighted",
  );
  console.log("ok - spoof link highlighted, benign link clean");
}

async function testBenignUsernamesClean() {
  const { document } = await loadPage();
  for (const el of document.usernames) {
    assert.equal(
      el.attributes["data-uhd-risk"],
      undefined,
      `username "${el.textContent}" must not be highlighted`,
    );
  }
  console.log("ok - benign usernames (incl. multilingual) not flagged");
}

async function testOfflineFailsOpen() {
  const { document } = await loadPage({ offline: true });
  const marked = document.querySelectorAll("[data-uhd-risk]");
  assert.equal(marked.length, 0, "offline service must leave the page untouched");
  console.log("ok - offline service fails open (no highlights, no errors)");
}

const tests = [testSpoofHighlighted, testBenignUsernamesClean, testOfflineFailsOpen];
let failures = 0;
for (const test of tests) {
  try {
    await test();
  } catch (error) {
    failures += 1;
    console.error(`FAIL - ${test.name}: ${error.message}`);
  }
}
if (failures) {
  console.error(`${failures} test(s) failed`);
  process.exit(1);
}
console.log("All content-script smoke tests passed.");
