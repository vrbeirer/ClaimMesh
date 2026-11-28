const assert = require("node:assert/strict");
const fs = require("node:fs");
const { createHash, webcrypto } = require("node:crypto");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../auth.js"), "utf8");
const callback = "https://claimmesh-test.chromiumapp.org/supabase";
const pause = () => new Promise(resolve => setImmediate(resolve));

function account(google, redirect = callback + "?code=example", options = {}) {
  const elements = new Map();
  const calls = [];
  const saved = [];
  let launches = 0;
  function get(id) {
    if (!elements.has(id)) {
      elements.set(id, {
        hidden: true, value: "", type: "password", events: {},
        children: id === "code-slots" ? Array.from({ length: 10 }, () => ({ toggleAttribute() {} })) : [],
        style: { setProperty() {} }, classList: { add() {}, remove() {}, toggle() {} },
        addEventListener(name, listener) { this.events[name] = listener; },
        toggleAttribute() {}, setAttribute() {}, removeAttribute() {}, focus() {}, reportValidity() { return true; },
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
      accessToken: async () => null,
      lastEmail: async () => options.lastEmail ?? "",
      request: async (path, requestOptions) => {
        calls.push([path, requestOptions]);
        if (path === "settings") return { external: { google } };
        return (options.request ?? (() => session))(path);
      },
      saveSession: async data => saved.push(data),
    },
    fetch: options.fetch ?? (async () => ({ ok: true })),
  });
  return { get, calls, saved, launches: () => launches };
}

test("a disabled Google provider leaves email signup and code verification available", async () => {
  const { get, calls, saved, launches } = account(false, undefined, {
    request: path => {
      if (path === "token?grant_type=password") throw Object.assign(new Error(), { code: "invalid_credentials" });
      return { user: { email: "tester@example.com" } };
    },
  });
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
  assert.equal(calls[1][0], "token?grant_type=password");
  assert.equal(calls[2][0], "signup");
  assert.match(get("auth-status").textContent, /^If this address needs verification/);
  get("email-code").value = "123456";
  get("verification").events.submit({ preventDefault() {} });
  await pause();
  assert.equal(calls[3][0], "verify");
  assert.equal(get("signed-in").hidden, false);
  assert.equal(saved.length, 1);
  assert.equal(launches(), 0);
});

test("valid returning credentials on signup open the same account without sending mail", async () => {
  const { get, calls, saved } = account(true);
  await pause();
  get("switch-mode").events.click();
  get("name").value = "Unsubmitted Name";
  get("email").value = "tester@example.com";
  get("password").value = "existing-password";
  get("credentials").events.submit({ preventDefault() {} });
  await pause();
  assert.deepEqual(calls.map(([path]) => path), ["settings", "token?grant_type=password"]);
  assert.match(get("auth-status").textContent, /already has a ClaimMesh account/);
  assert.equal(saved.length, 1);
  assert.equal(get("signed-in").hidden, false);
});

test("signup with an unconfirmed password account offers verification without requesting another code", async () => {
  const { get, calls, saved } = account(true, undefined, {
    request: () => { throw Object.assign(new Error(), { code: "email_not_confirmed" }); },
  });
  await pause();
  get("switch-mode").events.click();
  get("name").value = "Test User";
  get("email").value = "tester@example.com";
  get("password").value = "existing-password";
  get("credentials").events.submit({ preventDefault() {} });
  await pause();
  assert.deepEqual(calls.map(([path]) => path), ["settings", "token?grant_type=password"]);
  assert.match(get("auth-status").textContent, /still needs email verification/);
  assert.equal(get("verify-email").hidden, false);
  assert.equal(saved.length, 0);
});

test("returning email user signs in with a password without an email request", async () => {
  const { get, calls, saved } = account(true, undefined, { lastEmail: "returning@example.com" });
  await pause();
  assert.equal(get("email").value, "returning@example.com");
  assert.equal(get("show-verification").hidden, true);
  get("password").value = "existing-password";
  get("credentials").events.submit({ preventDefault() {} });
  await pause();
  assert.deepEqual(calls.map(([path]) => path), ["settings", "token?grant_type=password"]);
  assert.equal(saved.length, 1);
});

test("password recovery requires an explicit send and a verified code before updating", async () => {
  let eligibilityRequests = 0;
  const { get, calls, saved } = account(true, undefined, {
    lastEmail: "returning@example.com",
    request: path => path === "verify" ? { access_token: "synthetic-recovery-token" } : {},
    fetch: async () => { eligibilityRequests++; throw new Error("ClaimMesh backend unavailable"); },
  });
  await pause();
  get("forgot-password").events.click();
  assert.deepEqual(calls.map(([path]) => path), ["settings"]);
  assert.equal(get("code-field").hidden, true);
  assert.equal(get("reset-password-field").hidden, true);
  get("resend").events.click();
  await pause();
  assert.equal(calls[1][0], "recover");
  assert.match(get("auth-status").textContent, /^If a reset code is available/);
  assert.equal(get("code-field").hidden, false);
  assert.equal(get("reset-password-field").hidden, false);
  let prevented = false;
  get("email-code").events.paste({
    clipboardData: { getData: () => "123-456" },
    preventDefault: () => { prevented = true; },
  });
  assert.equal(prevented, true);
  assert.equal(get("code-slots").children.slice(0, 6).map(slot => slot.textContent).join(""), "123456");
  get("reset-password").value = "new-test-password";
  get("verification").events.submit({ preventDefault() {} });
  await pause();
  assert.equal(calls[2][1].body.type, "recovery");
  assert.equal(calls[3][0], "user");
  assert.equal(calls[3][1].method, "PUT");
  assert.equal(calls[3][1].token, "synthetic-recovery-token");
  assert.equal(calls[4][0], "logout?scope=local");
  assert.equal(saved.length, 0);
  assert.equal(get("signed-out").hidden, false);
  assert.equal(eligibilityRequests, 0);
});

test("failed mail delivery and expired codes do not claim success or update a password", async () => {
  const { get, calls, saved } = account(true, undefined, {
    lastEmail: "returning@example.com",
    request: path => { throw Object.assign(new Error(), {
      code: path === "recover" ? "email_address_not_authorized" : "otp_expired",
    }); },
  });
  await pause();
  get("forgot-password").events.click();
  get("resend").events.click();
  await pause();
  assert.match(get("auth-status").textContent, /can’t send account email/);
  get("have-reset-code").events.click();
  get("verification").events.submit({ preventDefault() {} });
  await pause();
  assert.match(get("auth-status").textContent, /invalid or expired/);
  assert.deepEqual(calls.map(([path]) => path), ["settings", "recover", "verify"]);
  assert.equal(saved.length, 0);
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
