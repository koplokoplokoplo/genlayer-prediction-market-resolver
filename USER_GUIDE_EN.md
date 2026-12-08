# Beginner's Guide — How to Use PredictionMarket

> For non-technical users — no coding needed. Everything here runs on
> **Studionet (a testnet)** with **testnet GEN (play money)**, not real
> money, so it's safe to experiment.

![How the prediction market works in 5 steps](docs/how-it-works.webp)

## ⚠️ Wallet safety — read this first

**Use a testnet / burner wallet only. NEVER use your main wallet for
experiments.**

- Create a **fresh wallet** (for example a new MetaMask account) that you
  use only for testnets, or use a dedicated burner wallet.
- **Never connect the wallet that holds your real funds** to Studio,
  testnet faucets, or any experimental contract.
- **Never import your main wallet's seed phrase or private key** into a
  test setup, and never paste a seed phrase or private key anywhere.
- Testnet GEN is free from the faucet and worthless — if a site ever asks
  you to pay real money or connect a mainnet wallet for this, stop: that
  is not part of this guide.

## At a glance: what is this?

Imagine you and your friends make a YES/NO bet, but the referee isn't a
person — it's AI reading the news on the internet. Example: *"Did
Argentina beat France in the 2022 FIFA World Cup final?"*

You only need to know 3 things: **what the question is, where the answer
can be found, and when the result is decided**. The contract handles the
rest — reading the web, judging the answer, and splitting the money.

---

## What you need

- A browser (Chrome / Brave / Firefox) on a laptop or phone.
- A crypto wallet, for example **MetaMask** (browser extension). If you
  don't have one, install it from [metamask.io](https://metamask.io) and
  create a **new, testnet-only wallet** (see the warning above).
  **Store your recovery phrase somewhere safe and never share it with
  anyone.**
- Testnet GEN — free, from the faucet (step 1 below).

---

## Step 1 — Open GenLayer Studio and get some GEN

1. Open **https://studio.genlayer.com**.
2. Click **Connect Wallet**, choose MetaMask, then Approve when MetaMask
   asks about the new network. Studio adds the **Studionet** network to
   MetaMask automatically.
3. Claim free GEN: click the **💧 faucet** button in Studio (in the
   account selector), or go to
   **https://testnet-faucet.genlayer.foundation/** and paste your wallet
   address (the one starting with `0x...`).
4. Wait a moment until the GEN balance shows up. One transaction here
   costs about **0.1 GEN**.

---

## Step 2 — Create your market (deploy the contract)

One contract = one market (one question). To create a new market:

1. In Studio, click **New Contract** (or **+**).
2. Open the file `contracts/prediction_market.py` from this repo, copy
   its entire contents, and paste them into the Studio editor.
   (Alternative: if Studio offers an upload button, upload the `.py`
   file directly — never deploy via a plain wallet transaction, that is
   rejected.)
3. Click **▶ Run and Debug**, then **Deploy**.
4. Studio will ask for 3 main inputs (these define your market):

   | Input | What to enter | Example |
   |---|---|---|
   | `question` | A yes/no question whose answer is on the internet | `Did Argentina beat France in the 2022 FIFA World Cup final?` |
   | `resolution_urls` | 2–8 web links that can answer the question, separated by commas | `https://en.wikipedia.org/wiki/2022_FIFA_World_Cup_final,https://www.bbc.com/sport/football/63967472` |
   | `resolution_time` | When the market may be decided, as a Unix number | `1765152000` |

   Two other inputs can be left as they are: `abstain_threshold_milli`
   `600` (confidence bar) and `tolerance_milli` `250`.
5. Confirm the transaction in MetaMask. Wait until the status is
   **FINALIZED / SUCCESS**.
6. **Copy and save the contract address** (starting with `0x...`). This
   is your market's address — share it with friends who want to bet.

