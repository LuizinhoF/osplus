// Private, one-request-at-a-time bridge for the Free Practice library. The
// game owns setup semantics. Here we only accept bounded UTF-8 snapshots,
// never a filename, command, URL, token or player ID from the game.
const fs = require("node:fs");
const path = require("node:path");
const { isUtf8 } = require("node:buffer");
const { spawn } = require("node:child_process");
const { randomBytes } = require("node:crypto");

const MAX_DATA = 512 * 1024;
const CODE = /^OS-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$/;

function validSnapshot(data) {
  return typeof data === "string" && data.isWellFormed() && Buffer.byteLength(data) <= MAX_DATA &&
    /^OSPlusPractice\t[123]\r?\nlayout\t/.test(data) && !/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(data);
}

function validCreator(name) {
  return typeof name === "string" && name.isWellFormed() && name.trim() !== "" &&
    Buffer.byteLength(name) <= 256 && Array.from(name).length <= 64 &&
    !/[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ufeff]/u.test(name);
}

function copyCode(code) {
  if (process.platform !== "win32" || !process.env.SystemRoot) return false;
  // A missing clipboard utility (e.g. Wine) leaves the code visible to copy.
  return new Promise((resolve) => {
    const exe = path.join(process.env.SystemRoot, "System32", "clip.exe");
    const proc = spawn(exe, [], { shell: false, windowsHide: true, timeout: 2000, stdio: ["pipe", "ignore", "ignore"] });
    proc.on("error", () => resolve(false));
    proc.on("close", (status) => resolve(status === 0));
    proc.stdin.on("error", () => resolve(false));
    proc.stdin.end(code, "ascii");
  });
}

async function runRequest(verb, payload, requestSetup, copy = copyCode) {
  if (verb === "share") {
    if (!validSnapshot(payload)) return ["invalid"];
  } else if ((verb !== "copy" && verb !== "get") || !CODE.test(payload)) {
    return ["invalid"];
  }
  if (verb === "copy") {
    try { return (await copy(payload)) ? ["ok", payload] : ["clipboard"]; }
    catch { return ["clipboard"]; }
  }

  let result;
  try { result = await requestSetup(verb, payload); }
  catch (err) { return [err.code === "ETIMEDOUT" ? "timeout" : "offline"]; }
  const { status, body } = result;
  if (status === 401 || status === 403) return ["identity"];
  if (status === 404 && verb === "get" && body?.error === "missing") return ["missing"];
  if (status === 404 && verb === "share" && body?.error === "profile_missing") return ["identity"];
  if (status === 429 || status === 507) return ["limit"];
  if (status === 400 || status === 413) return ["invalid"];
  if (status !== 200 && !(status === 201 && verb === "share")) return ["unavailable"];
  if (typeof body?.code !== "string" || !CODE.test(body.code) || !validCreator(body.creator)) return ["unavailable"];
  if (verb === "get" && (body.code !== payload || !validSnapshot(body.data))) return ["unavailable"];
  return ["ok", body.code, body.creator, verb === "get" ? body.data : ""];
}

function writeAtomic(file, text) {
  const stage = file + ".pending";
  fs.rmSync(stage, { force: true });
  fs.writeFileSync(stage, text, { flag: "wx", mode: 0o600 });
  fs.renameSync(stage, file);
}

function createSetupSharing({ ipcDir, requestSetup, log, copy, useStat = !!(process.env.WINEPREFIX || process.env.STEAM_COMPAT_DATA_PATH) }) {
  const dir = path.join(ipcDir, "PartyPractice");
  const ready = path.join(dir, "Share.ready");
  const request = path.join(dir, "Share.request");
  const claimed = path.join(dir, "Share.processing");
  const response = path.join(dir, "Share.response");
  const nonce = randomBytes(8).toString("hex");
  const seen = new Set();
  let stopped = false;
  let watcher;
  let busy = false;
  let latest;

  function owner() {
    try { return !stopped && fs.readFileSync(ready, "utf8") === nonce + "\n"; }
    catch { return false; }
  }

  function send(id, [status, code = "", creator = "", raw = ""], retry = 0) {
    if (id !== latest || !owner()) return;
    try { writeAtomic(response, [id, status, code, creator, raw].join("\n")); }
    catch {
      // Windows may briefly hold a read handle. Only retry the local rename,
      // never the POST. A newer request supersedes a late reply.
      if (retry < 3) setTimeout(() => send(id, [status, code, creator, raw], retry + 1), 40).unref();
      else log("[SETUPS] Could not write response");
    }
  }

  function receive() {
    if (!owner()) return;
    // Claim by rename before parsing. Multiple directory events for one
    // request must never translate into repeated writes or clipboard calls.
    try { fs.renameSync(request, claimed); }
    catch { return; }
    let raw;
    try {
      const file = fs.lstatSync(claimed);
      if (!file.isFile() || file.size > MAX_DATA + 80) return;
      const bytes = fs.readFileSync(claimed);
      if (!isUtf8(bytes)) return;
      raw = bytes.toString("utf8");
    } catch { return; }
    finally { try { fs.unlinkSync(claimed); } catch { /* never replay */ } }

    const header = /^([0-9a-f]{16}-[a-zA-Z0-9_-]{1,47})\n([a-z]{1,8})\n/.exec(raw);
    if (!header || !header[1].startsWith(nonce + "-")) return;
    const [, id, verb] = header;
    if (seen.has(id)) return;
    seen.add(id);
    if (seen.size > 256) seen.delete(seen.values().next().value);
    latest = id;
    if (busy) return send(id, ["busy"]);
    busy = true;
    runRequest(verb, raw.slice(header[0].length), requestSetup, copy)
      .then((reply) => send(id, reply), () => send(id, ["unavailable"]))
      .finally(() => { busy = false; });
  }

  // Some Proton filesystems lack reliable directory notifications. Watch
  // only this one mailbox in that case, independent of the game's framerate.
  function fallback() {
    watcher?.close();
    watcher = null;
    if (!stopped) fs.watchFile(request, { persistent: false, interval: 500 }, receive);
  }

  function shutdown() {
    if (owner()) { try { fs.unlinkSync(ready); } catch { /* nonce expires on restart */ } }
    stopped = true;
    if (watcher) watcher.close();
    else fs.unwatchFile(request, receive);
  }

  try {
    fs.mkdirSync(dir, { recursive: true });
    if (useStat) fallback();
    else {
      try {
        watcher = fs.watch(dir, { persistent: false }, (_, name) => {
          if (!name || name === "Share.request") receive();
        });
        watcher.on("error", fallback);
      } catch { fallback(); }
    }
    writeAtomic(ready, nonce + "\n");
  } catch {
    shutdown();
    log("[SETUPS] Library sharing unavailable");
  }
  return { shutdown };
}

module.exports = { createSetupSharing, runRequest };
