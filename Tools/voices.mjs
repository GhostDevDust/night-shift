// Everyone's voices (Dec 31): every line anyone says, as a WAV in that character's Kokoro voice.
//   node Tools/voices.mjs            list what's missing and make it (Kokoro runs on the CPU: a few minutes)
//   node Tools/voices.mjs --list     just count
// Lines come from the quests and jobs (Data/**/*.json: conversations, the Underground, the tail), the level builders'
// chase lines (Tools/build_*.py) and the C++ (Say(...) and PA(...) calls and the arrays of lines they pick from), plus
// Saved/voice-missing.txt, which the game writes when someone says something there's no clip for yet.
// Who sounds like whom: Data/voices.json. The game finds a clip by voice + line (NSVoice.cpp: the same hash as below).
// The speech itself is made by Ghost HQ's tools/tts-batch.mjs (Kokoro, the model Ghost mode talks with).
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const GHOST_HQ = process.env.GHOST_HQ_DIR || join(ROOT, "..", "ghost-hq");   // (Ghost HQ sits next to this project)
const cfg = JSON.parse(readFileSync(join(ROOT, "Data/voices.json"), "utf8"));

// ---------------------------------------------------------------------------------------------- who sounds like whom
/** The same rule as NSVoice::VoiceFor: name, then name prefix, then blueprint, then the default. */
export function voiceFor(name, body = "") {
  const n = String(name || "").replace(/\s*\(.*\)\s*$/, "").trim();
  if (cfg.names[n]) return cfg.names[n];
  for (const [p, v] of Object.entries(cfg.prefixes)) if (n.startsWith(p)) return v;
  if (body && cfg.bodies[body]) return cfg.bodies[body];
  return cfg.default;
}
const GUARDS = ["am_fenrir", "am_liam", "am_adam", "bm_lewis", "bm_george", "bm_daniel", "am_michael"];   // guards, chasers, bosses
const ALL = [...new Set([...Object.values(cfg.names), ...Object.values(cfg.prefixes), ...Object.values(cfg.bodies), cfg.default])].filter((v) => v !== cfg.names.PA);

/** FNV-1a over the UTF-16 units of "voice|line" (NSVoice.cpp does the same over TCHARs). */
export function clipHash(voice, line) {
  const s = `${voice}|${line.trim()}`;
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
  return h.toString(16).padStart(8, "0");
}

/** What Kokoro reads: no stage directions, no shouting in capitals (it would spell them out). */
export function speakable(line) {
  return line
    .replace(/\([^)]*\)/g, " ")
    .replace(/\bS&I\b/g, "S and I")
    .replace(/\bH-7\b/g, "H 7")
    .replace(/\b[A-Z]{2,}(?:'[A-Z]+)?\b/g, (w) => (["PA", "OK", "TV", "ID"].includes(w) ? w : w.toLowerCase()))
    .replace(/\s+/g, " ")
    .trim();
}

// ---------------------------------------------------------------------------------------------- the lines
const lines = [];      // { who: display name, or body: blueprint, or voices: the voices that might say it; say }
const add = (who, say, from, extra = {}) => { if (typeof say === "string" && say.trim() && !/%[ds]/.test(say)) lines.push({ who, say: say.trim(), from, ...extra }); };

function jsonFiles(dir) {
  const out = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) { if (!["maps", "machines"].includes(e.name)) out.push(...jsonFiles(p)); }
    else if (e.name.endsWith(".json") && e.name !== "voices.json") out.push(p);
  }
  return out;
}

const CONTACT_LISTS = ["call", "intro", "spotted", "company", "psst", "hello", "empty", "shrug"];
for (const f of jsonFiles(join(ROOT, "Data"))) {
  const d = JSON.parse(readFileSync(f, "utf8"));
  const from = f.slice(ROOT.length + 1);
  for (const c of d.conversations || d.convos || []) {
    const names = c.names || [];
    for (const l of c.lines || []) add(names[l.who || 0] || null, l.say, from);
    if (c.too_close) add(names[0] || null, c.too_close, from);
  }
  for (const k of d.contacts || []) {
    const names = (k.names || []).length >= 2 ? k.names : ["Mole", "Pip"];
    const said = (l) => (typeof l === "string" ? add(names[0], l, from) : add(names[l.who || 0] || names[0], l.say, from));
    for (const key of CONTACT_LISTS) for (const l of k[key] || []) said(l);
    for (const t of k.takes || []) for (const l of t.lines || []) said(l);
  }
  // the tail: the man you're following says his lines (who 0); anyone else, anyone
  for (const b of d.beats || []) for (const l of b.lines || []) {
    if (typeof l.who === "string") add(null, l.say, from, { body: l.who });      // (the tail names its speakers by blueprint)
    else add((l.who || 0) === 0 ? d.target_name || null : null, l.say, from);
  }
}
for (const e of cfg.extra || []) add(e.who, e.say, "Data/voices.json");

// the level builders' chase openers
for (const f of readdirSync(join(ROOT, "Tools")).filter((x) => /^build_.*\.py$/.test(x))) {
  const text = readFileSync(join(ROOT, "Tools", f), "utf8");
  for (const m of text.matchAll(/"start_line":\s*"((?:[^"\\]|\\.)*)"/g)) {
    const before = text.slice(Math.max(0, m.index - 300), m.index);
    const who = [...before.matchAll(/"start_who":\s*"([^"]*)"/g)].pop();
    add(who ? who[1] : null, m[1].replace(/\\(.)/g, "$1"), `Tools/${f}`);
  }
  // what the chasers say while they search ("a|b|c"): in the guards' and chasers' voices
  for (const m of text.matchAll(/"sweep_lines":\s*"((?:[^"\\]|\\.)*)"/g)) {
    for (const l of m[1].replace(/\\(.)/g, "$1").split("|")) add(null, l, `Tools/${f}`, { voices: GUARDS });
  }
}

