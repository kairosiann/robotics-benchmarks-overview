#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=2.3,<3"]
# ///
"""Smoke test: start mcp_server.py over stdio as an agent's client would, and call every tool and the prompt.

    uv run test_mcp_server.py [FINDINGS_DIR]
"""

import json
import os
import sys
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent


def payload(result):
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


async def main():
    env = dict(os.environ)
    if len(sys.argv) > 1:
        env["FINDINGS_DIR"] = sys.argv[1]
    server = StdioServerParameters(command="uv", args=["run", "--quiet", str(ROOT / "mcp_server.py")], env=env)
    async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
        init = await session.initialize()
        print("server:", init.server_info.name)

        tools = sorted(tool.name for tool in (await session.list_tools()).tools)
        assert tools == ["get_task", "list_catalog", "search_tasks", "team_findings"], tools
        print("tools:", tools)

        catalog = payload(await session.call_tool("list_catalog", {}))
        assert catalog["total"] > 2000
        print("catalog:", catalog["total"], "records,", len(catalog["families"]), "families")

        found = payload(await session.call_tool("search_tasks", {"query": "open the microwave door", "limit": 3}))
        assert found["results"], "no search results"
        first = found["results"][0]
        assert "media" not in first["task"]
        print("search:", found["total"], "matches; top:", first["task"]["id"], "| matched", first["matches"][:2])

        filtered = payload(await session.call_tool("search_tasks", {"query": "pick", "setting": "Real", "limit": 2}))
        assert filtered["results"] and all(item["task"]["setting"] == "Real" for item in filtered["results"])
        wrong = await session.call_tool("search_tasks", {"query": "drawer", "setting": "Physical"})
        assert wrong.is_error and "Sim-to-real" in wrong.content[0].text
        print("search_tasks (unknown setting): agent sees:", wrong.content[0].text)

        record = payload(await session.call_tool("get_task", {"task_id": first["task"]["id"]}))
        assert record["id"] == first["task"]["id"] and "source" in record
        print("get_task:", len(json.dumps(record)), "bytes")

        big = payload(await session.call_tool("get_task", {"task_id": "contactbench-sim--tighten-screw-with-allen-key-from-table"}))
        assert "clipped" in str(big["goal"]), "long field was not clipped"
        print("get_task (largest record):", len(json.dumps(big)), "bytes after clipping")

        missing = await session.call_tool("get_task", {"task_id": "no-such-task"})
        assert missing.is_error and "search_tasks" in missing.content[0].text
        print("get_task (bad id): agent sees:", missing.content[0].text)
        bad_mode = await session.call_tool("search_tasks", {"query": "drawer", "mode": "fuzzy"})
        assert bad_mode.is_error and "mode must be" in bad_mode.content[0].text
        print("search_tasks (bad mode): agent sees:", bad_mode.content[0].text)

        notes = payload(await session.call_tool("team_findings", {}))
        print("team_findings:", [note["name"] for note in notes["notes"]] or notes.get("message"))
        if notes["notes"]:
            hit = payload(await session.call_tool("team_findings", {"topic": "time limit"}))
            print("team_findings('time limit'):", [note["name"] for note in hit["notes"]])

        prompts = [prompt.name for prompt in (await session.list_prompts()).prompts]
        assert prompts == ["review_task"], prompts
        prompt = await session.get_prompt("review_task", {"proposal": "Robot pulls a tablecloth from under plates."})
        text = prompt.messages[0].content.text
        assert "## 1. Pin down the proposal" in text and "tablecloth" in text
        print("prompt review_task:", len(text), "chars")
    print("OK")


anyio.run(main)
