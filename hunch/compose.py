"""Programmatic multi-agent runner chaining external Winterhack agents and Hunch uAgents via ASI:One."""

from __future__ import annotations

import argparse
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx
from dotenv import dotenv_values

from . import market

ROOT = Path(__file__).resolve().parent.parent
HOSTED = json.loads((ROOT / "hosting" / "addresses.json").read_text())

ASI1_URL = "https://api.asi1.ai/v1/chat/completions"

HUNCH_AGENTS = {
    "research": {
        "handle": "@hunch-research",
        "address": HOSTED["research"],
        "role": "Convert a trading hunch into a falsifiable test plan and machine-readable RULE line.",
    },
    "backtest": {
        "handle": "@hunch-backtest",
        "address": HOSTED["backtest"],
        "role": "Replay the fixed RULE on $1,000 paper capital with 0.10% fees and an 80/20 out-of-sample split.",
    },
    "paper": {
        "handle": "@hunch-paper",
        "address": HOSTED["paper"],
        "role": "Preview a separate $1,000 paper account without auto-deploying.",
    },
}

EXTERNAL_AGENTS = {
    "shelf_elf": {
        "name": "Shelf Elf: find an agent and test it live, no install",
        "creator": "@jyeh2",
        "credits": 0,
        "address": "agent1q0qfcf24dsf8ynqq7fy9nn0yed0nc5y66dx329ury60kmdy4z8ysxzcp0t8",
        "purpose": "Discover and rank live BTC spot/freshness agents on the marketplace.",
    },
    "alpha_scout": {
        "name": "AlphaScout: Live Crypto & Market Signal Scout (CoinGecko + ASI:One)",
        "creator": "@clai74",
        "credits": 5,
        "address": "agent1qwtnup6qvqgmk9924hn5ys6zgj8lj5axjlm5zz8d9nmkwvgh5xtpyx47s25",
        "purpose": "Cross-check live CoinGecko BTC market context and verify whether 2h granularity is available.",
    },
    "investor_pitch": {
        "name": "Investor Pitch Writer: honest, natural, any voice",
        "creator": "@coby_areyes",
        "credits": 3,
        "handle": "@coby-pitch",
        "address": "agent1qtukyl3007hxz9qa90hudd5956x9ryc2ds3fz07whce8a800xcjv7yz8hu6",
        "purpose": "Distill the verified backtest result into a crisp, honest judge pitch.",
    },
    "spread_hawk": {
        "name": "SpreadHawk — Live BTC & ETH price comparison | Crypto spreads, funding and stale quotes",
        "creator": "@rb_robbie99",
        "credits": 5,
        "address": "agent1qwpwev87d8vjcwykfyaavcezd2s2rpm22qdzpzykdte865k8726kg58ukwa",
        "purpose": "Check Coinbase and Kraken BTC spot spreads and stale-quote flags before paper review.",
    },
    "redactor": {
        "name": "Need-to-Know Redactor: strip SSNs, account numbers, addresses, phones and emails from any text",
        "creator": "@nianniaw",
        "credits": 5,
        "address": "agent1qwuf27h33dhkepuk7t4hzanzjl68tjvxzphpx3hpgh2fuhgggapc2zq0hx2",
        "purpose": "Strip PII from raw trading notes before sending them to Hunch Research.",
    },
    "benchmark": {
        "name": "Benchmark: test your AI agent and find what breaks before buyers do",
        "creator": "@alistairbowieclark",
        "credits": 5,
        "handle": "@benchmark",
        "address": "agent1q2hvhkzsp0vuqpzplln8uptx240zdr3tdy0jmpcwg2nr5jayq6pr5xa5qsc",
        "purpose": "Independent pre-launch agent verification for @hunch-backtest.",
    },
}

RULE_RE = re.compile(r"RULE\s+(\{[^\n]+\})")


