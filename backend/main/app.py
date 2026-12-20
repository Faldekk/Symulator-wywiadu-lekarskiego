import re
from threading import Lock
from uuid import uuid4
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.ai import patient
from backend.conversation import emotions, personalities
from backend.conversation.exams import Exam, TEST_NAMES, normalize_test_name
from backend.main.voice import router as voice_router

from backend.main.health import readiness
from backend.main.config import MAX_PATIENT_TEXT

app = FastAPI()


@app.get("/health/live", include_in_schema=False)
def health_live():
    return {"status": "ok"}


@app.get("/health/ready", include_in_schema=False)
def health_ready():
    state = readiness()
    return JSONResponse(state, status_code=200 if state["ready"] else 503)

app.include_router(voice_router)
Difficulty = Literal["normal", "hard"]
LEGACY_CASES = ("headache", "thirst", "checkup", "home-reading")


@app.get("/api/cases")
def case_catalog():
    return {"cases": sorted(int(key) for key in patient.CASES if key.isdigit())}


def canonical_case_id(case_id: str):
    if case_id in LEGACY_CASES:
        return str((2, 4, 1, 3)[LEGACY_CASES.index(case_id)])
    return case_id


def get_case(case_id: str):
    case_id = canonical_case_id(case_id)
    case = patient.CASES.get(case_id)
    if case is None:
        raise HTTPException(404, "Nieznany przypadek.")
    return {**case, "diagnosis": patient.DISEASES.get(case_id, {})}


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_PATIENT_TEXT)


class ChatMessage(BaseModel):
    personality: personalities.Personality = "balanced"
    emotion_memory: emotions.EmotionMemory = Field(default_factory=emotions.EmotionMemory)
    doctor_gender: patient.DoctorGender = "male"
    text: str = Field(max_length=1500)
    trust: int | None = Field(default=None, ge=0, le=100)
    history: list[Turn] = Field(default_factory=list, max_length=40)


class TestOrder(BaseModel):
    name: str = Field(min_length=1, max_length=80)


diagnosis_sessions = {}
diagnosis_lock = Lock()


class DiagnosisAnswer(BaseModel):
    session_id: str
    disease: str = Field(min_length=1, max_length=200)


@app.post("/api/diagnosis")
def submit_diagnosis(answer: DiagnosisAnswer, case_id: str = "headache"):
    disease = answer.disease.strip()
    if not disease:
        raise HTTPException(422, "Wpisz rozpoznanie.")
    case = get_case(case_id)
    reference = case["diagnosis"]
    name = normalize_test_name(disease)
    aliases = [normalize_test_name(item) for item in [reference["label"], *reference.get("aliases", [])]]
    exact = name in aliases
    stopwords = {"podejrzenie", "obraz", "zgodny", "z", "w", "tym", "scenariuszu", "typu"}
    words = set(name.split()) - stopwords
    target = set(normalize_test_name(reference["label"]).split()) - stopwords
    overlap = len(words & target) / max(1, len(target))
    score = 100 if exact else min(70, round(overlap * 70))
    with diagnosis_lock:
        session = diagnosis_sessions.get(answer.session_id)
        if session is None or session["case"] != canonical_case_id(case_id):
            raise HTTPException(409, "Rozpocznij wizytę ponownie.")
        if session["closed"]:
            raise HTTPException(409, "Próby dla tej wizyty zostały zakończone.")
        session["attempts"] += 1
        session["closed"] = exact or session["attempts"] == 3
        closed, attempts = session["closed"], session["attempts"]
    return {
        "submitted": disease,
        "score": score,
        "remaining": 3 - attempts,
        "closed": closed,
        "feedback": "Rozpoznanie zgodne z kartą." if exact else
            "Częściowa zgodność nazwy. Doprecyzuj rozpoznanie." if score else
            "Rozpoznanie nie zgadza się z kartą. Wróć do wywiadu i wyników.",
        "reference": reference["label"] if closed else "",
        "explanation": " ".join(reference.get(key, "") for key in ("note", "differentiation")).strip() if closed else "",
    }


@app.get("/api/case")
def case_opening(case_id: str = "headache", difficulty: Difficulty = "normal", doctor_gender: patient.DoctorGender = "male"):
    case = get_case(case_id)
    session_id = str(uuid4())
    with diagnosis_lock:
        diagnosis_sessions[session_id] = {"case": canonical_case_id(case_id), "attempts": 0, "closed": False}
        if len(diagnosis_sessions) > 1000:
            del diagnosis_sessions[next(iter(diagnosis_sessions))]
    return {
        "session_id": session_id,
        "opening": patient.opening(case, difficulty, doctor_gender),
        "doctor_gender": doctor_gender,
        "profile": case["profile"],
        "trust": 50,
        "fact_count": len(case["symptoms"]),
    }


