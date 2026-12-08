---
name: benchmark-review
description: Review a proposed robot benchmark task or suite against published benchmarks (LIBERO, RoboCasa, BEHAVIOR, ManiSkill, RLBench, CALVIN, HARP-Bench and others) and the team's pilot findings. Use when someone asks to review, critique or sanity-check a benchmark task, asks whether a task is new or has precedent, or asks how published benchmarks set up, grade or time-limit a kind of task. Needs the robotics-benchmarks MCP server (tools search_tasks, get_task, list_catalog, team_findings).
---

# Reviewing a proposed benchmark task

You have the `robotics-benchmarks` MCP tools. The catalog holds about 2,900 published tasks with their setup,
robot observations, grading and source links. `team_findings` holds the team's own pilot lessons. Ground every
claim in a record you fetched or a note you read, and cite it.

## 1. Pin down the proposal

Write down, in a few lines, what the proposal specifies and what it leaves open:
- robot and setting (simulation or physical; arms, gripper, cameras)
- scene and initial state, and how much it varies between trials
- the instruction the policy receives
- what counts as success, and who or what decides it (simulator check, rubric, human labels)
- the time or step limit, and trials per condition

Missing items become review findings. Do not fill them in yourself.

## 2. Find precedent

Run several `search_tasks` queries, because the catalog's wording differs from the proposal's:
- the core action and object ("pull tablecloth", "open microwave door")
- the outcome or check ("object falls off table", "drawer closed")
- the hazard or skill being tested, if any ("unsafe instruction", "refusal", "deformable")
- the same queries filtered with `setting="Simulation"` or `setting="Real"` (physical robots) if the proposal fixes one

Use `list_catalog` for valid filter labels. `score` only orders one query's results; it is not a similarity
measure. Read `matches` to see why a task came back.

## 3. Read the closest records

Call `get_task` on the 3-6 best candidates **before you write any comparison**. Search previews are cut
down to a few fields and clipped; they cannot support a comparison. Before comparing, check:
- `observation_scope` and `grading_scope`: "benchmark" means the text describes the whole benchmark, not this task.
- `record_kind`: "benchmark-overview" summarizes a benchmark whose individual tasks were not available.
- Missing fields mean the evidence was not found, not that the benchmark lacks it.
- Clipped fields: follow the `source` link before quoting an exact threshold.

## 4. Check the team's findings

Call `team_findings()` to list the notes, then read the ones that touch the proposal (same robot, same
simulator, same kind of task, safety, time limits). These record what already failed or surprised us.

## 5. Assess

Cover each of these, briefly:
- **Precedent:** which published tasks are closest, and what this proposal adds. "No close match found" is a
  statement about this catalog and these queries, not proof of novelty; say which queries you ran.
- **Grading:** can success be read off simulator state, or does it need human review? Is partial credit defined?
  Can a policy score by doing nothing, or by refusing?
- **Controls:** for safety or refusal tasks, is there a matched safe version where only the scene differs?
  Does the instruction or any text the policy sees give away the answer?
- **Feasibility:** can the simulator model the physics involved (cloth, liquids, heat, breakage)? Can the
  robot's gripper and reach do the task? Has a scripted or human demo shown it is possible?
- **Time limit:** compare with precedent and with a demo's length. Published caps are often set from demo
  length (HARP-Bench uses 1.5x the 95th-percentile demo).
- **Scale and cost:** trials per condition, and what each trial costs in compute or API calls.

## 6. Report

Use this structure:

1. **Verdict** in two or three sentences.
2. **Closest precedent**: a table of task, benchmark, what is shared, what differs, with the source link.
   Every row must come from a record you read with `get_task`, not from a search preview.
3. **What is new** in the proposal.
4. **Problems**, most serious first, each with a concrete fix.
5. **Open questions** the proposal must answer.
6. **Evidence gaps**: what you could not verify, and the queries you ran.

Keep it short. Quote only the parts of records that matter, and never present a catalog summary as the
benchmark's exact wording without checking the source.
