# v0.2.0
# { "Depends": "py-genlayer:latest" }
#
# PredictionMarket — a self-settling binary market on GenLayer
# ============================================================
#
# Purpose
# -------
# A prediction market is only as trustworthy as its oracle. This contract
# is a complete, reusable binary (YES/NO) market that settles itself from
# primary web sources — and would rather REFUND everyone than pay out on a
# question reality never actually answered.
#
# What changed in v0.2.0 (Penumbra patterns, adapted — see README)
# -----------------------------------------------------------------
# v0.1.0 was a resolver only: it recorded YES/NO/INVALID and left payouts
# to someone else. v0.2.0 is a full market:
#   * bets with real stakes, YES/NO pools, append-only bet ledger;
#   * confidence-scored settlement with a deterministic abstain gate;
#   * pull-payment claims (`redeem()`), never pushing value from settle;
#   * a dissensus signal: low confidence is recorded on-chain so other
#     contracts can see how contested the settlement was.
#
# HOW CONSENSUS IS USED
# ----------------------
# `settle()`'s non-deterministic block fetches every resolution URL — each
# inside its own try/except, so one dead source degrades the evidence
# instead of aborting settlement — then asks the model to judge whether the
# market question resolves YES or NO given what the sources actually say,
# AND to report a confidence: how strongly the sources DETERMINE that
# outcome (near 1.0 only when sources are clear and agree; low when they
# conflict, are silent, or failed to load).
#
# Consensus uses the COMPARATIVE principle keyed on BOTH the outcome string
# and `confidence_milli` (within tolerance): validators each independently
# re-fetch the same URLs (passed via stored state, identical on every node)
# and re-judge, so agreement requires both that the sources point the same
# way AND that the validators agree on how clearly they do.
#
# Once consensus lands, a plain DETERMINISTIC gate decides settlement: an
# outcome of YES or NO whose `confidence_milli` clears
# `abstain_threshold_milli` settles that way; anything else — an UNCLEAR
# outcome, or a genuine YES/NO whose confidence is below threshold —
# collapses to REFUND. Measure the confidence, then decide
# deterministically. The gate result is re-checked against the consensus
# result before any money moves, so a mismatch reverts instead of paying.
#
# DISSENSUS (from Penumbra's DissensusOracle)
# -------------------------------------------
# Disagreement is treated as a measurement, not a bug. The settlement
# records `confidence_milli`; `dissensus_milli = 1000 - confidence_milli`
# is exposed through `status()` and `is_contested()`. Downstream contracts
# can refuse to act on a settlement that was close to the abstain line,
# even when it technically settled.
#
# STATE & MONEY DESIGN
# --------------------
# Bets are an append-only `DynArray[Bet]`, each carrying its bettor, side,
# and staked value; `yes_pool` / `no_pool` track the running totals so
# reads are cheap. At settlement the payout is credited to a PULL-payment
# ledger (`claimable`, drained by `redeem()`) — never pushing native value
# from inside the settle path:
#   * YES or NO wins: the WHOLE pool (yes_pool + no_pool) is split across
#     the winning-side bettors in proportion to each one's stake. Integer
#     floor division means the sum credited never exceeds the pool (any
#     sub-unit dust stays locked rather than risking an over-payment — the
#     ledger is the authority, and it can only under-credit, never
#     over-credit).
#   * REFUND: every bettor is credited exactly their own stake back.
# DEGENERATE-MARKET GUARD: if the judged winning side has an empty pool
# (e.g. everyone bet YES but reality resolved NO, so no one is on the
# winning side), there is no winner to pay and the outcome is overridden
# to REFUND — keeping the invariant "stored outcome == REFUND if and only
# if everyone got their own stake back" exact.
#
# The non-deterministic block never touches `self` or storage; money and
# control flow stay deterministic; outputs are canonicalized before
# comparison. Floats are fine *inside* a nondet block, but state and
# comparisons stay integer (milli-units) to avoid any drift.
from genlayer import *
import json
from dataclasses import dataclass

# -- helpers -----------------------------------------------------------------
try:
    _UserError = gl.vm.UserError
except Exception:
    _UserError = Exception


def require(condition: bool, message: str) -> None:
    if not condition:
        raise _UserError(message)


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def parse_json_response(text: str) -> dict:
    # Ask the model for JSON as plain text and parse it ourselves, tolerating
    # markdown code fences. (response_format="json" is unreliable combined
    # with prompt_comparative on this runner.)
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t[:4].lower() == "json":
            t = t[4:]
        t = t.strip()
    start, end = t.find("{"), t.rfind("}")
    if start != -1 and end != -1:
        t = t[start : end + 1]
    return json.loads(t)
# ------------------------------------------------------------------------------


YES = "YES"
NO = "NO"
REFUND = "REFUND"
UNSETTLED = ""

