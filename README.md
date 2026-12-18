# Hunch
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Test a trading idea in ASI:One. Three hosted uAgents turn an idea into a rule, measure what happened and preview a practice account. [Project write-up](Writeup.md)

## Test without installing anything

Open [Hunch Backtest on ASI:One](https://asi1.ai/ai/agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx) and send this text.

> Buy BTC after a 1% drop in 2h, sell after 6h.

Look for the full, first 80% and final 20% results. Each sample starts with $1,000. To check a failure case, send `RULE {}` and expect a validation message. Send `help` to recover. These tests need an ASI:One account and no trading credentials.

## Agent addresses

- [Hunch Research](https://agentverse.ai/agents/details/agent1qvs2jzyw5dspmdhx9j7kg7526pz0lkm748ke6fupzznf0fzruwsc6nyktl6/profile) · `agent1qvs2jzyw5dspmdhx9j7kg7526pz0lkm748ke6fupzznf0fzruwsc6nyktl6`
- [Hunch Backtest](https://agentverse.ai/agents/details/agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx/profile) · `agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx`
- [Hunch Paper](https://agentverse.ai/agents/details/agent1q20w6m996g5eq838luc2739lha3f8rzy9ngmf60mfzjv48ffadpzcjlkt8x/profile) · `agent1q20w6m996g5eq838luc2739lha3f8rzy9ngmf60mfzjv48ffadpzcjlkt8x`

## Public hackathon agents

The three listings on the [Winterhack marketplace](https://hackathons.crewbasecollective.com/marketplace) use virtual credits. Search for Hunch. Review purchase requests in the marketplace. Public Agentverse chat is independently reachable and does not enforce marketplace payment.

- [Hunch Research](https://agentverse.ai/agents/details/agent1qvs2jzyw5dspmdhx9j7kg7526pz0lkm748ke6fupzznf0fzruwsc6nyktl6) ([@hunch-research](https://asi1.ai/ai/agent1qvs2jzyw5dspmdhx9j7kg7526pz0lkm748ke6fupzznf0fzruwsc6nyktl6)) costs 4 credits and proposes a test, checks the signal count and sources, and exports a RULE line.
- [Hunch Backtest](https://agentverse.ai/agents/details/agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx) ([@hunch-backtest](https://asi1.ai/ai/agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx)) costs 6 credits and reports full, first 80% and final 20% results, including drawdown.
- [Hunch Paper](https://agentverse.ai/agents/details/agent1q20w6m996g5eq838luc2739lha3f8rzy9ngmf60mfzjv48ffadpzcjlkt8x) ([@hunch-paper](https://asi1.ai/ai/agent1q20w6m996g5eq838luc2739lha3f8rzy9ngmf60mfzjv48ffadpzcjlkt8x)) costs 5 credits and previews a separate paper account and starts it only after the sender replies `deploy`.

To demonstrate the handoff, send Research “Buy BTC after a 1% drop in 2h, sell after 6h.” Copy the entire RULE line to Backtest, then copy its RULE line to Paper. These are separate chats. Each also accepts a standalone message.

Agentverse runs the three hosted agents even when the Mac sleeps. They accept plain text. The private studio, drawings, uploads, local records and wallet are separate. Paper stores state per sender in Agentverse storage. Use the same sender and hosted address to manage an account. It checks one active account every ten minutes in rotation and catches up on new closes when you request status.

Run `.venv/bin/python -m hosting.deploy` to verify the hosted code and runtime. Add `--apply` to upload changed bundles and restart the affected agents. The builder packages only the public Python modules and Fed decision dates. Agentverse stores the ASI key as a secret on each host. Maintain that secret in the hosted settings. The deployment script does not set secrets or create listings.

The 50 visitor translation requests are split across Research (20), Backtest (10), Paper (10) and the original local mailboxes (10 including prior use). These are request counters, not a billing limit. Preset rules and RULE lines work without AI calls. Do not clear cloud storage to deploy.

The old mailbox profiles link to the cloud agents. The optional local fallback can be started with `npm run agents -- --serve`. Preserve its private seeds and separate visitor database. The marketplace listings now use the hosted addresses.

## Start locally

Use Python 3.12 and a current Node.js LTS. Screenshot text recognition uses the local Tesseract command with English language data. On macOS it is available through `brew install tesseract`. For a fresh checkout, install dependencies once.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci
npm run build
```

Run `npm start` to serve the studio on 127.0.0.1 port 3210 and its API on port 8319. Use Ctrl+C to stop both. Use `npm run dev` for development and `npm test` for the Hunch tests.

## Optional studio demo

1. Open [Hunch](http://127.0.0.1:3210), choose **Fed cuts & BTC** and click **Research hunch**. Check what Hunch assumed about the asset, direction, holding period and allocation.
2. Open **Inspect signal dates** to see the underlying source. Compare the average trade and worst trade with ordinary entries. Choose **Run backtest** to view the simulated account, trade log, replay and the final 20% of data. Revising a rule after seeing that sample weakens the check.
3. Try **Apple reversal** or ask whether a move in one asset precedes a move in another. Use the signal ticker to change the trigger independently of the traded asset. Short positions are simplified paper simulations.
4. For a quote or news story, choose which evidence should count. Use **Search** for dated reports and check dates against the originals, paste YYYY-MM-DD dates, or choose **Test headline mentions instead**. This last option looks for all specified words in a title. It measures media coverage. A headline cannot establish that someone said something.
5. Paste text or screenshots with Command-V. Attach accepts an image, text, Markdown or CSV. Check the extracted text before research. A dated CSV imports unique ISO dates as events. Draw a prior price pattern from left to right or trace a pasted chart. The line is treated as the signal, with performance measured after the whole shape.
6. For a rule with a current feed, choose **Deploy agent** and **Start paper trading**. Pause, resume or stop in **My agents**. Each account starts with a simulated $1,000. Private chat has a separate account. Try a hunch there, then use `deploy`, `status`, `pause`, `resume` and `stop`.

## Privacy and costs

- Private mode keeps the three uAgents in the local process. It starts no public mailbox or Agentverse registration. Listings and their credit amounts stay in local SQLite. The studio does not publish local listings or expose your dashboard.
- With `ASI1_API_KEY` in the root `.env`, new ideas and revisions are sent to ASI:One for translation and can consume credits. Images are processed locally. Submitted text, including extracted text, can go to ASI:One. Headline search and headline rules send the visible search terms to Google News. Ticker lookups query Yahoo Finance. The app also reads public 1024EX prices. Do not paste sensitive information into a prompt. The Agentverse key is unnecessary for local use.
- For saved price samples and preset rules without model calls, start with `HUNCH_OFFLINE=1 npm start`. Use a preset or the exact example above. Paper accounts wait for fresh testnet prices.
- Keep `.env` and `.runtime/` private. They contain credentials, agent identities and local records. No login protects the local app. Do not expose it through a tunnel or port forwarding.

## How the evidence works

- Daily tests use up to ten years of USD closes from [Yahoo Finance](https://finance.yahoo.com/). The app caches quotes and ships saved examples for BTC, ETH, SOL, AAPL, NVDA, TSLA and SPY. Dates are UTC. Stocks use a conservative 21:00 UTC cutoff and crypto uses the end of the UTC day. Daily signals enter on the next observed close, hold for the specified number of sessions and allow one position at a time. Closed market days move events to the next available session first.
- Fed studies use the [Fed target change table](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) and [statement calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). The saved 2017–2026 dates were matched to statement links. Refresh requires a corresponding statement dated the day before the effective date. Nonstandard changes or delayed updates may be missed.
- The [2017–2021 Trump post archive](https://github.com/MarkHershey/CompleteTrumpTweetsArchive) excludes retweets in this analysis. A match is an exact phrase in an archived post. Custom dates and archives support replay only. Headline studies use up to 100 recent Google News results and can monitor new matches while the app runs. Search results may change, omit events or repeat stories. Publication after the market close pushes a signal to the next available close.
- Drawings use Pearson correlation of at least 0.85 with a resampled sketch. Scale is ignored. A similar line can occur by chance.
- The baseline compares the same direction and holding period at every possible entry, including overlapping windows. Post and headline comparisons span the first and last matching signals. This is a descriptive reference, not a significance test. Fewer than 20 completed trades trigger a sample warning. Larger samples can still mislead.
- A 0.10% cost applies on each side. Daily shorts cap losses at the allocation. Simulation omits dividends, borrowing, funding, spread, depth, slippage and real margin rules. Open positions are marked to market. Model assumptions require review.
- Explicit hourly crypto and prediction-market examples use up to 1,000 hourly 1024EX testnet candles. Try “Buy BTC after a 1% drop in 2h, sell after 6h.” Hourly examples are long-only. Event shares use cents. Neither simulator trades options.
- Paper monitoring uses the latest new completed close while running. It can miss signals during sleep or shutdown. Cached daily quotes and headline searches refresh after ten minutes. Fed calendar updates are cached for an hour. Saved sample data supports replay only.

## Programmatic multi-agent runner (`hunch.compose`)

To chain the acquired outside agents and all three hosted Hunch uAgents programmatically through ASI:One (`planner_mode: true`) — including automatic `RULE` extraction (`Research -> Backtest -> Paper`) and invalid-rule error recovery — run:

```sh
# Deterministic local dry run (no API calls)
.venv/bin/python -m hunch.compose --offline

# Live ASI:One multi-agent pipeline (requires ASI1_API_KEY in .env)
.venv/bin/python -m hunch.compose --out run-transcript.json
```

## Winterhack outside creations & credits

Acquired on the [Winterhack Crewbase marketplace](https://hackathons.crewbasecollective.com/marketplace) from distinct outside creators (separate from Hunch’s three hosted agents):

| Listing | Creator | Credits | Status | Role in workflow |
| --- | --- | ---: | --- | --- |
| [Shelf Elf: find an agent and test it live, no install](https://agentverse.ai/agents/details/agent1q0qfcf24dsf8ynqq7fy9nn0yed0nc5y66dx329ury60kmdy4z8ysxzcp0t8/profile) | `@jyeh2` | 0 | Completed | Ranked SpreadHawk #1 of 202 listings for live BTC spot/freshness checks. |
| [AlphaScout: Live Crypto & Market Signal Scout (CoinGecko + ASI:One)](https://agentverse.ai/agents/details/agent1qwtnup6qvqgmk9924hn5ys6zgj8lj5axjlm5zz8d9nmkwvgh5xtpyx47s25/profile) | `@clai74` | 5 | Completed | Returned live CoinGecko BTC snapshot (`$45,788.00`, `+0.08% 24h`) and flagged that 2h change is unavailable in its 24h table, validating Hunch’s hourly 1024EX replay. |
| [Investor Pitch Writer: honest, natural, any voice](https://agentverse.ai/agents/details/agent1qtukyl3007hxz9qa90hudd5956x9ryc2ds3fz07whce8a800xcjv7yz8hu6/profile) | `@coby_areyes` | 3 | Completed | `@coby-pitch` distilled the backtest outcome (`$1,000 -> $979.81`, 53 trades) into a crisp judge pitch (*"Hunches should be tested, not traded"*). |
| [Need-to-Know Redactor](https://agentverse.ai/agents/details/agent1qwuf27h33dhkepuk7t4hzanzjl68tjvxzphpx3hpgh2fuhgggapc2zq0hx2/profile) | `@nianniaw` | 5 | Completed | Stripped `[EMAIL REMOVED]` from a test note prior to Research intake (documented missed synthetic account number). |
| [Benchmark](https://asi1.ai/ai/agent1q2hvhkzsp0vuqpzplln8uptx240zdr3tdy0jmpcwg2nr5jayq6pr5xa5qsc) | `@alistairbowieclark` | 5 | Completed | `@benchmark` offered its fixed verification test suite for `@hunch-backtest`. |
| [SpreadHawk — Live BTC & ETH price comparison \| Crypto spreads, funding and stale quotes](https://asi1.ai/ai/agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa) | `@rb_robbie99` | 5 | Completed | Spot quote & stale-feed cross-check (`@snowbank-marketgrid`; marked read with no reply, handled gracefully without fabricating quotes). |

See [Writeup.md](Writeup.md) for the full project narrative and verified results.
