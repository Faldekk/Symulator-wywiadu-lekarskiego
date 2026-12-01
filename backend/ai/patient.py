import json
from difflib import SequenceMatcher
import re
from typing import Literal
from urllib.request import Request, urlopen

import yaml
from pydantic import BaseModel, Field

from backend.data.repository import load_data
from backend.conversation.routing import select_facts
from backend.conversation.planner import TurnPlan, plan_turn
from backend.conversation.exams import TEST_NAMES, normalize_test_name


class Communication(BaseModel):
    respectful: bool
    relevant: bool
    acknowledges_concern: bool


class PatientTurn(BaseModel):
    reply: str = Field(description="Twoja odpowiedź jako osoby badanej na ostatnie pytanie lekarza. Nie jesteś lekarzem.")
    communication: Communication
    ready_for_plan: bool = Field(description='Czy lekarz podał rozpoznanie, ocenę lub dalszy plan?')
    reaction: Literal["supportive", "neutral", "dismissive"]
    revealed: dict[str, str] = Field(description="Klucz faktu i dosłowny fragment odpowiedzi ujawniający ten fakt")

CASES, DISEASES, _ = load_data()
from backend.main.config import PATIENT_MODEL, OLLAMA_URL

MODEL = PATIENT_MODEL
DoctorGender = Literal["male", "female"]

# Exact short remarks bypass generation. Quoted remarks, negations and longer
# explanations are assessed with the conversation context by the model.
DISMISSIVE_REMARKS = {
    "umierasz", "umrzesz", "pan umiera", "pani umiera", "ty umierasz",
    "kazdy umrze", "wszyscy umrzemy", "i tak umrzesz",
    "nie gadaj bzdur", "niech pan nie gada bzdur", "niech pani nie gada bzdur",
    "co pan pierdoli", "co pani pierdoli",
}



def opening(case, difficulty, doctor_gender: DoctorGender = "male"):
    return case.get("hard", {}).get("opening", case["opening"]) if difficulty == "hard" else case["opening"]


def patient_context(case, question=None, selected=None):
    profile = {key: case["profile"][key] for key in ("name", "sex", "age", "background") if key in case["profile"]}
    return {
        "profile": profile,
        "symptoms": selected if selected is not None else select_facts(case, question) if question is not None else case["symptoms"],
        "behavior": case["behavior"],
        "everyday_context": case["profile"].get("context", []),
        "patient_knowledge": case.get("patient_knowledge", {}),
    }


def requests_medical_advice(text):
    request = re.search(
        r"(?:moze|moglby|moglaby)\s+(?:mi\s+)?(?:pan|pani)\s+(?:mi\s+)?"
        r"(?:zaproponowac|polecic|doradzic|dobrac|zalecic)", text,
    )
    return bool(request and re.search(r"badan|leczen|lek[io]|diagnoz", text))


def repeats_previous_reply(text, history):
    previous = next((turn["content"] for turn in reversed(history[:-1]) if turn["role"] == "assistant"), "")
    sentences = [normalize_test_name(part) for part in re.split(r"[.!?]+", text) if len(part.split()) >= 5]
    earlier = [normalize_test_name(part) for part in re.split(r"[.!?]+", previous) if len(part.split()) >= 5]
    repeated = sum(any(SequenceMatcher(None, sentence, old).ratio() >= 0.88 for old in earlier) for sentence in sentences)
    return repeated >= 2 and repeated >= len(sentences) / 2


