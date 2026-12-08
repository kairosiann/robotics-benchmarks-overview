#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=2.3,<3"]
# ///
"""MCP server for the robotics benchmark task catalog.

Gives an agent four tools over the same catalog and search engine that task_api.py serves over HTTP:
search_tasks, get_task, list_catalog and team_findings. It also serves the benchmark-review skill as an
MCP prompt, so agents that cannot load Claude Code skills can still get the review procedure.

Run it with uv, which installs the MCP SDK on first use:

    uv run /path/to/robotics-benchmarks/mcp_server.py

Setup for Claude Code and other agents is in REVIEW_AGENT.md.

It speaks MCP over stdio, so the agent's client starts it as a subprocess. There is no port and no network
access; it reads tasks.json and, optionally, a folder of Markdown findings (FINDINGS_DIR).
"""

import json
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from task_api import TaskCatalog

ROOT = Path(__file__).resolve().parent
SKILL_PATH = ROOT / "skills" / "benchmark-review" / "SKILL.md"


def findings_dir():
    """Folder of team notes: FINDINGS_DIR, or the plugin's "Team findings folder" option, or ./findings.

    An empty value, or a "${...}" placeholder the host left unfilled, counts as not set. Without this an
    empty FINDINGS_DIR would mean the current folder, and the tool would read whatever Markdown is there.
    """
    for name in ("FINDINGS_DIR", "CLAUDE_PLUGIN_OPTION_FINDINGS_DIR"):
        value = os.environ.get(name, "").strip()
        if value and not value.startswith("${"):
            return Path(value).expanduser()
    return ROOT / "findings"


FINDINGS_DIR = findings_dir()

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

# Fields that only matter to a browser (pictures, videos); dropped so tool results stay small.
MEDIA_FIELDS = {"media", "video", "image", "media_source"}
# Search results carry a short preview; get_task returns the full record.
PREVIEW_CHARS = 500
FIELD_CHARS = 6000

CATALOG = TaskCatalog(json.loads((ROOT / "tasks.json").read_text(encoding="utf-8")))

mcp = MCPServer(
    "robotics-benchmarks",
    instructions=(
        "Catalog of about 2,900 published robot-manipulation benchmark tasks (LIBERO, RoboCasa, BEHAVIOR, "
        "ManiSkill, RLBench, CALVIN, HARP-Bench and others), with setup, robot observations, grading and "
        "source links. Use search_tasks to find precedent for a proposed task, get_task to read a full "
        "record before comparing, and cite source URLs. team_findings holds the team's own pilot notes. "
        "For the full review procedure, use the review_task prompt."
    ),
)


def clip(value, limit):
    """Shorten long text so one huge field (e.g. a 36 KB goal definition) cannot flood the context."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if len(text) <= limit:
        return value
    return text[:limit] + f" … [clipped {len(text) - limit:,} characters; read the source link for the rest]"


@mcp.tool(annotations=READ_ONLY)
def search_tasks(
    query: str,
    family: str = "",
    setting: str = "",
    suite: str = "",
    mode: str = "related",
    limit: int = 8,
    offset: int = 0,
) -> dict:
    """Search published benchmark tasks for precedent.

    query: a task description or keywords, e.g. "pull a tablecloth from under plates". Quotes group a phrase.
    family / setting / suite: optional exact labels from list_catalog (e.g. family="RoboCasa";
    setting is one of "Simulation", "Real", "Sim-to-real").
    mode: "related" ranks by shared terms and synonyms (default), "all" requires every term, "exact" matches a phrase.
    limit (1-25) and offset page through results; use next_offset for the next page.

    Each result has a short preview, a score that only orders this query's results (not a similarity
    percentage), and `matches` saying which term matched in which field. Call get_task before comparing.
    """
    for key, labels in (("family", CATALOG.metadata["families"]), ("setting", CATALOG.metadata["settings"])):
        value = locals()[key]
        if value and value.lower() not in {label.lower() for label in labels}:
            # An unknown label would match nothing and read as "no precedent". Say what is valid instead.
            raise ToolError(f"Unknown {key} {value!r}. Valid values: {', '.join(sorted(labels))}.")
    params = {"q": [query], "mode": [mode], "limit": [str(max(1, min(limit, 25)))], "offset": [str(offset)]}
    for key, value in (("family", family), ("setting", setting), ("suite", suite)):
        if value:
            params[key] = [value]
    try:
        result = CATALOG.search(params)
    except ValueError as exc:  # bad mode or filter: tell the agent so it can retry
        raise ToolError(str(exc)) from exc
    for item in result["results"]:
        item["task"] = {
            key: clip(value, PREVIEW_CHARS)
            for key, value in item["task"].items()
            if key not in MEDIA_FIELDS
        }
        item.pop("task_url", None)
    return result


@mcp.tool(annotations=READ_ONLY)
def get_task(task_id: str) -> dict:
    """Return one task's full record by id (from search_tasks): goal or rubric, initial conditions, setup,
    observations, grading evidence, and source URLs. Very long fields are clipped; follow the source link
    for the complete text. A missing field means the evidence was not available, not that it is absent
    from the benchmark."""
    task = CATALOG.by_id.get(task_id.strip())
    if task is None:
        raise ToolError(f"No task with id {task_id!r}. Use search_tasks to find ids.")
    return {key: clip(value, FIELD_CHARS) for key, value in task.items() if key not in MEDIA_FIELDS}


@mcp.tool(annotations=READ_ONLY)
def list_catalog() -> dict:
    """List benchmark families, settings, record kinds and per-benchmark suite counts. Use the labels here
    as search_tasks filters. record_kind "benchmark-overview" means the source's individual task
    definitions were unavailable; its reported_task_count is the source's own claim."""
    return CATALOG.metadata


def findings_files():
    if not FINDINGS_DIR.is_dir():
        return []
    return sorted(path for path in FINDINGS_DIR.glob("*.md") if path.is_file())


@mcp.tool(annotations=READ_ONLY)
def team_findings(topic: str = "") -> dict:
    """The team's own notes from pilots and reviews: lessons the published catalog does not contain.

    With no topic, lists the notes with a one-line summary each. With a topic, returns the full text of the
    note whose name matches it, or of every note that mentions it.
    """
    files = findings_files()
    if not files:
        return {"notes": [], "message": f"No team notes found in {FINDINGS_DIR}. Point FINDINGS_DIR, or the plugin's \"Team findings folder\" option, at a folder of Markdown notes."}

    def summary(path):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                return line.strip()[:200]
        return ""

    if not topic.strip():
        return {"notes": [{"name": path.stem, "summary": summary(path)} for path in files]}
    wanted = topic.strip().lower()
    by_name = [path for path in files if wanted in path.stem.lower()]
    hits = by_name or [path for path in files if wanted in path.read_text(encoding="utf-8").lower()]
    if not hits:
        return {"notes": [], "message": f"No note mentions {topic!r}.", "available": [path.stem for path in files]}
    return {"notes": [{"name": path.stem, "text": path.read_text(encoding="utf-8")} for path in hits]}


@mcp.prompt()
def review_task(proposal: str) -> str:
    """Review a proposed benchmark task against published precedent and the team's findings."""
    text = SKILL_PATH.read_text(encoding="utf-8")
    if text.startswith("---"):
        text = text.split("---", 2)[2].lstrip()
    return f"{text}\n\n## The proposal to review\n\n{proposal}"


if __name__ == "__main__":
    mcp.run()
