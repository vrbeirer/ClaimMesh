const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function worker({ betaOrigin, token, status = 200 } = {}) {
  const endpoint = betaOrigin ? `${betaOrigin}/beta/check` : "http://127.0.0.1:8000/check?stream=true";
  const sent = [];
  const id = "claimmesh-test";
  let connect;
  const context = vm.createContext({
    AbortController, AbortSignal, URL,
    chrome: { storage: { local: { get: async () => ({ betaSession: token && {
      accessToken: token, expiresAt: Date.now() + 60_000,
    } }) } }, runtime: {
      id,
      getURL: file => `chrome-extension://${id}/${file}`,
      onConnect: { addListener: listener => { connect = listener; } },
    } },
    fetch: async (url, options) => {
      assert.equal(url, endpoint);
      assert.equal(options.credentials, "omit");
      assert.equal(options.redirect, "error");
      assert.equal(options.headers.Authorization, betaOrigin ? `Bearer ${token}` : undefined);
      sent.push(JSON.parse(options.body));
      return { status, ok: status === 200, json: async () => status === 429
        ? { detail: "Your extension check limit is reached." } : { claims: [] } };
    },
  });
  const load = file => vm.runInContext(readFileSync(path.join(__dirname, "..", file), "utf8"), context);
  context.importScripts = (...files) => {
    files.forEach(load);
    if (betaOrigin) context.claimMeshBetaOrigin = betaOrigin;
  };
  load("service_worker.js");

  async function request(sender, fields = {}) {
    let receive;
    let answer;
    const port = {
      name: "claimmesh:check",
      sender: { id, ...sender },
      onDisconnect: { addListener() {} },
      onMessage: { addListener: listener => { receive = listener; } },
      postMessage: message => { answer = message; },
    };
    connect(port);
    delete port.sender;
    await receive({ type: "ping" });
    const check = { type: "check", source: "linkedin", text: " One public claim. ", ...fields };
    await receive(check);
    await receive(check);
    return answer;
  }
  return { request, sent };
}

test("a LinkedIn document can check a post after navigating within the site", async () => {
  const { request, sent } = worker();
  const result = await request({
    frameId: 0, origin: "https://www.linkedin.com", url: "https://www.linkedin.com/preload/",
  }, { url: "https://www.linkedin.com/feed/update/urn:li:share:123/?tracking=1" });
  assert.equal(result.claims.length, 0);
  assert.deepEqual(sent, [{
    text: "One public claim.",
    source: "linkedin",
    url: "https://www.linkedin.com/feed/update/urn:li:share:123/",
  }]);
});

test("the popup can check pasted text without attaching a post URL", async () => {
  const { request, sent } = worker();
  const result = await request({ url: "chrome-extension://claimmesh-test/popup.html" },
                               { source: "twitter", url: "https://x.com/a/status/123" });
  assert.equal(result.claims.length, 0);
  assert.deepEqual(sent, [{ text: "One public claim.", source: "twitter" }]);
});

test("foreign extensions, embedded frames and unmatched origins never call the backend", async () => {
  const { request, sent } = worker();
  const trusted = { frameId: 0, url: "https://www.linkedin.com/feed/" };
  for (const sender of [
    { ...trusted, id: "another-extension" },
    { ...trusted, frameId: 2 },
    { ...trusted, origin: "null" },
    { ...trusted, origin: "https://linkedin.com.evil.invalid" },
  ]) {
    assert.match((await request(sender)).error, /couldn’t connect/);
  }
  assert.match((await request(trusted, { source: "twitter" })).error, /Choose LinkedIn or X/);
  assert.match((await request(trusted, { text: "x".repeat(12001) })).error, /12,000/);
  assert.equal(sent.length, 0);
});

test("beta requires a signed-in account before fetching and displays the backend quota message", async () => {
  const betaOrigin = "https://claimmesh.example";
  const sender = { frameId: 0, url: "https://www.linkedin.com/feed/" };
  const unconfigured = worker({ betaOrigin });
  assert.match((await unconfigured.request(sender)).error, /Sign in/);
  assert.equal(unconfigured.sent.length, 0);

  const limited = worker({ betaOrigin, token: "account.access.token", status: 429 });
  assert.equal((await limited.request(sender)).error, "Your extension check limit is reached.");
  assert.equal(limited.sent.length, 1);
});
