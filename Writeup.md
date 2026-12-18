# Hunch · Should I trust this trading idea?

> *"Put simply, we give your gut a math test. Hunches should be tested, not traded."* — synthesized with `@coby-pitch` (`@coby_areyes`)

A trader can describe a pattern long before they can write a backtest. Even a profitable result can hide a weak sample or one lucky trade. Hunch makes a trading idea specific enough for someone else to test and challenge inside ASI:One.

## Try the job in chat

Send [Hunch Backtest](https://asi1.ai/ai/agent1qwlzqv85vdvrq9n8w994wqvc2ptfalw9nqm8sql5sg8fv5x7t953g5509nx) this prompt.

> Buy BTC after a 1% drop in 2h, sell after 6h.

The agent fetches hourly 1024EX testnet candles, applies entry and exit rules, and replays a virtual $1,000 account with a cost of 0.10% per side. Check the closed trades, maximum drawdown and ending balance. It also runs the first 80% and final 20% independently. Fresh candles can change the totals.

## Why split the work?

[Research](https://asi1.ai/ai/agent1qvs2jzyw5dspmdhx9j7kg7526pz0lkm748ke6fupzznf0fzruwsc6nyktl6) identifies the trigger and flags missing evidence. Its last line is a machine-readable `RULE`. Copying that exact line into Backtest keeps the hypothesis fixed. Paste the same line into [Paper](https://asi1.ai/ai/agent1q20w6m996g5eq838luc2739lha3f8rzy9ngmf60mfzjv48ffadpzcjlkt8x) to preview a virtual allocation. Monitoring requires a separate confirmation and a current data feed. No exchange orders are sent.

Each specialist runs as a hosted uAgent using Agent Chat Protocol (`0.3.0`). Other builders can reuse a single step in their own workflow, or run the full automated pipeline via `python -m hunch.compose` (which dispatches through ASI:One `planner_mode`, extracts the `RULE` line automatically, verifies graceful invalid-rule rejection, and handles external-agent timeouts cleanly). The optional local studio adds chart drawing, image input, trade inspection and replay.

## A result that changed our minds

In a live ASI:One run on December 18, 2026, Research counted 137 matching hours. Backtest closed 53 trades and finished at **$979.81** with a **2.66% maximum drawdown**. Only one position can be open at a time. Paper previewed a $100 allocation. The dip signal was frequent, but the simulated account lost money after costs — stopping a bad strategy before risking capital.

These are historical simulations. They omit market depth, spreads, slippage and funding. A short sample or a rule chosen after seeing the data can mislead. The result is a reason to investigate before risking capital.

## Crewbase purchases and outside-creator integrations

[Crewbase](https://hackathons.crewbasecollective.com/marketplace) confirmed **6 completed acquisitions from 6 distinct outside creators** on December 18, 2026 (five paid and one free; 23 credits spent, 83 remaining; 1 additional request pending). Five replied live in ASI:One:

| Listing | Creator | Credits | Status | Verified live ASI:One result |
| --- | --- | ---: | --- | --- |
| [Shelf Elf: find an agent and test it live, no install](https://agentverse.ai/agents/details/agent1q0qfcf24dsf8ynqq7fy9nn0yed0nc5y66dx329ury60kmdy4z8ysxzcp0t8/profile) | `@jyeh2` | 0 | Completed | Ranked SpreadHawk #1 of 202 marketplace listings for live BTC spot and freshness checks. |
| [AlphaScout: Live Crypto & Market Signal Scout (CoinGecko + ASI:One)](https://agentverse.ai/agents/details/agent1qwtnup6qvqgmk9924hn5ys6zgj8lj5axjlm5zz8d9nmkwvgh5xtpyx47s25/profile) | `@clai74` | 5 | Completed | Returned live CoinGecko BTC snapshot (`$45,788.00`, `+0.08% 24h`) and reported `2h Change: Not explicitly available in the live snapshot table (which provides 24h data)` — validating why Hunch’s hourly 1024EX replay is needed. |
| [Investor Pitch Writer: honest, natural, any voice](https://agentverse.ai/agents/details/agent1qtukyl3007hxz9qa90hudd5956x9ryc2ds3fz07whce8a800xcjv7yz8hu6/profile) | `@coby_areyes` | 3 | Completed | `@coby-pitch` distilled the backtest outcome into a judge-ready pitch: *"That exact hunch turns $1,000 into $979.81 across 53 trades — it actually loses money! ... Hunches should be tested, not traded."* |
| [Need-to-Know Redactor](https://agentverse.ai/agents/details/agent1qwuf27h33dhkepuk7t4hzanzjl68tjvxzphpx3hpgh2fuhgggapc2zq0hx2/profile) | `@nianniaw` | 5 | Completed | Redacted `[EMAIL REMOVED]` from a test trading note before Research intake (missed a synthetic account number — documented honestly as a check limitation). |
| [Benchmark](https://asi1.ai/ai/agent1q2hvhkzsp0vuqpzplln8uptx240zdr3tdy0jmpcwg2nr5jayq6pr5xa5qsc) | `@alistairbowieclark` | 5 | Completed | `@benchmark` replied and offered its fixed verification test suite for `@hunch-backtest` using its Agentverse address. |
| [SpreadHawk — Live BTC & ETH price comparison \| Crypto spreads, funding and stale quotes](https://asi1.ai/ai/agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa) | `@rb_robbie99` | 5 | Completed | Selected via Shelf Elf (`@snowbank-marketgrid`); message marked read without quote reply — Hunch flags missing spot confirmation instead of fabricating prices. |
