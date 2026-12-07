# GenLayer Prediction Market Resolver

A reusable **GenLayer Intelligent Contract** that resolves a yes/no prediction market from real-world evidence on the web.

Built for GenLayer contribution type 52 — *Intelligent Contracts*: standalone contracts that are useful, reusable, or educational for other builders.

## What it does

Anyone can create a market by asking a question and naming the sources that will decide it. Once the resolution time arrives, the contract:

1. Fetches every source URL (news pages, official results, standings, …).
2. Asks an LLM to answer the question with exactly one of **YES / NO / INVALID**, plus the evidence quote behind it.
3. Records the outcome on-chain. A separate market/payout contract reads `get_outcome()` to settle — this contract resolves only, keeping the primitive small and auditable.

**INVALID** means the question cannot be answered from the sources (ambiguous question, cancelled event, sources contradicting each other). Markets resolved INVALID refund participants instead of paying a side.

## Why it needs GenLayer consensus

Web pages and LLM answers are non-deterministic — two validators rarely produce byte-identical text. The outcome is therefore **not** decided by strict string equality. Instead, `gl.eq_principle.prompt_comparative` is used: each validator independently fetches the same sources and answers the same question, and an LLM judge checks whether the leader's answer and the validator's answer *mean the same thing*. Agreement on the outcome category is what matters; wording drift is tolerated, a different outcome is not.

Everything downstream of that single agreed-upon outcome — recording it, locking the market, exposing it for settlement — is plain deterministic Python.

## Contract

`contract.py` — `PredictionMarketResolver` (genlayer-py, `py-genlayer:latest`).

| Method | Type | Description |
|---|---|---|
| `__init__(question, source_urls, resolution_time)` | constructor | `source_urls` is comma-separated; use at least two independent sources so one dead link or biased page cannot decide the market alone. `resolution_time` is a Unix timestamp. |
| `resolve()` | write | Fetches sources, resolves the outcome via LLM consensus, and locks the market. No-op if already resolved or before `resolution_time`. |
| `get_outcome()` | view | `""` until resolved, then `YES`, `NO`, or `INVALID`. |
| `get_status()` | view | JSON with question, resolved flag, outcome, and evidence quote. |

## Example

```python
# "Did Team A win the match on 2026-12-08?"
resolver = PredictionMarketResolver(
    question="Did Team A beat Team B in their match on 2026-12-08?",
    source_urls="https://example.com/results,https://example.org/scoreboard",
    resolution_time=1765152000,
)
# ... after the resolution time ...
resolver.resolve()        # -> outcome "YES" / "NO" / "INVALID"
resolver.get_outcome()    # -> "YES"
```

## Deploy

Deploy with [GenLayer Studio](https://studio.genlayer.com) (paste `contract.py` as a new Intelligent Contract) or the GenLayer CLI. The contract needs no constructor funds — resolution is a normal write call once `resolution_time` has passed.

## Reuse

Other builders can point their own market, bounty, or escrow contracts at a deployed resolver and settle against `get_outcome()` — no need to re-implement web fetching, LLM extraction, or consensus for every market.

## License

MIT