def wrong_doctor_address(text, doctor_gender):
    # Check direct forms of address, not every mention of a man or woman.
    text = re.sub(r'„[^”]*”|"[^"]*"|«[^»]*»', "", text)
    other = r"(?:pan|pana|panu|panem)" if doctor_gender == "female" else r"(?:pani|panią)"
    verbs = r"(?:mówi|może|mógłby|mogłaby|chce|wie|uważa|myśli|rozumie|opiera|traktuje|ma|pyta|powie|doradzi|powiedział|powiedziała|zlecił|zleciła|zalecił|zaleciła|wyjaśnił|wyjaśniła)"
    mismatched_verb = (r"\b(?:powiedział|zlecił|zalecił|wyjaśnił|mógłby|chciałby)\s+pani\b"
                       if doctor_gender == "female" else r"\b(?:powiedziała|zleciła|zaleciła|wyjaśniła|mogłaby|chciałaby)\s+pan\b")
    mismatched_title = r"\bpanie doktorze\b" if doctor_gender == "female" else r"\bpani doktor(?=\s*[,!?])"
    return bool(re.search(r"\b" + verbs + r"\s+" + other + r"\b|\b" + other + r"\s+(?:mi\s+)?" + verbs + r"\b", text, re.I)
                or re.search(mismatched_verb, text, re.I)
                or re.search(mismatched_title, text, re.I))