// the C++: Say(...)/PA(...) lines, and the arrays of lines they pick from
const SPEAKS = ["NSPlant.cpp", "NSChase.cpp", "NSFloors.cpp", "NSStealth.cpp", "NSTail.cpp"];
const RECEIVER = { Gus: "Gus", Boss: "Mr. Plimpton", H: "Ms. Hatch", T: "Chet Sterling" };
const unescape = (s) => s.replace(/\\(.)/g, (_, c) => (c === "n" ? " " : c));
const lit = (s) => [...s.matchAll(/TEXT\("((?:[^"\\]|\\.)*)"\)/g)].map((m) => unescape(m[1]));
const spoken = (s) => /[a-z]/i.test(s) && !/^(S|SM|T|MI|M|V)_/.test(s) && (/\s/.test(s) || /[.!?]$/.test(s));
// (guards' and chasers' lines only in their voices: NSChase, NSStealth, the plant's watch, the guarding half of NSPlant)
const guardy = (f, fn) => f === "NSChase.cpp" || f === "NSStealth.cpp" || /TickGuard|Caught|Notice|Search|Hunt|Trespass|Watch/.test(fn || "");
const fnAt = (text, i) => { const heads = [...text.slice(0, i).matchAll(/^\S.*::(\w+)\(/gm)]; return heads.length ? heads[heads.length - 1][1] : ""; };
for (const f of SPEAKS) {
  const text = readFileSync(join(ROOT, "Source/NightShift", f), "utf8");
  const from = `Source/NightShift/${f}`;
  let fn = "";
  for (const ln of text.split(/\r?\n/)) {
    const head = /^\S.*::(\w+)\(/.exec(ln);
    if (head) fn = head[1];
    if (/^\s*\/\//.test(ln)) continue;
    const pa = /\bPA\(/.test(ln), say = /\bSay\(/.test(ln);
    if (!pa && !say) continue;
    const recv = /(\w+)->Say\(/.exec(ln);
    const who = pa ? "PA" : recv && RECEIVER[recv[1]] && !(f === "NSTail.cpp" && recv[1] !== "T") ? RECEIVER[recv[1]] : f === "NSFloors.cpp" && recv && recv[1] === "H" ? "Ms. Hatch" : null;
    for (const s of lit(ln)) if (spoken(s)) add(who, s, from, !who && guardy(f, fn) ? { voices: GUARDS } : {});
  }
  // arrays of lines: static const TCHAR* X[] = { TEXT(...), ... };  TArray<FString> L = { ... };
  for (const m of text.matchAll(/(?:TCHAR\*\s*\w+\[\]|TArray<FString>\s+\w+)\s*=\s*\{([^}]*)\}/g)) {
    const extra = f !== "NSTail.cpp" && guardy(f, fnAt(text, m.index)) ? { voices: GUARDS } : {};
    for (const s of lit(m[1])) if (spoken(s)) add(f === "NSTail.cpp" ? "Chet Sterling" : null, s, from, extra);
  }
}

// what the game asked for and didn't have
const missingFile = join(ROOT, "Saved/voice-missing.txt");
const missing = existsSync(missingFile) ? readFileSync(missingFile, "utf8").split(/\r?\n/).filter(Boolean).map((l) => l.split("|")) : [];

// ---------------------------------------------------------------------------------------------- the clips
const jobs = new Map();
const job = (voice, say) => {
  const out = join(ROOT, "Data/voices", voice, `${clipHash(voice, say)}.wav`).replace(/\\/g, "/");
  if (!jobs.has(out)) jobs.set(out, { voice, text: speakable(say), out, speed: cfg.speed[voice] || 1, line: say });
};
let specific = 0, general = 0;
for (const l of lines) {
  if (l.who) { job(voiceFor(l.who), l.say); specific++; }
  else if (l.body) { job(voiceFor("", l.body), l.say); specific++; }
  else { for (const v of l.voices || ALL) job(v, l.say); general++; }
}
for (const [voice, ...rest] of missing) if (voice && rest.length) job(voice, rest.join("|"));

const all = [...jobs.values()].filter((j) => j.text);
const todo = all.filter((j) => !existsSync(j.out));
console.log(`voices: ${lines.length} lines (${specific} with a known speaker, ${general} anyone might say, in ${ALL.length} voices); ${all.length} clips, ${todo.length} to make`);
if (process.argv.includes("--list")) {
  for (const l of lines.slice(0, 400)) console.log(`  ${(l.who || "*").padEnd(16)} ${l.say.slice(0, 80)}   [${l.from}]`);
  process.exit(0);
}
if (!todo.length) process.exit(0);
const jobFile = join(ROOT, "Saved/voices-jobs.json");
mkdirSync(dirname(jobFile), { recursive: true });
writeFileSync(jobFile, JSON.stringify(todo));
const r = spawnSync(process.execPath, [join(GHOST_HQ, "tools/tts-batch.mjs"), jobFile], { cwd: GHOST_HQ, stdio: "inherit" });
process.exit(r.status ?? 1);
