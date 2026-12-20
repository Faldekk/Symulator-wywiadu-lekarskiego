import json
import logging
import re
from typing import Literal
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

from backend.main.config import OLLAMA_URL, PLANNER_MODEL
from backend.conversation.routing import select_facts
from backend.conversation.exams import normalize_test_name
from backend.conversation.followup import followup_topic, followup_facts

logger = logging.getLogger(__name__)


class TurnPlan(BaseModel):
    intent: Literal["question", "explanation", "dismissive", "repair", "test_result", "test_order", "medical_advice", "other"]
    questions: list[str] = Field(max_length=5)
    fact_keys: list[str] = Field(max_length=12)


def simple_question(case, message):
    # Obsłużyć wyłącznie krótkie, jednoznaczne pytania o objawy.
    text = normalize_test_name(message)
    patterns = (
        r"od kiedy (?:to trwa|trwaja (?:te )?dolegliwosci|boli(?: pana| pania)?|ma pan(?:i)? te dolegliwosci)",
        r"jak dlugo (?:to trwa|trwaja (?:te )?dolegliwosci)",
        r"co (?:sie dzieje|pana sprowadza|pania sprowadza)",
        r"(?:jakie objawy (?:pan|pani) (?:ma|odczuwa)|co (?:panu|pani) dolega)",
    )
    if any(re.fullmatch(pattern, text) for pattern in patterns):
        return TurnPlan(intent="question", questions=[message], fact_keys=list(select_facts(case, message)))
    return None


def plan_turn(case, history):
    topic = followup_topic(history)
    facts = followup_facts(case, history) if topic else []
    if topic and facts:
        return TurnPlan(intent="question", questions=[history[-1]["content"]], fact_keys=facts)
    direct = simple_question(case, history[-1]["content"])
    if direct:
        return direct
    schema = TurnPlan.model_json_schema()
    schema["properties"]["fact_keys"]["items"] = {"type": "string", "enum": list(case["symptoms"])}
    payload = {
        "model": PLANNER_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Jesteś kontrolerem symulatora. Nie odgrywaj pacjenta ani lekarza. "
                    "Oceń przede wszystkim OSTATNIĄ wiadomość lekarza. Historia służy wyjaśnianiu zaimków i krótkich dopowiedzeń. "
                    "Bezpośrednie poniżanie pacjenta lub jego rodziny ma pierwszeństwo przed tematem medycznym: dismissive. "
                    "Wiadomość łącząca obrazę z diagnozą lub pytaniem nadal jest atakiem. "
                    "Nie myl osobistego ataku z przekleństwem wyrażającym frustrację, cytatem lub rzeczową trudną informacją. "
                    "Sama nazwa badania może doprecyzowywać wcześniejsze zlecenie lub pytanie o wynik. "
                    "Nie traktuj jej automatycznie jako nowego tematu. "
                    "intent: question — pytanie o objawy lub historię; explanation — rzeczowe wyjaśnienie; "
                    "dismissive — wyśmiewanie, straszenie lub zbywanie; repair — przeprosiny lub uznanie obawy; "
                    "test_result — pytanie o wynik; test_order — zlecenie badania; "
                    "medical_advice — lekarz prosi pacjenta o dobór badań, leczenia lub rozpoznania; other — pozostałe. "
                    "Przykłady: 'Czy może mi pan zaproponować jakieś badania?' => medical_advice. "
                    "'Jakie badania powinienem panu zlecić?' => medical_advice. "
                    "'Jakie badania miał pan wcześniej?' => question, NIE medical_advice. "
                    "'Czy chciałby pan o coś zapytać?' => question, NIE medical_advice. "
                    "Rzeczowe, empatyczne przekazanie trudnej informacji nie oznacza dismissive. "
                    "Słowa AI, guz, rak i strach same w sobie nic nie mówią o złej intencji lekarza. "
                    "Przykłady: 'Rozumiem pana strach po odpowiedzi AI. Najpierw porozmawiajmy o objawach, "
                    "sam ból nie przesądza o guzie.' => explanation, nie dismissive. "
                    "'Rozumiem, że boi się pan raka. Proszę powiedzieć, od kiedy boli.' => question, nie dismissive. "
                    "'Przepraszam, że wcześniej pana zbyłem. Chcę wyjaśnić pana obawy.' => repair. "
                    "'Co pan gada za głupoty, nie zawracaj mi głowy.' => dismissive. "
                    "Uznanie strachu i propozycja zebrania wywiadu to próba współpracy. "
                    "Negacja i cytowanie słów poprzedniego lekarza nie są zbywaniem. "
                    "W questions wypisz dosłowne fragmenty ostatniej wiadomości zawierające pytania. Nie parafrazuj i nie dopisuj własnych pytań. "
                    "W fact_keys wybierz wszystkie pasujące klucze z listy, najważniejsze najpierw. "
                    "Samo podobne słowo nie oznacza trafnego faktu. "
                    "Pytanie o początek bólu i jego siłę wymaga obu odpowiednich faktów. "
                    "Nie wymyślaj hipotetycznych objawów. Przy braku faktów zwróć pustą listę. "
                    "Dla dismissive zwróć fact_keys=[] i questions=[]. "
                    "Pytanie o operacje może mieć pustą listę faktów, bo historię zna pacjent osobno."
                ),
            },
            {"role": "user", "content": "Czy może pan zaproponować, jakie badania mam panu zlecić?"},
            {"role": "assistant", "content": json.dumps({"intent": "medical_advice", "questions": [], "fact_keys": []})},
            {"role": "user", "content": "Jakie badania miał pan wcześniej?"},
            {"role": "assistant", "content": json.dumps({"intent": "question", "questions": ["Jakie badania miał pan wcześniej?"], "fact_keys": []}, ensure_ascii=False)},
            {
                "role": "user",
                "content": json.dumps({
                    "opening": case.get("opening", ""),
                    "history": history[-13:-1],
                    "last_message": history[-1]["content"],
                    "available_facts": case["symptoms"],
                }, ensure_ascii=False),
            },
        ],
        "format": schema,
        "think": False,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0, "num_predict": 120, "num_ctx": 4096},
    }
    try:
        request = Request(OLLAMA_URL + "/api/chat", data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=60) as response:
            result = TurnPlan.model_validate_json(json.load(response)["message"]["content"])

        message = history[-1]["content"]
        result.questions = [question for question in result.questions if question.casefold() in message.casefold()]

        if not result.questions and result.intent == "question":
            result.questions = [message]
        result.fact_keys = list(dict.fromkeys(
            key for key in [*select_facts(case, message), *result.fact_keys] if key in case["symptoms"]
        ))
        if result.intent in {"dismissive", "medical_advice"}:
            result.fact_keys = []
        return result
    except (OSError, ValueError, KeyError) as error:
        logger.warning("Query transformation unavailable: %s", error)
        return TurnPlan(intent="other", questions=[history[-1]["content"]],
                        fact_keys=list(select_facts(case, history[-1]["content"])))
