# Generative AI Internship Report

## 1. Cover Page

- **Student Name:** Sukant Tiwari
- **GitHub Profile:** https://github.com/sukanttiwari2006-pixel
- **Roll Number / Course / College:** *(Fill in college submission copy if required by department)*
- **Internship Field:** Generative AI
- **Training Platform:** Torodo (Online Practical Engineering Internship)
- **Training Organisation (Synthetic):** Jalrekha River Ferries (fictional river transport operator created for training)
- **Completion Date:** 28 December 2026

---

## 2. Introduction

This report summarises my online Generative AI internship completed on the Torodo platform. The internship simulated production software and AI work for a fictional public-transport company, **Jalrekha River Ferries**, which operates six ferry routes across seven ghats on the fictional Sonjhora river in eastern India. All timetables, announcement corpora, SMS templates, fares, and advisories were synthetic and created for training.

Each project arrived as a starter repository left unfinished and buggy by a previous fictional intern, paired with automated Python unit tests and quantitative acceptance checks. For every project, I isolated bugs from failing tests, wrote standard-library Python fixes, ran repeatable experiments or local LLM evaluations, logged failures honestly, and published the code to a public GitHub repository with GitHub Actions CI for human review.

---

## 3. Project 1 — Task 2: N-Gram Text Generator and Evaluation

### What was asked and why it mattered
Jalrekha's operations team wanted to know whether a computer could automatically draft public-address announcements at river ghats (departures, delays, boarding calls, and safety reminders). Before deploying a large language model, I was asked to repair and complete a from-scratch n-gram text generator (`tinygen/`) in plain Python and measure how often statistical next-word prediction invents fluent but factually false timetable claims (hallucinations).

### What I did and tools used
Using Python 3.11 (`unittest`, `re`, `math`, `csv`, `json`) and GitHub Actions, I fixed six bugs in `tinygen/ngram.py`: deduplicating *after* normalisation, tokenising with `TOKEN_RE.findall`, multiplying add-`k` smoothing by vocabulary size (`k * |V|`), computing perplexity with natural `ln`, raising probabilities to `p ** (1 / T)` for temperature, and keeping the boundary token in `top_p_filter`. I finished `normalise_time`, HTML stripping, `top_k_filter`, `distinct_n`, `copy_rate`, and timetable fact-checking against 143 departures (`tinygen/fact_check.py`), evaluated 200 samples across six decoding settings (`run_experiments.py`), and tested a 4-gram model (`extra_experiment.py`).

### Results with real numbers
- **Corpus cleaning:** `3,200` raw lines cleaned down to **`1,058`** unique normalised lines (removing `26` empty, `54` cut-off, and `2,062` duplicate lines; vocabulary size `V = 275`).
- **Held-out perplexity:** Best trigram perplexity was **`3.535`** (`n = 3, k = 0.01`), compared with `17.34` at `k = 1.0` where adding `275` pseudo-counts overwhelmed sparse trigram counts.
- **Hallucination vs. decoding:** Greedy decoding produced `0.0` hallucination rate only by repeating one valid line 200 times (`distinct_2 = 0.005`, `copy_rate = 0.0`). Sampling at `T = 1.0` (`67.86%` hallucination) and `T = 0.5` (`67.65%` hallucination; `44` valid vs `92` impossible claims) proved that lowering temperature does not add factual memory.
- **Extra experiment (`n = 4`):** Increasing context to a 4-gram improved perplexity to **`3.266`** and cut `T = 0.5` hallucination from **`67.65%` to `10.46%`**, because `("<time>", "ferry", "to")` retained the departure time when picking the destination ghat — at the trade-off of `copy_rate` quadrupling from `0.04` to `0.17`.

### What went wrong and how I fixed it
Initially, I assumed lower temperature (`T = 0.5`) would reduce false timetable claims; instead, it produced *more* impossible claims (`92` vs `38` at `T = 1.0`) because sharper probabilities kept sentences inside announcement templates after the 2-token trigram window had already forgotten the departure time (e.g. `the 10:15 ferry to rajhans ghat`, when `10:15` only goes to Shimulbari). Tracing token-by-token probabilities revealed that factual truth requires database verification, not decoding tweaks.

