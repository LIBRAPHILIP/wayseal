"""Rule tests for the pure section of contracts/wayseal.py."""

import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "contracts" / "wayseal.py").read_text(encoding="utf-8")
START = SOURCE.index("# RULES_START\n") + len("# RULES_START\n")
END = SOURCE.index("# RULES_END")
NS = {}
exec(SOURCE[START:END], NS)

parse_spec = NS["parse_spec"]
preview_summary = NS["preview_summary"]
extract_record = NS["extract_record"]
records_equivalent = NS["records_equivalent"]
record_acceptable = NS["record_acceptable"]
apply_read = NS["apply_read"]
read_allowed = NS["read_allowed"]
pay_allowed = NS["pay_allowed"]
refund_allowed = NS["refund_allowed"]
flags_after_consent = NS["flags_after_consent"]
unwind_ready = NS["unwind_ready"]
reason_fits = NS["reason_fits"]
VERSION = NS["VERSION"]
BODY_CAP = NS["BODY_CAP"]

SPEEDRUN = "speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000"
SPEEDRUN_CAT = SPEEDRUN + " cat nxd1rk8q"
SPEEDRUN_URL = "https://www.speedrun.com/api/v1/runs/90y6pm7e"
RAID = "raid guild us illidan Liquid tier-mn-1 mythic 9"
RAID_URL = (
    "https://raider.io/api/v1/guilds/profile?region=us&realm=illidan&name=Liquid"
    "&fields=raid_progression:tier-mn-1"
)
CHAR = "raid character us area-52 Max the-venomous-abyss mythic 1"
CHAR_URL = (
    "https://raider.io/api/v1/characters/profile?region=us&realm=area-52&name=Max"
    "&fields=raid_progression:the-venomous-abyss"
)
LICHESS = "lichess q7ZvsdUF user Lance5500"
LICHESS_URL = "https://lichess.org/game/export/q7ZvsdUF"
SPONSOR = "0x" + ("11" * 20)
HUNTER = "0x" + ("22" * 20)


def speedrun_body(**overrides):
    run = {
        "id": "90y6pm7e",
        "game": "29d30dlp",
        "category": "nxd1rk8q",
        "status": {"status": "verified"},
        "players": [{"rel": "user", "id": "61xymxr9"}],
        "times": {"primary_t": 5421},
    }
    run.update(overrides)
    return {"data": run}


def raid_body(name="Liquid", region="us", summary="9/9 M", killed=9, raid="tier-mn-1"):
    return {
        "name": name,
        "region": region,
        "raid_progression": {
            raid: {
                "summary": summary,
                "normal_bosses_killed": killed,
                "heroic_bosses_killed": killed,
                "mythic_bosses_killed": killed,
            }
        },
    }


def pgn(white, black, result):
    return '[White "%s"]\n[Black "%s"]\n[Result "%s"]\n\n1. e4 e5\n' % (white, black, result)


def quest_from(spec):
    pin = parse_spec(spec)
    return {
        "status": "OPEN",
        "authority": pin["authority"],
        "source": pin["source"],
        "spec": pin["spec"],
        "last_outcome": "",
        "last_reason": "posted",
        "observed_a": "",
        "observed_b": "",
        "observed_c": "",
        "checked_at": "",
    }


class SpecTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(VERSION, "1.0.0-wayseal")

    def test_speedrun_url_is_contract_built(self):
        pin = parse_spec("  Speedrun   90Y6PM7E  game  29D30DLP player U:61XYMXR9 under 6000 ")
        self.assertEqual(pin["spec"], SPEEDRUN)
        self.assertEqual(pin["source"], SPEEDRUN_URL)
        self.assertNotIn("?", pin["source"])
        self.assertTrue(pin["source"].startswith("https://www.speedrun.com/"))

    def test_speedrun_category(self):
        pin = parse_spec(SPEEDRUN_CAT)
        self.assertEqual(pin["cat"], "nxd1rk8q")
        self.assertEqual(pin["source"], SPEEDRUN_URL)
        self.assertIn("category nxd1rk8q", preview_summary(pin))

    def test_guest_player(self):
        pin = parse_spec("speedrun 90y6pm7e game 29d30dlp player g:Alex under 120")
        self.assertEqual(pin["player_kind"], "guest")
        self.assertEqual(pin["player"], "Alex")
        self.assertTrue(pin["spec"].endswith("player g:Alex under 120"))

    def test_raid_urls(self):
        guild = parse_spec("raid GUILD US Illidan Liquid Tier-MN-1 MYTHIC 9")
        self.assertEqual(guild["spec"], RAID)
        self.assertEqual(guild["source"], RAID_URL)
        character = parse_spec(CHAR)
        self.assertEqual(character["source"], CHAR_URL)
        spaced = parse_spec("raid guild eu twisting-nether Clear+Water tier-mn-1 heroic 2")
        self.assertIn("name=Clear%20Water", spaced["source"])
        self.assertNotIn("+", spaced["source"])
        self.assertIn("Clear Water", preview_summary(spaced))

    def test_lichess_preserves_game_id_case(self):
        pin = parse_spec("lichess q7ZvsdUF user Lance5500")
        self.assertEqual(pin["spec"], LICHESS)
        self.assertEqual(pin["source"], LICHESS_URL)
        self.assertEqual(preview_summary(pin), "Lance5500 won Lichess game q7ZvsdUF")

    def test_rejects_hostile_specs(self):
        samples = [
            "",
            "https://example.com",
            "speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000 extra",
            "speedrun ../secret game 29d30dlp player u:61xymxr9 under 6000",
            "speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 0",
            "speedrun 90y6pm7e game 29d30dlp player nope under 10",
            "raid guild us illidan Liquid tier-mn-1 mythic 0",
            "raid guild us illidan Liquid&x=1 tier-mn-1 mythic 1",
            "raid guild us ../illidan Liquid tier-mn-1 mythic 1",
            "raid guild zz illidan Liquid tier-mn-1 mythic 1",
            "raid guild us illidan +Liquid tier-mn-1 mythic 1",
            "raid character us area-52 Max the-venomous-abyss mythic 1\nraid guild us illidan Liquid tier-mn-1 mythic 1",
            "lichess q7ZvsdUF user Lance5500 extra",
            "lichess ../../etc user Lance5500",
            "fact npm left-pad 1.3.0",
        ]
        for sample in samples:
            with self.assertRaises(ValueError, msg=sample):
                parse_spec(sample)


