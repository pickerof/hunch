"""Verify the three existing Agentverse hosts or redeploy them with --apply."""

import argparse
import json
import time

import httpx
from dotenv import dotenv_values

from .build import HERE, build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Update changed code and restart affected hosts",
    )
    args = parser.parse_args()
    addresses = json.loads((HERE / "addresses.json").read_text())
    key = dotenv_values(HERE.parent / ".env")["AGENTVERSE_API_KEY"]
    with httpx.Client(
        base_url="https://agentverse.ai/v2/",
        timeout=25,
        headers={"Authorization": "Bearer " + key},
    ) as api:
        for role, address in addresses.items():
            path = "hosting/" + address
            profile = api.get("agents/" + address).raise_for_status().json()
            if (
                profile["agent_type"] != "hosted"
                or profile["handle"] != "hunch-" + role
            ):
                raise RuntimeError("Unexpected profile for " + role)
            files = build(role)
            source = json.dumps(
                [dict(name=k, value=v, language="python") for k, v in files.items()]
            )
            if key in source:
                raise ValueError("Unexpected credential in code")

            def current():
                saved = api.get(path + "/code").raise_for_status().json()
                return {
                    file["name"]: file["value"] for file in json.loads(saved["code"])
                }

            state = api.get(path).raise_for_status().json()
            if args.apply and (
                files != current() or not state["running"] or not state["compiled"]
            ):
                if state["running"]:
                    api.post(path + "/stop").raise_for_status()
                    # Shutdown is asynchronous. Let the old worker deregister first.
                    time.sleep(5)
                try:
                    api.put(path + "/code", json={"code": source}).raise_for_status()
                finally:
                    api.post(path + "/start").raise_for_status()
                for _ in range(100):
                    time.sleep(1)
                    state = api.get(path).raise_for_status().json()
                    if state["compiled"] is not None:
                        break
            ok = state["running"] and state["compiled"] and current() == files
            if ok:
                for attempt in range(10 if args.apply else 1):
                    listing = (
                        httpx.get(
                            "https://agentverse.ai/v1/search/agents/" + address,
                            timeout=10,
                        )
                        .raise_for_status()
                        .json()
                    )
                    ok = listing["status"] == "active" and listing["type"] == "hosted"
                    if ok or not args.apply:
                        break
                    time.sleep(2)
            print(
                role,
                "running with matching code" if ok else "check deployment and logs",
                flush=True,
            )
            if not ok:
                raise SystemExit(1)


if __name__ == "__main__":
    main()
