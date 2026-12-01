/**
 * Builds the one-line spec the contract parses. The contract is the authority:
 * preview_spec must accept the line before a quest is posted.
 */

const SR_ID = /^[0-9a-z]{8}$/;
const SLUG = /^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])$/;
const CHAR = /^[A-Za-z]{2,12}$/;
const GUILD = /^[A-Za-z0-9][A-Za-z0-9+]{0,30}$/;
const LICHESS_ID = /^[A-Za-z0-9]{8}$|^[A-Za-z0-9]{12}$/;
const LICHESS_USER = /^[A-Za-z0-9_-]{2,20}$/;
const GUEST = /^[A-Za-z0-9][A-Za-z0-9_-]{0,23}$/;
const REGIONS = new Set(["us", "eu", "kr", "tw", "cn"]);
const DIFFS = new Set(["normal", "heroic", "mythic"]);

function fail(error) {
  return { spec: "", error };
}

function intToken(raw, lo, hi, label) {
  const text = String(raw || "").trim();
  if (!/^[0-9]{1,8}$/.test(text)) return { error: label };
  const num = Number(text);
  if (!Number.isSafeInteger(num) || num < lo || num > hi) return { error: label };
  return { value: String(num) };
}

function srId(raw, label) {
  const text = String(raw || "").trim().toLowerCase();
  if (!SR_ID.test(text)) return { error: label };
  return { value: text };
}

function slug(raw, label) {
  const text = String(raw || "").trim().toLowerCase();
  if (text.includes("..") || text.includes("--") || !SLUG.test(text)) return { error: label };
  return { value: text };
}

export function buildSpec(input) {
  const authority = String(input?.authority || "").toLowerCase();
  if (authority === "speedrun") return buildSpeedrun(input);
  if (authority === "raiderio") return buildRaid(input);
  if (authority === "lichess") return buildLichess(input);
  return fail("Choose a speedrun, a raid, or a Lichess game.");
}

function buildSpeedrun(input) {
  const run = srId(input.run, "Run id must be 8 letters or digits.");
  if (run.error) return fail(run.error);
  const game = srId(input.game, "Game id must be 8 letters or digits.");
  if (game.error) return fail(game.error);
  const guest = input.playerKind === "guest";
  let player = String(input.player || "").trim();
  if (!guest) player = player.toLowerCase();
  if (guest) {
    if (!GUEST.test(player)) return fail("Guest name must be 1–24 letters, digits, _ or -.");
  } else if (!SR_ID.test(player)) {
    return fail("Speedrun user id must be 8 letters or digits.");
  }
  const under = intToken(input.under, 1, 864000, "Time ceiling must be 1–864000 seconds.");
  if (under.error) return fail(under.error);
  const catRaw = String(input.cat || "").trim();
  let cat = "";
  if (catRaw) {
    const parsed = srId(catRaw, "Category id must be 8 letters or digits.");
    if (parsed.error) return fail(parsed.error);
    cat = parsed.value;
  }
  const kind = guest ? "g" : "u";
  let spec = `speedrun ${run.value} game ${game.value} player ${kind}:${player} under ${under.value}`;
  if (cat) spec += ` cat ${cat}`;
  return { spec, error: "" };
}

function guildToken(raw) {
  const text = String(raw || "").trim().replace(/\s+/g, "+");
  if (!GUILD.test(text) || text.startsWith("+") || text.endsWith("+") || text.includes("++")) {
    return { error: "Guild name must be 2–24 letters, digits, or single spaces." };
  }
  const decoded = text.replaceAll("+", " ");
  if (decoded.length < 2 || decoded.length > 24) {
    return { error: "Guild name must be 2–24 letters, digits, or single spaces." };
  }
  return { value: text };
}