class SpeedrunTests(unittest.TestCase):
    def test_verified_under_time_is_clear(self):
        pin = parse_spec(SPEEDRUN_CAT)
        rec = extract_record(pin, speedrun_body(), 200)
        self.assertEqual(rec["outcome"], "clear")
        self.assertEqual(rec["reason"], "verified_under_time")
        self.assertEqual(rec["observed_c"], "5421")
        self.assertEqual(rec["source"], SPEEDRUN_URL)

    def test_fractional_time_canonicalizes(self):
        pin = parse_spec(SPEEDRUN)
        rec = extract_record(pin, speedrun_body(times={"primary_t": 5421.0}), 200)
        self.assertEqual(rec["observed_c"], "5421")
        self.assertEqual(rec["outcome"], "clear")

    def test_over_time_does_not_clear(self):
        pin = parse_spec("speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 1000")
        rec = extract_record(pin, speedrun_body(), 200)
        self.assertEqual(rec["outcome"], "short")
        self.assertEqual(rec["reason"], "over_time")

    def test_awaiting_verification(self):
        pin = parse_spec(SPEEDRUN)
        rec = extract_record(pin, speedrun_body(status={"status": "new"}), 200)
        self.assertEqual(rec["reason"], "awaiting_verification")
        self.assertEqual(rec["outcome"], "short")

    def test_rejected_and_mismatches(self):
        pin = parse_spec(SPEEDRUN_CAT)
        self.assertEqual(extract_record(pin, speedrun_body(status={"status": "rejected"}), 200)["reason"], "rejected")
        self.assertEqual(extract_record(pin, speedrun_body(game="aaaaaaaa"), 200)["reason"], "game_mismatch")
        self.assertEqual(extract_record(pin, speedrun_body(category="bbbbbbbb"), 200)["reason"], "category_mismatch")
        self.assertEqual(
            extract_record(pin, speedrun_body(players=[{"rel": "user", "id": "zzzzzzzz"}]), 200)["reason"],
            "player_mismatch",
        )
        self.assertEqual(extract_record(pin, speedrun_body(id="zzzzzzzz"), 200)["reason"], "run_mismatch")

    def test_guest_match_is_casefold(self):
        pin = parse_spec("speedrun 90y6pm7e game 29d30dlp player g:Alex under 6000")
        body = speedrun_body(players=[{"rel": "guest", "name": "alex"}])
        self.assertEqual(extract_record(pin, body, 200)["outcome"], "clear")

    def test_absent_and_unreadable(self):
        pin = parse_spec(SPEEDRUN)
        self.assertEqual(extract_record(pin, "", 404)["reason"], "not_found")
        self.assertEqual(extract_record(pin, "nope", 200)["reason"], "not_json")
        self.assertEqual(extract_record(pin, {"data": {}}, 200)["reason"], "run_mismatch")
        self.assertEqual(extract_record(pin, speedrun_body(times={"primary_t": 0}), 200)["reason"], "missing_fields")
        huge = "{" + ("x" * (BODY_CAP + 5))
        self.assertEqual(extract_record(pin, huge, 200)["reason"], "body_too_large")


class RaiderTests(unittest.TestCase):
    def test_guild_clear(self):
        pin = parse_spec(RAID)
        rec = extract_record(pin, raid_body(), 200)
        self.assertEqual(rec["outcome"], "clear")
        self.assertEqual(rec["reason"], "kills_met")
        self.assertEqual(rec["observed_a"], "9/9 M")
        self.assertEqual(rec["observed_b"], "9")

    def test_spaced_guild_name(self):
        pin = parse_spec("raid guild eu twisting-nether Clear+Water tier-mn-1 heroic 2")
        body = raid_body(name="Clear Water", region="eu", killed=2, raid="tier-mn-1")
        self.assertEqual(extract_record(pin, body, 200)["outcome"], "clear")

    def test_short_progress(self):
        pin = parse_spec(CHAR)
        body = raid_body(name="Max", region="us", summary="", killed=0, raid="the-venomous-abyss")
        rec = extract_record(pin, body, 200)
        self.assertEqual(rec["outcome"], "short")
        self.assertEqual(rec["reason"], "kills_short")
        self.assertEqual(rec["observed_b"], "0")

    def test_missing_raid_name_and_region(self):
        pin = parse_spec(RAID)
        self.assertEqual(extract_record(pin, raid_body(raid="other-raid"), 200)["reason"], "raid_absent")
        self.assertEqual(extract_record(pin, raid_body(name="Other"), 200)["reason"], "name_mismatch")
        self.assertEqual(extract_record(pin, raid_body(region="eu"), 200)["reason"], "region_mismatch")

    def test_status_code_payload(self):
        pin = parse_spec(CHAR)
        rec = extract_record(pin, {"statusCode": 404, "error": "Not Found"}, 200)
        self.assertEqual(rec["outcome"], "absent")
        self.assertEqual(rec["reason"], "not_found")


