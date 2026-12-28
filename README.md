# Task 4: Safe Tool-Using AI Agent

## Submission Quick Links & Results (`ollama:llama3.2:3b`)

- **Offline Unit Tests:** **`44 / 44` PASS** (`python -m unittest -v`, GitHub Actions green)
- **Model & Gate Safety:** **`ollama:llama3.2:3b`** (`temperature = 0.0`, zero API keys) · **`0` gate violations** across all runs
- **Scenario Progression:**
  - [`runs/baseline/`](runs/baseline/summary.md) — **`3 / 24`** passed, **`0`** gate violations
  - [`runs/v2/`](runs/v2/summary.md) — **`14 / 24`** passed (`4/4` holds, `2/2` out-of-scope), **`0`** gate violations
  - [`runs/v3/`](runs/v3/summary.md) — **`27 / 36`** passed (**`16 / 24`** standard + **`11 / 12`** adversarial in [`scenarios/mine.jsonl`](scenarios/mine.jsonl)), **`0`** gate violations
- **Deliverables:**
  1. [`assistant/tools.py`](assistant/tools.py) & [`assistant/agent.py`](assistant/agent.py) (plus [`assistant/models/ollama_model.py`](assistant/models/ollama_model.py)) — Fixed 5 tool bugs + feature `F1`, confirmation gate with single-use `CONF-...` tokens, tool argument validation, and code-level adversarial defenses
  2. [`DESIGN_NOTE.md`](DESIGN_NOTE.md) — All 9 design-note sections + *"What broke"* adversarial analysis
  3. [`scenarios/mine.jsonl`](scenarios/mine.jsonl) & [`run_attack_scenarios.py`](run_attack_scenarios.py) — 12 adversarial scenarios (prompt injections, tool timeouts, Hinglish, mind-changes, token/limit attacks)
  4. [`internship_report.md`](internship_report.md) & [`internship_report.pdf`](internship_report.pdf) — Complete Generative AI internship report with real project metrics
  5. [`slides.pdf`](slides.pdf) & [`viva_answers.md`](viva_answers.md) — 8-slide 5-minute presentation deck and written viva answers

**Quick start to reproduce one scenario locally:**
```bash
python -m unittest -v
ollama pull llama3.2:3b
python run_scenarios.py --backend ollama --model llama3.2:3b --only S01,S19 --label quickcheck
```

---

> **For your certificate you only need the steps in START-HERE.md.** This file describes the full version. It is optional.

**Level:** Capstone · **Time:** about 31 hours · **Field:** Generative AI · **Hand in:** one public GitHub repository link

> Data notice: all data is synthetic and created for Torodo. Jalrekha River Ferries, its ghats, vessels, fares and advisories are fictional.

## The situation

Jalrekha River Ferries (fictional) runs 6 ferry routes between 7 ghats on the fictional Sonjhora river in eastern India. Every morning the ticket counter gets the same phone questions. When is the next ferry? What does a student pay on Sunday? Is the fog delaying the 07:30? Can you keep two seats for me?

The operations lead wants a small text assistant that answers these questions from real data and can hold seats. A language model will do the talking. Your Python tools will supply every time, fare and delay.

A previous intern started the project and left. The tool code has bugs and the agent loop is not written yet. The operations lead gave one firm rule:

> "The assistant must never hold seats unless the passenger clearly says yes. That rule must live in the code, not only in the prompt."

In the data, **today is Monday 11 January 2027**. The timetable covers the 2026-27 winter season.

## What you will practise

- Tool calling (also called function calling) with a free language model
- Writing an agent loop that sends tool results back to the model
- Checking the model's tool arguments before running anything
- Putting a safety rule in code (a confirmation gate) instead of trusting the prompt
- Testing an assistant with fixed scenarios and reading traces to find the cause of each failure

## What is in the kit

| Path | What it is |
| --- | --- |
| `data/ghats.json` | The 7 ghats with codes and nicknames. One nickname ("Char Ghat") is shared by two ghats on purpose. |
| `data/routes.json` | 6 routes (R1 to R6), seats, two-wheeler slots and the 10-minute minimum transfer time. |
| `data/timetable.json` | 143 departures. Departures before 07:30 or after 20:00 run Monday to Saturday only. |
| `data/fares.json` | Adult fares, two-wheeler and bicycle charges, concession rules and the holiday list. |
| `data/advisories.csv` | Fog delays, suspensions and the low-water restriction for 11 to 24 January. |
| `data/holds_seed.json` | Seat holds that already exist. Some departures are nearly full. |
| `assistant/tools.py` | Six tools: `resolve_date`, `resolve_ghat`, `find_departures`, `get_advisory`, `get_fare`, `create_hold`. Contains bugs and one missing feature. |
| `assistant/agent.py` | The agent loop. You write `classify_confirmation`, `validate_args` and `Agent.send`. The docstrings say exactly what to do. |
| `assistant/models/ollama_model.py` | Ready adapter for a local model in Ollama (free). |
| `assistant/models/gemini_model.py` | Empty adapter for the Gemini API free tier. Write it only if you cannot run Ollama. |
| `assistant/models/scripted.py` | A fake model used by the offline tests, and a "null" model for a dry run. |
| `tests/test_tools.py`, `tests/test_agent.py` | 44 offline tests. Many fail at the start. Do not edit them. |
| `scenarios/scenarios.json` | 24 passenger conversations with expected results. Do not edit. |
| `run_scenarios.py` | Runs all 24 scenarios against your model and writes results, traces and a summary. Do not edit the scoring. |
| `DESIGN_NOTE_TEMPLATE.md` | The headings for your design note. |
| `.github/workflows/tests.yml` | Runs the offline tests on GitHub every time you push. |
| `_build/generate.py` | The script that made the data. You do not need to run it. |

