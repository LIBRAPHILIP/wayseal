# Wayseal

Wayseal is a quest-completion board on GenLayer. A steward escrows GEN for one public clear. Validators re-fetch a URL the contract builds. The hunter is paid only when that official record is a clear.

The page cannot mark a quest complete. There is no model in the loop. A screenshot is not evidence.

Primary tag: **Gaming**. Tag 1: **Quest Completion**.

## Live

| | |
| --- | --- |
| App | Published from this repo with `npx vercel --prod` |
| Contract | [`0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC`](https://explorer-studio.genlayer.com/address/0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC) |
| Network | Studionet, chain 61999 |
| Deploy | [`0xb2c729742ba35f31978fc99fb162f4d40d1f458d4838f3c17e8144810b9b70cb`](https://explorer-studio.genlayer.com/tx/0xb2c729742ba35f31978fc99fb162f4d40d1f458d4838f3c17e8144810b9b70cb) |

Quest 0 is paid. The read sealed on `verified_under_time` for speedrun.com run `90y6pm7e`, and `pay` moved 0.02 GEN to the pinned hunter. See `SUBMISSION.md`.

## The trust problem

Community quests, speedrun bounties, and raid pots pay when someone says the clear happened. The person who holds the pot can also edit the rules after the fact. Wayseal freezes the rule when the GEN is deposited:

- **Speedrun.** [speedrun.com](https://www.speedrun.com/api/v1) must show the pinned run as `verified`, for the pinned game, player, and optional category, at or under a time ceiling. A run that is still `new` stays open and can be read again after the examiner verifies it.
- **Raid.** [Raider.IO](https://raider.io/api) must show at least the required boss kills for a character or a guild, on the pinned raid and difficulty.
- **Lichess.** The [game export](https://lichess.org/api) must show the pinned user as the winner. A draw does not seal.

An unreadable page does not seal the pot and does not refund it before the deadline. If validators disagree on the decision fields, the read reverts.

## Use the app

1. Open the deployed app (or `npm run dev`).
2. On Studionet, create an ephemeral account. The app asks Studio to fund it. Or connect a wallet.
3. Pick a template. **Verified speedrun** and **Mythic raid clear** are records that clear today. The other three are records that must stay short.
4. Check with the contract. Confirm the URL. Post at least 0.01 GEN, with a deadline of at least two minutes.
5. **Read record.** Wait until the receipt is accepted. The dock shows the consensus round.
6. If the status is `SEALED`, **Pay hunter**. The pot moves only on that call.

`pay` sends the escrow to the hunter pinned at post. After the deadline, anyone can refund an open quest to the steward. Both parties can consent to unwind while the quest is still open. A seal cannot be unwound.

## Develop

```bash
npm install
npm test
python -m unittest tests.test_rules
npm run dev
npm run deploy:studionet
npm run demo:studionet
```

The deploy key is written to `deploy/deployer.local.json` and is gitignored. Studionet chain id is 61999. The contract depends on `py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6`.

## Contract

`contracts/wayseal.py`

| Call | What it does |
| --- | --- |
| `post_quest` | Payable. Freezes the spec, the hunter, and the deadline. Status `OPEN`. |
| `read_record` | Validators re-fetch the contract URL. A `clear` moves the quest to `SEALED`. |
| `pay` | Pays the hunter. Only from `SEALED`. |
| `refund` | Returns the pot to the steward after the deadline, while still `OPEN`. |
| `consent_unwind` / `unwind` | Both parties agree to return the pot before a seal. |

Views: `get_meta`, `describe`, `get_quest`, `list_quests`, `preview_spec`.

## Docs

- [What it is](docs/PROJECT.md)
- [How a round agrees](docs/CONSENSUS.md)
- [Demo clicks](HOW_TO_DEMO.md)
- [Submission notes](SUBMISSION.md)
