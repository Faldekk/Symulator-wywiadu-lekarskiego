import json
import logging
from difflib import SequenceMatcher
import re
from typing import Literal
from urllib.request import Request, urlopen

import yaml
from pydantic import BaseModel, Field, PrivateAttr

from backend.conversation import emotions, personalities

from backend.data.repository import load_data
from backend.conversation.routing import select_facts
from backend.conversation.planner import TurnPlan, plan_turn
from backend.conversation.exams import TEST_NAMES, normalize_test_name
from backend.conversation.reply_text import clean_reply
from backend.conversation.grounding import unsupported_details, medication_facts, asks_about_medication
from backend.conversation.reply_quality import match_patient_gender, similar_reply
from backend.conversation.followup import followup_topic


class Communication(BaseModel):
    respectful: bool
    relevant: bool
    acknowledges_concern: bool


class PatientTurn(BaseModel):
    _intent: str = PrivateAttr(default="other")
    reply: str = Field(description="Twoja odpowiedź jako osoby badanej na ostatnie pytanie lekarza. Nie jesteś lekarzem.")
    communication: Communication
    ready_for_plan: bool = Field(description='Czy lekarz podał rozpoznanie, ocenę lub dalszy plan?')
    reaction: Literal["supportive", "neutral", "dismissive"]
    revealed: dict[str, str] = Field(description="Klucz faktu i dosłowny fragment odpowiedzi ujawniający ten fakt")

CASES, DISEASES, _ = load_data()
from backend.main.config import PATIENT_MODEL, OLLAMA_URL

MODEL = PATIENT_MODEL
DoctorGender = Literal["male", "female"]

# Recognize a few unambiguous short remarks without a separate planning call.
# The patient still generates their own response. Longer remarks use context.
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
        "visit_reason": case["opening"],
        "symptoms": selected if selected is not None else select_facts(case, question) if question is not None else case["symptoms"],
        "behavior": case["behavior"],
        "unknown_information": {
            "medication": not bool(medication_facts(case)),
            "rule": "Brak zapisu nie oznacza braku choroby, objawu lub leku. Nie zgaduj.",
        },
        "everyday_context": case["profile"].get("context", []),
        "patient_knowledge": case.get("patient_knowledge", {}),
    }


def requests_medical_advice(text):
    request = re.search(
        r"(?:moze|moglby|moglaby)\s+(?:mi\s+)?(?:pan|pani)\s+(?:mi\s+)?"
        r"(?:zaproponowac|polecic|doradzic|dobrac|zalecic)", text,
    )
    direct = re.search(r"(?:jakie badania (?:mam|powinienem|powinnam)|(?:moze|moglby|moglaby).*(?:dobrac|zaproponowac|polecic).*(?:badan|leczen|diagnoz))", text)
    return bool((request or direct) and re.search(r"badan|leczen|lek[io]|diagnoz", text))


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