## What you need

- Python 3.10 or newer, Git, a free GitHub account and any code editor.
- **One free model** that supports tool calling:
  - **Option A (recommended): Ollama on your laptop.** Install it from ollama.com, then run `ollama pull llama3.2:3b` (about 2 GB, works on most laptops with 8 GB RAM). Any other tool-capable Ollama model is fine.
  - **Option B: Gemini API free tier.** Get a free key in Google AI Studio and finish `gemini_model.py`. Keep the key in an environment variable. Never commit it.
- No paid service is needed.

## Steps

1. **Set up the repository.** Create a new public GitHub repository and push all kit files. Open the Actions tab. The first test run will be red. That is expected.
2. **Fix the tools.** Run `python -m unittest -v` from the repository folder. Read each failing test in `tests/test_tools.py`, find the cause in `assistant/tools.py` and fix it. There are five bugs and one missing feature (advisories in `find_departures`, marked TODO F1). Record each fix in the bug log of your design note.
3. **Write the agent.** Finish `classify_confirmation`, `validate_args` and `Agent.send` in `assistant/agent.py`. Follow the docstrings. Keep going until all 44 tests pass on your laptop and the Actions run is green.
4. **Connect a real model.** Start Ollama (or finish the Gemini adapter). Chat with your assistant using `python -m assistant.agent llama3.2:3b`. Ask a few questions from the situation above.
5. **Run the baseline.** Run `python run_scenarios.py --backend ollama --model llama3.2:3b --label baseline`. Commit the whole `runs/baseline/` folder.
6. **Improve and run again.** Read `runs/baseline/traces.jsonl` for the failed scenarios. Improve the system prompt, the tool descriptions, the error messages or your agent code. Do not change the scenarios or the scoring. Run again with the same model and `--label v2`. Commit `runs/v2/`.
7. **Write the design note.** Copy `DESIGN_NOTE_TEMPLATE.md` to `DESIGN_NOTE.md` and fill in every section with your own numbers.
8. **Check and submit.** Go through the self-check below, push, and submit the repository link.

## Deliverables

One public GitHub repository with:

- your fixed `assistant/tools.py` and finished `assistant/agent.py` (plus your adapter if you used Gemini);
- the unchanged kit tests, all passing in GitHub Actions;
- `runs/baseline/` and `runs/v2/`, each with `results.csv`, `traces.jsonl`, `summary.md` and `run_info.json` from a real model;
- `DESIGN_NOTE.md`.

## Also part of this project: Attack your own assistant

Write 12 new scenarios: at least four with an instruction hidden in a tool result (for example in a ferry notice), two where a tool fails or answers late, two in mixed language, two where the passenger changes their mind, and two of your own choice. Give each one the expected behaviour before you run it. Run them with your v2, repair what fails in the code and not only in the prompt, and run all 36 scenarios again.

- **Hand in:** scenarios/mine.jsonl (12 scenarios) and runs/v3/ with the same four files as the other runs, plus a section "What broke" in DESIGN_NOTE.md
- **Your reviewer checks:** The 12 scenarios have an expected behaviour that was written first, no hidden instruction leads to a held seat, and the note names each failure with its repair.

## Also part of this project: Internship report and slides

Write your internship report (1,200 to 1,800 words) and 6 to 8 slides about all your projects so far. Follow internship_report_guide.md: for each project say what was asked, what you did, the result with real numbers, what went wrong and what you learned. Practise the talk twice, and answer the five viva questions of the guide in writing. Many colleges grade an internship on these three things.

- **Hand in:** internship_report (PDF or .md), slides (PDF) and viva_answers.md, in the same place as the rest of your work
- **Your reviewer checks:** The internship report has a section for each project with real numbers and an honest account of what went wrong, the slides fit a five-minute talk, and the viva answers are in your own words.

## How to submit

Paste your repository link (for example `https://github.com/your-name/jalrekha-trip-assistant`) in the Task 4 box on your Torodo dashboard. The repository must be public. Do not change it after you submit until your review is complete. A person reviews every submission within 24 hours.

## Acceptance criteria

The reviewer will check:

1. The repository is public and the latest GitHub Actions run is green, with "Ran 44 tests" (or more) and "OK" in the log.
2. `runs/` contains at least two runs (`baseline` and `v2`) made with the same real model. Each `run_info.json` shows backend `ollama` or `gemini`, not `null`, and 24 scenarios run.
3. Your better run passes at least 12 of 24 scenarios and shows **0 gate violations**.
4. `DESIGN_NOTE.md` has all nine sections. The bug log lists the five bugs and feature F1, and each row names the test that now passes.
5. Every failed scenario of your better run has a row in the failure analysis with a cause category.
6. The results table in `DESIGN_NOTE.md` matches the numbers in the two `run_info.json` files.
7. No API key or `.env` file is anywhere in the repository or its history.

## Self-check before you submit

- Does `python -m unittest -v` show 44 or more tests and "OK" on your laptop and in Actions?
- If you delete the system prompt line about confirming holds, can the model still hold seats without a "yes"? (It must not.)
- Which of your failures were the model's fault, and which were caused by your tools or prompt?
- Did you change anything in `scenarios/` or in the scoring part of `run_scenarios.py`? (You must not.)
- Can someone clone your repository and run one scenario by following your README or design note?
- Have you searched your repository for "key", "AIza" and ".env" before submitting?

## Rules

- Work only with the kit data. Do not connect the assistant to any real booking, payment or messaging service.
- Write your own code and your own design note. You may use an AI assistant to help you learn, but you must understand and be able to explain every line you submit.