function buildRaid(input) {
  const kind = String(input.kind || "").toLowerCase();
  if (kind !== "character" && kind !== "guild") return fail("Choose a character or a guild.");
  const region = String(input.region || "").trim().toLowerCase();
  if (!REGIONS.has(region)) return fail("Region must be us, eu, kr, tw, or cn.");
  const realm = slug(input.realm, "Realm slug must be lowercase, like illidan or area-52.");
  if (realm.error) return fail(realm.error);
  let name;
  if (kind === "character") {
    const text = String(input.name || "").trim();
    if (!CHAR.test(text)) return fail("Character name must be 2–12 letters.");
    name = text;
  } else {
    const parsed = guildToken(input.name);
    if (parsed.error) return fail(parsed.error);
    name = parsed.value;
  }
  const raid = slug(input.raid, "Raid slug must be lowercase, like tier-mn-1.");
  if (raid.error) return fail(raid.error);
  const diff = String(input.diff || "").trim().toLowerCase();
  if (!DIFFS.has(diff)) return fail("Difficulty must be normal, heroic, or mythic.");
  const kills = intToken(input.kills, 1, 20, "Required kills must be 1–20.");
  if (kills.error) return fail(kills.error);
  const spec = `raid ${kind} ${region} ${realm.value} ${name} ${raid.value} ${diff} ${kills.value}`;
  return { spec, error: "" };
}

function buildLichess(input) {
  const game = String(input.gameId || "").trim();
  if (!LICHESS_ID.test(game)) return fail("Lichess game id must be 8 or 12 letters or digits.");
  const user = String(input.user || "").trim();
  if (!LICHESS_USER.test(user)) return fail("Lichess username must be 2–20 letters, digits, _ or -.");
  return { spec: `lichess ${game} user ${user}`, error: "" };
}

export function humanHref(spec) {
  const parts = String(spec || "").trim().split(/\s+/);
  if (parts[0] === "speedrun" && SR_ID.test(parts[1] || "")) {
    return `https://www.speedrun.com/run/${parts[1]}`;
  }
  if (parts[0] === "raid" && (parts[1] === "character" || parts[1] === "guild") && parts.length >= 5) {
    const kind = parts[1] === "guild" ? "guilds" : "characters";
    const name = encodeURIComponent(parts[4].replaceAll("+", " "));
    return `https://raider.io/${kind}/${parts[2]}/${parts[3]}/${name}`;
  }
  if (parts[0] === "lichess" && LICHESS_ID.test(parts[1] || "")) {
    return `https://lichess.org/${parts[1]}`;
  }
  return "";
}

export function safeHttpsHref(value) {
  try {
    const url = new URL(String(value || ""));
    if (url.protocol !== "https:") return "";
    const host = url.hostname.toLowerCase();
    if (host !== "www.speedrun.com" && host !== "raider.io" && host !== "lichess.org") return "";
    return url.toString();
  } catch {
    return "";
  }
}

export function parseGenToWei(text) {
  const raw = String(text ?? "").trim();
  if (!/^\d+(\.\d{1,6})?$/.test(raw)) return null;
  const [whole, frac = ""] = raw.split(".");
  const padded = (frac + "000000000000000000").slice(0, 18);
  return BigInt(whole) * 10n ** 18n + BigInt(padded);
}

export function formatGen(wei) {
  let value;
  try {
    value = BigInt(wei || 0);
  } catch {
    return "0";
  }
  const negative = value < 0n;
  if (negative) value = -value;
  const whole = value / 10n ** 18n;
  const frac = (value % 10n ** 18n).toString().padStart(18, "0").slice(0, 4).replace(/0+$/, "");
  const text = frac ? `${whole}.${frac}` : `${whole}`;
  return negative ? `-${text}` : text;
}

export function isAddress(value) {
  return /^0x[0-9a-fA-F]{40}$/.test(String(value || "").trim());
}

export function short(value) {
  const text = String(value || "");
  if (text.length < 12) return text;
  return `${text.slice(0, 6)}…${text.slice(-4)}`;
}

export function errorText(error) {
  if (!error) return "Something went wrong.";
  if (typeof error === "string") return error;
  return error.message || String(error);
}