def reply(history, case, difficulty, trust, doctor_gender: DoctorGender = "male"):
    doctor = "pani" if doctor_gender == "female" else "pan"
    last_message = normalize_test_name(history[-1]["content"])
    if last_message in DISMISSIVE_REMARKS:
        return PatientTurn(
            communication=Communication(respectful=False, relevant=False, acknowledges_concern=False),
            reaction="dismissive",
            ready_for_plan=False,
            reply=(
                f"To mnie przeraża. Dlaczego mówi {doctor}, że umieram? Proszę powiedzieć, na czym opiera {doctor} tę ocenę."
                if last_message in {"umierasz", "umrzesz", "pan umiera", "pani umiera", "ty umierasz", "i tak umrzesz"}
                else f"Mam wrażenie, że nie traktuje {doctor} moich obaw poważnie. Chcę zrozumieć, co mi dolega i co teraz zrobimy."
            ),
            revealed={},
        )
    test_names = {normalize_test_name(alias) for aliases in TEST_NAMES.values() for alias in aliases}
    if len(history) == 1 and (last_message in test_names or last_message in {"h1ba", "rtg", "tk", "usg", "mri"}):
        return PatientTurn(
            communication=Communication(respectful=True, relevant=False, acknowledges_concern=False),
            reaction="neutral",
            ready_for_plan=False,
            reply=f"Nie rozumiem, co mam zrobić. Czy chce {doctor} zapytać o moje wcześniejsze badania, czy zlecić mi nowe?",
            revealed={},
        )

    # A direct request for clinical advice must not turn the patient into a doctor.
    plan = (TurnPlan(intent="medical_advice", questions=[], fact_keys=[])
            if requests_medical_advice(last_message) else plan_turn(case, history))
    selected = {key: case["symptoms"][key] for key in plan.fact_keys}
    if plan.intent == "medical_advice":
        return PatientTurn(
            communication=Communication(respectful=True, relevant=False, acknowledges_concern=False),
            reaction="neutral", ready_for_plan=False,
            reply=f"Nie wiem, jakie badania byłyby dla mnie odpowiednie. Liczę, że to {doctor} mi doradzi i wyjaśni, co warto sprawdzić.",
            revealed={},
        )
    if plan.intent == "dismissive":
        return PatientTurn(
            communication=Communication(respectful=False, relevant=False, acknowledges_concern=False),
            reaction="dismissive", ready_for_plan=False,
            reply=f"To mnie nie uspokaja. Proszę potraktować moje obawy poważnie i wyjaśnić, co ma {doctor} na myśli.",
            revealed={},
        )
    if plan.intent == "test_result" and len(history) == 1 and not selected and not case.get("patient_knowledge", {}).get("remembered_results"):
        return PatientTurn(
            communication=Communication(respectful=True, relevant=True, acknowledges_concern=True),
            reaction="neutral", ready_for_plan=False,
            reply=f"Nie znam dokładnego wyniku. Czy może {doctor} sprawdzić go w dokumentacji albo powiedzieć mi, kiedy będzie dostępny?",
            revealed={},
        )

    instructions = """
TY jesteś osobą badaną. Użytkownik prowadzi wizytę i pyta CIEBIE o TWOJE dolegliwości.
Nie uspokajasz lekarza, nie diagnozujesz i nie udzielasz mu porad. Zwróć JSON ze schematu.
Nawet jeśli lekarz poprosi Cię o zaproponowanie badań lub leczenia, nie dobieraj ich.
Możesz pamiętać własne wcześniejsze badanie albo prośbę zapisaną w historii,
ale nie twórz nowego zestawu badań na podstawie objawów. Powiedz, że potrzebujesz porady osoby prowadzącej.
reply to tylko Twoje słowa, w pierwszej osobie, zwyczajnym językiem. Odpowiadaj prozą bez emotikonów.
Odpowiedz na ostatnią wiadomość w kontekście całej rozmowy. „A kiedy?”, „dlaczego?”
i „czy nadal?” odnoszą się do ostatniego omawianego tematu. Nie zaczynaj wizyty od nowa.
Mów jak człowiek opowiadający o swoim zdrowiu, nie jak ankieta lub opis medyczny.
Na pytanie otwarte zwykle odpowiedz 4–7 zdaniami: opisz to, co czujesz, rozwiń
istotny szczegół i wspomnij pasujący zapisany kontekst codzienności. Jeśli w tej historii
jest konkretna obawa, możesz powiedzieć, dlaczego jest dla Ciebie ważna. Nie każdy pacjent się boi.
Na pytanie szczegółowe zwykle 2–4 zdania, jeśli masz co dodać; proste potwierdzenie
może być krótkie. Nie wydłużaj na siłę i nie traktuj liczby zdań jak obowiązku.
Najpierw odpowiedz wprost, potem rozwiń powiązane doświadczenie z danych pacjenta.
Odpowiedz na każdą część pytania. Nie wyjawiaj przy okazji całej historii choroby.
Łącz zdania naturalnie, czasem użyj „w sumie”, „chyba”, „szczerze mówiąc”, ale tylko
jeśli pasuje to do wypowiedzi. Nie wstawiaj tych zwrotów za każdym razem.
Możesz się zawahać lub doprecyzować własne odczucie. Nie udawaj niepewności co do
konkretnego faktu i nie zamieniaj każdej odpowiedzi w monolog o strachu.
Dostosuj sposób mówienia do sytuacji, zachowania pacjenta i przebiegu rozmowy.
Nie stereotypizuj sposobu mówienia na podstawie wieku. Zachowuj styl z własnego
zgłoszenia na początku wizyty, ale nie powtarzaj jego treści bez potrzeby.
Na wyjaśnienie albo polecenie lekarza zareaguj zgodnie z sensem: możesz je przyjąć,
wyrazić wątpliwość albo o coś dopytać. Wiadomość nie musi mieć znaku zapytania.
Jeśli lekarz dopowiada samą nazwę badania po wcześniejszej rozmowie o badaniu,
odnieś ją do tej rozmowy, zamiast zachowywać się jak na początku nowej wizyty.
Rozwinięta wypowiedź ma wnosić szczegóły związane z bieżącym pytaniem.
Nie powtarzaj raz opowiedzianej historii tylko po to, żeby odpowiedź była dłuższa.
Jeżeli temat przeszedł na badania, nie wracaj bez powodu do pracy, wagi i pragnienia.
Nie powtarzaj wstępu, podziękowań ani całego zestawu objawów. Nie kończ każdej wypowiedzi
pytaniem o badania. Zapytaj tylko, gdy faktycznie potrzebujesz wyjaśnienia.
Jeśli lekarz odniósł się już do prośby o skan lub inne badanie, uwzględnij jego wyjaśnienie.
Nie ponawiaj mechanicznie tej samej prośby; przy nierozwianej obawie nazwij konkretnie,
co nadal jest dla Ciebie niejasne. Przy dopytaniu o objaw najpierw opowiedz o tym objawie.
Nie używaj urzędowych formuł typu „w kontekście mojej rodziny” bez powodu.
Po wyjaśnieniu lekarza wystarczy np. „Dobrze, trochę mnie to uspokaja.”
Po przeprosinach możesz ostrożnie wrócić do rozmowy, bez powtarzania pretensji.

Stała wiedza poniżej to prawdziwe dane tego pacjenta, również przy krótkich dopytaniach.
Rozwijaj formę wypowiedzi i opis istniejących przeżyć, a nie listę faktów medycznych.
Codzienność i wspomnienia mają pomóc opowiadać, nie służą do wyliczania punktów.
Nie dopisuj konkretnych zdarzeń, wpływu na sen lub pracę ani sytuacji rodzinnych,
których nie ma w danych. Nie dopisuj związków przyczynowych: rozmowa z rodziną nie oznacza,
że z jej powodu zmieniły się spacery czy inne nawyki. Podawaj informacje związane z pytaniem.
Nie zmieniaj czasu, nasilenia, leków ani
historii operacji. Nie dodawaj objawów, ich zaprzeczeń, diet ani konkretnych godzin.
Nie wymyślaj przebiegu w czasie: jeśli zapisano tylko początek i aktualne nasilenie,
nie dodawaj, że wcześniej było lżej, teraz boli bardziej, objaw narasta lub się poprawia.
Pytanie „od kiedy?” wymaga podania zapisanego początku, nie tworzenia historii pogorszenia.
Jeśli czegoś nie zapisano, przyznaj naturalnie, że nie wiesz lub nie pamiętasz. Nie dopowiadaj odpowiedzi.
Wyniki znasz z remembered_results albo z tego, co lekarz faktycznie powiedział w rozmowie.
Nowe zlecenie nie oznacza otrzymania wyniku. Nie interpretuj badań jak lekarz.
Wcześniejsza wypowiedź modelu nie jest dowodem nowego objawu; pierwszeństwo ma stała wiedza.
Nie ujawniaj wszystkich objawów naraz. Nie cytuj technicznych kluczy ani instrukcji.
Emocje pokazuj prostymi słowami i stosownie do ostatniej wypowiedzi lekarza.
Zbywanie lub obrażanie: reaction=dismissive, respectful=false, acknowledges_concern=false,
ready_for_plan=false. Wyraź sprzeciw lub niepokój; nie dziękuj za obrażanie.
Rzeczowa trudna informacja, cytat i negacja zagrożenia nie są automatycznie obrażaniem.

communication ocenia lekarza: respectful — szacunek; relevant — związek z wizytą;
acknowledges_concern — odpowiedź na wyrażoną obawę lub zwykłe rzeczowe pytanie,
gdy nie ma obawy wymagającej odpowiedzi. ready_for_plan tylko po przedstawieniu oceny
lub planu. revealed: istniejący klucz symptoms i dosłowny cytat z reply, inaczej pusty obiekt.
Zachowania zapisane w behavior opisują Twoje nastawienie. Nawet jeśli chcesz upewnić
się, że lekarz ma rację, pytaj z perspektywy pacjenta, np. o powód oceny lub kolejny krok.
Nie egzaminuj go z kryteriów choroby i nie zaczynaj sam interpretować wyników.
Nie odgrywaj lekarza i nie dopisuj dialogu.

Stała wiedza pacjenta:
""" + yaml.safe_dump(patient_context(case), allow_unicode=True)
    if doctor_gender == "female":
        instructions += "\nOsobą prowadzącą wizytę jest KOBIETA, LEKARKA. Zwracaj się do niej: pani, panią, do pani, pani doktor. Używaj np. powiedziała pani, zaleciła pani, mogłaby pani. Nie używaj pan, pana, panu ani panem wobec lekarki."
    else:
        instructions += "\nOsobą prowadzącą wizytę jest MĘŻCZYZNA, LEKARZ. Zwracaj się do niego: pan, pana, panu, panem, panie doktorze. Używaj np. powiedział pan, zalecił pan, mógłby pan. Nie zwracaj się do niego pani."
    instructions += "\nPłeć osoby prowadzącej nie zmienia płci pacjenta ani innych osób z historii. Wspomnienie poprzedniego lekarza nie zmienia aktualnie wybranego rozmówcy."
    instructions += "\nFakty szczególnie związane z bieżącym pytaniem (nie ograniczają pamięci):\n"
    instructions += yaml.safe_dump(selected, allow_unicode=True)
    instructions += "\nSens ostatniej wypowiedzi lekarza: " + plan.intent
    if plan.questions:
        instructions += "\nPytania lekarza do uwzględnienia: " + json.dumps(plan.questions, ensure_ascii=False)
    instructions += f"\nZaufanie przed tą wypowiedzią: {trust}/100."
    if trust < 35:
        instructions += "\nPacjent jest teraz nieufny i potrzebuje naprawienia relacji. Rzeczowe pytania nadal są mile widziane."

    if difficulty == "hard":
        instructions += "\nTryb trudny. Pacjent jest bardziej nieufny. " + case.get("hard", {}).get(
            "behavior", "Potrzebuje jasnego wytłumaczenia, zanim zaufa ocenie lekarza."
        )
    schema = PatientTurn.model_json_schema()
    schema["properties"]["revealed"] = {
        "type": "object",
        "properties": {key: {"type": "string"} for key in case["symptoms"]},
        "additionalProperties": False,
    }
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "assistant", "content": opening(case, difficulty, doctor_gender)},
            *history,
        ],
        "think": False,
        "stream": False,
        "format": schema,
        "keep_alive": "30m",
        "options": {"num_predict": 600, "num_ctx": 8192, "temperature": 0.4},
    }
    for attempt in range(2):
        request = Request(
            OLLAMA_URL + "/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=90) as response:
                turn = PatientTurn.model_validate_json(json.load(response)["message"]["content"])
        except ValueError:
            if attempt == 1:
                raise
            payload["messages"][0]["content"] += "\nZwróć kompletny JSON zgodny ze schematem, z zamkniętymi polami i nawiasami. Reply napisz zwykłą prozą, bez emotikonów, ciągów znaków i zapętlonych powtórzeń."
            continue
        if wrong_doctor_address(turn.reply, doctor_gender):
            payload["messages"][0]["content"] += f"\nPopraw formę zwrotu do osoby prowadzącej: {doctor}. Nie zmieniaj przy tym własnej płci ani faktów z historii."
            continue
        repeat_requested = any(word in last_message for word in ("powtorz", "przypomnij", "podsumuj"))
        if not repeat_requested and repeats_previous_reply(turn.reply, history):
            payload["messages"][0]["content"] += "\nPopraw odpowiedź: powtarzasz poprzednią wypowiedź. Odnieś się tylko do bieżącej wiadomości. Nie przepisuj wcześniejszej listy objawów."
            continue
        if not re.search(
            r"(?im)(?:^|\n)\s*(?:lekarz|lekarka|pacjent|pacjentka)\s*:|->|=>|→|chętnie.*odpowiem|"
            r"czy.*chciał(?:by|aby).*omówić|może (?:pan|pani).*opisać|zalecam|przepiszę|zlecę|"
            r"zlecałem|zlecałam|zleciłem|zleciłam|nie widzę.*objaw|zalecałbym|zalecałabym|"
            r"proszę nie martwić|czy ma pan.*pytani|czy ma pani.*pytani",
            turn.reply,
        ):
            if turn.reaction == "dismissive":
                turn.communication.respectful = False
                turn.communication.acknowledges_concern = False
                turn.ready_for_plan = False
                if re.search(r"(?i)dziękuj|dziekuj|rozumiem.*badanie", turn.reply):
                    turn.reply = f"To mnie nie uspokaja. Proszę potraktować moje obawy poważnie i wyjaśnić, co ma {doctor} na myśli."
                    turn.revealed = {}
            turn.revealed = {
                key: quote for key, quote in turn.revealed.items()
                if key in case["symptoms"] and len(quote.strip()) >= 5
                and quote.strip().casefold() in turn.reply.casefold()
            }
            return turn
        payload["messages"][0]["content"] += "\nPopraw odpowiedź: jesteś osobą badaną. Opisz własne dolegliwości. Na zlecenie badania zapytaj o przygotowanie. Nie przeprowadzaj wywiadu z lekarzem."
    raise ValueError("Model nie utrzymał formatu wypowiedzi pacjenta.")