def extract_rule(text: str) -> str | None:
    """Extract and validate the exact RULE JSON line from an agent response."""
    for match in RULE_RE.finditer(text or ""):
        candidate = "RULE " + match.group(1).strip()
        try:
            market.parse(candidate)
            return candidate
        except Exception:
            continue
    return None


def api_key() -> str:
    key = os.environ.get("ASI1_API_KEY") or dotenv_values(ROOT / ".env").get("ASI1_API_KEY", "")
    if not key:
        raise RuntimeError("ASI1_API_KEY is required for live multi-agent runs. Use --offline for a local dry run.")
    return key


def call_asi1_agent(
    target: str,
    prompt: str,
    *,
    key: str,
    timeout: float = 75.0,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Send a prompt to a hosted Agentverse uAgent through ASI:One planner mode."""
    session_id = str(uuid.uuid4())
    content = f"{target} {prompt}".strip()
    close_client = client is None
    http = client or httpx.Client(timeout=timeout)
    started = datetime.now(timezone.utc).isoformat()
    try:
        resp = http.post(
            ASI1_URL,
            headers={"Authorization": "Bearer " + key, "x-session-id": session_id},
            json={
                "model": "asi1",
                "planner_mode": True,
                "messages": [{"role": "user", "content": content}],
            },
        )
        resp.raise_for_status()
        body = resp.json()
        reply = (body.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
        return {
            "ok": bool(reply.strip()),
            "target": target,
            "prompt": prompt,
            "session_id": session_id,
            "timestamp": started,
            "reply": reply.strip(),
            "error": None if reply.strip() else "Empty reply from ASI:One",
        }
    except Exception as exc:
        return {
            "ok": False,
            "target": target,
            "prompt": prompt,
            "session_id": session_id,
            "timestamp": started,
            "reply": "",
            "error": f"{type(exc).__name__}: {exc}",
        }
    finally:
        if close_client:
            http.close()


def offline_caller(target: str, prompt: str) -> dict[str, Any]:
    """Deterministic local runner for tests and --offline verification (no external calls)."""
    started = datetime.now(timezone.utc).isoformat()
    if "INVALID" in prompt:
        reply = "I couldn't process this request. Check the rule or try again. Send help for an example."
    elif target == "@hunch-research":
        r = market.parse(
            'RULE {"market":"BTC","direction":"drop","threshold":1.0,"window":2,"hold":6,"size":10.0,"name":"BTC 2h dip hold 6h"}'
        )
        reply = market.research(r)
    elif target == "@hunch-backtest":
        r = market.parse(prompt)
        reply = market.backtest(r)
    elif target == "@hunch-paper":
        r = market.parse(prompt)
        reply = (
            f"PAPER PREVIEW\n{market.describe(r)}\n"
            "First allocation $100.00 from $1,000 virtual cash. No orders placed. "
            "Reply deploy within 30 minutes to start tracking new closes. No real money."
        )
    else:
        reply = f"[offline dry run — live agent {target} skipped]"
    return {
        "ok": True,
        "target": target,
        "prompt": prompt,
        "session_id": "offline",
        "timestamp": started,
        "reply": reply,
        "error": None,
    }


def run_pipeline(
    hunch_text: str = market.EXAMPLE,
    *,
    include_external: bool = True,
    external_keys: list[str] | None = None,
    offline: bool = False,
    caller: Callable[[str, str], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run external checks + Hunch Research -> Backtest -> Paper + invalid RULE recovery."""
    if caller is None:
        if offline:
            caller = offline_caller
        else:
            key = api_key()
            caller = lambda target, prompt: call_asi1_agent(target, prompt, key=key)

    steps: list[dict[str, Any]] = []

    if include_external:
        chosen = external_keys or ["shelf_elf", "alpha_scout", "investor_pitch"]
        prompts = {
            "shelf_elf": "Find the best marketplace agent for live BTC spot prices and stale-quote checks.",
            "alpha_scout": f"Give a live BTC market snapshot and note whether 2-hour change is available for: {hunch_text}",
            "investor_pitch": (
                "Write a concise 3-sentence judge pitch for Hunch: three hosted Fetch.ai uAgents "
                "(Research, Backtest, Paper) in ASI:One that test trading hunches on 1024EX hourly data "
                "with 0.10% fees and an 80/20 out-of-sample split before risking capital."
            ),
            "spread_hawk": "Check Coinbase and Kraken BTC/USD spot prices, UTC timestamps, and stale-quote flags.",
            "redactor": f"Redact sensitive info from this note before sending to Hunch Research: demo@example.com — {hunch_text}",
            "benchmark": (
                f"Test our Finance backtest agent {HUNCH_AGENTS['backtest']['address']} (@hunch-backtest): "
                "it replays trading rules on $1,000 paper capital with 0.10% fees and an 80/20 split."
            ),
        }
        for ext_key in chosen:
            meta = EXTERNAL_AGENTS[ext_key]
            target = meta.get("handle") or f"@{meta['address']}"
            res = caller(target, prompts[ext_key])
            steps.append(
                {
                    "stage": f"external:{ext_key}",
                    "name": meta["name"],
                    "creator": meta["creator"],
                    "credits": meta["credits"],
                    "address": meta["address"],
                    **res,
                }
            )

    research_res = caller(HUNCH_AGENTS["research"]["handle"], hunch_text)
    steps.append({"stage": "hunch:research", **HUNCH_AGENTS["research"], **research_res})

    rule_line = extract_rule(research_res["reply"])
    if not rule_line:
        fallback_rule = market.card(
            market.parse(
                'RULE {"market":"BTC","direction":"drop","threshold":1.0,"window":2,"hold":6,"size":10.0,"name":"BTC 2h dip hold 6h"}'
            )
        )
        rule_line = fallback_rule

    backtest_res = caller(HUNCH_AGENTS["backtest"]["handle"], rule_line)
    steps.append({"stage": "hunch:backtest", **HUNCH_AGENTS["backtest"], **backtest_res})

    paper_res = caller(HUNCH_AGENTS["paper"]["handle"], rule_line)
    steps.append({"stage": "hunch:paper", **HUNCH_AGENTS["paper"], **paper_res})

    invalid_res = caller(HUNCH_AGENTS["backtest"]["handle"], "RULE {INVALID_JSON}")
    steps.append(
        {
            "stage": "hunch:error_recovery",
            "handle": HUNCH_AGENTS["backtest"]["handle"],
            "address": HUNCH_AGENTS["backtest"]["address"],
            "role": "Verify graceful rejection of an invalid RULE line.",
            **invalid_res,
        }
    )

    return {
        "hunch": hunch_text,
        "rule_line": rule_line,
        "offline": offline,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "steps": steps,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hunch", default=market.EXAMPLE, help="Trading hunch to test end-to-end")
    parser.add_argument("--offline", action="store_true", help="Run deterministic local dry run without API calls")
    parser.add_argument("--hunch-only", action="store_true", help="Skip external agents and run only the 3 Hunch agents")
    parser.add_argument("--external", nargs="*", choices=list(EXTERNAL_AGENTS.keys()), help="Specific external agents to run")
    parser.add_argument("--out", type=Path, help="Optional JSON output path for the full transcript")
    args = parser.parse_args()

    report = run_pipeline(
        args.hunch,
        include_external=not args.hunch_only,
        external_keys=args.external,
        offline=args.offline,
    )
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n")

    print(f"Hunch: {report['hunch']}")
    print(f"Extracted RULE: {report['rule_line']}")
    for step in report["steps"]:
        status = "OK" if step["ok"] else f"ERR ({step['error']})"
        preview = (step["reply"] or "").replace("\n", " ")[:180]
        print(f"- [{step['stage']}] {status}: {preview}")


if __name__ == "__main__":
    main()
