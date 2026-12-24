const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const Database = require("better-sqlite3");
const { createApi } = require("../api");
const { applySchema } = require("../api/profile/schema");
const { createStore, clientIp } = require("../api/setups");
const { isSetup, MAX_BYTES } = require("../api/setups/format");

const PID = "a".repeat(24);
const OTHER = "b".repeat(24);
const TOKEN = "test_token_for_first_owner";
const SECOND_TOKEN = "test_token_for_second_owner";
const BOT = "bot\tCD_X\t2\t0\t\t-9.5\t1\t2\t3\n";
const V1 = "OSPlusPractice\t1\nlayout\tStandoff\tGTD_Test\t1\n" + BOT + "idle\n";
const V2 = "OSPlusPractice\t2\nlayout\tRéaction 🏒\tGTD_Test\t1\n" + BOT
  + "loadout\t2\ntraining\tTD_A\ntraining\tTD_B\nbehavior\t3\t20\nrule\t0\t1\t2\t3\t900\t0\t0\n";
const V3 = "OSPlusPractice\t3\nlayout\tDouble strike\tGTD_Test\t1\ncore\t3000\t-1\t0\t10\t0\n" + BOT
  + "loadout\t-\nbehavior\t-\t-\nrule\t3\t2\t4\t0\t0\t25\t7\n"
  + "move\t0\t0\t-1e-8\nwalk\t10\t3\t1\narrive\t1\t2\t3\nwait\t0.25\n"
  + "action\t1\tself\naction\t4\tpoint\t10\t11\t12\naction\t2\tcore\n";

test("validates full v1–3 layouts and enforces record counts, limits and cross-field constraints", () => {
  for (const data of [V1, V2, V3, V3.trimEnd(), V3.replaceAll("\n", "\r\n")]) {
    assert.equal(isSetup(data), true);
  }
  for (const data of [
    undefined, "", V1 + "\n", V1 + "trailing", V1.replace("Practice\t1", "Practice\t4"),
    V1.replace("CD_X", "CD_../X"), V1.replace("GTD_Test", "unknown"), V1.replace("idle", "move"),
    V1.replace("Standoff", "😀".repeat(49)), V1.replace("Standoff", "x\u202ey"),
    V1.replace("Standoff", "\ud800"), V1.replace("Standoff", "a\rb"),
    V1.replace("-9.5", "NaN"), V1.replace("-9.5", "1e888"), V1.replace("-9.5", "361"),
    V1.replace("idle", "rule\t0\t0\t0\t0\t0\t0\t1\nwalk\t0\t0\t0"),
    V2.replace("TD_B", "TD_A"), V2.replace("TD_A", "CD_A"), V2.replace("3\t20", "0\t20"),
    V2.replace("3\t20", "4\t20"), V2.replace(/rule.+/, "idle"),
    V3.replace("-1\t0", "-\t0"), V3.replace("-1\t0", "9\t0"), V3.replace("3000", "3001"),
    V3.replace("25\t7", "24\t7"), V3.replace("25\t7", "25\t1025"), V3.replace("0.25", "61"),
    V3.replace("1e-8", "20001"), V3.replace("self", "other"), V3.replace("4\tpoint", "5\tpoint"),
    V3.replace("2\tcore", "2\tcore\t1"), V3.slice(0, -6),
  ]) assert.equal(isSetup(data), false, String(data));
});

async function fixture(t) {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), "osplus-setups-"));
  const logs = [];
  const open = () => createApi({ dataDir, log: line => logs.push(line) });
  let api = open();
  const server = http.createServer((req, res) => api.handleHttp(req, res));
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  t.after(async () => {
    await new Promise(resolve => server.close(resolve));
    api.close();
    fs.rmSync(dataDir, { recursive: true });
  });
  async function request(method, route, body, token) {
    const headers = { "Content-Type": "application/json" };
    if (token) headers.Authorization = "Bearer " + token;
    const response = await fetch(`http://127.0.0.1:${server.address().port}/api/${route}`, {
      method, headers, body: Buffer.isBuffer(body) ? body : JSON.stringify(body),
    });
    if (route.startsWith("setups/")) assert.equal(response.headers.get("cache-control"), "no-store");
    return [response.status, await response.json()];
  }
  return {
    request, logs,
    restart() { api.close(); api = open(); },
    pair: (pid, token) => request("POST", "auth/pair", { prometheusId: pid, token }),
    profile: (pid, token, displayName) => request("PUT", "profiles/" + pid, { displayName }, token),
    post: (owner, token, data) => request("POST", "setups/" + owner, { data }, token),
    get: code => request("GET", "setups/" + code),
  };
}

