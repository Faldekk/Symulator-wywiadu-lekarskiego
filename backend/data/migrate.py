"""Import the existing YAML cards into SQLite once, without replacing an existing database."""
from pathlib import Path

import yaml

from backend.conversation.exams import TEST_NAMES
from backend.data.repository import DATABASE, connect

BASE = Path(__file__).with_name("seeds")


def migrate(destination=DATABASE):
    if destination.exists():
        raise FileExistsError(f"Baza już istnieje: {destination}")
    connection = connect(destination, create=True)
    try:
        connection.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8-sig"))
        with connection:
            for exam, names in TEST_NAMES.items():
                connection.execute("INSERT INTO exams VALUES (?)", (exam.value,))
                connection.executemany("INSERT INTO exam_aliases VALUES (?,?)", [(exam.value, name) for name in set(names)])
            for path in sorted((BASE / "cases").glob("*.yaml"), key=lambda p: int(p.stem)):
                case_id = int(path.stem)
                case = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
                profile = case["profile"]
                connection.execute("INSERT INTO patients(id,name,sex,age,background) VALUES (?,?,?,?,?)", (case_id, profile.get("name", ""), profile["sex"], profile["age"], profile["background"]))
                hard = case.get("hard", {})
                rules = case.get("conversation", {})
                connection.execute("INSERT INTO cases VALUES (?,?,?,?,?,?)", (case_id, case_id, case["opening"], hard.get("opening"), hard.get("behavior"), rules.get("unknown_response")))
                diagnosis = yaml.safe_load((BASE / "diseases" / path.name).read_text(encoding="utf-8-sig"))
                connection.execute("INSERT OR IGNORE INTO diseases(name,code) VALUES (?,?)", (diagnosis["label"], diagnosis.get("code")))
                disease_id = connection.execute("SELECT id FROM diseases WHERE name=?", (diagnosis["label"],)).fetchone()[0]
                connection.execute("INSERT INTO case_diagnoses VALUES (?,?,?,?)", (case_id, disease_id, diagnosis.get("note"), diagnosis.get("differentiation")))
                connection.executemany("INSERT OR IGNORE INTO disease_aliases VALUES (?,?)", [(disease_id, alias) for alias in diagnosis.get("aliases", [])])
                for position, (key, value) in enumerate(case["symptoms"].items()):
                    connection.execute("INSERT OR IGNORE INTO symptoms(description) VALUES (?)", (value,))
                    symptom_id = connection.execute("SELECT id FROM symptoms WHERE description=?", (value,)).fetchone()[0]
                    connection.execute("INSERT INTO case_symptoms VALUES (?,?,?,?,?,?)", (case_id, key, symptom_id, case["fact_labels"][key], position, key in rules.get("opening_facts", [])))
                    connection.executemany("INSERT INTO question_cues VALUES (?,?,?,?)", [(case_id, key, i, cue) for i, cue in enumerate(rules.get("question_cues", {}).get(key, []))])
                for i, event in enumerate(profile.get("history", [])):
                    connection.execute("INSERT INTO patient_history VALUES (?,?,?,?)", (case_id, i, event["when"], event["detail"]))
                connection.executemany("INSERT INTO patient_context VALUES (?,?,?)", [(case_id, i, text) for i, text in enumerate(profile.get("context", []))])
                for kind, entries in case.get("patient_knowledge", {}).items():
                    connection.executemany("INSERT INTO patient_memories VALUES (?,?,?,?)", [(case_id, kind, i, text) for i, text in enumerate(entries)])
                connection.executemany("INSERT INTO case_behaviors VALUES (?,?,?)", [(case_id, i, text) for i, text in enumerate(case["behavior"])])
                connection.executemany("INSERT INTO case_sources VALUES (?,?,?)", [(case_id, key, str(value)) for key, value in case.get("source", {}).items()])
                for key, action in case["actions"].items():
                    connection.execute("INSERT OR IGNORE INTO actions VALUES (?)", (key,))
                    exam_id = key if key in TEST_NAMES else None
                    connection.execute("INSERT INTO case_actions VALUES (?,?,?,?,?,?,?,?,?)", (case_id, key, exam_id, *[action.get(field) for field in ("label", "title", "result", "source", "note", "finding")]))
                    insert_labs(connection, case_id, key, action.get("labs", []))
                insert_labs(connection, case_id, None, case.get("labs", []))
                for exam_id, keys in case.get("indications", {}).items():
                    connection.executemany("INSERT INTO indications VALUES (?,?,?,?)", [(case_id, exam_id, key, i) for i, key in enumerate(keys)])
            if connection.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Niespójne klucze obce")
    except Exception:
        connection.close()
        # The destination was created by this invocation and is safe to remove on failure.
        destination.unlink(missing_ok=True)
        raise
    else:
        connection.close()


def insert_labs(connection, case_id, action_id, rows):
    for i, row in enumerate(rows):
        connection.execute("INSERT OR IGNORE INTO analytes(name,code,unit) VALUES (?,?,?)", (row["name"], row.get("code"), row["unit"]))
        analyte_id = connection.execute("SELECT id FROM analytes WHERE name=? AND unit=?", (row["name"], row["unit"])).fetchone()[0]
        connection.execute(
            "INSERT INTO lab_results(case_id,action_id,analyte_id,position,value,lower_bound,upper_bound,upper_exclusive) VALUES (?,?,?,?,?,?,?,?)",
            (case_id, action_id, analyte_id, i, row["value"], row.get("lower"), row.get("upper"), row.get("upper_exclusive", False)),
        )


if __name__ == "__main__":
    migrate()
    print(f"Utworzono bazę: {DATABASE}")
