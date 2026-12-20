"""Ujednolicić pierwszą osobę pacjenta i wykrywać powtórzenia."""
import re
from difflib import SequenceMatcher

from backend.conversation.exams import normalize_test_name

# Wyłącznie jednoznaczne formy pierwszej osoby.
FORMS = (
    ("byłem", "byłam"), ("chciałem", "chciałam"), ("chciałbym", "chciałabym"),
    ("mogłem", "mogłam"), ("mógłbym", "mogłabym"), ("przyszedłem", "przyszłam"),
    ("zauważyłem", "zauważyłam"), ("zrobiłem", "zrobiłam"), ("miałem", "miałam"),
    ("zacząłem", "zaczęłam"), ("trafiłem", "trafiłam"), ("pomyślałem", "pomyślałam"),
    ("martwiłem się", "martwiłam się"), ("zastanawiałem się", "zastanawiałam się"),
    ("liczyłem", "liczyłam"), ("słyszałem", "słyszałam"), ("wolałbym", "wolałabym"),
    ("powiedziałem", "powiedziałam"), ("czułem się", "czułam się"),
    ("jestem pewny", "jestem pewna"), ("nie jestem pewny", "nie jestem pewna"),
    ("jestem zaniepokojony", "jestem zaniepokojona"),
    ("jestem zmęczony", "jestem zmęczona"), ("jestem spokojny", "jestem spokojna"),
    ("jestem zdenerwowany", "jestem zdenerwowana"), ("jestem zaskoczony", "jestem zaskoczona"),
    ("jestem zmartwiony", "jestem zmartwiona"), ("jestem gotowy", "jestem gotowa"),
)


def match_patient_gender(text, sex):
    if sex.casefold() not in {"mężczyzna", "kobieta"}:
        return text
    male = sex.casefold() == "mężczyzna"
    mapping = {(female if male else man): (man if male else female) for man, female in FORMS}
    pattern = r"\b(?:" + "|".join(re.escape(word) for word in sorted(mapping, key=len, reverse=True)) + r")\b"

    def replace(match):
        word = match.group()
        value = mapping[word.casefold()]
        return value[0].upper() + value[1:] if word[0].isupper() else value

    # Zachować cytowane słowa innych osób.
    parts = re.split(r'(„[^”]*”|"[^"]*"|«[^»]*»)', text)
    return "".join(part if i % 2 else re.sub(pattern, replace, part, flags=re.I)
                   for i, part in enumerate(parts))


def similar_reply(text, history):
    def normalize_meaning(value):
        value = normalize_test_name(value)
        for phrase in ("boje sie", "obawiam sie", "martwie sie", "niepokoje sie"):
            value = value.replace(phrase, "lek")
        return value

    current = normalize_meaning(text)
    stop = {"sie", "ze", "to", "na", "i", "a", "ale", "czy", "mi", "jest", "pan", "pani", "tak", "jak", "troche"}
    def words(value):
        return {word[:5] for word in value.split() if len(word) > 2 and word not in stop}
    current_words = words(current)
    if len(current_words) < 4:
        return False
    for turn in [item for item in history[:-1] if item["role"] == "assistant"][-4:]:
        old = normalize_meaning(turn["content"])
        old_words = words(old)
        union = current_words | old_words
        overlap = len(current_words & old_words) / len(union) if union else 0
        if current == old or SequenceMatcher(None, current, old).ratio() >= 0.84 or (len(current_words & old_words) >= 4 and overlap >= 0.72):
            return True
    return False