test("uses paired owner, stores immutable bytes and attribution, supports anonymous GET after restart", async t => {
  const { pair, profile, post, get, restart, request, logs } = await fixture(t);
  assert.equal((await pair(PID, TOKEN))[0], 201);
  assert.equal((await pair(OTHER, SECOND_TOKEN))[0], 201);
  assert.equal((await post(PID, null, V3))[0], 401);
  assert.equal((await post(OTHER, TOKEN, V3))[0], 401);
  assert.deepEqual(await post(PID, TOKEN, V3), [404, { error: "profile_missing" }]);
  assert.equal((await profile(PID, TOKEN, "Mika / 🏒"))[0], 200);
  assert.equal((await profile(OTHER, SECOND_TOKEN, "K\tAI"))[0], 200);
  const uploads = await Promise.all([post(PID, TOKEN, V3), post(PID, TOKEN, V3)]);
  assert.deepEqual(uploads.map(x => x[0]).sort(), [200, 201]);
  const saved = uploads[0][1];
  assert.match(saved.code, /^OS-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$/);
  assert.deepEqual(saved, { code: saved.code, creator: "Mika / 🏒" });
  assert.deepEqual(uploads[1][1], saved);
  assert.equal((await profile(PID, TOKEN, "Another name"))[0], 200);
  assert.deepEqual(await post(PID, TOKEN, V3), [200, saved]);
  const [, edited] = await post(PID, TOKEN, V3.trimEnd());
  assert.notEqual(edited.code, saved.code);
  assert.equal(edited.creator, "Another name");
  const [, other] = await post(OTHER, SECOND_TOKEN, V3);
  assert.notEqual(other.code, saved.code);
  assert.equal(other.creator, "Player");
  const steamId = "78901234567890123";
  await request("PUT", "profiles/" + OTHER, { displayName: steamId, steamId }, SECOND_TOKEN);
  assert.equal((await post(OTHER, SECOND_TOKEN, V2))[1].creator, "Player");
  restart();
  assert.deepEqual(await get(saved.code), [200, { ...saved, data: V3 }]);
  assert.deepEqual(await get(edited.code), [200, { ...edited, data: V3.trimEnd() }]);
  assert.equal((await request("DELETE", "setups/" + saved.code))[0], 405);
  assert.equal((await request("GET", "profiles/" + PID))[0], 401);
  assert.equal((await request("GET", "profiles/" + PID, undefined, SECOND_TOKEN))[0], 403);
  assert.equal(logs.some(line => line.includes(saved.code) || line.includes("Double strike")), false);
});

test("rejects malformed and oversized bodies, unknown IDs, forged attribution and arbitrary uploads", async t => {
  const { request, get, post } = await fixture(t);
  assert.deepEqual(await get("OS-ABCD-2345"), [404, { error: "missing" }]);
  assert.equal((await get("OS-I000-1234"))[0], 400);
  assert.equal((await post("wrong", TOKEN, V1))[0], 400);
  const broken = Buffer.from(JSON.stringify({ data: V1 }));
  broken[broken.indexOf("Standoff")] = 0xff;
  for (const body of [null, { data: "hello" }, { data: V1, creator: "Forged" }, Buffer.from("{"), broken]) {
    assert.equal((await request("POST", "setups/" + PID, body, TOKEN))[0], 400);
  }
  for (const size of [MAX_BYTES + 1, 3 * MAX_BYTES]) {
    assert.equal((await post(PID, TOKEN, "x".repeat(size)))[0], 413);
  }
  assert.equal((await request("POST", "auth/pair", { token: "x".repeat(8192) }))[0], 413);
});

test("large six-bot sequences round-trip beyond the profile cap, and rate limits are scoped", async t => {
  const { pair, profile, post, get } = await fixture(t);
  await pair(PID, TOKEN);
  await profile(PID, TOKEN, "Player");
  const bot = BOT + "rule\t0\t0\t0\t0\t0\t0\t1024\n" + "action\t1\tpoint\t12.2\t3.4\t5.6\n".repeat(1024);
  const big = "OSPlusPractice\t1\nlayout\tLarge\tGTD_Test\t6\n" + bot.repeat(6);
  const [status, saved] = await post(PID, TOKEN, big);
  assert.equal(status, 201);
  for (let i = 0; i < 19; i++) assert.equal((await post(PID, TOKEN, big))[0], 200);
  assert.equal((await post(PID, TOKEN, V2))[0], 429);
  assert.deepEqual(await get(saved.code), [200, { ...saved, data: big }]);
  for (let i = 0; i < 119; i++) assert.equal((await get("bad"))[0], 400);
  assert.equal((await get(saved.code))[0], 429);
});

test("accepts only the nearest forwarded IP from a trusted local proxy", () => {
  const req = { socket: { remoteAddress: "127.0.0.1" }, headers: { "x-forwarded-for": "192.0.2.1, 192.0.2.2" } };
  assert.equal(clientIp(req, false), "127.0.0.1");
  assert.equal(clientIp(req, true), "192.0.2.2");
  req.socket.remoteAddress = "192.0.2.3";
  assert.equal(clientIp(req, true), "192.0.2.3");
});

test("collisions cannot replace a snapshot, and storage budgets permit duplicate uploads", t => {
  const db = new Database(":memory:");
  t.after(() => db.close());
  applySchema(db);
  for (const pid of [PID, OTHER]) {
    db.prepare("INSERT INTO profiles(prometheus_id, display_name, created_at, updated_at) VALUES (?, 'Kai', '', '')").run(pid);
  }
  const codes = ["OS-AAAA-AAAA", "OS-AAAA-AAAA"];
  const store = createStore(db, () => codes.shift() || "OS-BBBB-BBBB");
  const [status, first] = store.put(PID, V1);
  assert.equal(status, 201);
  assert.equal(store.put(PID, V2)[1].code, "OS-BBBB-BBBB");
  assert.equal(store.put(PID, V3)[0], 503);
  assert.equal(store.get(first.code).data, V1);
  db.prepare("UPDATE shared_setups SET stored_bytes = ?").run(32 * 1024 * 1024);
  assert.equal(store.put(PID, V3)[0], 507);
  db.prepare("UPDATE shared_setups SET stored_bytes = ?").run(256 * 1024 * 1024);
  assert.equal(store.put(OTHER, V3)[0], 507);
  assert.deepEqual(store.put(PID, V1), [200, first]);
});
