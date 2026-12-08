# GenLayer Prediction Market

A reusable **GenLayer Intelligent Contract**: a self-settling binary (YES/NO) prediction market that resolves from real-world web evidence — and would rather refund everyone than pay out on a question reality never answered.

Built for GenLayer contribution type 52 — *Intelligent Contracts*: standalone contracts that are useful, reusable, or educational for other builders.

> **Orang awam?** Baca panduan pemula langkah demi langkah, tanpa perlu bisa coding: [Bahasa Indonesia](USER_GUIDE_ID.md) · [English](USER_GUIDE_EN.md).
>
> ⚠️ **Gunakan dompet testnet / burner saja — jangan pernah pakai dompet utama (main wallet) untuk percobaan.**

## What it does

Create a market with a question and the sources that will decide it. Bettors stake YES or NO. Once the resolution time arrives, anyone can call `settle()`:

1. Validators independently fetch every source URL and judge whether the question resolves **YES** or **NO**, reporting a **confidence** in how strongly the sources determine that answer.
2. Consensus (comparative equivalence) requires agreement on **both** the outcome and the confidence within tolerance.
3. A deterministic gate decides: a YES/NO whose confidence clears the abstain threshold (default 600/1000) settles that way; anything else — an UNCLEAR outcome, low confidence, or an empty winning pool — collapses to **REFUND**, returning every bettor's exact stake.
4. Winners split the whole pool pro-rata; payouts are credited to a pull-payment ledger and collected with `redeem()`.

## Why it needs GenLayer consensus

Web pages and LLM answers are non-deterministic — two validators rarely produce byte-identical text. The outcome is therefore **not** decided by strict string equality. Instead, `gl.eq_principle.prompt_comparative` is used: each validator independently fetches the same sources and answers the same question, and an LLM judge checks whether the answers *mean the same thing*. Agreement on the outcome category and on the confidence level is what matters; wording drift is tolerated, a different outcome is not.

## Dissensus as a signal

Disagreement is treated as a measurement, not a bug. The settlement records `confidence_milli`; `dissensus_milli = 1000 - confidence_milli` is exposed in `status()`, and `is_contested()` flags settlements that landed close to the abstain line. Downstream contracts can refuse to act on a settlement that was too close to call.

## Money safety

- **Pull payments only** — `settle()` credits a ledger; `redeem()` pays out. Value is never pushed from inside the settle path.
- **Never over-credits** — integer floor division means the sum credited can only under-credit the pool, never exceed it. Sub-unit dust stays locked.
- **Degenerate-market guard** — if the winning side has an empty pool (everyone bet YES but reality said NO), the outcome is overridden to REFUND, keeping "REFUND ⟺ everyone got their stake back" exact.
- **Guarded fetches** — every source URL is fetched inside try/except; a dead source counts *against* confidence instead of aborting settlement.
- **Non-determinism quarantined** — the nondet block never touches storage; money and control flow stay deterministic; outputs are canonicalized before comparison.

## Contract

`contract.py` — `PredictionMarket` (genlayer-py, `py-genlayer:latest`).

| Method | Type | Description |
|---|---|---|
| `__init__(question, resolution_urls, resolution_time, abstain_threshold_milli=600, tolerance_milli=250)` | constructor | `resolution_urls` is comma-separated, 2–8 URLs. Use at least two independent sources so one dead link or biased page cannot decide the market alone. |
| `bet(side)` | write, payable | Stake on `YES` or `NO`. Returns the bet index. |
| `settle()` | write | Resolves via LLM consensus + deterministic gate. Returns `YES`, `NO`, or `REFUND`. No-op guards: already settled, no bets, too early. |
| `redeem()` | write | Collects your credited payout/refund in native GEN. |
| `get_outcome()` / `settled_outcome()` | view | `""` until settled, then `YES`, `NO`, or `REFUND`. |
| `is_settled()` / `is_contested()` | view | Settlement status; whether confidence was close to the abstain line. |
| `claimable_of(who)` / `count()` / `get(i)` / `status()` | view | Claims, bets, and full market status (incl. `confidence_milli` and `dissensus_milli`). |

## Tests

`tests/test_settlement_math.py` — offline mirror tests for the deterministic settlement math (abstain gate, pro-rata payouts, never-over-credit invariant, exact refunds, dust behavior). They mirror the on-chain logic in plain Python; the non-deterministic part (web fetch + LLM judgment) is out of scope for offline tests.

```bash
python3 tests/test_settlement_math.py   # 8 tests
```

## Example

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

## Deploy

Deploy with [GenLayer Studio](https://studio.genlayer.com) (paste `contract.py` as a new Intelligent Contract) or the GenLayer CLI. Note: `bet()` is payable — the raw CLI hardcodes value 0, so real stakes need a client that sends value (e.g. genlayer-js) or a test harness.

## Patterns & attribution

The v0.2.0 design adapts patterns from [Penumbra](https://github.com/luch91/penumbra) (MIT) by luch91 — read-only reference, not a fork: the confidence-scored abstain gate and guarded per-source fetch from `RealitySettledMarket`, the dissensus-as-measurement idea from `DissensusOracle`, and the pull-payment ledger shape. The implementation here is original; Penumbra's contracts are a catalog of 20 primitives worth reading in full.

## Changelog

- **v0.2.0** — full market: bets, pools, confidence-scored settlement with abstain gate, pull-payment redeem, dissensus signal, guarded fetches, settlement-math tests.
- **v0.1.0** — resolver only: recorded YES/NO/INVALID, payouts left to the caller.

## License

MIT
