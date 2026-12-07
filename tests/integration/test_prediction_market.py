"""On-chain integration tests — require GenLayer Studionet.

Run with: gltest tests/integration/ -v -s --network studionet

These exercise the full consensus pipeline on the hosted Studionet: a real
deploy, real GEN stakes, a real outbound fetch of the resolution sources, a
real LLM judgment, and equivalence-principle agreement across validators.

The market question is a settled historical fact (Argentina beat France in
the 2022 FIFA World Cup final), so the expected outcome is YES — but the
test asserts the *mechanism* rather than hard-coding the verdict: the market
must reach a terminal outcome (YES / NO / REFUND), the recorded confidence
must be consistent with the dissensus signal, and the money must add up
(winners split the pool pro-rata, or everyone is refunded exactly their
stake, and the total credited never exceeds the pool). The settlement-math
invariants are covered exhaustively by the fast offline mirror tests in
tests/test_settlement_math.py, which don't need a network.
"""

import json
import os
import time

import pytest
from gltest import get_accounts, get_contract_factory, get_default_account
from gltest.assertions import tx_execution_succeeded

# Studionet requires an explicit fee preset: a bare write reverts with
# FeesDistributionMissing. The preset below was estimated with genlayer-js
# estimateTransactionFees({numOfInitialValidators: 3}) against Studionet
# (feeValue 100000000000010352, ~0.1 GEN per tx).
with open(os.path.join(os.path.dirname(__file__), "fees.json")) as f:
    FEES = json.load(f)

QUESTION = "Did Argentina beat France in the 2022 FIFA World Cup final?"
RESOLUTION_URLS = (
    "https://en.wikipedia.org/wiki/2022_FIFA_World_Cup_final,"
    "https://www.bbc.com/sport/football/63967435"
)
STAKE = 10**15  # 0.001 GEN per side
MAX_WAIT_SECONDS = 600
POLL_SECONDS = 10


def _status(contract):
    return json.loads(contract.status(args=[]).call())


def _wait_until_settled(contract):
    deadline = time.time() + MAX_WAIT_SECONDS
    while time.time() < deadline:
        status = _status(contract)
        if status["outcome"]:
            return status
        time.sleep(POLL_SECONDS)
    return _status(contract)


@pytest.mark.integration
def test_full_market_lifecycle_on_studionet():
    factory = get_contract_factory("PredictionMarket")
    deployer = get_default_account()
    bettor_no = get_accounts()[1]

    contract = factory.deploy(
        args=[QUESTION, RESOLUTION_URLS, int(time.time())],
        account=deployer,
        fees=FEES,
    )
    address = contract.address
    print(f"\nDeployed PredictionMarket at {address} on Studionet")

    # Freshly deployed: empty pools, unsettled.
    status = _status(contract)
    assert status["outcome"] == ""
    assert status["yes_pool"] == 0
    assert status["no_pool"] == 0

    # Two opposing bets, 0.001 GEN each.
    receipt = contract.bet(args=["YES"]).transact(
        value=STAKE, fees=FEES, wait_interval=10000, wait_retries=30
    )
    assert tx_execution_succeeded(receipt)

    no_side = contract.connect(bettor_no)
    receipt = no_side.bet(args=["NO"]).transact(
        value=STAKE, fees=FEES, wait_interval=10000, wait_retries=30
    )
    assert tx_execution_succeeded(receipt)

    status = _status(contract)
    assert status["yes_pool"] == STAKE
    assert status["no_pool"] == STAKE
    assert status["bets"] == 2

    # Settle: real fetch + LLM judgment + validator consensus.
    receipt = contract.settle(args=[]).transact(
        fees=FEES, wait_interval=10000, wait_retries=60
    )
    assert tx_execution_succeeded(receipt)

    status = _wait_until_settled(contract)
    print(f"\nSettled: {json.dumps(status, indent=2)}")
    assert status["outcome"] in ("YES", "NO", "REFUND")
    assert 0 <= status["confidence_milli"] <= 1000
    assert (
        status["dissensus_milli"] == 1000 - status["confidence_milli"]
    )

    # Money must add up, whatever the outcome.
    pool = status["yes_pool"] + status["no_pool"]
    yes_claim = contract.claimable_of(args=[deployer.address]).call()
    no_claim = contract.claimable_of(args=[bettor_no.address]).call()
    assert yes_claim + no_claim <= pool
    if status["outcome"] == "REFUND":
        assert yes_claim == STAKE
        assert no_claim == STAKE
    elif status["outcome"] == "YES":
        assert yes_claim == pool  # sole YES bettor takes the whole pool
        assert no_claim == 0
    else:  # NO
        assert no_claim == pool
        assert yes_claim == 0

    # Redeem the YES bettor's claim (winnings or refund).
    receipt = contract.redeem(args=[]).transact(
        fees=FEES, wait_interval=10000, wait_retries=30
    )
    assert tx_execution_succeeded(receipt)
    assert contract.claimable_of(args=[deployer.address]).call() == 0
