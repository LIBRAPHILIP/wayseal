# Wayseal

Gaming quest completion. GenLayer holds the pot and reads the official record.

## Problem

A quest bounty is a promise to pay when a clear happens outside the contract: a verified speedrun, a raid boss, a won game. The usual proof is a screenshot or a chat message. The organizer can move the deadline, change the rule, or pay a friend. The player cannot show a third party that the public record, and only the public record, released the funds.

Wayseal is that third party. The steward picks a record the contract knows how to build. The GEN sits in the contract. Validators fetch the record themselves. The hunter named at the start is paid only after they agree the record is a clear.

## What a quest is

One line, parsed by the contract. The steward does not choose the URL.

```
speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000 cat nxd1rk8q
raid guild us illidan Liquid tier-mn-1 mythic 9
raid character us area-52 Max the-venomous-abyss mythic 1
lichess q7ZvsdUF user Lance5500
```

`u:` is a speedrun.com user id. `g:` is a guest name. A guild name with a space is written with `+` (`Clear+Water`). Lichess game ids keep their case.

## Outcomes

| Outcome | Meaning | Money |
| --- | --- | --- |
| `clear` | The pinned rule holds on the official record | Status becomes `SEALED`. `pay` sends the pot to the hunter. |
| `short` | The page was read and the rule does not hold yet | Stays `OPEN`. Read it again before the deadline. |
| `absent` | The record is not found | Stays `OPEN`. |
| `unreadable` | The page could not be turned into a decision | Stays `OPEN`. This is not a refund. |

`short` is the useful waiting state. A speedrun submitted as `new` can be read again after it is verified. A raid at 3 of 8 kills can be read again after the next boss. A deadline that passes first refunds the steward, so a late clear does not pay.

## Why this is not an LLM judge

The authorities already publish structured records. Asking a model "did they look like they finished" would add a second opinion the quest does not need, and validators would be comparing prose. Wayseal compares seven strings: authority, source, outcome, reason, and three short observations (status or summary, player or kill count, time or difficulty or color).

## Accounts

The app talks to GenLayer from the browser. Studionet can fund an ephemeral account. A wallet on Studionet, Bradbury, or a local Studio works the same way. Reads use the public RPC. Writes quote the Studio fee, then wait until the receipt is decided, and show the consensus round, with appeal and finalize when the network offers them.

The Studionet board is [`0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC`](https://explorer-studio.genlayer.com/address/0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC). The page loads that address from `src/deployed.json`. Quest 0 on that board is `PAID`.

## What this is not

It is not a leaderboard, a tournament bracket, or a place to paste a proof URL. It does not score creativity. It does not move GEN because a form checkbox was ticked.
