# How Wayseal agrees

A quest post is deterministic. The spec is parsed, the URL is built, and the GEN is stored. No web request.

`read_record` is the only non-deterministic call. The leader fetches the contract URL and returns a decision record. Each validator fetches that same URL and accepts the leader only when all seven fields are equal:

- `authority`
- `source`
- `outcome` — `clear`, `short`, `absent`, or `unreadable`
- `reason` — a code from the table for that outcome, not a sentence
- `observed_a`, `observed_b`, `observed_c` — short clipped strings

The reason has to fit the outcome. `clear` cannot carry `drawn` or `kills_short`. A record for a different URL is rejected before the comparison.

If the two fetches disagree, the validator rejects and the round does not seal. The quest stays as it was. The caller can read again.

Numbers that are whole (`5421` and `5421.0`) are written as the same integer string before the comparison, so a harmless JSON difference does not fail the round. Anything that is not a clean number is `unreadable`, and unreadable does not seal.

`pay`, `refund`, `consent_unwind`, and `unwind` do not fetch the web. They only move GEN when the stored status and the signatures say they may.

The model is not called. `get_meta.llm_rule` is `none`.
