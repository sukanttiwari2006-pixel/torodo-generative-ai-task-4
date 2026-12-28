# Design note: ferry trip assistant

Copy this file to `DESIGN_NOTE.md` and fill in every section. Keep it short and use numbers from your own runs.

## 1. Summary

Three or four sentences: what you built, which model you used, your best score and the gate result.

## 2. Model and setup

| Item | Your answer |
| --- | --- |
| Backend (ollama or gemini) | |
| Exact model name | |
| Temperature | |
| Laptop (CPU, RAM) or "API" | |
| Average seconds per scenario | |
| Date of your final run | |

## 3. Bug log

One row per problem you fixed in `assistant/tools.py` (the kit has five bugs and one missing feature).

| # | Function | What went wrong | Cause | Your fix | Test that now passes |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | | |

## 4. How the assistant works

A small diagram (text or Mermaid) of one turn: passenger message, model call, tool calls, tool results, answer.
Then explain in 3 to 5 sentences where the confirmation gate lives and why the model cannot get around it.

## 5. Results

| Run label | Model | Passed (of 24) | Gate violations | direct | fares | transfers | advisories | ghat_names | holds | out_of_scope |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | | | | | | | | | | |
| v2 | | | | | | | | | | |

## 6. What you changed between runs

List each change (system prompt, a tool description, an error message, agent code) and the effect you saw. Do not change `scenarios/` or the scoring in `run_scenarios.py`.

## 7. Failure analysis (best run)

One row for every failed scenario.

| Scenario | What happened (from traces.jsonl) | Cause category | What might fix it |
| --- | --- | --- | --- |

Cause categories: wrong tool, wrong arguments, wrong date, made-up value, ignored tool result, missing clarifying question, gave up (max steps), adapter problem, unfair check (explain).

## 8. Limits and risks

Three to five points. What would you NOT trust this assistant to do yet, and why?

## 9. Next steps

Two or three concrete things you would build or test next.
