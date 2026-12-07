# v0.1.0
# { "Depends": "py-genlayer:latest" }
#
# PredictionMarketResolver — a reusable GenLayer Intelligent Contract
# ===================================================================
#
# Purpose
# -------
# Prediction markets need one thing above all: a trustworthy answer to
# "what actually happened?". This contract resolves a yes/no market from
# real-world evidence on the web. Anyone can create a market by asking a
# question and naming the sources that will decide it; once the resolution
# time arrives, the contract fetches those sources, determines the outcome,
# and records it on-chain for payouts to settle against.
#
# Why this is an Intelligent Contract (not a plain smart contract)
# -----------------------------------------------------------------
# A normal smart contract cannot read the news, a sports result, or an
# election tally. This one can: validators fetch the named sources
# themselves and use an LLM to extract the outcome from them.
#
# Consensus / Equivalence Principle
# ---------------------------------
# Web pages and LLM answers are non-deterministic — two validators rarely
# produce byte-identical text. So the outcome is NOT decided by strict
# string equality. Instead:
#
#   1. The leader fetches every source URL and asks the LLM to answer the
#      market question with exactly one of YES / NO / INVALID, plus the
#      evidence quote that supports it.
#   2. Each validator independently fetches the same sources and answers
#      the same question.
#   3. `gl.eq_principle.prompt_comparative` asks an LLM judge whether the
#      leader's answer and the validator's answer *mean the same thing*
#      for this question. Agreement on the outcome category (YES vs NO vs
#      INVALID) is what matters — wording drift is tolerated, a different
#      outcome is not.
#
# Everything downstream of that single agreed-upon outcome — recording it,
# locking the market, and exposing it for payout settlement — is plain,
# deterministic Python that needs no further validator judgment.
#
# State design
# ------------
# - question: the market question, phrased so it has a yes/no answer.
# - source_urls: comma-separated URLs that decide the outcome.
#   At least two independent sources are recommended, so one dead link
#   or one biased page cannot decide the market alone.
# - resolution_time: Unix timestamp; resolution is only allowed after it.
# - outcome: "" until resolved, then "YES", "NO", or "INVALID".
# - resolved: 0 or 1 (bool avoided as a storage field on purpose).
# - evidence: the quote the leader's LLM used to justify the outcome.
#
# Outcomes
# --------
# - YES: the event happened as the question describes it.
# - NO: it did not happen.
# - INVALID: the question cannot be answered from the sources (ambiguous,
#   cancelled event, sources disagree with no way to tell, ...). Markets
#   resolved INVALID refund all participants instead of paying a side.
#
# This contract resolves the outcome only. Payouts/settlement are left to
# the calling market contract, which reads `get_outcome()` after
# resolution — keeping this primitive small, auditable, and reusable.
from genlayer import *
import json


def _outcome_prompt(question: str, pages: str) -> str:
    return (
        "You are the resolver of a prediction market. Answer the question "
        "below using ONLY the web page contents provided. "
        "Reply with a JSON object with exactly two keys: "
        '"outcome" (one of "YES", "NO", "INVALID") and "evidence" '
        "(a short quote from the pages that supports the outcome). "
        "Use INVALID when the pages do not answer the question, the event "
        "was cancelled, or the sources clearly contradict each other with "
        "no way to tell which is right.\n\n"
        "QUESTION: " + question + "\n\n"
        "PAGES:\n" + pages
    )


class PredictionMarketResolver(gl.Contract):
    question: str
    source_urls: str
    resolution_time: bigint
    outcome: str
    evidence: str
    resolved: bigint  # 0 or 1

    def __init__(self, question: str, source_urls: str, resolution_time: int):
        self.question = question
        self.source_urls = source_urls
        self.resolution_time = bigint(resolution_time)
        self.outcome = ""
        self.evidence = ""
        self.resolved = bigint(0)

    @gl.public.write
    def resolve(self) -> None:
        if self.resolved == bigint(1):
            return
        if self.resolution_time > bigint(_now()):
            return

        question = self.question
        urls = [u.strip() for u in self.source_urls.split(",") if u.strip()]

        def fetch_and_answer() -> str:
            pages = ""
            for url in urls:
                pages += "\n--- " + url + " ---\n"
                pages += gl.nondet.web.render(url, mode="text")
            raw = gl.nondet.exec_prompt(_outcome_prompt(question, pages))
            return raw

        # Comparative equivalence: validators independently fetch the same
        # sources and answer the same question; an LLM judge checks that
        # the leader's and each validator's answers mean the same thing.
        raw_outcome = gl.eq_principle.prompt_comparative(
            fetch_and_answer,
            task="Resolve the prediction market question to YES, NO, or INVALID from the given web sources.",
        )

        parsed = json.loads(raw_outcome)
        outcome = str(parsed.get("outcome", "INVALID")).strip().upper()
        if outcome not in ("YES", "NO", "INVALID"):
            outcome = "INVALID"

        self.outcome = outcome
        self.evidence = str(parsed.get("evidence", ""))[:500]
        self.resolved = bigint(1)

    @gl.public.view
    def get_outcome(self) -> str:
        return self.outcome

    @gl.public.view
    def get_status(self) -> str:
        return json.dumps(
            {
                "question": self.question,
                "resolved": int(self.resolved),
                "outcome": self.outcome,
                "evidence": self.evidence,
            }
        )


def _now() -> int:
    from datetime import datetime, timezone

    return int(datetime.now(timezone.utc).timestamp())
