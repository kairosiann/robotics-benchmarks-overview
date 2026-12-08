# Benchmark review agent: MCP server and skill

Lets any MCP-capable agent (Claude Code, Claude Desktop, Cursor, or your own) review a proposed robot benchmark task against the ~2,900 published tasks in this catalog.

Two parts:
- `mcp_server.py`: the tools. Search the catalog, read full task records, list families, read team findings.
- `skills/benchmark-review/SKILL.md`: the procedure. How to search for precedent, what to compare, and the report format.

## Requirements

[uv](https://docs.astral.sh/uv/) (`brew install uv`, or see its install page). It installs Python and the MCP SDK on first run; nothing else to install.

## Claude Code: install the plugin

One command, run in a terminal. It adds the tools and the review skill together:

```sh
claude plugin install benchmark-review --marketplace kairosiann/robotics-benchmarks-overview
```

On Claude Code older than 2.1.275, use two commands instead:

```sh
claude plugin marketplace add kairosiann/robotics-benchmarks-overview
claude plugin install benchmark-review@robotics-benchmarks
```

Start a new Claude Code session and ask: "Review this benchmark task: ...". The skill loads when the request matches. `/mcp` should list `plugin:benchmark-review:catalog` as connected. The install takes a few seconds and uses about 440 MB of disk, because the plugin is this whole repository, sources included.

To add your team's notes (see [Team findings](#team-findings)), set the plugin's one option to the folder's absolute path:

```sh
echo '{"findings_dir": "/absolute/path/to/findings"}' | claude plugin configure benchmark-review@robotics-benchmarks --values-stdin
```

To get a newer catalog later:

```sh
claude plugin marketplace update robotics-benchmarks
claude plugin update benchmark-review@robotics-benchmarks
```

## Claude Code: from a clone

Use this if you want to edit the server or the skill.

```sh
git clone https://github.com/kairosiann/robotics-benchmarks-overview.git
cd robotics-benchmarks-overview

# the tools
claude mcp add robotics-benchmarks --scope user -- uv run --quiet "$PWD/mcp_server.py"

# the review procedure
mkdir -p ~/.claude/skills && cp -r skills/benchmark-review ~/.claude/skills/
```

You can also run the procedure directly with `/mcp__robotics-benchmarks__review_task <proposal>`. To add team findings, add `-e FINDINGS_DIR=/path/to/findings` before the `--` in the `claude mcp add` line.

## Other agents (Claude Desktop, Cursor, Codex, your own)

Clone the repository, then add the server to the client's MCP config. `tasks.json` must stay next to `mcp_server.py`.

```json
{
  "mcpServers": {
    "robotics-benchmarks": {
      "command": "uv",
      "args": ["run", "--quiet", "/absolute/path/to/mcp_server.py"],
      "env": { "FINDINGS_DIR": "/absolute/path/to/findings" }
    }
  }
}
```

Leave out `env` if you have no team notes. For clients without skills, the same procedure is served as the MCP prompt `review_task`, or paste the body of `skills/benchmark-review/SKILL.md` into the agent's system prompt.

## Tools

| Tool | Use |
|---|---|
| `search_tasks(query, family?, setting?, suite?, mode?, limit?, offset?)` | Find precedent. Returns short previews with `matches` showing which term hit which field. |
| `get_task(task_id)` | Full record: goal or rubric, initial state, observations, grading evidence, sources. Fields over 6,000 characters are clipped with a pointer to the source. |
| `list_catalog()` | Families, settings and suites, for filter labels. |
| `team_findings(topic?)` | The team's own notes. No topic lists them; a topic returns matching notes in full. |

All tools are read-only and local: the server reads files and makes no network calls.

## Team findings

A folder of Markdown files, one topic per file, with the first non-heading line as its summary. The server reads it from the plugin's `findings_dir` option or the `FINDINGS_DIR` environment variable. Without one, `team_findings` returns nothing and reviews use the published catalog only.

This repository is public, so keep unpublished notes somewhere else: a private repository or shared folder that each teammate has a copy of. (`findings/` here is git-ignored as a guard.) Add a note whenever a pilot teaches something a reviewer should know; the agent reads new files on the next call, with no restart.

## Check it works

```sh
uv run test_mcp_server.py [/path/to/findings]
```

Starts the server as a client would and calls every tool and the prompt. Prints `OK` on success.

## Limits

- Search is keyword plus a synonym list (`task_concepts.json`), not semantic. Paraphrases can miss; the skill tells the agent to run several queries, and to treat "no match" as a statement about its queries, not proof of novelty.
- The catalog is a 2026-11-11 snapshot. Time limits are recorded for only a few families.
- Catalog summaries are not exact benchmark wording. Agents are told to check the source link before quoting thresholds.
- Source material has mixed licenses; see `THIRD_PARTY.md`.
