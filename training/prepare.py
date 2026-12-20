"""Zbudować dane SFT na podstawie 30 przypadków z SQLite i wzorcowych rozmów."""
import json
from pathlib import Path

import yaml

from backend.conversation.personalities import describe
from backend.conversation.emotions import EmotionMemory, describe as describe_emotions
from backend.data.repository import load_data

ROOT = Path(__file__).parent


def target(reply, reaction, respectful, revealed=None):
    return json.dumps({
        "reply": reply,
        "communication": {"respectful": respectful, "relevant": respectful,
                          "acknowledges_concern": respectful},
        "ready_for_plan": False, "reaction": reaction, "revealed": revealed or {},
    }, ensure_ascii=False)


def example(case_id, personality, instructions, conversation, reply):
    return {"case_id": case_id, "personality": personality, "messages": [
        {"role": "system", "content": instructions},
        {"role": "user", "content": conversation},
        {"role": "assistant", "content": reply},
    ]}


def generate():
    cases, _, _ = load_data()
    dialogues = json.loads((ROOT / "dialogues.json").read_text(encoding="utf-8"))
    splits = {"train": [], "validation": []}
    validation_openings = {cases[case_id]["opening"] for case_id in ("5", "20", "29")}
    base = ("Jesteś pacjentem na wizycie, rozmówca to lekarz. "
            "Odpowiedz po polsku, wyłącznie słowami pacjenta, bez narracji i emotikonów. "
            "Nie zmieniaj faktów o swoim zdrowiu, nie udzielaj porad medycznych. "
            "Zwróć JSON: reply, communication (respectful, relevant, acknowledges_concern), "
            "ready_for_plan, reaction, revealed. Communication ocenia lekarza. ")
    for index, row in enumerate(dialogues):
        personality = row["personality"]
        instructions = base + f"Płeć pacjenta: {row['sex']}. " + describe(personality)
        lines = []
        for role, message in row.get("history", []):
            lines.append(("Lekarz" if role == "doctor" else "Pacjent") + ": " + message)
        lines.append("Lekarz: " + row["doctor"])
        lines.append("Odpowiedz jako pacjent.")
        kind = row["kind"]
        reaction = "dismissive" if kind == "insult" else "supportive" if kind in ("repair", "support") else "neutral"
        rows = splits[row["split"]]
        rows.append(example(f"dialogue-{index}", personality, instructions, "\n".join(lines),
                            target(row["reply"], reaction, kind != "insult")))
    for case_id, case in cases.items():
        split = "validation" if case["opening"] in validation_openings else "train"
        instructions = base + f"Płeć pacjenta: {case['profile']['sex']}. " + describe("balanced")
        instructions += f"Powód wizyty pacjenta: {case['opening']}"
        splits[split].append(example(case_id, "balanced", instructions, "Co sprowadza na wizytę?",
                                     target(case["opening"], "neutral", True)))
    return splits




def main():
    output = ROOT / "artifacts" / "data"
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in generate().items():
        (output / f"{name}.jsonl").write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
        print(f"{name}: {len(rows)} przykładów, {len({row['case_id'] for row in rows})} przypadków")


if __name__ == "__main__":
    main()
