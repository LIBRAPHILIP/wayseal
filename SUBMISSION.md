# Wayseal — portal submission

Type 41 project. Primary tag **Gaming**. Tag 1 **Quest Completion**.

## What it does

Wayseal is a quest board. A steward escrows GEN against one official gaming record. GenLayer validators re-fetch that record. The pinned hunter is paid only when the record is a clear.

## The problem it solves

Quest payouts depend on a fact that lives on someone else's site: a verified speedrun, a raid clear, a won game. Screenshots and chat claims are easy to fake, and the organizer who holds the pot can change the rule. Wayseal freezes the rule at deposit and pays from the contract only after an independent re-read. It is not a better model answer. The model is not called.

## How to use it

1. Open the live app and create an ephemeral Studionet account, or connect a wallet.
2. Use **Verified speedrun** or **Mythic raid clear**. Check the contract URL.
3. Post at least 0.01 GEN.
4. Read the record and wait for the accepted receipt.
5. Pay the hunter once the quest is sealed.

Details: `HOW_TO_DEMO.md`, `docs/PROJECT.md`, `docs/CONSENSUS.md`.

## Evidence

- GitHub: https://github.com/LIBRAPHILIP/wayseal
- Live app: published on Vercel after this contract (see the production URL in the repository README)
- Contract: `0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC`
- Explorer: https://explorer-studio.genlayer.com/address/0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC
- Deploy tx: `0xb2c729742ba35f31978fc99fb162f4d40d1f458d4838f3c17e8144810b9b70cb`
- Network: Studionet, chain 61999
- Version: `1.0.0-wayseal`
- `get_meta.category` = `gaming`
- `get_meta.tag` = `quest-completion`
- `get_meta.llm_rule` = `none`
- `get_meta.pay_rule` = `sealed_clear_only`

## Authorities

| Record | Clear when |
| --- | --- |
| speedrun.com run API | `status` is `verified`, pins match, `primary_t` is at or under the ceiling |
| Raider.IO character or guild raid progression | boss kills on that difficulty are at least the pin |
| Lichess game export | the pinned user won |

The contract builds every URL. A user-supplied page is rejected.

## Live clear

Quest 0 on the address above was posted, read, and paid on Studionet.

- Spec: `speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000`
- Post: `0x3d7e1d89b77c34386e07298eef1e7c9f1b001b3c7f3ea420940ad4d4cf8176be`
- Read: `0x667c98b8e85eb5e35fcd1f99b69c0440d47f05b930e35d6a52cca97748e8d94f` — `SEALED`, `verified_under_time`
- Pay: `0x8edf6d4e515777cfd1d944ebee4ea7b1574c23a46157221064e22aa37f8abc8d` — `PAID`, `sealed_clear`, escrow 0
- Hunter `0xC631646DBBF90Dceab267a618Fc464D488b1E872` holds the 0.02 GEN pot on top of the Studio fund.

`npm run demo:studionet` then paid quest 1 the same way. The hunter balance rose by exactly `20000000000000000` wei. Receipts are in `deployments/live-check.json`.