@app.post("/api/chat")
def chat(message: ChatMessage, case_id: str = "headache", difficulty: Difficulty = "normal"):
    case = get_case(case_id)
    text = message.text.strip()
    if not text:
        raise HTTPException(422, "Wpisz wiadomość.")

    history = [turn.model_dump() for turn in message.history]
    history.append({"role": "user", "content": text})
    trust = message.trust if message.trust is not None else (50)
    try:
        turn = patient.reply(history, case, difficulty, trust, message.doctor_gender,
                             personality=message.personality, emotion_memory=message.emotion_memory)
    except (OSError, ValueError, KeyError) as error:
        raise HTTPException(503, "Brak poprawnej odpowiedzi pacjenta. Spróbuj ponownie i sprawdź działanie Ollamy.") from error
    explicit_plan = re.match(
        r"(?i)^(?:(?:moje )?(?:robocze )?rozpoznanie\s*(?:to\s+|:\s*)|plan\s*:\s*)[^?]+(?:[.!]|$)",
        text,
    )
    if not turn.reply.strip():
        raise HTTPException(502, "Model zwrócił pustą odpowiedź. Spróbuj ponownie.")
    communication_score = round(sum(turn.communication.model_dump().values()) / 3 * 100)
    trust_change = 12 if communication_score >= 67 else -18
    return {
        "reply": turn.reply.strip(),
        "emotion_memory": emotions.advance(message.emotion_memory, turn.reaction, turn._intent).model_dump(),
        "communication_score": communication_score,
        "trust_change": trust_change,
        "trust": max(0, min(100, trust + trust_change)),
        "plan_ready": bool(turn.ready_for_plan or explicit_plan),
        "facts": {
            key: {
                "label": case["fact_labels"][key],
                "value": case["symptoms"][key],
            }
            for key, quote in turn.revealed.items()
            if key in case["fact_labels"] and key in case["symptoms"]
            and len(quote.strip()) >= 5 and quote.strip().casefold() in turn.reply.casefold()
        },
        "actions": [
            {"id": key, "label": value["label"]}
            for key, value in case_actions(case).items()
            if key != "morphology" and "labs" not in value and "finding" not in value
        ] if turn.ready_for_plan or explicit_plan else [],
    }


def case_actions(case):
    return {**patient.CASES["2"]["actions"], **case["actions"]}


def abnormal_labs(rows):
    results = []
    for row in rows:
        value = row["value"]
        low, high = row.get("lower"), row.get("upper")
        if low is not None and value < low:
            status = "Poniżej normy"
        elif high is not None and (value > high or value == high and row.get("upper_exclusive")):
            status = "Powyżej normy"
        else:
            continue
        operator = "<" if row.get("upper_exclusive") else "≤"
        limits = " / ".join(
            f"{sign} {bound:g} {row['unit']}"
            for sign, bound in (("≥", low), (operator, high))
            if bound is not None
        )
        results.append({
            "name": row["name"],
            "value": f"{value:g}".replace(".", ",") + " " + row["unit"],
            "range": limits.replace(".", ","),
            "status": status,
        })
    return results


@app.post("/api/actions/{action_id}")
def visit_action(action_id: str, case_id: str = "headache"):
    case = get_case(case_id)
    action = case_actions(case).get(action_id)
    if action is None:
        raise HTTPException(404, "Nieznana czynność.")

    rows = action.get("labs", [])
    if action_id == "morphology" and "finding" not in action and "labs" not in action:
        rows = patient.CASES["2"]["labs"]
    labs = abnormal_labs(rows)
    note = action.get("note", "")
    normal_count = len(rows) - len(labs)

    result = action["result"]
    if action_id == "finish" and "diagnosis" in case:
        diagnosis = case["diagnosis"]
        result += " Rozpoznanie w karcie przypadku: " + diagnosis["label"] + "."
        if diagnosis.get("note"):
            result += " " + diagnosis["note"]
        if diagnosis.get("differentiation"):
            result += " " + diagnosis["differentiation"]
    return {
        "result": result,
        "finished": action_id == "finish",
        "labs": labs,
        "lab_note": note,
        "finding": action.get("finding", ""),
        "normal_count": normal_count,
        "source": action.get("source", "Scenariusz"),
        "test": "Morfologia" if action_id == "morphology" else action.get(
            "title", action["label"].removeprefix("Zleć ")
        ),
    }


@app.post("/api/tests")
def order_test(order: TestOrder, case_id: str = "headache"):
    case = get_case(case_id)
    name = normalize_test_name(order.name)
    if name in {"rtg", "usg", "tk", "tomografia", "mr", "mri", "rezonans"}:
        raise HTTPException(422, "Podaj okolicę ciała, której ma dotyczyć badanie.")
    for key, action in case_actions(case).items():
        if key != "morphology" and "labs" not in action and "finding" not in action:
            continue
        exam = Exam(key)
        names = TEST_NAMES[exam]
        if name == normalize_test_name(action["label"]) or name in names:
            return visit_action(exam.value, case_id)

    if any(name in aliases for aliases in TEST_NAMES.values()):
        raise HTTPException(404, "Zlecenie rozpoznane. W tym scenariuszu nie ma przygotowanego wyniku tego badania.")
    raise HTTPException(404, "Nie udało się rozpoznać nazwy badania. Wpisz pełną nazwę lub inny skrót.")



frontend = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")











