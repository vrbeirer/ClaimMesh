const assert = require("node:assert/strict");
const fs = require("node:fs");
const { createHash, webcrypto } = require("node:crypto");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../auth.js"), "utf8");
const callback = "https://claimmesh-test.chromiumapp.org/supabase";
const pause = () => new Promise(resolve => setImmediate(resolve));

function account(google, redirect = callback + "?code=example") {
  const elements = new Map();
  const calls = [];
  const saved = [];
  let launches = 0;
  function get(id) {
    if (!elements.has(id)) {
      elements.set(id, {
        hidden: true, value: "", type: "password", events: {},
        addEventListener(name, listener) { this.events[name] = listener; },
        toggleAttribute() {}, setAttribute() {}, removeAttribute() {}, focus() {},
      });
    }
    return elements.get(id);
  }
  const session = { user: { email: "tester@example.com" } };
  vm.runInNewContext(source, {
    URL, URLSearchParams, TextEncoder, AbortSignal, btoa,
    crypto: {
      getRandomValues: bytes => webcrypto.getRandomValues(bytes),
      subtle: { digest: async (_, bytes) => createHash("sha256").update(bytes).digest() },
    },
    document: { getElementById: get, querySelectorAll: () => [] },
    chrome: { identity: {
      getRedirectURL: () => callback,
      launchWebAuthFlow: async ({ url }) => {
        launches++;
        const params = new URL(url).searchParams;
        assert.equal(params.get("redirect_to"), callback);
        assert.equal(params.get("provider"), "google");
        assert.ok(params.get("code_challenge"));
        return redirect;
      },
    } },
    claimMeshBetaOrigin: "https://claimmesh.example",
    claimMeshAuthConfig: { origin: "https://auth.example" },
    claimMeshAuth: {
      readSession: async () => null,
      request: async (path, options) => {
        calls.push([path, options]);
        if (path === "settings") return { external: { google } };
        return session;
      },
      saveSession: async data => saved.push(data),
    },
    fetch: async () => ({ ok: true }),
  });
  return { get, calls, saved, launches: () => launches };
}

test("a disabled Google provider leaves email signup and code verification available", async () => {
  const { get, calls, saved, launches } = account(false);
  await pause();
  assert.equal(get("google-option").hidden, true);
  assert.equal(get("signed-out").hidden, false);
  get("switch-mode").events.click();
  get("name").value = "Test User";
  get("email").value = "tester@example.com";
  get("password").value = "test-password";
  get("credentials").events.submit({ preventDefault() {} });
  await pause();
  assert.equal(get("verify-email").hidden, false);
  assert.equal(calls[1][0], "signup");
  get("email-code").value = "123456";
  get("verification").events.submit({ preventDefault() {} });
  await pause();
  assert.equal(calls[2][0], "verify");
  assert.equal(get("signed-in").hidden, false);
  assert.equal(saved.length, 1);
  assert.equal(launches(), 0);
});

test("an enabled Google provider exchanges its callback code and opens the signed-in screen", async () => {
  const { get, calls } = account(true);
  await pause();
  assert.equal(get("google-option").hidden, false);
  get("google").events.click();
  await pause();
  await pause();
  assert.equal(calls[1][0], "token?grant_type=pkce");
  assert.equal(calls[1][1].body.auth_code, "example");
  assert.equal(get("signed-in").hidden, false);
});

test("Google callbacks from other origins cannot be exchanged", async () => {
  const { get, calls, saved } = account(true, "https://wrong.example/supabase?code=example");
  await pause();
  get("google").events.click();
  await pause();
  await pause();
  assert.equal(calls.length, 1);
  assert.equal(saved.length, 0);
  assert.match(get("auth-status").textContent, /unexpected address/);
});