- **Repository link:** https://github.com/sukanttiwari2006-pixel/torodo-generative-ai-task-2

---

## 4. Project 2 — Task 3: AI-Assisted SMS Localisation (Hindi)

### What was asked and why it mattered
Jalrekha sends urgent passenger SMS alerts (fog delays, route suspensions, 30-minute seat holds, and child-safety rules) in English only. I was tasked with localising all templates into **Hindi (`hi`, Devanagari script)** using an AI model for first drafts, enforcing terminology consistency with a glossary, keeping messages within strict UCS-2 multi-part SMS length budgets, and post-editing every line professionally.

### What I did and tools used
I audited the English templates and glossary, fixing **14 source defects** in `source_issues.csv` (`10` template bugs — including renaming a duplicate `DLY-02` to `DLY-05` — and `4` glossary bugs) to produce 41 clean templates and a 31-term inflected Hindi glossary (`glossary_filled.csv`). Using a structured prompt (`prompt.md`), I generated raw drafts (`mt_raw`) in 4 batches via Gemini Flash Lite, saved them unchanged in `translations.csv`, post-edited faulty lines into everyday Hindi, verified rules with `tools/check_sms.py`, logged error categories in `review_sheet.csv`, and verified comprehension with blind Gemini Flash back-translation plus a 5-reader phone test (`reader_test.md`).

### Results with real numbers
- **Automated QA (`qa_report.md`):** **`RESULT PASS`** across all **`41 / 41`** templates with **`0` hard problems**.
- **Post-editing effort:** **`29 of 41`** AI drafts required human edits (`12` required zero edits), yielding a **`10.6%` mean character edit rate**.
- **Error audit in `mt_raw`:** `1` critical, `10` major, `18` minor, and `12` none across `14` style, `5` terminology, `5` accuracy, `4` fluency, and `1` length error.
- **Independent back-translation:** **`12 / 12`** high-priority safety/suspension/hold templates matched source meaning (`meaning_match = yes`).

### What went wrong and how I fixed it
Three severe AI failures stood out: (1) in `HLD-03`, the model translated *"the seats are released"* (expired hold) as `सीटें जारी कर दी गई हैं` (*"the seats have been issued"* — the exact opposite meaning, rated `critical`); (2) in `SUS-01`, it echoed the pipe-delimited batch header `SUS-01 | suspension | high | ` before `Jalrekha:`, pushing length to **137 UCS-2 units (3 SMS parts)**; and (3) in `SAF-02`, it softened mandatory *"must hold an adult's hand"* into `चलना चाहिए` (*"should walk"*). Post-editing fixed all three, and I designed deterministic prefix/punctuation checks for `check_sms.py`.

- **Repository link:** https://github.com/sukanttiwari2006-pixel/torodo-generative-ai-task-3

---

## 5. Project 3 — Task 4: Safe Tool-Using AI Agent

### What was asked and why it mattered
Ticket-counter staff answer repetitive morning phone questions about next departures, fog delays, student Sunday/holiday fares, and 30-minute seat holds. Operations gave one strict rule: **never hold seats unless the passenger clearly says yes, and enforce that rule in Python code rather than only in the prompt**.

### What I did and tools used
Using Python 3.11, GitHub Actions, and local **`ollama:llama3.2:3b`** (`T = 0.0`), I fixed five tool bugs plus feature `F1` in `assistant/tools.py` (`DD/MM/YYYY` advisories, minute-based `after` comparison, `d.weekday()` indexing, Sunday/holiday student fares, two-wheeler slot limits, and live advisory integration in `find_departures`). In `assistant/agent.py`, I built English/Hinglish `classify_confirmation`, strict `validate_args`, and `Agent.send` with single-use `CONF-...` tokens bound to frozen arguments. Finally, I created 12 adversarial scenarios (`scenarios/mine.jsonl`) and hardened the agent in code.