> **How to get the `resolution_time` number:** open
> [epochconverter.com](https://www.epochconverter.com), enter the date
> and time of the decision (for example a day after the match ends), and
> copy the Unix number. It must be in the future when you deploy.

### Tips for picking a question and sources

- **The question must be answerable YES or NO**, and the answer must
  definitely be on the internet after `resolution_time`.
- **Use 2 or more different sources** (for example Wikipedia + BBC),
  not two pages from the same site.
- **Don't use a question whose answer can still change** after the
  decision time (for example "will the price go up this week?" — use a
  clear date instead).
- **Don't use sources that need a login** or pages whose content changes
  all the time.

---

## Step 3 — People place bets

Anyone with the contract address can join:

1. In Studio, open your contract and find the **`bet`** function.
2. Enter your side: `"YES"` or `"NO"`.
3. Enter the amount of GEN to stake in the **value** field (the amount
   sent with the transaction), for example `0.001` GEN.
4. Confirm in MetaMask.

Everybody's money goes into one shared pool. You can bet multiple times,
and you may bet on both sides (but that doesn't help you — you'd just be
splitting your own money).

Check the market's state anytime with **`status()`** — it shows the
question, the YES/NO pool totals, and whether the market is finished.

---

## Step 4 — Decide the result (settle)

After `resolution_time` has passed, **anyone** can decide the result:

1. In Studio, call **`settle()`** (no GEN needs to be sent).
2. Wait about 1–2 minutes. Behind the scenes, GenLayer validators each
   open your source links, read them, and must agree on the answer — and
   on how confident they are.
3. The result is one of three:

   | Result | Meaning |
   |---|---|
   | `YES` | The sources agree: the answer is yes |
   | `NO` | The sources agree: the answer is no |
   | `REFUND` | The answer is unclear — the contract refuses to guess |

**When does REFUND happen?** When the sources contradict each other, a
source is dead, validator confidence falls below the bar (600/1000), or
nobody bet on the winning side. On REFUND, **everyone gets their stake
back in full** — nobody wins, nobody loses.

In `status()` you can also see `confidence_milli` (how confident the
validators were, 0–1000) and `dissensus_milli` (how much they disagreed).
The smaller the dissensus, the more clear-cut the result.

---

## Step 5 — Collect your money (redeem)

After the market is settled:

1. Call **`redeem()`** from the same wallet you bet with.
2. If you won, you get a share of the **whole pool**, proportional to
   your stake. Example: total pool 0.002 GEN, you bet YES 0.001 GEN and
   the result is YES — you receive 0.002 GEN (your stake back + 0.001
   GEN winnings).
3. On REFUND, you get your stake back exactly.
4. Money is **not** sent automatically — **you must call `redeem()`**
   yourself. Until you do, your money sits safely recorded in the
   contract, and you can check it in `status()`.

---

## A complete example that already ran

A market tested on Studionet:

- **Question:** "Did Argentina beat France in the 2022 FIFA World Cup
  final?"
- **Sources:** Wikipedia + BBC
- **Bets:** YES 0.001 GEN and NO 0.001 GEN
- **Result:** **YES, confidence 970/1000** — the YES bettor collected the
  full 0.002 GEN pool.
- **Contract address:** `0x59154228D557280C8DB144c61c9C7dF5c8e8e740`
  ([view on explorer](https://explorer-studio.genlayer.com/address/0x59154228D557280C8DB144c61c9C7dF5c8e8e740))

You can open that address in the explorer to see what a finished market
looks like.

---

## Frequently asked questions

**Is this real money?**
No. Studionet is a testnet — GEN here is free from the faucet and has no
value. It's made for learning and experimenting.

**Who decides the result?**
Not the market creator, not one person, and not a single AI. Several
independent validators read the same sources and must agree. If they
can't agree, the result is REFUND — not a guess.

**Can the market creator cheat and take the money?**
No. Money only leaves through `redeem()`, called by each bettor, based
on the result the validators agreed on. The creator has no "take it all"
button.

**Why does settle take 1–2 minutes?**
Because validators actually open and read the web pages, then reach
agreement. It's not a single instant click like a normal transfer.

**What happens if a source is deleted by settle time?**
A dead source lowers validator confidence. If confidence falls below the
bar, the result is REFUND and everyone gets their money back.

**Can I bet after the market is decided?**
No. Once `settle()` succeeds, the market is locked.

**Do I have to deploy my own contract?**
Only if you want a market with your own question. If you just want to bet
on an existing market, ask for its contract address and call `bet()` from
Studio.

---

## Troubleshooting

| Problem | Try this |
|---|---|
| MetaMask won't connect to Studio | Temporarily disable other wallet extensions that conflict |
| GEN balance is 0 after claiming from the faucet | Wait 1–2 minutes, then refresh Studio |
| Deploy fails with `FeesDistributionMissing` | Deploy through Studio (Run and Debug → Deploy), not via a plain wallet transaction |
| Deploy fails with `invalid_contract runner malformed` | Make sure the `.py` file is copied exactly from the repo, with no extra comment lines above `from genlayer import *` |
| `settle()` fails before its time | Wait until after `resolution_time` |
| `redeem()` returns 0 | Check `status()` — you may have lost the bet, or the market hasn't been settled yet |

Still confused? See [README.md](README.md) for the technical explanation,
or open an Issue in this repo.

---

*Bahasa Indonesia version: [Panduan Pemula](USER_GUIDE_ID.md).*
