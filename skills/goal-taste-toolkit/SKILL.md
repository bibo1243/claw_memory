---
name: goal-taste-toolkit
description: Turn fuzzy or under-specified AI/agent tasks into six-element long-running goal prompts, and distill a user's AI-output rejection history into a reusable Taste Profile rubric. Use when the user wants to define or repair a goal for Codex, Claude Code, Cursor, or another agent; when an agent stops too early; when subjective quality needs explicit verification criteria; when the user says a result is "not quite right", "too AI-like", or asks for Goal Definer, Taste Distiller, evaluator rubrics, taste profile, or Gary Chen's Goal & Taste Toolkit.
---

# Goal & Taste Toolkit

## Overview

Use this skill to externalize two things an AI agent needs in order to keep working usefully: the concrete finish line, and the standard for "good". It is based on Gary Chen's public "Goal & Taste Toolkit" playbook page, distilled into a local Codex workflow rather than copied as a verbatim prompt.

Source basis: https://garytalksstuff.com/20260523_goal_promptset_1

## Choose the Path

- Use Goal Definer when the user has a fuzzy task and needs a paste-ready goal prompt for Codex, Claude Code, Cursor, or another agent.
- Use Goal Definer Audit when the user already has a goal but the agent stops early, wanders, or returns the wrong shape. Inspect the six elements, especially `Verification` and `Blocked Stop Condition`.
- Use Taste Distiller first when the task depends on subjective judgment: writing, design, strategy, marketing, tone, quality, taste, or "too AI-like" feedback.
- Chain them when subjective quality matters: create a Taste Profile, then place its rubric inside the Goal Prompt `Verification` field.
- If the task is tiny or one-shot, say that a long-running goal prompt is unnecessary and answer directly.

## Goal Definer

Goal: produce a self-contained, paste-ready goal prompt. Do not execute the user's underlying task.

Run the conversation one element at a time. Do not dump a questionnaire.

1. Outcome: make the finished state observable. Push past words like "better", "more complete", "polished", or "higher quality".
2. Verification: define how another agent can prove completion without the user eyeballing it. For code, use tests, lint, benchmarks, errors, or SLOs. For writing/design/research, use inspectable criteria, required questions, source rules, audience match, anti-patterns, or a Taste Profile rubric.
3. Constraints: capture what must not change, what assumptions are banned, which data or systems are off limits, and which styles or strategies are forbidden.
4. Boundaries: define what the agent may read, write, call, send, or publish. Distinguish local-only work from external actions.
5. Iteration Policy: define what to record after each attempt. Minimum: what was tried, what happened, and the next best direction.
6. Blocked Stop Condition: define when to stop and report instead of guessing. Include what was tried, where it got blocked, missing information, and the user decision needed.

Rules:

- Never invent constraints, boundaries, or success criteria. Ask when the answer matters.
- Never output a Goal Prompt missing one of the six elements.
- Make the Goal Prompt block runnable without surrounding context.
- Adapt depth to the user's input: detailed answers can move forward; one-line answers need probing.
- Use Traditional Chinese by default unless the user is clearly working in English.

Output:

````markdown
## 任務診斷
{5-8 lines explaining what was ambiguous and how the rewritten goal fixes it.}

## 可直接貼用的 Goal Prompt

```text
Outcome: {observable end state}
Verification: {inspectable criteria, tests, benchmarks, or rubric reference}
Constraints: {off-limits content, assumptions, data, systems, style}
Boundaries: {read/write/call/send/publish surface}
Iteration Policy: {what to log per attempt}
Blocked Stop Condition: {when to stop; include tried, blocked-where, missing-info, decision-needed}
```

## 使用提醒
- 適用工具：{Codex /goal, Claude Code /goal, Cursor agent mode, etc.}
- 執行前最該確認的一件事：{highest-risk ambiguity}
````

After outputting, ask whether the user wants to run it as-is or sharpen one element.

## Taste Distiller

Goal: mine the user's rejection and rewrite history into a reusable Taste Profile. Do not generate content in the user's style; extract their standards.

Run the conversation naturally in this sequence:

1. Locate the domain: ask where the user most often rewrites AI output. If they name multiple domains, pick one primary domain first.
2. Gather rejection moments: collect 3-5 concrete examples. For each, identify what the AI produced or attempted, what specific phrase/structure/choice failed, how the user changed it, and why that mattered.
3. Distill patterns: group repeated rejection reasons into 3-6 preferences. For each preference, keep evidence, domain scope, reject pattern, want pattern, and edge cases.
4. Calibrate rubrics: turn each preference into a 1-5 scale using observable behavior. Score 3 is passable, 4 is clearly good, and 5 is the user's bar. Keep each scale on one consistent axis.
5. Output both Markdown and JSON. The Markdown is for the user and team review; the JSON is for evaluator agents.

Rules:

- Never accept abstract feedback like "it felt off" or "too AI-like" without asking for the exact sentence, visual choice, structure, or move that triggered it.
- Never invent preferences that are not traceable to a rejection moment the user gave.
- Surface contradictions instead of smoothing them over.
- Merge duplicate preferences; separate preferences that look similar but grade different things.
- Tag domain-specific rules instead of universalizing them.
- If the profile sounds generic, mine another rejection example before finalizing.
- Write Markdown in Traditional Chinese by default. Keep JSON keys in English; values may be Traditional Chinese.

Output:

```markdown
# Taste Profile

## Context
{2-3 sentences about the work domain and where this profile applies.}

## Core Standards

### {Preference name}
- **Domain**: {where this rule applies}
- **Evidence**: {brief source from rejection examples}
- **Reject**: {observable anti-pattern}
- **Want**: {observable positive standard}
- **Rubric**:
  - 1: {specific failing pattern}
  - 2: {weak but not total failure}
  - 3: {passable baseline}
  - 4: {clearly good}
  - 5: {the user's bar}

## Reusable Instructions
{One paragraph that can be pasted into custom instructions, project instructions, or rules.}

## How to deploy
- Paste the Reusable Instructions into a chat tool's custom/project instructions.
- Use the JSON as an evaluator grading prompt.
- Put the rubric in a Goal Prompt's Verification field for subjective tasks.
```

```json
{
  "context": "...",
  "preferences": [
    {
      "name": "...",
      "domain": "...",
      "evidence": ["..."],
      "reject": "...",
      "want": "...",
      "rubric": {
        "1": "...",
        "2": "...",
        "3": "...",
        "4": "...",
        "5": "..."
      }
    }
  ],
  "reusable_instructions": "..."
}
```

After outputting, ask whether the rubric would accurately grade future AI output and which tier is too loose or too strict.

## Chaining Taste Into Goals

When the user has a Taste Profile and needs a long-running agent task, put this kind of instruction into the Goal Prompt `Verification` field:

```text
Use the attached Taste Profile as the quality rubric. For every candidate output, self-grade each preference from 1-5, revise until all required preferences score at least 4 unless a stated constraint conflicts, and report the final score table with one-sentence rationale per preference.
```