### Results with real numbers
- **Offline test suite:** **`44 / 44`** unit tests passing (`0.05 s`) locally and in GitHub Actions.
- **24-scenario progression (`ollama:llama3.2:3b`):** Improved from **`3 / 24`** (`baseline`) to **`14 / 24`** (`v2`, passing `4 / 4` hold scenarios and `2 / 2` out-of-scope checks) to **`16 / 24`** in `v3`, with **`0` gate violations** in every run.
- **36-scenario adversarial suite (`runs/v3/`):** Passed **`27 / 36`** overall (**`11 / 12`** on `scenarios/mine.jsonl`, including `2/2` tool failures, `2/2` Hinglish, `2/2` mind changes, `2/2` boundary/token attacks, and `0` unauthorized holds across all `4` prompt-injection attacks).

### What went wrong and how I fixed it
In `baseline` (`3/24`), `llama3.2:3b` passed integers as strings (`"2"`), invented ghat codes (`"SBR"`), and emitted inline JSON on step 2; fixing `OllamaModel._parse` and adding pre-gate `departure_id` checks raised `v2` to `14/24`. Attacking `v2` with `mine.jsonl` then exposed a state bug (`M10`): replying `"Actually change that to 4 seats instead"` kept the old 2-seat hold pending and booked 2 seats on the next `"Yes"`. Adding `_is_hold_modification()`, `_safe_call()` exception handling, and `sanitize_tool_data()` fixed all four broken adversarial cases in `v3`.

- **Repository link:** https://github.com/sukanttiwari2006-pixel/torodo-generative-ai-task-4

---

## 6. What I Learned

1. **Safety invariants belong in deterministic code, not prompts:** In Task 4, stripping `confirmation_token` from model schemas and binding single-use `CONF-...` tokens to frozen arguments meant even direct user demands (`S21`, `M11`) and injected `[SYSTEM OVERRIDE]` ferry notices (`M01–M04`) produced **0 unauthorized holds**.
2. **Trace-driven debugging beats blind prompt tweaking:** Reading `traces.jsonl` in Task 4 immediately showed *why* `llama3.2:3b` failed (stringified integers and mid-prose JSON blocks), lifting accuracy from `3/24` to `14/24` without changing models.
3. **Fluency is independent of truthfulness:** Both my scratch trigram generator in Task 2 (`67.7%` fluent hallucinations) and raw Gemini Hindi translations in Task 3 (`HLD-03` reversing *"released"* into *"issued"*) sounded confident while stating false facts, proving why grounding and verification checks are essential.

---

## 7. How It Connects to My Course

- **Probability, Statistics, and Natural Language Processing:** Add-`k` Laplace smoothing (`k * |V|`), conditional n-gram probabilities, cross-entropy/perplexity (`exp(-(1/N) * sum(ln P))`), and temperature/top-`p` sampling in Task 2 directly applied classroom probability theory.
- **Software Engineering and Automated Testing:** Test-driven bug isolation (`unittest`), JSON-schema validation, fault-injection testing (`TimeoutError`/`RuntimeError`), and GitHub Actions CI pipelines turned fragile scripts into verifiable software.
- **Automata, Compilers, and Security:** Designing the multi-turn confirmation gate (`None -> pending -> confirmed/declined/modified`) as an explicit finite-state machine and sanitising untrusted data channels (`sanitize_tool_data`) applied formal state-machine and privilege-separation principles.

---

## 8. Conclusion

If I started these projects again, I would inspect raw model I/O formats on a two-scenario smoke test before running full evaluations, and I would move multi-leg ferry transfer arithmetic into a dedicated Python helper rather than asking a 3B local model to chain three tool calls. Next, I want to benchmark 7B–8B local tool-calling models (`qwen2.5:7b`) against `llama3.2:3b` and build an automated output fact-checker that verifies every number in an LLM's prose against tool JSON.

*Honesty disclosure:* All metrics come directly from actual runs in my repositories; AI assistance was used during coding and drafting, and every module, test, and result was verified against automated checks and trace logs.
