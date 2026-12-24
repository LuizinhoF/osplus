// Unlisted, immutable snapshots. A code grants read access only. The uploader
// must already be paired and have a profile. No list or update endpoint.
const crypto = require("node:crypto");
const { isIP } = require("node:net");
const { PID_RE } = require("../profile");
const { MAX_BYTES, isSetup, validName } = require("./format");

const ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const CODE = new RegExp(`^OS-[${ALPHABET}]{4}-[${ALPHABET}]{4}$`);
const OWNER_BYTES = 64 * 1024 * 1024;
const TOTAL_BYTES = 512 * 1024 * 1024;

function randomCode() {
  // 32 symbols, so each group of five random bits maps uniformly.
  const chars = Array.from(crypto.randomBytes(8), b => ALPHABET[b & 31]).join("");
  return `OS-${chars.slice(0, 4)}-${chars.slice(4)}`;
}

function createStore(db, makeCode = randomCode) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS shared_setups (
      code         TEXT PRIMARY KEY NOT NULL,
      owner        TEXT NOT NULL REFERENCES profiles(prometheus_id),
      fingerprint  TEXT NOT NULL,
      creator      TEXT NOT NULL,
      data         TEXT NOT NULL,
      stored_bytes INTEGER NOT NULL,
      created_at   TEXT NOT NULL,
      UNIQUE(owner, fingerprint)
    );
    CREATE INDEX IF NOT EXISTS shared_setups_usage ON shared_setups(owner, stored_bytes);
  `);
  const find = db.prepare("SELECT code, creator, data FROM shared_setups WHERE code = ?");
  const profile = db.prepare("SELECT display_name, steam_id FROM profiles WHERE prometheus_id = ?");
  const existing = db.prepare("SELECT code, creator FROM shared_setups WHERE owner = ? AND fingerprint = ?");
  const usage = "SELECT COALESCE(SUM(stored_bytes), 0) FROM shared_setups";
  const byOwner = db.prepare(usage + " WHERE owner = ?").pluck();
  const total = db.prepare(usage).pluck();
  const insert = db.prepare(`
    INSERT INTO shared_setups (code, owner, fingerprint, creator, data, stored_bytes, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(code) DO NOTHING
  `);

  // Keep the original attribution and code, including after a profile rename
  // or when the relay is full. Never overwrite another snapshot on collision.
  const put = db.transaction((owner, data) => {
    const digest = crypto.createHash("sha256").update(data).digest("hex");
    const saved = existing.get(owner, digest);
    if (saved) return [200, saved];

    const author = profile.get(owner);
    if (!author) return [404, { error: "profile_missing" }];
    const name = author.display_name.trim();
    // Display names never become paths. Unlike layout names, they may contain "/".
    const usable = validName(name.replace(/[/\\]/g, "_"), 64)
      && !PID_RE.test(name.toLowerCase()) && name !== author.steam_id;
    const creator = usable ? name : "Player";
    const bytes = Math.max(1024, Buffer.byteLength(data));
    if (byOwner.get(owner) + bytes > OWNER_BYTES || total.get() + bytes > TOTAL_BYTES) {
      return [507, { error: "quota" }];
    }
    for (let attempt = 0; attempt < 8; attempt++) {
      const code = makeCode();
      if (insert.run(code, owner, digest, creator, data, bytes, new Date().toISOString()).changes) {
        return [201, { code, creator }];
      }
    }
    return [503, { error: "unavailable" }];
  });
  return { get: code => find.get(code), put: put.immediate };
}

function clientIp(req, trustProxy) {
  const peer = req.socket.remoteAddress || "unknown";
  // Production has exactly one Caddy proxy. Only its nearest hop is trusted.
  if (trustProxy && ["127.0.0.1", "::1", "::ffff:127.0.0.1"].includes(peer)) {
    const forwarded = req.headers["x-forwarded-for"]?.split(",").at(-1).trim();
    if (isIP(forwarded)) return forwarded;
  }
  return peer;
}

function createBudget() {
  const counters = new Map();
  let end = 0;
  return (key, limit) => {
    const now = Date.now();
    if (now >= end) {
      counters.clear();
      end = now + 60000;
    }
    const count = counters.get(key) || 0;
    if (count >= limit || (!count && counters.size >= 8192)) return false;
    counters.set(key, count + 1);
    return true;
  };
}

function createSetupRoutes({ db, auth, readBody, writeJson, trustProxy }) {
  const store = createStore(db);
  const allow = createBudget();
  return async function handle(req, res, id) {
    res.setHeader("Cache-Control", "no-store");
    const ip = clientIp(req, trustProxy);
    if (req.method === "GET") {
      if (!allow("read:" + ip, 120)) return writeJson(res, 429, { error: "rate" });
      if (!CODE.test(id)) return writeJson(res, 400, { error: "invalid" });
      const saved = store.get(id);
      if (!saved) return writeJson(res, 404, { error: "missing" });
      return writeJson(res, 200, saved);
    }
    if (req.method !== "POST") return writeJson(res, 405, { error: "method not allowed" });
    if (!allow("post:" + ip, 60)) return writeJson(res, 429, { error: "rate" });
    if (!PID_RE.test(id)) return writeJson(res, 400, { error: "invalid" });

    // JSON escapes tabs and newlines. The actual wire file has a separate,
    // tighter byte limit and must be well-formed UTF-8.
    let body;
    try {
      body = JSON.parse(await readBody(req, MAX_BYTES * 2 + 32, true));
    } catch (err) {
      if (err.tooLarge) return writeJson(res, 413, { error: "too_large" });
      return writeJson(res, 400, { error: "invalid" });
    }
    if (!body || typeof body.data !== "string" || Object.keys(body).length !== 1) {
      return writeJson(res, 400, { error: "invalid" });
    }
    if (Buffer.byteLength(body.data) > MAX_BYTES) return writeJson(res, 413, { error: "too_large" });
    if (!isSetup(body.data)) return writeJson(res, 400, { error: "invalid" });
    const owner = await auth.authenticate(req, id);
    if (!owner.ok) return writeJson(res, owner.status, { error: "unauthorized" });
    if (owner.prometheusId !== id) return writeJson(res, 403, { error: "unauthorized" });
    if (!allow("owner:" + id, 20)) return writeJson(res, 429, { error: "rate" });
    return writeJson(res, ...store.put(id, body.data));
  };
}

module.exports = { createSetupRoutes, createStore, clientIp };
