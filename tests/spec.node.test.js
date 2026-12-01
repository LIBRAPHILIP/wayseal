import test from "node:test";
import assert from "node:assert/strict";
import { buildSpec, humanHref, parseGenToWei, formatGen, safeHttpsHref } from "../src/genlayer/spec.js";

const SPEEDRUN = "speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000";
const RAID = "raid guild us illidan Liquid tier-mn-1 mythic 9";
const CHAR = "raid character us area-52 Max the-venomous-abyss mythic 1";
const LICHESS = "lichess q7ZvsdUF user Lance5500";

test("speedrun spec matches the contract canonical line", () => {
  const built = buildSpec({
    authority: "speedrun",
    run: "90Y6PM7E",
    game: "29D30DLP",
    playerKind: "user",
    player: "61XYMXR9",
    under: "06000",
    cat: "",
  });
  assert.equal(built.error, "");
  assert.equal(built.spec, SPEEDRUN);
  assert.equal(humanHref(built.spec), "https://www.speedrun.com/run/90y6pm7e");
});

test("category is appended only when it is present", () => {
  const built = buildSpec({
    authority: "speedrun",
    run: "90y6pm7e",
    game: "29d30dlp",
    playerKind: "user",
    player: "61xymxr9",
    under: "6000",
    cat: "nxd1rk8q",
  });
  assert.equal(built.spec, `${SPEEDRUN} cat nxd1rk8q`);
});

test("raid specs encode a guild space and keep a character name", () => {
  const guild = buildSpec({
    authority: "raiderio",
    kind: "guild",
    region: "US",
    realm: "Illidan",
    name: "Liquid",
    raid: "Tier-MN-1",
    diff: "MYTHIC",
    kills: "9",
  });
  assert.equal(guild.spec, RAID);
  const spaced = buildSpec({
    authority: "raiderio",
    kind: "guild",
    region: "eu",
    realm: "twisting-nether",
    name: "Clear Water",
    raid: "tier-mn-1",
    diff: "heroic",
    kills: "2",
  });
  assert.equal(spaced.spec, "raid guild eu twisting-nether Clear+Water tier-mn-1 heroic 2");
  assert.equal(
    humanHref(spaced.spec),
    "https://raider.io/guilds/eu/twisting-nether/Clear%20Water"
  );
  const character = buildSpec({
    authority: "raiderio",
    kind: "character",
    region: "us",
    realm: "area-52",
    name: "Max",
    raid: "the-venomous-abyss",
    diff: "mythic",
    kills: "1",
  });
  assert.equal(character.spec, CHAR);
});

test("lichess keeps the game id case", () => {
  const built = buildSpec({
    authority: "lichess",
    gameId: "q7ZvsdUF",
    user: "Lance5500",
  });
  assert.equal(built.spec, LICHESS);
  assert.equal(humanHref(built.spec), "https://lichess.org/q7ZvsdUF");
});

test("hostile lines are refused before they reach the contract", () => {
  assert.ok(buildSpec({ authority: "speedrun", run: "../secret", game: "29d30dlp", playerKind: "user", player: "61xymxr9", under: "10" }).error);
  assert.ok(buildSpec({ authority: "raiderio", kind: "guild", region: "us", realm: "../x", name: "Liquid", raid: "tier-mn-1", diff: "mythic", kills: "1" }).error);
  assert.ok(buildSpec({ authority: "lichess", gameId: "../../etc", user: "Ada" }).error);
});

test("gen parsing and public links stay inside the three hosts", () => {
  assert.equal(parseGenToWei("0.02"), 20000000000000000n);
  assert.equal(formatGen(20000000000000000n), "0.02");
  assert.equal(safeHttpsHref("https://www.speedrun.com/api/v1/runs/90y6pm7e"), "https://www.speedrun.com/api/v1/runs/90y6pm7e");
  assert.equal(safeHttpsHref("http://www.speedrun.com/run/90y6pm7e"), "");
  assert.equal(safeHttpsHref("https://example.com/run/90y6pm7e"), "");
});
