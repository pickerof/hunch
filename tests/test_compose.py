"""Tests for the programmatic multi-agent runner (hunch.compose)."""

from hunch import compose


def test_extract_rule_parses_valid_line_and_rejects_broken_json():
    reply = (
        "TEST PLAN\n"
        'RULE {"market":"BTC","direction":"drop","threshold":1.0,"window":2,"hold":6,"size":10.0,"name":"BTC 2h dip hold 6h"}\n'
    )
    extracted = compose.extract_rule(reply)
    assert extracted is not None
    assert extracted.startswith("RULE ")
    assert '"market":"BTC"' in extracted
    assert compose.extract_rule("RULE {not valid json}") is None


def test_offline_pipeline_chains_research_backtest_paper_and_error_recovery():
    report = compose.run_pipeline(offline=True)
    stages = [step["stage"] for step in report["steps"]]
    assert "external:shelf_elf" in stages
    assert "external:alpha_scout" in stages
    assert "external:investor_pitch" in stages
    assert stages[-4:] == [
        "hunch:research",
        "hunch:backtest",
        "hunch:paper",
        "hunch:error_recovery",
    ]
    assert report["rule_line"].startswith("RULE ")
    assert all(step["ok"] for step in report["steps"])
    backtest_step = next(s for s in report["steps"] if s["stage"] == "hunch:backtest")
    assert "$1,000" in backtest_step["reply"]
    paper_step = next(s for s in report["steps"] if s["stage"] == "hunch:paper")
    assert "PAPER PREVIEW" in paper_step["reply"]


def test_pipeline_survives_external_agent_failure():
    def flaky_caller(target: str, prompt: str):
        if target.startswith("@agent1qwpwev"):
            return {
                "ok": False,
                "target": target,
                "prompt": prompt,
                "session_id": "test",
                "timestamp": "2026-12-18T00:00:00+00:00",
                "reply": "",
                "error": "TimeoutError: no response",
            }
        return compose.offline_caller(target, prompt)

    report = compose.run_pipeline(
        external_keys=["spread_hawk", "alpha_scout"],
        caller=flaky_caller,
    )
    hawk = next(s for s in report["steps"] if s["stage"] == "external:spread_hawk")
    assert hawk["ok"] is False
    assert "TimeoutError" in hawk["error"]
    bt = next(s for s in report["steps"] if s["stage"] == "hunch:backtest")
    assert bt["ok"] is True