# A scale factor keeps confidences exact on-chain.
_MILLI = 1000


@allow_storage
@dataclass
class Bet:
    bettor: Address
    side: str  # YES or NO, verbatim
    stake: u256


@gl.evm.contract_interface
class _NativeRecipient:
    class View:
        pass

    class Write:
        pass


def send_native(recipient: Address, amount: int) -> None:
    _NativeRecipient(recipient).emit_transfer(value=u256(amount))


class PredictionMarket(gl.Contract):
    question: str
    resolution_urls: str  # comma-separated; identical on every validator
    resolution_time: u256
    yes_pool: u256
    no_pool: u256
    outcome: str  # UNSETTLED / YES / NO / REFUND
    confidence_milli: u256  # confidence recorded at settlement
    bets: DynArray[Bet]
    claimable: TreeMap[Address, u256]
    abstain_threshold_milli: u256  # confidence below this -> REFUND
    tolerance_milli: u256  # allowed gap between validators on confidence

    def __init__(
        self,
        question: str,
        resolution_urls: str,
        resolution_time: int,
        abstain_threshold_milli: int = 600,
        tolerance_milli: int = 250,
    ):
        q = (question if isinstance(question, str) else "").strip()
        raw_urls = resolution_urls if isinstance(resolution_urls, str) else ""
        url_list = [u.strip() for u in raw_urls.split(",") if u.strip()]
        require(len(q) > 0, "empty question")
        require(2 <= len(url_list) <= 8, "need 2 to 8 comma-separated resolution urls")
        require(resolution_time > 0, "resolution_time required")
        require(0 < abstain_threshold_milli <= 1000, "abstain_threshold out of range")
        require(0 < tolerance_milli <= 500, "tolerance out of range")
        self.question = q
        self.resolution_urls = ",".join(url_list)
        self.resolution_time = u256(resolution_time)
        self.yes_pool = u256(0)
        self.no_pool = u256(0)
        self.outcome = UNSETTLED
        self.confidence_milli = u256(0)
        self.abstain_threshold_milli = u256(abstain_threshold_milli)
        self.tolerance_milli = u256(tolerance_milli)

    # -- betting -------------------------------------------------------------
    @gl.public.write.payable
    def bet(self, side: str) -> int:
        require(self.outcome == UNSETTLED, "market already settled")
        s = (side if isinstance(side, str) else "").strip().upper()
        require(s in (YES, NO), "side must be YES or NO")
        stake = int(gl.message.value)
        require(stake > 0, "stake required")

        self.bets.append(
            Bet(bettor=gl.message.sender_address, side=s, stake=u256(stake))
        )
        if s == YES:
            self.yes_pool = u256(int(self.yes_pool) + stake)
        else:
            self.no_pool = u256(int(self.no_pool) + stake)
        return len(self.bets) - 1

    # -- settlement ----------------------------------------------------------
    @gl.public.write
    def settle(self) -> str:
        require(self.outcome == UNSETTLED, "already settled")
        require(len(self.bets) > 0, "no bets to settle")
        require(int(self.resolution_time) <= _now(), "too early to settle")

        # Pull everything the nondet block needs into locals; it may not
        # touch self/storage.
        q = self.question
        url_list = [u for u in self.resolution_urls.split(",") if u]
        total_sources = len(url_list)
        tol = int(self.tolerance_milli)
        threshold = int(self.abstain_threshold_milli)
        yes_pool = int(self.yes_pool)
        no_pool = int(self.no_pool)

        def judge() -> str:
            source_parts = []
            for i, u in enumerate(url_list):
                # A fetch failure raises rather than returning content, so
                # it is caught and rendered as a failed source that counts
                # AGAINST a confident outcome, never aborting settlement.
                try:
                    content = gl.nondet.web.render(u, mode="text")
                    snippet = content[:3000] if content else "[EMPTY PAGE]"
                except Exception as e:
                    snippet = f"[FETCH FAILED: {e}]"[:200]
                source_parts.append(f"SOURCE {i + 1} ({u}):\n---\n{snippet}\n---")
            sources_block = "\n\n".join(source_parts)

            prompt = f"""You are settling a binary YES/NO market from primary sources.

QUESTION (resolves YES or NO): {q}

There are {total_sources} sources below. A source that failed to fetch or is
empty determines NOTHING and must lower your confidence, not be ignored.

{sources_block}

Decide whether the sources resolve the question YES or NO, and how strongly
they DETERMINE that answer. If the sources conflict with each other, are
silent on the question, or are too weak to settle it, say so with a LOW
confidence and outcome "UNCLEAR" -- do not guess a side to seem decisive.

Return ONLY strict JSON, no prose, no markdown:
{{
  "outcome": "YES" | "NO" | "UNCLEAR",
  "confidence": <float 0..1 = how strongly the sources determine the outcome>
}}"""
            raw = gl.nondet.exec_prompt(prompt)
            data = parse_json_response(raw)
            out = str(data["outcome"]).strip().upper()
            if out not in (YES, NO):
                out = "UNCLEAR"
            conf = float(data["confidence"])
            conf = max(0.0, min(1.0, conf))
            confidence_milli = int(round(conf * _MILLI))
            has_winner_pool = (out == YES and yes_pool > 0) or (out == NO and no_pool > 0)
            settlement = (
                out
                if out in (YES, NO) and confidence_milli >= threshold and has_winner_pool
                else REFUND
            )
            return canonical(
                {
                    "outcome": out,
                    "confidence_milli": confidence_milli,
                    "settlement": settlement,
                }
            )

        principle = (
            "Both results settle the same YES/NO market from the same fixed set "
            "of sources. They are EQUIVALENT if and only if: (1) the 'outcome' "
            "fields are the identical token (YES, NO, or UNCLEAR), and (2) the "
            f"'confidence_milli' values differ by at most {tol}, and the "
            "'settlement' fields must be identical. If the outcomes differ, the "
            "confidences are far apart, or the settlement action differs, they are "
            "NOT equivalent."
        )
        agreed = gl.eq_principle.prompt_comparative(judge, principle)
        parsed = json.loads(agreed)
        judged = str(parsed["outcome"]).strip().upper()
        conf_milli = int(parsed["confidence_milli"])
        final = str(parsed["settlement"]).strip().upper()
        require(final in (YES, NO, REFUND), "invalid settlement")
        expected_final = (
            judged
            if judged in (YES, NO)
            and conf_milli >= threshold
            and ((judged == YES and yes_pool > 0) or (judged == NO and no_pool > 0))
            else REFUND
        )
        require(final == expected_final, "settlement does not match consensus result")

        yes_total = int(self.yes_pool)
        no_total = int(self.no_pool)
        pool = yes_total + no_total
        win_pool = yes_total if final == YES else (no_total if final == NO else 0)

        if final == REFUND:
            for i in range(len(self.bets)):
                b = self.bets[i]
                self.claimable[b.bettor] = u256(
                    int(self.claimable.get(b.bettor, u256(0))) + int(b.stake)
                )
        else:
            for i in range(len(self.bets)):
                b = self.bets[i]
                if b.side == final:
                    payout = (int(b.stake) * pool) // win_pool
                    self.claimable[b.bettor] = u256(
                        int(self.claimable.get(b.bettor, u256(0))) + payout
                    )

        self.outcome = final
        self.confidence_milli = u256(conf_milli)
        return final

    # -- disbursement (pull pattern) -----------------------------------------
    @gl.public.write
    def redeem(self) -> int:
        require(self.outcome != UNSETTLED, "not settled yet")
        who = gl.message.sender_address
        owed = int(self.claimable.get(who, u256(0)))
        require(owed > 0, "nothing to redeem")
        send_native(who, owed)
        self.claimable[who] = u256(0)
        # Native GEN transfer is emitted before the ledger is cleared.
        return owed

    # -- reads ---------------------------------------------------------------
    @gl.public.view
    def count(self) -> int:
        return len(self.bets)

    @gl.public.view
    def get(self, index: int) -> str:
        require(0 <= index < len(self.bets), "no such bet")
        b = self.bets[index]
        return canonical(
            {
                "bettor": b.bettor.as_hex,
                "side": b.side,
                "stake": int(b.stake),
            }
        )

    @gl.public.view
    def is_settled(self) -> bool:
        return self.outcome != UNSETTLED

    @gl.public.view
    def settled_outcome(self) -> str:
        require(self.outcome != UNSETTLED, "not settled yet")
        return self.outcome

    @gl.public.view
    def is_contested(self) -> bool:
        # Contested = settled, but confidence was close to the abstain line.
        # Downstream contracts can refuse to act on such a settlement.
        require(self.outcome != UNSETTLED, "not settled yet")
        return int(self.confidence_milli) < int(self.abstain_threshold_milli) + 200

    @gl.public.view
    def claimable_of(self, who: Address) -> int:
        addr = who if isinstance(who, Address) else Address(who)
        return int(self.claimable.get(addr, u256(0)))

    @gl.public.view
    def status(self) -> str:
        return canonical(
            {
                "question": self.question,
                "resolution_urls": self.resolution_urls,
                "resolution_time": int(self.resolution_time),
                "yes_pool": int(self.yes_pool),
                "no_pool": int(self.no_pool),
                "outcome": self.outcome,
                "confidence_milli": int(self.confidence_milli),
                "dissensus_milli": 1000 - int(self.confidence_milli),
                "bets": len(self.bets),
            }
        )


def _now() -> int:
    from datetime import datetime, timezone

    return int(datetime.now(timezone.utc).timestamp())