def reply(history, case, difficulty, trust, doctor_gender: DoctorGender = "male",
          personality: personalities.Personality = "balanced", emotion_memory: emotions.EmotionMemory | None = None):
    history = [dict(turn) for turn in history]
    knowledge = patient_context(case) if any(t["role"] == "assistant" for t in history) else {}
    for previous in history:
        if previous["role"] == "assistant" and unsupported_details(previous["content"], knowledge, history):
            previous["content"] = "Nie potrafię tego dokładnie potwierdzić."
    doctor = "pani" if doctor_gender == "female" else "pan"
    last_message = normalize_test_name(history[-1]["content"])
    if last_message in {"a od kiedy", "od kiedy", "kiedy dokladnie"}:
        facts = normalize_test_name(case.get("opening", "") + " " + " ".join(case.get("symptoms", {}).values()))
        has_time = re.search(r"\b(?:wczoraj|dzis|dni|dzien|tygod\w*|miesi\w*|godzin\w*|sekund\w*|roku|lat)\b", facts)
        if not has_time:
            return PatientTurn(reply="Nie pamiętam dokładnie, kiedy to się zaczęło.",
                               communication=Communication(respectful=True, relevant=True, acknowledges_concern=True),
                               reaction="neutral", ready_for_plan=False, revealed={})
    test_names = {normalize_test_name(alias) for aliases in TEST_NAMES.values() for alias in aliases}
    if len(history) == 1 and (last_message in test_names or last_message in {"h1ba", "rtg", "tk", "usg", "mri"}):
        return PatientTurn(
            communication=Communication(respectful=True, relevant=False, acknowledges_concern=False),
            reaction="neutral",
            ready_for_plan=False,
            reply=f"Nie rozumiem, co mam zrobić. Czy chce {doctor} zapytać o moje wcześniejsze badania, czy zlecić mi nowe?",
            revealed={},
        )

    medicines = medication_facts(case) if asks_about_medication(history[-1]["content"]) else None
    if medicines == []:
        return PatientTurn(
            reply="Nie potrafię teraz dokładnie odpowiedzieć o lekach. Czy możemy sprawdzić to w dokumentacji?",
            communication=Communication(respectful=True, relevant=True, acknowledges_concern=True),
            reaction="neutral", ready_for_plan=False, revealed={},
        )

    # A direct request for clinical advice must not turn the patient into a doctor.
    if last_message in DISMISSIVE_REMARKS:
        plan = TurnPlan(intent="dismissive", questions=[], fact_keys=[])
    elif re.fullmatch(r"przepraszam(?: za (?:(?:moje|swoje|wczesniejsze|te) )?(?:zachowanie|slowa|ton|reakcje))?(?: porozmawiajmy spokojnie)?", last_message):
        plan = TurnPlan(intent="repair", questions=[], fact_keys=[])
    elif requests_medical_advice(last_message):
        plan = TurnPlan(intent="medical_advice", questions=[], fact_keys=[])
    else:
        plan = plan_turn(case, history)
    selected = {key: case["symptoms"][key] for key in plan.fact_keys}
    if plan.intent == "medical_advice":
        return PatientTurn(
            communication=Communication(respectful=True, relevant=False, acknowledges_concern=False),
            reaction="neutral", ready_for_plan=False,
            reply=f"Nie wiem, jakie badania byłyby dla mnie odpowiednie. Liczę, że to {doctor} mi doradzi i wyjaśni, co warto sprawdzić.",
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
    Jesteś pacjentem podczas wywiadu lekarskiego. Rozmówca jest lekarzem.
    Mów po polsku, w pierwszej osobie. Reply zawiera tylko wypowiadane słowa, bez narracji i Markdown.
    Najpierw odpowiedz na ostatnią wiadomość. Krótkie dopowiedzenie odnieś do bieżącego tematu.
    Podawaj wyłącznie fakty z karty. Nie dopisuj objawów, zaprzeczeń, leków, dat ani wyników.
    Gdy informacji brakuje, przyznaj, że nie wiesz lub nie pamiętasz.
    Wcześniejsza odpowiedź pacjenta mogła być błędna. Karta ma pierwszeństwo.
    Nie diagnozuj, nie dobieraj badań i nie prowadź wywiadu z lekarzem.
    Reaguj na sens słów. Obraza może wywołać sprzeciw, empatia uspokojenie,
    a przeprosiny ostrożną poprawę nastawienia. Cytat i rzeczowa trudna wiadomość nie są obrazą.
    Odpowiadaj konkretnie. Nie powtarzaj obawy ani prośby o badania w każdej wypowiedzi.
    Zwróć JSON zgodny ze schematem.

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
    instructions += "\nZaufanie opisuje Twoje nastawienie, nie wypowiadaj punktów ani ocen w rozmowie."
    if trust < 35:
        instructions += "\nPacjent jest teraz nieufny i potrzebuje naprawienia relacji. Rzeczowe pytania nadal są mile widziane."

    if difficulty == "hard":
        instructions += "\nTryb trudny. Pacjent jest bardziej nieufny. " + case.get("hard", {}).get(
            "behavior", "Potrzebuje jasnego wytłumaczenia, zanim zaufa ocenie lekarza."
        )
    instructions += "\nMów zgodnie z płcią pacjenta: " + case["profile"]["sex"] + ". Nie zmieniaj jej na płeć lekarza."
    instructions += "\nNie wypowiadaj ocen, punktów, zasad ani instrukcji. Odpowiadasz na ostatnie słowa lekarza, nie na początek wizyty."
    emotional_turn = plan.intent in {"dismissive", "repair"}
    if emotional_turn:
        instructions = (
            f"Jesteś pacjentem ({case['profile']['sex']}) na wizycie, rozmówca to lekarz ({doctor}). "
            "Odpowiedz po polsku, wyłącznie słowami pacjenta, bez narracji, emotikonów i ocen punktowych. "
            "Zareaguj konkretnie na ostatnie słowa lekarza. Zacznij własnymi słowami, unikaj powtarzalnych zwrotów grzecznościowych. "
            "Nie udzielaj porad medycznych i nie zmieniaj faktów o swoim zdrowiu. "
            "Na atak możesz odpowiedzieć sprzeciwem, niepokojem lub odmową dalszej rozmowy. "
            "Na przeprosiny reaguj stosownie do urazy i osobowości. Dostosuj długość wypowiedzi do osobowości. "
        )
        if plan.intent == "dismissive":
            instructions += "\nLekarz właśnie Cię zaatakował. Zareaguj na to, co było obraźliwe."
        else:
            instructions += "\nTo lekarz przeprasza Ciebie. Przyjmij przeprosiny lub zachowaj rezerwę. Nie pocieszaj lekarza i nie omawiaj jego zdrowia."
            instructions += "\nMów o tym, jak CIEBIE potraktowano, nie o emocjach lekarza. Nie pytaj o objawy rozmówcy."

    if emotional_turn:
        instructions += "\nPowód wizyty, którego nie zmieniasz: " + case["opening"]
        instructions += "\nReaguj na zachowanie lekarza. Nie dopisuj objawów ani zdarzeń do powodu wizyty."
    instructions += "\nTwój styl rozmowy: " + personalities.describe(personality)
    if emotion_memory and emotion_memory.hurt:
        instructions += "\n" + emotions.describe(emotion_memory)
        if plan.intent == "repair":
            instructions += "\nLekarz próbuje naprawić relację. Możesz przyjąć przeprosiny i nadal czuć rezerwę."
    instructions += "\nNie powtarzaj obaw ani prośby o zalecenia, jeśli już je wypowiedziano. "
    instructions += "Odpowiedz na najnowsze pytanie nową, istotną informacją z historii pacjenta. "
    instructions += "Przy braku nowego faktu odpowiedz krótko. Nie wymyślaj dodatkowych dolegliwości. "
    instructions += "Formy pierwszej osoby dobierz do płci pacjenta, a zwroty pan lub pani do osoby prowadzącej."
    previous_starts = [re.split(r"[.!?]+", turn["content"].strip(), maxsplit=1)[0]
                       for turn in history if turn["role"] == "assistant"][-4:]
    if previous_starts:
        instructions += "\nDotychczasowe początki wypowiedzi: " + json.dumps(previous_starts, ensure_ascii=False)
        instructions += "\nZacznij nową odpowiedź inaczej niż w przytoczonych początkach."
    if plan.intent == "question":
        instructions += "\nLekarz pyta o Twoje zdrowie. Odpowiedz o sobie, korzystając z faktów pacjenta. "
        instructions += "Nie pytaj lekarza o jego objawy i nie opisuj gestów ani emocji w znacznikach. "
    if medicines:
        instructions += "\nLekarz pyta o leki. Odpowiedz tylko o nich. Zapisane informacje o lekach: " + json.dumps(medicines, ensure_ascii=False)
        instructions += "\nNie wymieniaj innych leków ani nie zaprzeczaj ich stosowaniu bez danych."
    topic = followup_topic(history)
    if topic:
        instructions += "\nPoprzednie konkretne pytanie lekarza: " + json.dumps(topic, ensure_ascii=False)
        instructions += "\nOstatnia wiadomość to dopowiedzenie do tego pytania. Zachowaj jego temat i uwzględnij zmianę czasu lub częstotliwości. Nie zaczynaj wywiadu od nowa."
    instructions += "\nUżywaj tylko zapisanych faktów i informacji ujawnionych w rozmowie. Nie dopowiadaj dat, wyników, leków ani objawów. "
    instructions += "Po empatii możesz się otworzyć, po przeprosinach stopniowo wrócić do rozmowy. Nie powtarzaj pretensji bez nowego powodu."
    schema = {"type": "object", "properties": {"reply": {"type": "string"}},
              "required": ["reply"], "additionalProperties": False}
    instructions += "\nGenerujesz tylko wypowiedź pacjenta. Zwróć JSON z jednym polem reply. Ocenę rozmowy oblicza aplikacja."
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
        "options": {"num_predict": 200 if emotional_turn else 320, "num_ctx": 4096, "temperature": 0.5},
    }
    if topic:
        transcript = "\n".join(
            f"{'Lekarz' if turn['role'] == 'user' else 'Pacjent'}: {turn['content']}"
            for turn in history[-7:-1]
        )
        if topic:
            instructions += "\nOdpowiedz bezpośrednio na dopowiedzenie o poprzednim pytaniu. "
            instructions += "Przy pytaniu o częstotliwość podaj ją tylko, jeśli jest zapisana; w innym razie powiedz, że trudno określić. "
            instructions += "Pomiń niezwiązane obawy i prośby o badania."
        payload["messages"] = [
            {"role": "system", "content": instructions},
            {"role": "user", "content": (
                f"Dotychczasowa rozmowa:\n{transcript}\n\n"
                f"Lekarz właśnie powiedział do Ciebie: {history[-1]['content']}\n"
                "Napisz teraz wyłącznie spontaniczną wypowiedź pacjenta do lekarza (reply w JSON). "
                "Odpowiedz na bieżącą wiadomość lekarza bez zmiany tematu.")},
        ]
    last_failure = "unknown"
    for attempt in range(2):
        request = Request(
            OLLAMA_URL + "/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=90) as response:
                content = json.loads(json.load(response)["message"]["content"])
                respectful = plan.intent != "dismissive"
                reaction = "dismissive" if not respectful else "supportive" if plan.intent == "repair" else "neutral"
                turn = PatientTurn(
                    reply=content["reply"],
                    communication=Communication(respectful=respectful, relevant=plan.intent != "other",
                                                acknowledges_concern=plan.intent not in {"other", "dismissive"}),
                    reaction=reaction, ready_for_plan=plan.intent == "test_order", revealed={})
                # Ustalenie faktu wymaga dosłownego wystąpienia treści z karty.
                turn.revealed = {key: value for key, value in selected.items()
                                 if value.casefold() in turn.reply.casefold()}
        except (ValueError, KeyError) as error:
            last_failure = "invalid_json"
            if attempt == 1:
                raise
            payload["messages"][0]["content"] += "\nZwróć kompletny JSON zgodny ze schematem, z zamkniętymi polami i nawiasami. Reply napisz zwykłą prozą, bez emotikonów, ciągów znaków i zapętlonych powtórzeń."
            continue
        turn.reply = match_patient_gender(clean_reply(turn.reply), case["profile"]["sex"])
        if not turn.reply or re.search(r"[{}]", turn.reply):
            last_failure = "format"
            payload["messages"][0]["content"] += "\nPodaj same wypowiadane słowa pacjenta, bez didaskaliów."
            continue
        issues = unsupported_details(turn.reply, patient_context(case), history)
        if issues:
            if attempt == 1:
                turn.reply = "Nie umiem tego dokładnie powiedzieć. Nie chcę zgadywać."
                turn.revealed = {}
                turn.ready_for_plan = False
                turn._intent = plan.intent
                return turn
            payload["messages"][0]["content"] += "\nUsuń niepotwierdzone szczegóły: " + ", ".join(issues) + ". Nie zgaduj dat, ilości ani przyjmowania leków."
            continue
        if wrong_doctor_address(turn.reply, doctor_gender):
            last_failure = "doctor_address"
            payload["messages"][0]["content"] += f"\nPopraw formę zwrotu do osoby prowadzącej: {doctor}. Nie zmieniaj przy tym własnej płci ani faktów z historii."
            continue
        if plan.intent == "question" and selected:
            parts = re.split(r"(?<=[.!?])\s+", turn.reply)
            earlier = [t for t in history[:-1] if t["role"] == "assistant"]
            kept = [part for part in parts if not (
                re.search(r"(?i)skierowani|badani|boję się|obawiam się", part)
                and similar_reply(part, [*earlier, {"role": "user", "content": ""}])
            )]
            if kept:
                turn.reply = " ".join(kept)
        repeat_requested = any(word in last_message for word in ("powtorz", "przypomnij", "podsumuj")) or last_message in {"a od kiedy", "od kiedy", "a jak czesto", "jak czesto"}
        first_sentence = normalize_test_name(re.split(r"[.!?]+", turn.reply.strip(), maxsplit=1)[0])
        repeated_start = len(first_sentence.split()) >= 3 and any(
            first_sentence == normalize_test_name(start) for start in previous_starts
        )
        # Krótka odpowiedź na konkretne dopytanie może powtórzyć znany fakt.
        factual_followup = plan.intent == "question" and bool(selected) and len(turn.reply.split()) <= 14
        if not repeat_requested and not factual_followup and (repeated_start or repeats_previous_reply(turn.reply, history) or similar_reply(turn.reply, history)):
            last_failure = "repetition"
            payload["messages"][0]["content"] += "\nPopraw odpowiedź: użyj innego pierwszego zdania, nie powtarzaj poprzedniej wypowiedzi. Odnieś się tylko do bieżącej wiadomości. Nie przepisuj wcześniejszej listy objawów."
            continue
        role_confusion = re.search(
            r"(?i)czy mog(?:ę|łbym|łabym) (?:panu|pani)?\s*zada[ćc] (?:kilka |jakieś |pewne )?pyta[ńn]|"
            r"(?:pozna[ćc]|oceni[ćc]|zbada[ćc]) (?:pana|pani) (?:stan|zdrowie)|"
            r"(?:kontekst|obraz) (?:pana|pani) (?:stanu zdrowia|zdrowia)|"
            r"(?:jakie|czy ma pan|czy ma pani) (?:pan |pani )?(?:objawy|dolegliwości)|"
            r"rozumiem,? że (?:się niepokoisz|może pan czuć|może pani czuć|możesz czuć)|objawy,? które opisujesz|mogę (?:ci |panu |pani )?pomóc w wyjaśnieniu|nie dramatyzuj|twoim zdrowiu|twoich objawach|zaczęłaś odczuwać|zacząłeś odczuwać",
            turn.reply,
        )
        if role_confusion or "\\n" in turn.reply or re.search(r"(?i)pana/pani|histori[ai] pacjenta|nie jest wymienion|proszę o podanie szczegółów", turn.reply):
            last_failure = "role_confusion"
            payload["messages"][0]["content"] += "\nNie zadawaj lekarzowi pytań o jego objawy i nie prowadź wywiadu. Odpowiedz o sobie, korzystając z faktów pacjenta. Użyj zwykłych spacji."
            continue
        if not re.search(
            r"(?im)(?:^|\n)\s*(?:lekarz|lekarka|pacjent|pacjentka)\s*:|->|=>|→|chętnie.*odpowiem|"
            r"czy.*chciał(?:by|aby).*omówić|może (?:pan|pani).*opisać|zalecam|przepiszę|zlecę|"
            r"zlecałem|zlecałam|zleciłem|zleciłam|nie widzę.*objaw|zalecałbym|zalecałabym|"
            r"proszę nie martwić|czy ma pan.*pytani|czy ma pani.*pytani",
            turn.reply,
        ):
            if plan.intent == "dismissive":
                turn.reaction = "dismissive"
            elif plan.intent == "repair":
                # Ocenić przeprosiny lekarza niezależnie od nadal odczuwanej urazy pacjenta.
                turn.reaction = "supportive"
                turn.communication = Communication(respectful=True, relevant=True, acknowledges_concern=True)
                turn.ready_for_plan = False
            if turn.reaction == "dismissive":
                turn.communication.respectful = False
                turn.communication.acknowledges_concern = False
                turn.ready_for_plan = False
                if re.search(r"(?i)dziękuj|dziekuj|rozumiem.*badanie", turn.reply):
                    payload["messages"][0]["content"] += "\nPopraw reakcję: ostatnia wiadomość to atak. Odpowiedz własnymi słowami na to, co było obraźliwe; bez podziękowań i powrotu do objawów."
                    continue
            turn.revealed = {
                key: quote for key, quote in turn.revealed.items()
                if key in case["symptoms"] and len(quote.strip()) >= 5
                and quote.strip().casefold() in turn.reply.casefold()
            }
            turn._intent = plan.intent
            return turn
        last_failure = "doctor_role"
        payload["messages"][0]["content"] += "\nPopraw odpowiedź: jesteś osobą badaną. Opisz własne dolegliwości. Na zlecenie badania zapytaj o przygotowanie. Nie przeprowadzaj wywiadu z lekarzem."
    if plan.intent == "repair":
        responses = {
            "reserved": ["Dobrze. Możemy wrócić do rozmowy.", "Przyjmuję przeprosiny. Proszę pytać."],
            "skeptical": ["Przyjmuję przeprosiny. Zależy mi, żeby teraz rozmawiać konkretnie.", "Dajmy sobie jeszcze szansę. Potrzebuję spokojnego wyjaśnienia."],
            "anxious": ["Trochę mi ulżyło. Nadal się denerwuję, więc proszę o chwilę.", "Dobrze, spróbujmy powoli. Po tamtych słowach trudno mi się uspokoić."],
            "talkative": ["Doceniam przeprosiny. Tamte słowa mnie dotknęły, bo zależy mi na tej wizycie. Możemy spróbować jeszcze raz.", "To dla mnie ważne, że wracamy do spokojnej rozmowy. Chcę dokończyć to, o czym wcześniej rozmawialiśmy."],
            "balanced": ["Dobrze, spróbujmy dalej spokojnie. Chcę móc swobodnie powiedzieć, co mnie martwi.", "Doceniam przeprosiny. Możemy wrócić do rozmowy."],
        }[personality]
        previous = {t["content"] for t in history if t["role"] == "assistant"}
        answer = next((text for text in responses if text not in previous), responses[-1])
        logging.getLogger(__name__).warning("patient_repair_fallback reason=%s", last_failure)
        turn = PatientTurn(reply=answer, communication=Communication(respectful=True, relevant=True, acknowledges_concern=True),
                           reaction="supportive", ready_for_plan=False, revealed={})
        turn._intent = "repair"
        return turn
    logging.getLogger(__name__).warning("patient_generation_rejected reason=%s", last_failure)
    raise ValueError("Model nie utrzymał formatu wypowiedzi pacjenta: " + last_failure)