class LichessTests(unittest.TestCase):
    def test_win_draw_loss_and_unfinished(self):
        pin = parse_spec("lichess q7ZvsdUF user Ada")
        self.assertEqual(extract_record(pin, pgn("Ada", "Bob", "1-0"), 200)["reason"], "user_won")
        self.assertEqual(extract_record(pin, pgn("ada", "Bob", "1-0"), 200)["outcome"], "clear")
        self.assertEqual(extract_record(pin, pgn("Ada", "Bob", "0-1"), 200)["reason"], "not_winner")
        self.assertEqual(extract_record(pin, pgn("Ada", "Bob", "1/2-1/2"), 200)["reason"], "drawn")
        self.assertEqual(extract_record(pin, pgn("Ada", "Bob", "*"), 200)["reason"], "unfinished")
        black = parse_spec("lichess q7ZvsdUF user Bob")
        self.assertEqual(extract_record(black, pgn("Ada", "Bob", "0-1"), 200)["outcome"], "clear")

    def test_player_absent_and_bad_pgn(self):
        pin = parse_spec(LICHESS)
        self.assertEqual(extract_record(pin, pgn("Ada", "Bob", "1-0"), 200)["reason"], "player_absent")
        self.assertEqual(extract_record(pin, "<html>nope</html>", 200)["reason"], "bad_pgn")
        self.assertEqual(extract_record(pin, "", 404)["reason"], "not_found")


class LifecycleTests(unittest.TestCase):
    def test_only_a_clear_seals(self):
        rec = quest_from(SPEEDRUN)
        pin = parse_spec(SPEEDRUN)
        short = extract_record(pin, speedrun_body(status={"status": "new"}), 200)
        apply_read(rec, short, 100)
        self.assertEqual(rec["status"], "OPEN")
        self.assertEqual(rec["last_reason"], "awaiting_verification")
        clear = extract_record(pin, speedrun_body(), 200)
        apply_read(rec, clear, 200)
        self.assertEqual(rec["status"], "SEALED")
        self.assertTrue(pay_allowed(rec["status"]))
        self.assertFalse(refund_allowed(rec["status"], "999", 5000))
        self.assertFalse(read_allowed(rec["status"], "999", 50))

    def test_deadline_blocks_read_and_opens_refund(self):
        self.assertTrue(read_allowed("OPEN", "1000", 999))
        self.assertFalse(read_allowed("OPEN", "1000", 1000))
        self.assertTrue(refund_allowed("OPEN", "1000", 1000))
        self.assertFalse(refund_allowed("OPEN", "1000", 999))
        self.assertFalse(pay_allowed("OPEN"))

    def test_validators_must_agree_on_decision_fields(self):
        pin = parse_spec(RAID)
        left = extract_record(pin, raid_body(), 200)
        right = extract_record(pin, raid_body(), 200)
        self.assertTrue(records_equivalent(left, right))
        self.assertTrue(record_acceptable(left, pin))
        right["outcome"] = "short"
        right["reason"] = "kills_short"
        self.assertFalse(records_equivalent(left, right))

    def test_reason_table_rejects_a_clear_with_a_short_reason(self):
        self.assertTrue(reason_fits("clear", "user_won"))
        self.assertFalse(reason_fits("clear", "drawn"))
        self.assertFalse(reason_fits("short", "kills_met"))

    def test_unwind_needs_both_parties_until_they_are_the_same_account(self):
        sponsor_flag, payee_flag = flags_after_consent(SPONSOR, SPONSOR, HUNTER, "0", "0")
        self.assertEqual((sponsor_flag, payee_flag), ("1", "0"))
        self.assertFalse(unwind_ready(sponsor_flag, payee_flag))
        sponsor_flag, payee_flag = flags_after_consent(HUNTER, SPONSOR, HUNTER, sponsor_flag, payee_flag)
        self.assertTrue(unwind_ready(sponsor_flag, payee_flag))
        both, both_payee = flags_after_consent(SPONSOR, SPONSOR, SPONSOR, "0", "0")
        self.assertTrue(unwind_ready(both, both_payee))

    def test_stored_spec_round_trips(self):
        for spec in (SPEEDRUN, SPEEDRUN_CAT, RAID, CHAR, LICHESS):
            pin = parse_spec(spec)
            again = parse_spec(pin["spec"])
            self.assertEqual(again["source"], pin["source"])
            self.assertEqual(again["spec"], pin["spec"])
            blob = json.dumps(pin, sort_keys=True)
            self.assertNotIn("http://", blob)


if __name__ == "__main__":
    unittest.main()
