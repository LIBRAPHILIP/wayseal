# Demo Wayseal

Studionet, chain 61999. Test GEN only.

## Click path

1. Open https://wayseal-six.vercel.app. The health line should show Studionet.
2. Click **Ephemeral account**. Wait until the dock says the account is funded. The hunter field fills with that address.
3. Leave **Verified speedrun** selected. The spec line is:

   `speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000 cat nxd1rk8q`

4. Click **Check with the contract**. The summary must name that run, and the source must be `https://www.speedrun.com/api/v1/runs/90y6pm7e`.
5. Set the deadline to **1 hour** and the escrow to **0.02**. Click **Post quest**.
6. Watch the dock: submitting, then consensus (rounds and votes), then accepted. The new quest appears as `OPEN`.
7. Click **Read record**. This round fetches speedrun.com. When it is accepted, the quest is `SEALED` with reason `verified_under_time`.
8. Click **Pay hunter**. The status becomes `PAID`, the escrow shows 0, and the basis is `sealed_clear`.

## A clear that must not pay

Switch the template to **Under the real time** (ceiling 1000 seconds) or **Drawn chess game** and post a second quest. **Read record** stays `OPEN` with `over_time` or `drawn`. Pay is not offered.

## Script

After `npm run deploy:studionet`:

```bash
npm run demo:studionet
npm run demo:studionet -- raid
```

`speedrun` posts the Vice City run, reads it, and pays a fresh hunter 0.02 GEN. `raid` does the same for Liquid's 9/9 mythic record on Raider.IO. The script writes `deployments/live-check.json` and exits non-zero if the pot does not move.

The deploy key and the hunter key stay in gitignored `deploy/*.local.json`.

## Recorded clear

On `0x70C76851F3dFD69d1418ed004DFc69F4411e8fAC`, quest 0 sealed and paid:

- Post `0x3d7e1d89b77c34386e07298eef1e7c9f1b001b3c7f3ea420940ad4d4cf8176be`
- Read `0x667c98b8e85eb5e35fcd1f99b69c0440d47f05b930e35d6a52cca97748e8d94f` (`SEALED`, `verified_under_time`)
- Pay `0x8edf6d4e515777cfd1d944ebee4ea7b1574c23a46157221064e22aa37f8abc8d` (`PAID`, `sealed_clear`)

The hunter balance includes that 0.02 GEN. Studio's balance RPC lagged the accepted receipt, so the script now polls until the delta matches the escrow.

The script then paid quest 1 to `0xd24629e71EdF3444338C57f6D1A15186ecFF5Cab`. The balance rose by exactly 0.02 GEN. `deployments/live-check.json` records post `0xbe41fad2ffdd8f0d62741520fc395157a77a28ae8a03e6f91966d6a8277a68bc`, read `0x666d2b98ec59ffecd2ec9cfa01905dfc38fa47305a35105d26fd5577705af3b7`, and pay `0x5b3e5e73a3cb5e14d3906cfbb41a6ecba1c5cd278e00b4385fa7fccf48d184cc`.
