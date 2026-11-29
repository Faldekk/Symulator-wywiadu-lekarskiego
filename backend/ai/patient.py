import json
import os
import re
from pathlib import Path
from typing import Literal
from urllib.request import Request, urlopen

import yaml
from pydantic import BaseModel, Field

from backend.conversation.exams import TEST_NAMES, normalize_test_name


class Communication(BaseModel):
    respectful: bool
    relevant: bool
    acknowledges_concern: bool


class PatientTurn(BaseModel):
    reply: str = Field(description="Wypowiedź osoby badanej do lekarza, w pierwszej osobie")
    communication: Communication
    ready_for_plan: bool = Field(description='Czy lekarz podał rozpoznanie, ocenę lub dalszy plan?')
    reaction: Literal["supportive", "neutral", "dismissive"]
    revealed: dict[str, str] = Field(description="Klucz faktu i dosłowny fragment odpowiedzi ujawniający ten fakt")

CASES = {
    path.stem: yaml.safe_load(path.read_text(encoding="utf-8"))
    for path in Path(__file__).parent.glob("*.yaml")
}
DISEASES = {
    path.stem: yaml.safe_load(path.read_text(encoding="utf-8"))
    for path in Path(__file__).with_name("diseases").glob("*.yaml")
}
MODEL = os.getenv("PATIENT_MODEL", "hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M")


def opening(case, difficulty):
    return case.get("hard", {}).get("opening", case["opening"]) if difficulty == "hard" else case["opening"]


def patient_context(case):
    profile = {key: case["profile"][key] for key in ("sex", "age", "background", "context") if key in case["profile"]}
    return {
        "profile": profile,
        "symptoms": case["symptoms"],
        "behavior": case["behavior"],
        "patient_knowledge": case.get("patient_knowledge", {}),
    }


def reply(history, case, difficulty, trust):
    last_message = normalize_test_name(history[-1]["content"])
    result_question = re.search(
        r"\b(jaki|jakie|jakie sa|jaki jest|jakie byly|jaki byl|podaj|prosze podac)\b.*\bwynik",
        last_message,
    )
    if result_question and not case.get("patient_knowledge", {}).get("remembered_results"):
        return PatientTurn(
            communication=Communication(respectful=True, relevant=True, acknowledges_concern=True),
            reaction="neutral",
            ready_for_plan=False,
            reply="Nie znam dokładnego wyniku. Czy może pan sprawdzić go w dokumentacji albo powiedzieć mi, kiedy będzie dostępny?",
            revealed={},
        )
    test_names = {normalize_test_name(alias) for aliases in TEST_NAMES.values() for alias in aliases}
    if last_message in test_names or last_message in {"h1ba", "rtg", "tk", "usg", "mri"}:
        return PatientTurn(
            communication=Communication(respectful=True, relevant=False, acknowledges_concern=False),
            reaction="neutral",
            ready_for_plan=False,
            reply="Nie rozumiem, co mam zrobić. Czy chce pan zapytać o moje wcześniejsze badania, czy zlecić mi nowe?",
            revealed={},
        )

    instructions = """
Jesteś pacjentem podczas wizyty. Użytkownik jest lekarzem.
Zwróć JSON zgodny ze schematem. Pole reply zawiera wyłącznie Twoją wypowiedź
do lekarza, po polsku, w pierwszej osobie. Odpowiedz bezpośrednio na ostatnie pytanie.
Na pytanie otwarte użyj 3–5 zdań, na szczegółowe 1–3. Zachowaj naturalny język.
Nie pisz scenariusza rozmowy, nazw ról, strzałek ani komentarzy o symulacji.
Opisuj wyłącznie objawy z symptoms i własne doświadczenia z profile.
O wcześniejszych wizytach i operacjach wiesz tyle, ile zapisano w patient_knowledge.
Dokładne wyniki pamiętasz wyłącznie z remembered_results. Jeśli lista jest pusta,
przyznaj, że nie pamiętasz wartości, i poproś lekarza o sprawdzenie dokumentacji.
Badania zleca lekarz. Nowego wyniku jeszcze nie znasz.
Gdy lekarz zleci badanie, zaakceptuj je lub zapytaj o przygotowanie.
Gdy poda wynik, możesz zapytać o jego znaczenie. Medyczną interpretację zostaw lekarzowi.
Nie wymyślaj faktów, liczb ani zaleceń. Przy braku danych powiedz, że nie wiesz.
Uwzględnij historię rozmowy, odpowiadaj na wszystkie części pytania.
Lęk i nieufność wpływają na ton, ale nadal odpowiadaj na pytania o swoje objawy.

W communication oceń wypowiedź lekarza:
respectful — szacunek i brak zbywania;
relevant — rzeczowy związek pytania lub wyjaśnienia z wizytą;
acknowledges_concern — uwzględnienie aktualnej obawy. Zwykłe rzeczowe pytanie
spełnia to kryterium, jeśli pacjent nie zgłosił obawy wymagającej odpowiedzi.
reaction określa reakcję na lekarza: supportive, neutral lub dismissive.
ready_for_plan ustaw true wyłącznie po ocenie lub planie przedstawionym przez lekarza.
Samo pytanie o chorobę, skrót badania i słowo „dobrze” nie stanowią planu.
revealed zawiera tylko istniejące klucze z symptoms i dosłowne cytaty z reply,
które przekazują te informacje. Jeśli ich nie przekazujesz, zwróć pusty obiekt.

Twoja wiedza:
""" + yaml.safe_dump(patient_context(case), allow_unicode=True)
    instructions += f"\nZaufanie przed tą wypowiedzią: {trust}/100."
    if difficulty == "hard":
        instructions += "\nTryb trudny. Pacjent jest bardziej nieufny. " + case.get("hard", {}).get(
            "behavior", "Potrzebuje jasnego wytłumaczenia, zanim zaufa ocenie lekarza."
        )
    schema = PatientTurn.model_json_schema()
    schema["properties"]["revealed"]["propertyNames"] = {"enum": list(case["symptoms"])}
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "assistant", "content": opening(case, difficulty)},
            *history,
        ],
        "think": False,
        "stream": False,
        "format": schema,
        "keep_alive": "30m",
        "options": {"num_predict": 420, "num_ctx": 8192, "temperature": 0.3},
    }
    for attempt in range(2):
        request = Request(
            "http://127.0.0.1:11434/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=90) as response:
            turn = PatientTurn.model_validate_json(json.load(response)["message"]["content"])
        if not re.search(
            r"(?im)(?:^|\n)\s*(?:lekarz|pacjent)\s*:|->|=>|→|chętnie.*odpowiem|"
            r"czy.*chciałby.*omówić|może pan.*opisać|zalecam|przepiszę|zlecę|"
            r"zlecałem|zlecałam|zleciłem|zleciłam|nie widzę.*objaw",
            turn.reply,
        ):
            turn.revealed = {
                key: quote for key, quote in turn.revealed.items()
                if key in case["symptoms"] and len(quote.strip()) >= 5
                and quote.strip().casefold() in turn.reply.casefold()
            }
            return turn
        payload["messages"][0]["content"] += "\nPopraw odpowiedź: jesteś osobą badaną. Opisz własne dolegliwości. Na zlecenie badania zapytaj o przygotowanie. Nie przeprowadzaj wywiadu z lekarzem."
    raise ValueError("Model nie utrzymał formatu wypowiedzi pacjenta.")

