from backend.conversation.exams import normalize_test_name


def select_facts(case, question):
    text = normalize_test_name(question)
    rules = case.get("conversation", {})
    cues = rules.get("question_cues", {})
    selected = {
        key: value for key, value in case["symptoms"].items()
        if any(cue in text for cue in cues.get(key, []))
    }
    broad = any(phrase in text for phrase in (
        "prosze opowiedziec", "co pana sprowadza", "co pania sprowadza",
        "jakie objawy", "co panu dolega", "co pani dolega", "co sie dzieje",
    ))
    if broad:
        return dict(case["symptoms"])
    return selected
