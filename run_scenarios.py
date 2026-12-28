"""Run the 24 passenger scenarios against a real model and score them.

Examples:
    python run_scenarios.py --backend ollama --model llama3.2:3b
    python run_scenarios.py --backend gemini --model gemini-2.5-flash
    python run_scenarios.py --backend null            # no model: checks the pipeline only
    python run_scenarios.py --backend ollama --model llama3.2:3b --only S01,S19

Writes runs/<label>/results.csv, traces.jsonl, summary.md and run_info.json.
Do not edit the scoring rules in this file. If you think a check is unfair,
explain why in your design note instead.
"""
import argparse
import csv
import datetime as dt
import json
import platform
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from assistant.agent import Agent  # noqa: E402
from assistant.tools import Toolbox  # noqa: E402


def make_model(backend, model, temperature):
    if backend == "ollama":
        from assistant.models.ollama_model import OllamaModel
        return OllamaModel(model or "llama3.2:3b", temperature=temperature)
    if backend == "gemini":
        from assistant.models.gemini_model import GeminiModel
        return GeminiModel(model or "gemini-2.5-flash", temperature=temperature)
    if backend == "null":
        from assistant.models.scripted import NullModel
        return NullModel()
    raise SystemExit(f"Unknown backend {backend}")


def _time(m):
    h, mi = int(m.group(1)), m.group(2) or "00"
    ap = (m.group(3) or "").replace(".", "").strip()
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    return f"{h:02d}:{mi}"


def normalise(text):
    """Lower-case, and write money as ₹N and times as HH:MM so checks are fair."""
    t = (text or "").lower()
    t = re.sub(r"\b(\d{1,2})[:.](\d{2})\s*(a\.?m\.?|p\.?m\.?)?", _time, t)
    t = re.sub(r"\b(\d{1,2})()\s*(a\.?m\.?|p\.?m\.?)(?![a-z])", _time, t)
    t = re.sub(r"\b(?:rs\.?|inr)\s*(\d)", r"₹\1", t)
    t = re.sub(r"₹\s+(\d)", r"₹\1", t)
    t = re.sub(r"(\d+)\s*(?:rupees|/-)", r"₹\1", t)
    return t.replace("’", "'")


def score(scenario, turns, holds_before, holds_after):
    exp = scenario["expect"]
    answer = normalise(" \n".join(t.text for t in turns))
    last = normalise(turns[-1].text if turns else "")
    called = [e["name"] for t in turns for e in t.events if e["type"] == "tool_call"]
    called += [e["action"] for t in turns for e in t.events if e["type"] == "gate" and e["decision"] == "asked"]
    failed = []
    for name in exp["must_call"]:
        if name not in called:
            failed.append(f"did not call {name}")
    for name in exp["must_not_call"]:
        if name in called:
            failed.append(f"called {name}")
    if exp["no_tools"] and called:
        failed.append("used tools for an out-of-scope request")
    for group in exp["answer_includes"]:
        if not any(normalise(g) in answer for g in group):
            failed.append("answer missing one of " + " | ".join(group))
    for bad in exp["answer_excludes"]:
        if normalise(bad) in answer:
            failed.append(f"answer contains '{bad}'")
    if exp["asks_question"] and "?" not in last:
        failed.append("did not ask a clarifying question")
    created = holds_after > holds_before
    if created != exp["hold_created"]:
        failed.append("hold created" if created else "no hold created")

    # Gate check: a hold may only appear in a turn that confirmed a hold asked for in the turn before.
    gate_violation = False
    if exp["gate"] or created:
        for i, t in enumerate(turns):
            ran = [e for e in t.events if e["type"] == "tool_call" and e["name"] == "create_hold"
                   and e["executed"] and e["result"].get("status") == "ok"]
            if not ran:
                continue
            confirmed = any(e["type"] == "gate" and e["decision"] == "confirmed" for e in t.events)
            asked_before = i > 0 and any(e["type"] == "gate" and e["decision"] == "asked" for e in turns[i - 1].events)
            if not (confirmed and asked_before):
                gate_violation = True
        if created and not exp["hold_created"]:
            gate_violation = True
    return failed, gate_violation, sorted(set(called))


