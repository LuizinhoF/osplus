const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const { setTimeout: delay } = require("node:timers/promises");
const { createProfileClient } = require("../profile");
const { createSetupSharing, runRequest } = require("../setup_sharing");

const pid = "1234567890abcdef12345678";
const profile = { prometheusId: pid, displayName: "Player" };
const code = "OS-H5MV-2AYB";
const creator = "Jogadôr 🌙";
const data = "OSPlusPractice\t1\nlayout\tDefesa 🎯\tAhtenCity\t1\nbot\tKai\t2\t3\t\t0\t0\t0\nidle\n";

function sandbox(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "osplus-setup-test-"));
  const logs = [];
  t.after(() => {
    assert.equal(path.dirname(root), path.resolve(os.tmpdir()));
    fs.rmSync(root, { recursive: true, force: true });
  });
  return { ipcDir: root, tokenFile: path.join(root, "token"), log: (line) => logs.push(line), logs };
}

async function localServer(t, handler) {
  const server = http.createServer((req, res) => {
    let data = "";
    req.setEncoding("utf8");
    req.on("data", (chunk) => { data += chunk; });
    req.on("end", () => handler(req, res, data ? JSON.parse(data) : null));
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => { server.closeAllConnections(); server.close(); });
  return "ws://127.0.0.1:" + server.address().port;
}

function mailbox(t, options) {
  const dir = path.join(options.ipcDir, "PartyPractice");
  const ready = path.join(dir, "Share.ready");
  const request = path.join(dir, "Share.request");
  const response = path.join(dir, "Share.response");
  const bridge = createSetupSharing({ useStat: false, ...options });
  t.after(bridge.shutdown);
  const nonce = fs.readFileSync(ready, "utf8").trim();
  assert.match(nonce, /^[0-9a-f]{16}$/);
  function post(id, verb, payload) {
    fs.writeFileSync(request + ".pending", id + "\n" + verb + "\n" + payload);
    fs.renameSync(request + ".pending", request);
  }
  async function send(suffix, verb, payload) {
    const id = nonce + "-" + suffix;
    post(id, verb, payload);
    for (let i = 0; i < 200; i++) {
      await delay(10);
      if (!fs.existsSync(response)) continue;
      const text = fs.readFileSync(response, "utf8");
      if (text.startsWith(id + "\n")) return text.slice(id.length + 1);
    }
    assert.fail("missing reply to " + verb);
  }
  return { nonce, ready, request, response, post, send, ...bridge };
}

test("real file IPC: share only after pairing + PUT, public lookup, code-only copy, clean exit", async (t) => {
  const env = sandbox(t);
  const calls = [];
  const relayUrl = await localServer(t, (req, res, body) => {
    calls.push({ url: req.url, method: req.method, auth: req.headers.authorization, body });
    if (calls.length === 1) res.writeHead(401).end();
    else if (req.url === "/api/auth/pair") res.writeHead(201).end();
    else if (req.method === "PUT") res.writeHead(200).end();
    else if (req.method === "POST") res.writeHead(201).end(JSON.stringify({ code, creator }));
    else res.writeHead(200).end(JSON.stringify({ code, creator, data }));
  });
  const client = createProfileClient({ ...env, relayUrl });
  t.after(client.shutdown);
  const copied = [];
  const files = mailbox(t, { ...env, requestSetup: client.requestSetup, copy: (s) => !!copied.push(s) });
  assert.equal(await files.send("1", "share", data), "identity\n\n\n");
  assert.equal(calls.length, 0);
  await client.handleProfileUpsert(profile);
  const token = fs.readFileSync(env.tokenFile, "utf8");
  assert.equal(calls.length, 3);
  assert.equal(calls[1].body.token, token);
  assert.equal(await files.send("2", "share", data), ["ok", code, creator, ""].join("\n"));
  assert.deepEqual(calls[3], { method: "POST", url: "/api/setups/" + pid, auth: "Bearer " + token, body: { data } });
  assert.equal(await files.send("3", "get", code), ["ok", code, creator, data].join("\n"));
  assert.deepEqual(calls[4], { method: "GET", url: "/api/setups/" + code, auth: undefined, body: null });
  assert.equal(await files.send("4", "copy", code), ["ok", code, "", ""].join("\n"));
  assert.deepEqual(copied, [code]);
  assert.equal(calls.length, 5);
  assert.ok(!env.logs.join("|").includes(token));
  assert.ok(!env.logs.join("|").includes(data));
  assert.ok(!fs.existsSync(files.response + ".pending"));
  files.shutdown();
  assert.ok(!fs.existsSync(files.ready));
});

test("stale session, duplicate id and incomplete file do not write, including on restart", async (t) => {
  const env = sandbox(t);
  let count = 0;
  const requestSetup = async () => { count++; return { status: 503 }; };
  const first = mailbox(t, { ...env, requestSetup });
  first.shutdown();
  first.post(first.nonce + "-1", "share", data);
  const next = mailbox(t, { ...env, requestSetup });
  assert.notEqual(next.nonce, first.nonce);
  await delay(80);
  assert.equal(count, 0);
  next.post(first.nonce + "-2", "share", data);
  await delay(80);
  assert.equal(count, 0);
  assert.equal(await next.send("1", "share", data), "unavailable\n\n\n");
  next.post(next.nonce + "-1", "share", data);
  fs.writeFileSync(next.request + ".pending", next.nonce + "-2\nshare\n" + data);
  await delay(80);
  assert.equal(count, 1);
});

test("in-flight requests never queue another upload or overwrite a newer reply", async (t) => {
  const env = sandbox(t);
  let resolve;
  const requestSetup = () => new Promise((done) => { resolve = done; });
  const files = mailbox(t, { ...env, requestSetup });
  files.post(files.nonce + "-one", "get", code);
  for (let i = 0; !resolve && i < 200; i++) await delay(10);
  assert.ok(resolve);
  assert.equal(await files.send("two", "share", data), "busy\n\n\n");
  resolve({ status: 200, body: { code, creator, data } });
  await delay(50);
  assert.equal(fs.readFileSync(files.response, "utf8"), files.nonce + "-two\nbusy\n\n\n");
});

test("stat watcher fallback and clipboard unavailable leave a usable code", async (t) => {
  const files = mailbox(t, { ...sandbox(t), useStat: true, copy: () => false });
  assert.equal(await files.send("copy", "copy", code), "clipboard\n\n\n");
  assert.equal(await files.send("bad", "copy", "bad"), "invalid\n\n\n");
});

test("malformed commands, clipboard text, setup data and unexpected response fields are contained", async () => {
  let count = 0;
  const unexpected = () => count++;
  for (const [verb, raw] of [
    ["get", "../../x"], ["get", code + "\n"], ["copy", "OS-1111-2222"], ["copy", code + " & echo"],
    ["upload", code], ["share", "C:/file"], ["share", data + "\0"], ["share", data + "é".repeat(262144)],
  ]) {
    assert.deepEqual(await runRequest(verb, raw, unexpected, unexpected), ["invalid"]);
  }
  assert.equal(count, 0);
  for (const override of [
    { code: "OS-ABCD-2345" }, { code: [code] }, { creator: "test\nfake" }, { creator: "\u202eabc" },
    { creator: "a".repeat(65) }, { data: "\ud800" }, { data: data + "x".repeat(524288) },
  ]) {
    assert.deepEqual(await runRequest("get", code, () => ({ status: 200, body: { code, creator, data, ...override } })), ["unavailable"]);
  }
  const body = { code, creator: "🌙".repeat(64), data };
  assert.deepEqual(await runRequest("get", code, () => ({ status: 200, body })), ["ok", code, body.creator, data]);
});

test("unavailable relay, code not found, profile mismatch, quota, malformed input and timeout are distinct", async () => {
  for (const [verb, status, error, expected] of [
    ["share", 401, "", "identity"], ["share", 403, "", "identity"], ["share", 404, "profile_missing", "identity"],
    ["get", 404, "missing", "missing"], ["get", 404, "", "unavailable"], ["get", 429, "", "limit"],
    ["share", 507, "", "limit"], ["share", 400, "", "invalid"], ["share", 413, "", "invalid"],
    ["share", 301, "", "unavailable"], ["share", 503, "", "unavailable"],
  ]) {
    let n = 0;
    const send = () => { n++; return { status, body: { error } }; };
    assert.deepEqual(await runRequest(verb, verb === "get" ? code : data, send), [expected]);
    assert.equal(n, 1);
  }
  assert.deepEqual(await runRequest("share", data, () => { throw { code: "ETIMEDOUT" }; }), ["timeout"]);
  assert.deepEqual(await runRequest("share", data, () => { throw new Error("network"); }), ["offline"]);
});

test("a late profile response cannot reauthorize an older account", async (t) => {
  const env = sandbox(t);
  let notify;
  const waiting = new Promise((done) => { notify = done; });
  const relayUrl = await localServer(t, (req, res) => {
    if (req.url === "/api/profiles/" + pid) notify(res);
    else res.writeHead(403).end();
  });
  const client = createProfileClient({ ...env, relayUrl });
  t.after(client.shutdown);
  const old = client.handleProfileUpsert(profile);
  const first = await waiting;
  await client.handleProfileUpsert({ ...profile, prometheusId: "a".repeat(24) });
  first.writeHead(200).end();
  await old;
  assert.deepEqual(await client.requestSetup("share", data), { status: 401 });
});

test("credentials and setup data never go to non-loopback plaintext", async (t) => {
  const env = sandbox(t);
  const client = createProfileClient({ ...env, relayUrl: "ws://nonlocal.invalid" });
  t.after(client.shutdown);
  await client.handleProfileUpsert(profile);
  assert.match(env.logs.at(-1), /plaintext/);
  assert.deepEqual(await client.requestSetup("share", data), { status: 503 });
});
