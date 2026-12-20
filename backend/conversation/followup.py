"""Odczytać krótkie dopowiedzenia z poprzedniego pytania lekarza."""
from backend.conversation.exams import normalize_test_name
from backend.conversation.routing import select_facts


FOLLOWUPS = {
    "a wczesniej", "a przedtem", "a poprzednio", "a od kiedy", "a jak czesto",
    "jak czesto", "a kiedy", "kiedy dokladnie", "a teraz", "a potem",
    "a w nocy", "a wczesniej bylo podobnie", "czy cos jeszcze",
}


def followup_topic(history):
    if not history or normalize_test_name(history[-1]["content"]) not in FOLLOWUPS:
        return None
    # Zachować ostatnie konkretne pytanie także po kilku dopowiedzeniach.
    for turn in reversed(history[:-1]):
        if turn["role"] == "user":
            text = turn["content"]
            if normalize_test_name(text) in FOLLOWUPS:
                continue
            return text if "?" in text else None
    return None


def followup_facts(case, history):
    topic = followup_topic(history)
    return list(select_facts(case, topic)) if topic else []
