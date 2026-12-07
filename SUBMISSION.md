# Submission Draft — GenLayer Contribution Type 52: Intelligent Contracts

> DRAFT — prepared for Bang to submit manually in the Portal.
> Category: contribution-type/52 "Intelligent Contracts".
> Do NOT submit automatically; the owner submits this himself.

## Title

**PredictionMarket — a self-settling binary market that refuses to guess**

## One-line summary

A reusable GenLayer Intelligent Contract that settles a yes/no prediction
market from real-world web evidence, and refunds everyone rather than paying
out on a question reality never answered.

## Repository

https://github.com/koplokoplokoplo/genlayer-prediction-market-resolver

## Live deployment (Studionet, chain 61999)

- Contract: `0x59154228D557280C8DB144c61c9C7dF5c8e8e740`
- Explorer: https://explorer-studio.genlayer.com/address/0x59154228D557280C8DB144c61c9C7dF5c8e8e740
- Source: `contracts/prediction_market.py` (v0.2.0, genlayer-py)

## The problem

A prediction market is only as trustworthy as its oracle. The usual failure
mode is a confidently-wrong settlement on a question reality never actually
answered — sources that conflict, an event that was cancelled, a question
that turned out ambiguous. A plain smart contract cannot read the news, a
sports result, or an official tally at all, so markets either trust a
centralized resolver or settle on vibes.

## What this contract does

Anyone creates a market with a question and 2–8 source URLs that will decide
it. Bettors stake YES or NO. Once the resolution time arrives, anyone can
call `settle()`:

1. Validators independently fetch every source URL and judge whether the
   question resolves YES or NO, reporting a **confidence** in how strongly
   the sources determine that answer.
2. A deterministic gate decides: a YES/NO whose confidence clears the
   abstain threshold (default 600/1000) settles that way. Anything else —
   an UNCLEAR outcome, low confidence, or an empty winning pool — collapses
   to **REFUND**, returning every bettor's exact stake.
3. Winners split the whole pool pro-rata; payouts are credited to a
   pull-payment ledger and collected with `redeem()`.

## How consensus is used

Web pages and LLM answers are non-deterministic — two validators rarely
produce byte-identical text. The outcome is therefore NOT decided by strict
string equality. Instead, `gl.eq_principle.prompt_comparative` is used:
each validator independently fetches the same sources and answers the same
question, and an LLM judge checks whether the answers *mean the same
thing*. Consensus requires agreement on **both** the outcome token and the
`confidence_milli` value (within a 250-milli tolerance).

Once consensus lands, a plain deterministic gate decides the settlement,
and the gate result is re-checked against the consensus result before any
money moves — a mismatch reverts instead of paying.

Disagreement is treated as a measurement, not a bug: the settlement records
`confidence_milli`, and `dissensus_milli = 1000 - confidence_milli` is
exposed in `status()`, with `is_contested()` flagging settlements that
landed close to the abstain line. Downstream contracts can refuse to act on
a settlement that was too close to call.

## State & money design

- Bets are an append-only `DynArray[Bet]` (bettor, side, stake);
  `yes_pool` / `no_pool` track running totals so reads are cheap.
- **Pull payments only** — `settle()` credits a `claimable` ledger;
  `redeem()` pays out. Value is never pushed from inside the settle path.
- **Never over-credits** — integer floor division means the sum credited
  can only under-credit the pool, never exceed it. Sub-unit dust stays
  locked.
- **Degenerate-market guard** — if the judged winning side has an empty
  pool (everyone bet YES but reality said NO), the outcome is overridden to
  REFUND, keeping "REFUND ⟺ everyone got their stake back" exact.
- **Guarded fetches** — every source URL is fetched inside try/except; a
  dead source counts *against* confidence instead of aborting settlement.
- **Non-determinism quarantined** — the nondet block never touches storage;
  money and control flow stay deterministic; outputs are canonicalized
  before comparison.

## Why this is a primitive, not a demo

- It names *which* equivalence principle it uses and *why that one* — the
  choice is the design.
- It is reusable: any market, bounty, parametric-insurance, or escrow
  contract can point at a deployed resolver and settle against
  `get_outcome()` without re-implementing web fetching, LLM extraction, or
  consensus.
- It is not a thin LLM wrapper: the LLM judgment is one step inside a
  larger consensus + deterministic-gate + money-safety design, and the
  contract is explicit about when it refuses to decide.

## Tests & verification

- **On-chain integration test (Studionet) — PASSED 2026-12-08:**
  `tests/integration/test_prediction_market.py` (run with
  `gltest tests/integration/ -v -s --network studionet`). Deployed the
  contract, placed opposing bets of 0.001 GEN each, settled the historical
  question "Did Argentina beat France in the 2022 FIFA World Cup final?"
  from Wikipedia + BBC. Validators settled **YES with confidence 970/1000
  (dissensus 30)**, the YES bettor redeemed the full 0.002 GEN pool, and
  the claimable balance returned to 0. Full run: 90 seconds.
- **Offline mirror tests — 8 passing:** `tests/test_settlement_math.py`
  mirrors the deterministic settlement gate and payout logic in plain
  Python (abstain gate, pro-rata payouts, never-over-credit invariant,
  exact refunds, dust behavior). Run with
  `python3 tests/test_settlement_math.py`.
- **Patterns & attribution:** the v0.2.0 design adapts patterns from
  [Penumbra](https://github.com/luch91/penumbra) (MIT) by luch91 —
  read-only reference, not a fork: the confidence-scored abstain gate and
  guarded per-source fetch from `RealitySettledMarket`, the
  dissensus-as-measurement idea from `DissensusOracle`, and the
  pull-payment ledger shape. The implementation here is original.
- **Known lesson documented in the repo:** any `#` comment line between
  the `Depends` header and `from genlayer import *` makes GenVM reject the
  contract as `invalid_contract runner malformed` — documentation lives in
  a module docstring after the imports. Studionet deploys also need an
  explicit fee preset (~0.1 GEN/tx, `tests/integration/fees.json`) or they
  revert with `FeesDistributionMissing`.

## How to use it (for builders)

```python
market = PredictionMarket(
    question="Did Team A beat Team B in their match on 2026-12-08?",
    resolution_urls="https://example.com/results,https://example.org/scoreboard",
    resolution_time=1765152000,
)
market.bet("YES")        # payable, stake in GEN
# ... after the resolution time ...
market.settle()          # -> "YES" / "NO" / "REFUND"
market.redeem()          # collect winnings or refund
```

Deploy with [GenLayer Studio](https://studio.genlayer.com) (paste
`contracts/prediction_market.py` as a new Intelligent Contract) or the
GenLayer CLI. Note: `bet()` is payable — the raw CLI hardcodes value 0, so
real stakes need a client that sends value (e.g. genlayer-js) or a test
harness.

## Checklist for the submitter

- [ ] Title, summary, and repo link above pasted into the Portal form
- [ ] Contract address `0x59154228D557280C8DB144c61c9C7dF5c8e8e740` (Studionet) linked
- [ ] "How consensus is used" section included (reviewers look for this)
- [ ] Test evidence linked (`tests/integration/`, on-chain run 2026-12-08)
