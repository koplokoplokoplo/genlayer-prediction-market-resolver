"""Offline mirror tests for the deterministic settlement math in contract.py.

These do NOT run the contract on GenLayer — they mirror the deterministic
gate and payout logic in plain Python so the money invariants can be checked
without a node. The non-deterministic part (web fetch + LLM judgment) is
deliberately out of scope here; what is tested is everything downstream of
the agreed-upon (outcome, confidence_milli) pair:

  * the abstain gate (low confidence / UNCLEAR / empty winner pool -> REFUND)
  * the payout split (winners share the whole pool pro-rata, floor division)
  * the hard invariant: total credited NEVER exceeds the pool
  * REFUND credits every bettor exactly their own stake

Run: python3 -m pytest tests/  (or: python3 tests/test_settlement_math.py)
"""

YES, NO, REFUND, UNCLEAR = "YES", "NO", "REFUND", "UNCLEAR"


def settle_gate(judged, conf_milli, threshold, yes_pool, no_pool):
    """Mirror of the deterministic gate in contract.py settle()."""
    has_winner_pool = (judged == YES and yes_pool > 0) or (judged == NO and no_pool > 0)
    if judged in (YES, NO) and conf_milli >= threshold and has_winner_pool:
        return judged
    return REFUND


def payouts(final, bets):
    """Mirror of the payout loop. bets: list of (side, stake).
    Returns dict bettor-index -> credited amount."""
    pool = sum(s for _, s in bets)
    if final == REFUND:
        return {i: s for i, (_, s) in enumerate(bets)}
    win_pool = sum(s for side, s in bets if side == final)
    out = {}
    for i, (side, s) in enumerate(bets):
        if side == final:
            out[i] = (s * pool) // win_pool
    return out


def test_high_confidence_yes_settles_yes():
    assert settle_gate(YES, 900, 600, 100, 50) == YES


def test_low_confidence_collapses_to_refund():
    assert settle_gate(YES, 599, 600, 100, 50) == REFUND
    assert settle_gate(NO, 400, 600, 100, 50) == REFUND


def test_unclear_always_refunds():
    assert settle_gate(UNCLEAR, 1000, 600, 100, 50) == REFUND


def test_empty_winner_pool_refunds():
    # Everyone bet YES but reality resolved NO: no winner to pay.
    assert settle_gate(NO, 950, 600, 100, 0) == REFUND
    assert settle_gate(YES, 950, 600, 0, 100) == REFUND


def test_winners_split_whole_pool_pro_rata():
    bets = [(YES, 30), (YES, 70), (NO, 50)]
    p = payouts(YES, bets)
    assert p == {0: 45, 1: 105}  # pool 150 split 30/70
    assert sum(p.values()) <= 150


def test_payouts_never_over_credit_pool():
    import random

    random.seed(7)
    for _ in range(500):
        bets = [(random.choice([YES, NO]), random.randint(1, 10**6)) for _ in range(random.randint(1, 20))]
        for final in (YES, NO, REFUND):
            p = payouts(final, bets)
            assert sum(p.values()) <= sum(s for _, s in bets), (final, bets, p)


def test_refund_returns_exact_stakes():
    bets = [(YES, 30), (NO, 50), (YES, 20)]
    assert payouts(REFUND, bets) == {0: 30, 1: 50, 2: 20}


def test_floor_division_dust_stays_locked():
    # 100 pool, winners staked 1 and 2 -> payouts 33 + 66 = 99, 1 dust locked.
    bets = [(YES, 1), (YES, 2), (NO, 97)]
    p = payouts(YES, bets)
    assert p == {0: 33, 1: 66}
    assert sum(p.values()) == 99 < 100


if __name__ == "__main__":
    import sys

    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
    print(f"OK: {len(tests)} settlement-math tests passed")
    sys.exit(0)