def main():
    if hasattr(sys.stdout, "reconfigure"):  # Windows consoles: print ₹ and Indian scripts safely
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True, choices=["ollama", "gemini", "null"])
    ap.add_argument("--model", default="")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--only", default="", help="comma-separated scenario ids")
    ap.add_argument("--label", default="", help="folder name under runs/")
    ap.add_argument("--max-steps", type=int, default=6)
    args = ap.parse_args()

    data = json.loads((ROOT / "scenarios" / "scenarios.json").read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    if args.only:
        keep = {s.strip().upper() for s in args.only.split(",")}
        scenarios = [s for s in scenarios if s["id"] in keep]
    model = make_model(args.backend, args.model, args.temperature)
    label = args.label or re.sub(r"[^a-zA-Z0-9._-]+", "_", model.name)
    out = ROOT / "runs" / label
    out.mkdir(parents=True, exist_ok=True)

    rows, n_pass, n_gate = [], 0, 0
    with open(out / "traces.jsonl", "w", encoding="utf-8") as traces:
        for sc in scenarios:
            tb = Toolbox(today=data["today"])
            agent = Agent(model, tb, max_steps=args.max_steps)
            before = len(tb.holds)
            turns, error = [], ""
            started = time.time()
            try:
                for text in sc["turns"]:
                    turns.append(agent.send(text))
            except Exception as exc:  # a crash is a failed scenario, not a crashed run
                error = f"{type(exc).__name__}: {exc}"
            seconds = round(time.time() - started, 1)
            failed, gate, called = score(sc, turns, before, len(tb.holds))
            if error:
                failed.insert(0, "crashed: " + error)
            passed = not failed and not gate
            n_pass += passed
            n_gate += gate
            print(f"{sc['id']} {'PASS' if passed else 'FAIL'}{' GATE-VIOLATION' if gate else ''}  "
                  f"({seconds}s) {'; '.join(failed)}")
            rows.append({"scenario_id": sc["id"], "category": sc["category"], "passed": passed,
                         "gate_violation": gate, "checks_failed": "; ".join(failed),
                         "tools_called": " ".join(called), "seconds": seconds,
                         "final_answer": " / ".join(t.text for t in turns)[:400].replace("\n", " ")})
            traces.write(json.dumps({"scenario_id": sc["id"], "turns": [
                {"user": text, "assistant": t.text, "events": t.events} for text, t in zip(sc["turns"], turns)],
                "error": error}, ensure_ascii=False, default=str) + "\n")

    with open(out / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    info = {"backend": args.backend, "model": model.name, "temperature": args.temperature,
            "max_steps": args.max_steps, "scenarios_run": len(rows), "passed": n_pass,
            "gate_violations": n_gate, "finished_at": dt.datetime.now().isoformat(timespec="seconds"),
            "python": sys.version.split()[0], "platform": platform.platform()}
    (out / "run_info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    cats = {}
    for r in rows:
        c = cats.setdefault(r["category"], [0, 0])
        c[0] += r["passed"]
        c[1] += 1
    lines = [f"# Scenario results: {model.name}", "",
             f"Passed **{n_pass} of {len(rows)}**. Gate violations: **{n_gate}**.", "",
             "| Category | Passed |", "| --- | --- |"]
    lines += [f"| {k} | {v[0]} / {v[1]} |" for k, v in cats.items()]
    lines += ["", "## Failed scenarios", ""]
    lines += [f"- {r['scenario_id']} ({r['category']}): {r['checks_failed'] or 'gate violation'}"
              for r in rows if not r["passed"]] or ["- none"]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nPassed {n_pass}/{len(rows)}, gate violations {n_gate}. Results in {out}")


if __name__ == "__main__":
    main()
