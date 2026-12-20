"""Sprawdzić konkretne szczegóły, których nie zapisano w karcie."""
import json
import re
from backend.conversation.exams import normalize_test_name

NUMBERS = {"jeden": "1", "jednego": "1", "dwa": "2", "dwoch": "2", "dwóch": "2",
           "trzy": "3", "trzech": "3", "cztery": "4", "czterech": "4",
           "piec": "5", "pieciu": "5", "szesc": "6", "szesciu": "6",
           "siedem": "7", "siedmiu": "7"}


def normalized(text):
    text = normalize_test_name(text)
    return re.sub(r"\b(" + "|".join(NUMBERS) + r")\b", lambda m: NUMBERS[m.group()], text)


def unsupported_details(reply, knowledge, history):
    # Wypowiedzi modelu nie stanowią źródła nowych faktów.
    source = normalized(json.dumps(knowledge, ensure_ascii=False) + " " +
                        " ".join(t["content"] for t in history if t["role"] == "user"))
    answer = normalized(reply)
    issues = []
    for value, unit in re.findall(r"\b(\d+)\s+(dni|dzien|tygod\w*|miesi\w*|lat|godzin\w*|mg)\b", answer):
        if not re.search(r"\b" + value + r"\s+" + unit[:3], source):
            issues.append("unsupported_quantity")
    for quantity, unit in re.findall(r"\b(kilka|kilku|paru|pare)\s+(dni|tygod\w*|miesi\w*|godzin\w*)\b", answer):
        if not re.search(r"\b(?:kilka|kilku|paru|pare)\s+" + unit[:3], source):
            issues.append("unsupported_quantity")
    frequencies = re.findall(r"\b(?:codziennie|sporadycznie|rzadko|(?:\d+|kilka|pare) razy (?:w tygodniu|dziennie|na dobe)|raz na (?:tydzien|miesiac|kilka dni))\b", answer)
    for frequency in frequencies:
        if frequency not in source:
            issues.append("unsupported_frequency")
    periods = re.findall(r"\bod (?:okolo )?(roku|tygodnia|miesiaca)\b|\b(poczatku tego roku)\b", answer)
    for period, calendar in periods:
        term = period or calendar
        if term not in source:
            issues.append("unsupported_period")
    denial = re.search(r"\bnie (?:przyjmuje|biore|zazywam) (?:obecnie |zadnych |regularnie )*(?:lekow|leki)", answer)
    if denial and not re.search(r"nie (?:przyjmuje|biore|zazywa|stosuje).*lek|bez (?:stalych )?lek", source):
        issues.append("unsupported_medication_denial")
    return sorted(set(issues))


def medication_facts(case):
    values = list(case["symptoms"].values())
    profile = case["profile"]
    values += [profile.get("background", "")]
    values += [item["detail"] for item in profile.get("history", [])]
    values += case.get("patient_knowledge", {}).get("past_events", [])
    pattern = r"\b(?:leki|lekow|leku|lekach|ramipryl\w*|metformin\w*|amlodypin\w*|insulin\w*)\b"
    return [value for value in values if re.search(pattern, normalize_test_name(value))]


def asks_about_medication(text):
    text = normalize_test_name(text)
    return bool(re.search(r"(?:jakie leki|co .*przyjmuje|czy .*przyjmuje.*lek|czy .*zazywa)", text))
