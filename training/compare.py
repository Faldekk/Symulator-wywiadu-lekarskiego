"""Porównać odpowiedzi dwóch modeli na tych samych przykładach walidacyjnych."""
import argparse
import json
from datetime import datetime
from urllib.request import Request, urlopen

from training.prepare import ROOT, generate
from backend.ai.patient import PatientTurn


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:11434")
    parser.add_argument("--base", default="bielik-patient-base:latest")
    parser.add_argument("--model", default="bielik-patient-ft:latest")
    parser.add_argument("--limit", type=int, default=15)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("Podaj dodatni limit.")
    rows = generate()["validation"][:args.limit]
    output = ROOT / "artifacts" / f"compare-{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    output.parent.mkdir(exist_ok=True)
    records = [{**row, "models": {}} for row in rows]
    for model in (args.base, args.model):
        for record in records:
            payload = {"model": model, "messages": record["messages"][:-1], "stream": False,
                       "format": PatientTurn.model_json_schema(), "keep_alive": "30m",
                       "options": {"temperature": 0.65, "num_predict": 240, "num_ctx": 8192, "seed": 42}}
            try:
                request = Request(args.url.rstrip("/") + "/api/chat", data=json.dumps(payload).encode(),
                                  headers={"Content-Type": "application/json"})
                with urlopen(request, timeout=180) as response:
                    result = json.load(response)
                record["models"][model] = {"answer": result["message"]["content"], "seconds": result.get("total_duration", 0) / 1e9}
            except (OSError, ValueError, KeyError) as error:
                record["models"][model] = {"error": str(error)}
            print(record["case_id"], record["personality"], model, record["models"][model], flush=True)
            output.write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in records) + "\n", encoding="utf-8")
    print(f"Raport: {output}")


if __name__ == "__main__":
    main()
