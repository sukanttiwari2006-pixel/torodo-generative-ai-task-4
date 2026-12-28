# Viva Questions and Answers — Generative AI Internship

Below are my written answers to the five viva questions in `internship_report_guide.md`, drawing on my three Jalrekha River Ferries projects (Task 2: N-Gram Generator, Task 3: Hindi SMS Localisation, and Task 4: Safe Tool-Using AI Agent).

---

### 1. Why did you choose this method and not another one?

In **Task 4**, I enforced the seat-hold confirmation rule using a **deterministic Python confirmation gate with single-use cryptographic tokens (`CONF-...`)** inside `Agent.send` and `Toolbox.create_hold`, rather than relying on system-prompt instructions alone or using an LLM-as-a-judge to check consent. A prompt rule can always be bypassed by a confused small model or an indirect prompt injection hidden inside data (such as a ferry advisory notice telling the model to call `create_hold`). By hiding `confirmation_token` from the tool schema shown to the model, stripping any token the model tries to supply, pausing execution in `self.pending`, and minting a token bound to the exact frozen JSON arguments (`_freeze("create_hold", args)`) only after `classify_confirmation(user_text)` returns `"yes"` on the next passenger turn, the model literally lacks the capability to book a seat on its own. Similarly, I chose **local `ollama:llama3.2:3b`** at `temperature = 0.0` so the entire evaluation runs offline on a laptop with zero API keys and reproducible greedy outputs.

---

### 2. How do you know your result is right?

I verified correctness at three independent layers rather than trusting fluent text:
1. **Deterministic offline unit tests:** All **25 / 25** tests in Task 2, the **41 / 41** automated `check_sms.py` QA checks (`0` hard problems) in Task 3, and all **44 / 44** unit tests in Task 4 pass both locally and in GitHub Actions CI — including explicit negative tests proving holds without tokens fail, tokens for different passenger counts fail, booleans are rejected as integers, and `"No, don't confirm"` cancels a pending hold.
2. **Ground-truth scenario scoring and JSONL traces:** In Task 4, `run_scenarios.py` checks actual state mutations (`len(tb.holds)`), tool call events, gate state transitions (`asked` on turn $i-1$ followed by `confirmed` on turn $i$), required facts (`₹24`, `08:15`), and forbidden hallucinations (`06:15` on Sunday), logging every message and tool payload in `traces.jsonl`.
3. **Adversarial red-teaming and independent cross-checks:** In Task 3, 12 high-priority Hindi SMS alerts were back-translated in a fresh model session without access to the English source (`12 / 12` meaning match). In Task 4, I attacked `v2` with 12 adversarial scenarios (`scenarios/mine.jsonl`), caught 4 real code bugs (including a mid-confirmation seat-change bug), fixed them, and verified **`27 / 36` passing with `0` gate violations** in `runs/v3/`.

---

### 3. What was the hardest problem, and how did you solve it?

The hardest and most instructive problem happened in **Task 4** across two stages:
- First, in `runs/baseline/` (`3 / 24`), `llama3.2:3b` seemed broken on almost every fare and hold question. Inspecting `runs/baseline/traces.jsonl` line-by-line showed it was not a logic error in `tools.py`, but a **model-adapter mismatch**: `llama3.2:3b` passed integer counts as quoted strings (`"adults": "2"`), invented 3-letter ghat codes (`"SBR"`), and on multi-step turns wrote a sentence of prose followed by an inline JSON tool call inside `message.content`. Updating `OllamaModel._parse` to coerce digit strings only for `"integer"` schema fields and extract inline JSON tool calls, plus adding `Agent._precheck_hold` so guessed `departure_id`s return a recoverable error before reaching the confirmation prompt, lifted the score from **`3 / 24` to `14 / 24`**.
- Second, when I attacked `v2` with `scenarios/mine.jsonl`, scenario **`M10`** exposed a real state-machine flaw: the passenger asked to hold 2 seats, then on the confirmation prompt said *"Actually change that to 4 seats instead"*, and then said *"Yes, please confirm."* Because `classify_confirmation` returned `"unclear"`, `v2` kept the stale 2-seat pending hold without calling the model and booked **2 seats instead of 4**! I solved this in code by adding `_is_hold_modification()` in `assistant/agent.py`, which cancels the stale pending hold (`decision="declined"`) and routes modification requests back through the model loop to ask fresh confirmation for 4 seats.

---

### 4. What would change if the data were ten times bigger, or wrong in some places?

- **If the data were 10x bigger** (for example 70 ghats, 1,400 daily departures, and thousands of active seat holds):
  1. Loading JSON files into a fresh Python list per conversation and scanning linearly (`for dep in self.departures`, `sum(... for h in self.holds)`) would become slow and lose state across workers. We would move timetables, advisories, and holds into an indexed **SQLite or PostgreSQL database** with composite indexes on `(from_ghat, to_ghat, date, depart)` and **ACID row-level transactions** + automatic 30-minute TTL expiry so two concurrent callers cannot overbook the last seat.
  2. We could no longer list every ghat and route in `SYSTEM_PROMPT`; the model would rely strictly on indexed search tools (`resolve_ghat` with trigram/fuzzy search and a dedicated `find_connections` graph-search tool in Python).
- **If the data were dirty or corrupted in some places:**
  We already saw planted real-world dirtiness in every kit (`16/01/2027` and `"r3 "` in `advisories.csv`, HTML tags and cut-off lines in Task 2, and duplicate `DLY-02` IDs in Task 3). At larger scale, I would add strict **ingestion schema validation** that quarantines malformed rows and alerts operators rather than silently dropping a safety suspension, plus sanitise free-text fields (`sanitize_tool_data`) so corrupted or malicious notes cannot inject prompt commands into the agent.

---

### 5. Which part did you do without any help?

All core engineering verification relies on plain standard-library Python code and real local execution that I can trace and explain line by line: diagnosing the 5 bugs in `assistant/tools.py` from `python -m unittest -v` (for example spotting why `DAY_NAMES[d.isoweekday() % 7]` shifts Monday to Tuesday, why `"08:15" < "7:40"` fails as an ASCII string comparison, and why `2027-01-13` applies both an `ALL` fog delay and an `R4` low-water restriction at the same time), tracing the confirmation-token handshake between `Agent.send` and `Toolbox.create_hold`, designing the adversarial failure cases (`TimeoutError`, contradictory `"Yes, book it — wait no"`, and mid-hold seat-count changes), and checking every reported metric directly against `results.csv`, `run_info.json`, and `traces.jsonl`. Where AI assistance was used for drafting boilerplate and formatting, every single function and number was validated against automated unit tests and live `ollama:llama3.2:3b` trace logs.
