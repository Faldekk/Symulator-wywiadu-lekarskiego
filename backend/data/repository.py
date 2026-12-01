import sqlite3
from pathlib import Path

from backend.main.config import DATABASE_PATH

DATABASE = DATABASE_PATH


def connect(path=DATABASE, create=False):
    if not create and not path.is_file():
        raise FileNotFoundError(f"Brak bazy scenariuszy: {path}")
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def load_data(path=DATABASE):
    cases, diseases, aliases = {}, {}, {}
    connection = connect(path)
    try:
        for row in connection.execute("SELECT c.*, p.name, p.sex, p.age, p.background FROM cases c JOIN patients p ON p.id=c.patient_id ORDER BY c.id"):
            key = str(row["id"])
            profile = {field: row[field] for field in ("name", "sex", "age", "background")}
            cases[key] = {
                "opening": row["opening"], "profile": profile,
                "symptoms": {}, "fact_labels": {}, "behavior": [], "actions": {},
                "patient_knowledge": {"past_events": [], "remembered_results": []},
                "conversation": {"question_cues": {}, "opening_facts": [], "unknown_response": row["unknown_response"]},
            }
            if row["hard_opening"] or row["hard_behavior"]:
                cases[key]["hard"] = {field: row["hard_" + field] for field in ("opening", "behavior") if row["hard_" + field] is not None}
        for row in connection.execute("SELECT cd.*, d.name, d.code FROM case_diagnoses cd JOIN diseases d ON d.id=cd.disease_id"):
            diagnosis = {"label": row["name"]}
            for field in ("code", "note", "differentiation"):
                if row[field] is not None:
                    diagnosis[field] = row[field]
            diagnosis["aliases"] = [r[0] for r in connection.execute("SELECT alias FROM disease_aliases WHERE disease_id=? ORDER BY alias", (row["disease_id"],))]
            diseases[str(row["case_id"])] = diagnosis
        for row in connection.execute("SELECT cs.*, s.description FROM case_symptoms cs JOIN symptoms s ON s.id=cs.symptom_id ORDER BY cs.case_id, cs.position"):
            case = cases[str(row["case_id"])]
            key = row["fact_key"]
            case["symptoms"][key] = row["description"]
            case["fact_labels"][key] = row["label"]
            case["conversation"]["question_cues"][key] = []
            if row["opening_fact"]:
                case["conversation"]["opening_facts"].append(key)
        for row in connection.execute("SELECT * FROM question_cues ORDER BY position"):
            cases[str(row["case_id"])]["conversation"]["question_cues"][row["fact_key"]].append(row["cue"])
        for table, field in (("patient_history", "history"), ("patient_context", "context")):
            for row in connection.execute(f"SELECT c.id AS case_id, t.* FROM {table} t JOIN cases c ON c.patient_id=t.patient_id ORDER BY t.position"):
                value = {"when": row["time_label"], "detail": row["detail"]} if field == "history" else row["detail"]
                cases[str(row["case_id"])]["profile"].setdefault(field, []).append(value)
        for row in connection.execute("SELECT c.id AS case_id, m.* FROM patient_memories m JOIN cases c ON c.patient_id=m.patient_id ORDER BY m.position"):
            cases[str(row["case_id"])]["patient_knowledge"][row["kind"]].append(row["detail"])
        for row in connection.execute("SELECT * FROM case_behaviors ORDER BY position"):
            cases[str(row["case_id"])]["behavior"].append(row["instruction"])
        for row in connection.execute("SELECT * FROM case_sources"):
            cases[str(row["case_id"])].setdefault("source", {})[row["field"]] = row["value"]
        for row in connection.execute("SELECT * FROM case_actions ORDER BY rowid"):
            action = {field: row[field] for field in ("label", "title", "result", "source", "note", "finding") if row[field] is not None}
            cases[str(row["case_id"])]["actions"][row["action_id"]] = action
        for row in connection.execute("SELECT r.*, a.name, a.code, a.unit FROM lab_results r JOIN analytes a ON a.id=r.analyte_id ORDER BY r.position"):
            result = {"name": row["name"], "value": row["value"], "unit": row["unit"]}
            for db_field, field in (("code", "code"), ("lower_bound", "lower"), ("upper_bound", "upper")):
                if row[db_field] is not None:
                    result[field] = row[db_field]
            if row["upper_exclusive"]:
                result["upper_exclusive"] = True
            case = cases[str(row["case_id"])]
            owner = case["actions"][row["action_id"]] if row["action_id"] else case
            owner.setdefault("labs", []).append(result)
        for row in connection.execute("SELECT * FROM indications ORDER BY position"):
            cases[str(row["case_id"])].setdefault("indications", {}).setdefault(row["exam_id"], []).append(row["fact_key"])
        for row in connection.execute("SELECT * FROM exam_aliases ORDER BY exam_id,alias"):
            aliases.setdefault(row["exam_id"], []).append(row["alias"])
    finally:
        connection.close()
    return cases, diseases, {key: tuple(value) for key, value in aliases.items()}



def load_exam_aliases():
    connection = connect()
    try:
        aliases = {}
        for row in connection.execute("SELECT exam_id,alias FROM exam_aliases ORDER BY exam_id,alias"):
            aliases.setdefault(row["exam_id"], []).append(row["alias"])
        return {key: tuple(value) for key, value in aliases.items()}
    finally:
        connection.close()
