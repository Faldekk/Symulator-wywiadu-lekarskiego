"""Ponowić nieudane wywołania z raportu, zachowując historię rozmowy."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlencode

from evals.run import request_json, automatic_issues
from backend.ai.patient import CASES, patient_context, wrong_doctor_address
from backend.conversation.grounding import unsupported_details

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--url", default="http://localhost:8080")
    parser.add_argument("--doctor-gender", choices=["male", "female"], default="female")
    args = parser.parse_args()
    source = json.loads(args.report.read_text(encoding="utf-8"))
    conversations, results = {}, []
    output = args.report.with_name("retry-failures.json")
    for row in source["turns"]:
        history, trust, memory = conversations.get(row["conversation"], ([], 50, {"hurt": 0}))
        if row["status"] == "error":
            result = {"conversation": row["conversation"], "case_id": row["case_id"], "turn": row["turn"], "question": row["question"]}
            try:
                payload = {"text": row["question"], "history": history, "trust": trust,
                           "emotion_memory": memory, "doctor_gender": args.doctor_gender}
                response = request_json(args.url + "/api/chat?" + urlencode({"case_id": row["case_id"]}), payload)
                reply = response["reply"]
                issues = automatic_issues(reply, history)
                issues += unsupported_details(reply, patient_context(CASES[row["case_id"]]),
                                              [*history, {"role": "user", "content": row["question"]}])
                if wrong_doctor_address(reply, args.doctor_gender):
                    issues.append("doctor_gender")
                result.update(reply=reply, automatic_issues=issues,
                              status="fail" if issues else "needs_review")
            except (OSError, ValueError, KeyError) as error:
                result.update(status="error", error=str(error))
            results.append(result)
            output.write_text(json.dumps({"turns": results}, ensure_ascii=False, indent=2), encoding="utf-8")
            print(row["case_id"], row["turn"], result["status"], flush=True)
        if row.get("reply"):
            history = [*history, {"role": "user", "content": row["question"]},
                       {"role": "assistant", "content": row["reply"]}]
            trust, memory = row.get("trust", trust), row.get("emotion_memory", memory)
        conversations[row["conversation"]] = (history, trust, memory)
    print("Raport:", output)
    return 1 if any(row["status"] in {"error", "fail"} for row in results) else 0

if __name__ == "__main__":
    raise SystemExit(main())
