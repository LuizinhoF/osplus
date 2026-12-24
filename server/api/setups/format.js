// Mirror mod/OSPlus/scripts/practice_presets.lua at the public upload boundary.
// The game still validates catalog membership and whether a setup can be placed
// on the current map. Never evaluate, normalize or reserialize the submitted text.
const MAX_BYTES = 512 * 1024;
const UNSAFE_NAME = /[\x00-\x1f\x7f-\x9f\u2028-\u202f\u2066-\u2069\ufeff\ud800-\udfff/\\]/u;

function validName(value, limit) {
  return /\S/u.test(value) && !UNSAFE_NAME.test(value) && [...value].length <= limit;
}

const INVALID = Symbol("invalid setup");
function check(condition) {
  if (!condition) throw INVALID;
}

function integer(token, min, max) {
  check(/^\d{1,5}$/.test(token) && +token >= min && +token <= max);
  return +token;
}

function decimal(token, min = -20000, max = 20000) {
  check(token.length <= 26 && /^-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?$/.test(token));
  check(+token >= min && +token <= max);
  return +token;
}

function core(row) {
  check(row.length === 6 && row[0] === "core");
  integer(row[1], 0, 3000);
  const [, , x, y, ax, ay] = row;
  for (const [a, b] of [[x, y], [ax, ay]]) {
    if (a === "-" && b === "-") continue;
    decimal(a);
    decimal(b);
  }
  check(x === "-" || ax === "-" || (x - ax) ** 2 + (y - ay) ** 2 > 1);
}

function step(row, extended) {
  if (row[0] === "wait") {
    check(row.length === 2);
    decimal(row[1], 0, 60);
  } else if (row[0] === "move" || (extended && ["walk", "arrive"].includes(row[0]))) {
    check(row.length === 4);
    for (const axis of row.slice(1)) decimal(axis);
  } else {
    check(row[0] === "action");
    integer(row[1], 1, 4);
    if (row[2] === "point") {
      check(row.length === 6);
      for (const axis of row.slice(3)) decimal(axis);
    } else {
      check(row.length === 3 && ["self", "core"].includes(row[2]));
    }
  }
}

function bot(next, extended) {
  const row = next();
  check(row.length === 9 && row[0] === "bot" && /^CD_[a-zA-Z0-9_]{1,77}$/.test(row[1]));
  integer(row[2], 1, 2);
  integer(row[3], 0, 100);
  check(row[4] === "" || validName(row[4], 32));
  decimal(row[5], -360, 360);
  for (const axis of row.slice(6)) decimal(axis);

  let ai, reaction;
  if (extended) {
    const loadout = next();
    check(loadout.length === 2 && loadout[0] === "loadout");
    const n = loadout[1] === "-" ? 0 : integer(loadout[1], 0, 128);
    const ids = new Set();
    for (let i = 0; i < n; i++) {
      const training = next();
      check(training.length === 2 && training[0] === "training");
      check(/^TD_[a-zA-Z0-9_]{1,125}$/.test(training[1]) && !ids.has(training[1]));
      ids.add(training[1]);
    }
    const behavior = next();
    check(behavior.length === 3 && behavior[0] === "behavior");
    if (behavior[1] !== "-") ai = integer(behavior[1], 0, 3);
    if (behavior[2] !== "-") reaction = integer(behavior[2], 0, 1000);
  }

  const rule = next();
  if (rule[0] === "idle") {
    check(rule.length === 1 && ai === undefined && reaction === undefined);
    return;
  }
  check(rule.length === 8 && rule[0] === "rule");
  integer(rule[1], 0, 3);
  integer(rule[2], 0, 2);
  const trigger = integer(rule[3], 0, 4);
  integer(rule[4], 0, 3);
  integer(rule[5], 0, trigger === 4 ? 0 : 10000);
  integer(rule[6], trigger === 4 ? 25 : 0, 10000);
  const steps = integer(rule[7], ai > 0 ? 0 : 1, 1024);
  for (let i = 0; i < steps; i++) step(next(), extended);
}

function isSetup(data) {
  if (typeof data !== "string" || Buffer.byteLength(data) > MAX_BYTES) return false;
  let offset = 0;
  function next() {
    const newline = data.indexOf("\n", offset);
    const end = newline === -1 ? data.length : newline;
    check(end > offset && end - offset <= 512);
    let line = data.slice(offset, end);
    check(Buffer.byteLength(line) <= 512);
    if (newline !== -1 && line.endsWith("\r")) line = line.slice(0, -1);
    check(!/[\x00-\x08\x0a-\x1f\x7f]/.test(line));
    offset = end + 1;
    return line.split("\t");
  }

  try {
    const header = next();
    check(header.length === 2 && header[0] === "OSPlusPractice" && /^[123]$/.test(header[1]));
    const layout = next();
    check(layout.length === 4 && layout[0] === "layout" && validName(layout[1], 48));
    check(/^GTD_[a-zA-Z0-9_]{1,124}$/.test(layout[2]));
    const count = integer(layout[3], 1, 6);
    if (header[1] === "3") core(next());
    for (let i = 0; i < count; i++) bot(next, header[1] !== "1");
    return offset >= data.length;
  } catch (err) {
    if (err !== INVALID) throw err;
    return false;
  }
}

module.exports = { MAX_BYTES, isSetup, validName };
