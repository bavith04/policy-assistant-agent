"""Run the test questions and report accuracy.  Usage: python -m eval.eval"""
import json
from collections import Counter
from pathlib import Path

from app.assistant import PolicyAssistant

HERE = Path(__file__).parent


def check(case: dict, answer) -> bool:
    if answer.found != case["found"]:
        return False
    if not case["found"]:
        return True
    cited = any(case["doc"] in c.doc_name and c.page == case["page"] for c in answer.citations)
    return cited and answer.conflict_detected == case["conflict"]


def main():
    cases = json.loads((HERE / "questions.json").read_text())
    assistant = PolicyAssistant()
    passed, total, rows = Counter(), Counter(), []

    for case in cases:
        answer, mode = assistant.ask(case["question"])
        ok = check(case, answer)
        total[case["type"]] += 1
        passed[case["type"]] += ok
        rows.append({**case, "passed": ok, "mode": mode, "answer": answer.answer,
                     "conflict_detected": answer.conflict_detected,
                     "citations": [f"{c.doc_name} {c.version} p.{c.page}" for c in answer.citations]})
        print(f"{'PASS' if ok else 'FAIL'} [{case['type']:<12}] {case['question']}")

    print("\nAccuracy by type:")
    for kind in total:
        print(f"  {kind:<13} {passed[kind]}/{total[kind]}")
    overall = sum(passed.values()) / sum(total.values())
    print(f"  {'overall':<13} {sum(passed.values())}/{sum(total.values())} = {overall:.0%}  (mode: {mode})")
    (HERE / "results.json").write_text(json.dumps({"accuracy": overall, "results": rows}, indent=2))


if __name__ == "__main__":
    main()
