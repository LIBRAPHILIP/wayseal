# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""Wayseal — quest-completion bounties on GenLayer.

A steward escrows GEN for one public clear. The contract builds the HTTPS
URL. Validators re-fetch it and keep a small decision record. The pot is
sealed only when that record is a clear, and it is paid to the pinned hunter
only after the seal. An unreadable page does not seal and does not refund.
The steward cannot edit the quest, and the page cannot mark it clear.

Authorities, all read without an API key:

  speedrun   speedrun.com run. Clear when the run is verified, the pinned
             game, player, and optional category match, and primary_t is
             at or under the ceiling.
  raiderio   Raider.IO character or guild raid progression. Clear when the
             pinned difficulty has at least the required boss kills.
  lichess    Lichess game export. Clear when the pinned user won.

The LLM is not called. The official record is already the decision.
"""

from genlayer import *

import json
import time
import typing


# RULES_START
import json
import re

VERSION = "1.0.0-wayseal"
AUTHORITIES = ("speedrun", "raiderio", "lichess")
MIN_ESCROW_WEI = 10**16
MIN_DEADLINE_SECS = 120
MAX_DEADLINE_SECS = 30 * 24 * 3600
MAX_TITLE = 60
MAX_NOTE = 160
BODY_CAP = 350000
MAX_OBSERVED = 120

OUTCOMES = ("clear", "short", "absent", "unreadable")
CLEAR_REASONS = ("verified_under_time", "kills_met", "user_won")
SHORT_REASONS = (
    "awaiting_verification",
    "rejected",
    "over_time",
    "player_mismatch",
    "game_mismatch",
    "category_mismatch",
    "run_mismatch",
    "kills_short",
    "raid_absent",
    "name_mismatch",
    "region_mismatch",
    "drawn",
    "unfinished",
    "not_winner",
    "player_absent",
)
ABSENT_REASONS = ("not_found",)
UNREADABLE_REASONS = (
    "fetch_failed",
    "http_error",
    "empty_body",
    "not_json",
    "bad_json",
    "not_object",
    "body_too_large",
    "missing_fields",
    "bad_pgn",
)
REASONS = CLEAR_REASONS + SHORT_REASONS + ABSENT_REASONS + UNREADABLE_REASONS
DECISION_FIELDS = (
    "authority",
    "source",
    "outcome",
    "reason",
    "observed_a",
    "observed_b",
    "observed_c",
)

REGIONS = ("us", "eu", "kr", "tw", "cn")
DIFFICULTIES = ("normal", "heroic", "mythic")
_SR_ID = re.compile(r"^[0-9a-z]{8}$")
_SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])$")
_CHAR = re.compile(r"^[A-Za-z]{2,12}$")
_GUILD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+]{0,30}$")
_LICHESS_ID = re.compile(r"^[A-Za-z0-9]{8}$|^[A-Za-z0-9]{12}$")
_LICHESS_USER = re.compile(r"^[A-Za-z0-9_-]{2,20}$")
_GUEST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,23}$")
_SECS = re.compile(r"^[0-9]{1,8}$")
_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
_PGN_HEADER = re.compile(r"^\[([A-Za-z0-9]+)\s+\"([^\"]*)\"\]\s*$")


def reason_fits(outcome: str, reason: str) -> bool:
    if outcome == "clear":
        return reason in CLEAR_REASONS
    if outcome == "short":
        return reason in SHORT_REASONS
    if outcome == "absent":
        return reason in ABSENT_REASONS
    if outcome == "unreadable":
        return reason in UNREADABLE_REASONS
    return False


def clip_text(value: str, limit: int, code: str, required: bool, min_len: int) -> str:
    text = (value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if "\n" in text or "\x00" in text:
        raise ValueError(code)
    if required and len(text) < min_len:
        raise ValueError(code)
    if len(text) > limit:
        raise ValueError(code)
    return text


def _clip_observed(value) -> str:
    text = str(value if value is not None else "")
    text = "".join(ch for ch in text if ch >= " " and ch != "\x7f")
    if len(text) > MAX_OBSERVED:
        text = text[:MAX_OBSERVED]
    return text


def _whole(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    num = float(value)
    if num < 0 or num > 10**12:
        return None
    if abs(num - round(num)) > 1e-6:
        return None
    return int(round(num))


def _canon_time(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return ""
    num = float(value)
    if num < 0 or num > 10**7:
        return ""
    if abs(num - round(num)) < 1e-6:
        return str(int(round(num)))
    text = ("%.3f" % num).rstrip("0").rstrip(".")
    return text


def normalize_address(raw: str) -> str:
    text = (raw or "").strip()
    if text[:2].lower() == "0x":
        text = "0x" + text[2:]
    if not _ADDRESS.match(text):
        raise ValueError("bad_address")
    lowered = text.lower()
    if lowered == "0x" + ("0" * 40):
        raise ValueError("bad_address")
    return lowered


def parse_deadline(raw: str) -> int:
    text = (raw or "").strip()
    if not _SECS.match(text):
        raise ValueError("bad_deadline")
    secs = int(text)
    if secs < MIN_DEADLINE_SECS or secs > MAX_DEADLINE_SECS:
        raise ValueError("bad_deadline")
    return secs


def _sr_id(token: str, code: str) -> str:
    text = (token or "").strip().lower()
    if not _SR_ID.match(text):
        raise ValueError(code)
    return text


def _slug(token: str, code: str) -> str:
    text = (token or "").strip().lower()
    if ".." in text or "--" in text or not _SLUG.match(text):
        raise ValueError(code)
    return text


def _int_token(token: str, code: str, lo: int, hi: int) -> str:
    text = (token or "").strip()
    if not _SECS.match(text):
        raise ValueError(code)
    num = int(text)
    if num < lo or num > hi:
        raise ValueError(code)
    return str(num)


def _player_token(token: str) -> tuple:
    raw = (token or "").strip()
    if len(raw) < 3 or raw[1] != ":":
        raise ValueError("bad_player")
    kind = raw[0].lower()
    rest = raw[2:]
    if kind == "u":
        return "user", _sr_id(rest, "bad_player")
    if kind == "g":
        if not _GUEST.match(rest):
            raise ValueError("bad_player")
        return "guest", rest
    raise ValueError("bad_player")


def _guild_token(token: str) -> str:
    text = (token or "").strip()
    if not _GUILD.match(text) or text.startswith("+") or text.endswith("+") or "++" in text:
        raise ValueError("bad_guild")
    decoded = text.replace("+", " ")
    if len(decoded) < 2 or len(decoded) > 24:
        raise ValueError("bad_guild")
    return text


def speedrun_url(run_id: str) -> str:
    return "https://www.speedrun.com/api/v1/runs/" + run_id


def raider_url(kind: str, region: str, realm: str, name_token: str, raid: str) -> str:
    if kind == "character":
        base = "https://raider.io/api/v1/characters/profile"
        name = name_token
    else:
        base = "https://raider.io/api/v1/guilds/profile"
        name = name_token.replace("+", "%20")
    return (
        base
        + "?region="
        + region
        + "&realm="
        + realm
        + "&name="
        + name
        + "&fields=raid_progression:"
        + raid
    )


def lichess_url(game_id: str) -> str:
    return "https://lichess.org/game/export/" + game_id


def _empty_pin() -> dict:
    return {
        "authority": "",
        "source": "",
        "spec": "",
        "kind": "",
        "run": "",
        "game": "",
        "player_kind": "",
        "player": "",
        "under": "",
        "cat": "",
        "region": "",
        "realm": "",
        "name": "",
        "raid": "",
        "diff": "",
        "kills": "",
        "game_id": "",
        "lichess_user": "",
    }


def _parse_speedrun(parts: list) -> dict:
    if len(parts) not in (8, 10):
        raise ValueError("bad_line")
    if parts[2] != "game" or parts[4] != "player" or parts[6] != "under":
        raise ValueError("bad_line")
    if len(parts) == 10 and parts[8] != "cat":
        raise ValueError("bad_line")
    run = _sr_id(parts[1], "bad_run")
    game = _sr_id(parts[3], "bad_game")
    player_kind, player = _player_token(parts[5])
    under = _int_token(parts[7], "bad_under", 1, 864000)
    cat = ""
    if len(parts) == 10:
        cat = _sr_id(parts[9], "bad_category")
    pin = _empty_pin()
    pin["authority"] = "speedrun"
    pin["kind"] = "run"
    pin["run"] = run
    pin["game"] = game
    pin["player_kind"] = player_kind
    pin["player"] = player
    pin["under"] = under
    pin["cat"] = cat
    pin["source"] = speedrun_url(run)
    spec = "speedrun " + run + " game " + game + " player " + player_kind[0] + ":" + player + " under " + under
    if cat:
        spec += " cat " + cat
    pin["spec"] = spec
    return pin


def _parse_raid(parts: list) -> dict:
    if len(parts) != 8:
        raise ValueError("bad_line")
    kind = parts[1].strip().lower()
    if kind not in ("character", "guild"):
        raise ValueError("bad_kind")
    region = parts[2].strip().lower()
    if region not in REGIONS:
        raise ValueError("bad_region")
    realm = _slug(parts[3], "bad_realm")
    if kind == "character":
        name = (parts[4] or "").strip()
        if not _CHAR.match(name):
            raise ValueError("bad_character")
    else:
        name = _guild_token(parts[4])
    raid = _slug(parts[5], "bad_raid")
    diff = parts[6].strip().lower()
    if diff not in DIFFICULTIES:
        raise ValueError("bad_difficulty")
    kills = _int_token(parts[7], "bad_kills", 1, 20)
    pin = _empty_pin()
    pin["authority"] = "raiderio"
    pin["kind"] = kind
    pin["region"] = region
    pin["realm"] = realm
    pin["name"] = name
    pin["raid"] = raid
    pin["diff"] = diff
    pin["kills"] = kills
    pin["source"] = raider_url(kind, region, realm, name, raid)
    pin["spec"] = "raid " + kind + " " + region + " " + realm + " " + name + " " + raid + " " + diff + " " + kills
    return pin


def _parse_lichess(parts: list) -> dict:
    if len(parts) != 4 or parts[2] != "user":
        raise ValueError("bad_line")
    game_id = (parts[1] or "").strip()
    if not _LICHESS_ID.match(game_id):
        raise ValueError("bad_game_id")
    user = (parts[3] or "").strip()
    if not _LICHESS_USER.match(user):
        raise ValueError("bad_user")
    pin = _empty_pin()
    pin["authority"] = "lichess"
    pin["kind"] = "game"
    pin["game_id"] = game_id
    pin["lichess_user"] = user
    pin["source"] = lichess_url(game_id)
    pin["spec"] = "lichess " + game_id + " user " + user
    return pin


def parse_spec(raw: str) -> dict:
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("empty_spec")
    if "\n" in text or len(text) > 240:
        raise ValueError("bad_line")
    parts = text.split()
    if not parts:
        raise ValueError("empty_spec")
    verb = parts[0].lower()
    if verb == "speedrun":
        return _parse_speedrun(parts)
    if verb == "raid":
        return _parse_raid(parts)
    if verb == "lichess":
        return _parse_lichess(parts)
    raise ValueError("bad_authority")


def preview_summary(pin: dict) -> str:
    if pin["authority"] == "speedrun":
        who = ("guest " if pin["player_kind"] == "guest" else "user ") + pin["player"]
        text = "Verified run " + pin["run"] + " on game " + pin["game"] + " by " + who + " at or under " + pin["under"] + "s"
        if pin["cat"]:
            text += " in category " + pin["cat"]
        return text
    if pin["authority"] == "raiderio":
        shown = pin["name"].replace("+", " ")
        return (
            pin["kind"]
            + " "
            + shown
            + " on "
            + pin["region"]
            + "/"
            + pin["realm"]
            + " has at least "
            + pin["kills"]
            + " "
            + pin["diff"]
            + " kills in "
            + pin["raid"]
        )
    return pin["lichess_user"] + " won Lichess game " + pin["game_id"]


def _blank(pin: dict, outcome: str, reason: str) -> dict:
    return {
        "authority": pin["authority"],
        "source": pin["source"],
        "outcome": outcome,
        "reason": reason,
        "observed_a": "",
        "observed_b": "",
        "observed_c": "",
    }


def _load_json(body):
    if isinstance(body, dict):
        return body
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8", errors="replace")
    text = str(body or "").strip()
    if not text:
        raise ValueError("empty_body")
    if text[0] not in "{[":
        raise ValueError("not_json")
    if len(text) > BODY_CAP:
        raise ValueError("body_too_large")
    try:
        data = json.loads(text)
    except Exception:
        raise ValueError("bad_json")
    if not isinstance(data, dict):
        raise ValueError("not_object")
    return data


def _status_gate(rec: dict, status: int) -> bool:
    code = int(status or 0)
    if code == 0:
        rec["outcome"] = "unreadable"
        rec["reason"] = "fetch_failed"
        return True
    if code == 404:
        rec["outcome"] = "absent"
        rec["reason"] = "not_found"
        return True
    if code >= 400:
        rec["outcome"] = "unreadable"
        rec["reason"] = "http_error"
        return True
    return False


def _player_matches(players, kind: str, player: str) -> bool:
    if not isinstance(players, list):
        return False
    want = player.casefold()
    for row in players:
        if not isinstance(row, dict):
            continue
        rel = str(row.get("rel") or "")
        if kind == "user" and rel == "user" and str(row.get("id") or "").lower() == player:
            return True
        if kind == "guest" and rel == "guest" and str(row.get("name") or "").casefold() == want:
            return True
    return False


def extract_speedrun(pin: dict, body, status: int) -> dict:
    rec = _blank(pin, "unreadable", "fetch_failed")
    if _status_gate(rec, status):
        return rec
    if isinstance(body, str) and len(body) > BODY_CAP:
        rec["reason"] = "body_too_large"
        return rec
    try:
        data = _load_json(body)
    except ValueError as exc:
        rec["reason"] = str(exc)
        return rec
    run = data.get("data")
    if not isinstance(run, dict):
        rec["reason"] = "missing_fields"
        return rec
    run_id = str(run.get("id") or "").lower()
    game = str(run.get("game") or "").lower()
    category = run.get("category")
    cat = "" if category is None else str(category).lower()
    status_obj = run.get("status") if isinstance(run.get("status"), dict) else {}
    run_status = str(status_obj.get("status") or "")
    times = run.get("times") if isinstance(run.get("times"), dict) else {}
    primary = _canon_time(times.get("primary_t"))
    rec["observed_a"] = _clip_observed(run_status)
    rec["observed_b"] = _clip_observed(pin["player"])
    rec["observed_c"] = primary
    if run_id != pin["run"]:
        rec["outcome"] = "short"
        rec["reason"] = "run_mismatch"
        return rec
    if game != pin["game"]:
        rec["outcome"] = "short"
        rec["reason"] = "game_mismatch"
        return rec
    if pin["cat"] and cat != pin["cat"]:
        rec["outcome"] = "short"
        rec["reason"] = "category_mismatch"
        return rec
    if not _player_matches(run.get("players"), pin["player_kind"], pin["player"]):
        rec["outcome"] = "short"
        rec["reason"] = "player_mismatch"
        return rec
    if run_status == "rejected":
        rec["outcome"] = "short"
        rec["reason"] = "rejected"
        return rec
    if run_status == "new":
        if primary and _whole(times.get("primary_t")) is not None and _whole(times.get("primary_t")) > int(pin["under"]):
            rec["outcome"] = "short"
            rec["reason"] = "over_time"
            return rec
        rec["outcome"] = "short"
        rec["reason"] = "awaiting_verification"
        return rec
    if run_status != "verified":
        rec["outcome"] = "unreadable"
        rec["reason"] = "missing_fields"
        return rec
    if not primary or float(primary) <= 0:
        rec["outcome"] = "unreadable"
        rec["reason"] = "missing_fields"
        return rec
    if float(primary) > float(pin["under"]):
        rec["outcome"] = "short"
        rec["reason"] = "over_time"
        return rec
    rec["outcome"] = "clear"
    rec["reason"] = "verified_under_time"
    return rec


def _raid_name(pin: dict) -> str:
    if pin["kind"] == "guild":
        return pin["name"].replace("+", " ")
    return pin["name"]


def extract_raider(pin: dict, body, status: int) -> dict:
    rec = _blank(pin, "unreadable", "fetch_failed")
    if _status_gate(rec, status):
        return rec
    if isinstance(body, str) and len(body) > BODY_CAP:
        rec["reason"] = "body_too_large"
        return rec
    try:
        data = _load_json(body)
    except ValueError as exc:
        rec["reason"] = str(exc)
        return rec
    if "raid_progression" not in data and "statusCode" in data:
        try:
            code = int(data.get("statusCode") or 0)
        except Exception:
            code = 0
        if code == 404:
            rec["outcome"] = "absent"
            rec["reason"] = "not_found"
        else:
            rec["reason"] = "http_error"
        return rec
    name = data.get("name")
    region = data.get("region")
    if not isinstance(name, str) or not isinstance(region, str):
        rec["reason"] = "missing_fields"
        return rec
    want = _raid_name(pin)
    rec["observed_a"] = _clip_observed(name)
    rec["observed_b"] = "0"
    rec["observed_c"] = pin["diff"]
    if name.casefold() != want.casefold():
        rec["outcome"] = "short"
        rec["reason"] = "name_mismatch"
        return rec
    if region.casefold() != pin["region"]:
        rec["outcome"] = "short"
        rec["reason"] = "region_mismatch"
        return rec
    prog = data.get("raid_progression")
    if not isinstance(prog, dict):
        rec["reason"] = "missing_fields"
        return rec
    block = prog.get(pin["raid"])
    if not isinstance(block, dict):
        rec["outcome"] = "short"
        rec["reason"] = "raid_absent"
        return rec
    field = pin["diff"] + "_bosses_killed"
    killed = _whole(block.get(field))
    if killed is None:
        rec["observed_a"] = _clip_observed(block.get("summary"))
        rec["reason"] = "missing_fields"
        return rec
    rec["observed_a"] = _clip_observed(block.get("summary"))
    rec["observed_b"] = str(killed)
    if killed >= int(pin["kills"]):
        rec["outcome"] = "clear"
        rec["reason"] = "kills_met"
        return rec
    rec["outcome"] = "short"
    rec["reason"] = "kills_short"
    return rec


def _pgn_headers(body: str) -> dict:
    headers = {}
    count = 0
    for line in body.split("\n"):
        count += 1
        if count > 80:
            break
        stripped = line.strip()
        if not stripped:
            if headers:
                break
            continue
        match = _PGN_HEADER.match(stripped)
        if not match:
            if headers:
                break
            continue
        headers[match.group(1)] = match.group(2)
    return headers


def extract_lichess(pin: dict, body, status: int) -> dict:
    rec = _blank(pin, "unreadable", "fetch_failed")
    if _status_gate(rec, status):
        return rec
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8", errors="replace")
    text = str(body or "").replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        rec["reason"] = "empty_body"
        return rec
    if len(text) > BODY_CAP:
        rec["reason"] = "body_too_large"
        return rec
    headers = _pgn_headers(text)
    result = headers.get("Result", "")
    white = headers.get("White", "")
    black = headers.get("Black", "")
    if not result or not white or not black:
        rec["reason"] = "bad_pgn"
        return rec
    user = pin["lichess_user"].casefold()
    side = ""
    shown = ""
    if white.casefold() == user:
        side = "white"
        shown = white
    elif black.casefold() == user:
        side = "black"
        shown = black
    rec["observed_a"] = _clip_observed(result)
    rec["observed_b"] = side
    rec["observed_c"] = _clip_observed(shown)
    if not side:
        rec["outcome"] = "short"
        rec["reason"] = "player_absent"
        return rec
    if result == "*":
        rec["outcome"] = "short"
        rec["reason"] = "unfinished"
        return rec
    if result == "1/2-1/2":
        rec["outcome"] = "short"
        rec["reason"] = "drawn"
        return rec
    won = (result == "1-0" and side == "white") or (result == "0-1" and side == "black")
    lost = (result == "1-0" and side == "black") or (result == "0-1" and side == "white")
    if won:
        rec["outcome"] = "clear"
        rec["reason"] = "user_won"
        return rec
    if lost:
        rec["outcome"] = "short"
        rec["reason"] = "not_winner"
        return rec
    rec["reason"] = "bad_pgn"
    return rec


def extract_record(pin: dict, body, status: int) -> dict:
    if pin["authority"] == "speedrun":
        return extract_speedrun(pin, body, status)
    if pin["authority"] == "raiderio":
        return extract_raider(pin, body, status)
    if pin["authority"] == "lichess":
        return extract_lichess(pin, body, status)
    raise ValueError("bad_authority")


def records_equivalent(left: dict, right: dict) -> bool:
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    for field in DECISION_FIELDS:
        if str(left.get(field)) != str(right.get(field)):
            return False
    return True


def record_acceptable(record: dict, pin: dict) -> bool:
    if not isinstance(record, dict) or not isinstance(pin, dict):
        return False
    for field in DECISION_FIELDS:
        if not isinstance(record.get(field), str):
            return False
    if record["authority"] != pin["authority"] or record["source"] != pin["source"]:
        return False
    if record["outcome"] not in OUTCOMES:
        return False
    if not reason_fits(record["outcome"], record["reason"]):
        return False
    if len(record["observed_a"]) > MAX_OBSERVED:
        return False
    if len(record["observed_b"]) > MAX_OBSERVED or len(record["observed_c"]) > MAX_OBSERVED:
        return False
    return True


def read_allowed(status: str, deadline_at: str, now: int) -> bool:
    return status == "OPEN" and int(now) < int(deadline_at)


def pay_allowed(status: str) -> bool:
    return status == "SEALED"


def refund_allowed(status: str, deadline_at: str, now: int) -> bool:
    return status == "OPEN" and int(now) >= int(deadline_at)


def flags_after_consent(sender: str, sponsor: str, payee: str, sponsor_flag: str, payee_flag: str) -> tuple:
    sponsor_next = sponsor_flag
    payee_next = payee_flag
    if sender == sponsor:
        sponsor_next = "1"
    if sender == payee:
        payee_next = "1"
    return sponsor_next, payee_next


def unwind_ready(sponsor_flag: str, payee_flag: str) -> bool:
    return sponsor_flag == "1" and payee_flag == "1"


def apply_read(rec: dict, decision: dict, now: int) -> dict:
    if not record_acceptable(decision, {"authority": rec["authority"], "source": rec["source"]}):
        raise ValueError("record_not_for_quest")
    rec["last_outcome"] = decision["outcome"]
    rec["last_reason"] = decision["reason"]
    rec["observed_a"] = decision["observed_a"]
    rec["observed_b"] = decision["observed_b"]
    rec["observed_c"] = decision["observed_c"]
    rec["checked_at"] = str(int(now))
    if decision["outcome"] == "clear":
        rec["status"] = "SEALED"
    return rec

# RULES_END


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


class Wayseal(gl.Contract):
    quest_count: u256
    quests: TreeMap[str, str]
    version: str
    title: str

    def __init__(self):
        self.quest_count = u256(0)
        self.version = VERSION
        self.title = "Wayseal"

    @gl.public.view
    def get_meta(self) -> dict[str, str]:
        return {
            "title": self.title,
            "version": self.version,
            "quest_count": str(self.quest_count),
            "primitive": "quest-completion-board",
            "category": "gaming",
            "tag": "quest-completion",
            "llm_rule": "none",
            "source_rule": "contract_built_https_only",
            "edit_rule": "spec_frozen_at_post",
            "pay_rule": "sealed_clear_only",
            "refund_rule": "deadline_while_open",
            "unwind_rule": "sponsor_and_payee_consent_while_open",
            "fail_rule": "unreadable_does_not_seal",
            "authorities": ",".join(AUTHORITIES),
            "min_escrow_wei": str(MIN_ESCROW_WEI),
            "min_deadline_secs": str(MIN_DEADLINE_SECS),
            "max_deadline_secs": str(MAX_DEADLINE_SECS),
        }

    @gl.public.view
    def describe(self) -> dict[str, str]:
        return {
            "name": "Wayseal",
            "problem": "A quest bounty usually pays on a screenshot or a Discord claim. Wayseal pays only when the official public record shows the clear.",
            "speedrun": "Validators re-fetch the speedrun.com run. Verified, matching pins, and at or under the time ceiling seals the pot.",
            "raiderio": "Validators re-fetch Raider.IO raid progression for a character or a guild. The kill count must meet the pin.",
            "lichess": "Validators re-fetch the Lichess game. The pinned user must be the winner.",
            "pays_on": "status SEALED, via pay, to the hunter pinned when the quest was posted",
            "refunds_on": "deadline passed while the quest is still OPEN, to the steward",
            "unreadable": "does not seal and does not refund before the deadline",
            "llm": "not used",
            "not_accepted": "a URL chosen by the steward",
        }

    @gl.public.view
    def get_quest_count(self) -> u256:
        return self.quest_count

    @gl.public.view
    def get_quest(self, quest_id: str) -> str:
        rec = self._read(quest_id)
        if rec is None:
            return json.dumps({"error": "quest_not_found", "quest_id": str(quest_id)})
        return json.dumps(rec, sort_keys=True)

    @gl.public.view
    def list_quests(self, offset: u256, limit: u256) -> typing.Any:
        off = max(0, int(offset))
        lim = int(limit)
        if lim <= 0:
            lim = 10
        if lim > 20:
            lim = 20
        total = int(self.quest_count)
        out = []
        idx = total - 1 - off
        while idx >= 0 and len(out) < lim:
            key = str(idx)
            if key in self.quests:
                out.append(self.quests[key])
            idx -= 1
        return out

    @gl.public.view
    def preview_spec(self, spec: str) -> str:
        try:
            pin = parse_spec(spec or "")
        except ValueError as exc:
            return json.dumps({"error": str(exc)})
        return json.dumps(
            {
                "authority": pin["authority"],
                "source": pin["source"],
                "spec": pin["spec"],
                "summary": preview_summary(pin),
            },
            sort_keys=True,
        )

    @gl.public.write.payable
    def post_quest(self, title: str, note: str, payee: str, deadline_secs: str, spec: str) -> str:
        try:
            pin = parse_spec(spec or "")
            title_text = clip_text(title, MAX_TITLE, "bad_title", True, 2)
            note_text = clip_text(note, MAX_NOTE, "bad_note", False, 0)
            payee_addr = normalize_address(payee)
            secs = parse_deadline(deadline_secs)
        except ValueError as exc:
            raise Exception(str(exc))
        escrow = int(gl.message.value)
        if escrow < MIN_ESCROW_WEI:
            raise Exception("escrow_too_small")
        now = _now_ts()
        quest_id = str(int(self.quest_count))
        rec = {
            "quest_id": quest_id,
            "status": "OPEN",
            "title": title_text,
            "note": note_text,
            "sponsor": self._sender(),
            "payee": payee_addr,
            "escrow_wei": str(escrow),
            "opened_at": str(now),
            "deadline_at": str(now + secs),
            "spec": pin["spec"],
            "source": pin["source"],
            "authority": pin["authority"],
            "last_outcome": "",
            "last_reason": "posted",
            "observed_a": "",
            "observed_b": "",
            "observed_c": "",
            "checked_at": "",
            "sponsor_unwind": "0",
            "payee_unwind": "0",
            "settlement_basis": "",
        }
        self._write(rec)
        self.quest_count = u256(int(self.quest_count) + 1)
        return json.dumps(
            {"quest_id": quest_id, "status": "OPEN", "escrow_wei": str(escrow), "source": pin["source"]},
            sort_keys=True,
        )

    @gl.public.write
    def read_record(self, quest_id: str) -> str:
        self._reject_value()
        rec = self._require(quest_id)
        now = _now_ts()
        if not read_allowed(rec["status"], rec["deadline_at"], now):
            if rec["status"] != "OPEN":
                raise Exception("not_open")
            raise Exception("deadline_passed")
        try:
            pin = parse_spec(rec["spec"])
        except ValueError as exc:
            raise Exception(str(exc))
        if pin["source"] != rec["source"] or pin["authority"] != rec["authority"]:
            raise Exception("spec_drift")
        decision = self._consensus_record(pin)
        try:
            apply_read(rec, decision, now)
        except ValueError as exc:
            raise Exception(str(exc))
        self._write(rec)
        return json.dumps(
            {
                "quest_id": rec["quest_id"],
                "status": rec["status"],
                "outcome": decision["outcome"],
                "reason": decision["reason"],
            },
            sort_keys=True,
        )

    @gl.public.write
    def pay(self, quest_id: str) -> str:
        self._reject_value()
        rec = self._require(quest_id)
        if not pay_allowed(rec["status"]):
            raise Exception("not_sealed")
        self._finish(rec, "PAID", "sealed_clear", rec["payee"])
        return "PAID"

    @gl.public.write
    def refund(self, quest_id: str) -> str:
        self._reject_value()
        rec = self._require(quest_id)
        now = _now_ts()
        if not refund_allowed(rec["status"], rec["deadline_at"], now):
            if rec["status"] != "OPEN":
                raise Exception("not_open")
            raise Exception("deadline_open")
        self._finish(rec, "REFUNDED", "deadline_passed", rec["sponsor"])
        return "REFUNDED"

    @gl.public.write
    def consent_unwind(self, quest_id: str) -> str:
        self._reject_value()
        rec = self._require(quest_id)
        if rec["status"] != "OPEN":
            raise Exception("not_open")
        sender = self._sender()
        if sender != rec["sponsor"] and sender != rec["payee"]:
            raise Exception("not_party")
        sponsor_flag, payee_flag = flags_after_consent(
            sender,
            rec["sponsor"],
            rec["payee"],
            rec["sponsor_unwind"],
            rec["payee_unwind"],
        )
        rec["sponsor_unwind"] = sponsor_flag
        rec["payee_unwind"] = payee_flag
        rec["last_reason"] = "consent"
        self._write(rec)
        return json.dumps(
            {
                "quest_id": rec["quest_id"],
                "sponsor_unwind": rec["sponsor_unwind"],
                "payee_unwind": rec["payee_unwind"],
            },
            sort_keys=True,
        )

    @gl.public.write
    def unwind(self, quest_id: str) -> str:
        self._reject_value()
        rec = self._require(quest_id)
        if rec["status"] != "OPEN":
            raise Exception("not_open")
        if not unwind_ready(rec["sponsor_unwind"], rec["payee_unwind"]):
            raise Exception("consent_incomplete")
        self._finish(rec, "UNWOUND", "mutual_unwind", rec["sponsor"])
        return "UNWOUND"

    def _finish(self, rec: dict, status: str, basis: str, payee: str) -> None:
        amount = int(rec["escrow_wei"])
        rec["escrow_wei"] = "0"
        rec["status"] = status
        rec["settlement_basis"] = basis
        rec["last_reason"] = basis
        self._write(rec)
        self._pay(payee, amount)

    def _consensus_record(self, pin: dict) -> dict:
        frozen = dict(pin)

        def leader_fn():
            return _fetch_record(frozen)

        def validator_fn(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            proposed = leader_result.calldata
            if not record_acceptable(proposed, frozen):
                return False
            try:
                mine = leader_fn()
            except Exception:
                return False
            return records_equivalent(proposed, mine)

        payload = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        if not record_acceptable(payload, frozen):
            raise Exception("invalid_consensus_payload")
        return payload

    def _read(self, quest_id: str):
        key = str(quest_id).strip()
        if key not in self.quests:
            return None
        try:
            rec = json.loads(self.quests[key])
        except Exception:
            return None
        if not isinstance(rec, dict):
            return None
        return rec

    def _require(self, quest_id: str) -> dict:
        rec = self._read(quest_id)
        if rec is None:
            raise Exception("quest_not_found")
        return rec

    def _write(self, rec: dict) -> None:
        self.quests[str(rec["quest_id"])] = json.dumps(rec, sort_keys=True)

    def _sender(self) -> str:
        return gl.message.sender_address.as_hex.lower()

    def _reject_value(self) -> None:
        if int(gl.message.value) != 0:
            raise Exception("unexpected_value")

    def _pay(self, to_hex: str, amount: int) -> None:
        if int(amount) <= 0 or not to_hex:
            return
        _Recipient(Address(to_hex)).emit_transfer(value=u256(int(amount)))


def _now_ts() -> int:
    return int(time.time())


def _fetch_record(pin: dict) -> dict:
    try:
        status, body = _http_get(pin["source"])
        return extract_record(pin, body, status)
    except Exception:
        return _blank(pin, "unreadable", "fetch_failed")


def _http_get(url: str) -> tuple:
    try:
        res = gl.nondet.web.get(url)
    except Exception:
        return 0, ""
    if isinstance(res, str):
        return 200, res
    if isinstance(res, (bytes, bytearray)):
        return 200, res.decode("utf-8", errors="replace")
    if isinstance(res, dict):
        status = int(res.get("status_code") or res.get("status") or 200)
        raw = res.get("body", "")
    else:
        status = int(getattr(res, "status_code", 200) or 200)
        raw = getattr(res, "body", b"")
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", errors="replace")
    text = str(raw or "")
    if status >= 400 and text[:1] not in ("{", "["):
        return status, ""
    return status, text
