"""Oczyścić wypowiedź pacjenta z formatowania i didaskaliów."""
import re

STAGE = re.compile(
    r"(?i)\b(?:wzdych\w*|westchn\w*|zawiesze\w*|milcz\w*|pauz\w*|"
    r"kiwa\w*|marszcz\w*|uśmiech\w*|usmiech\w*|spogląd\w*|"
    r"patrz\w*|mówi\w*|dodaj\w*|szep\w*|czerwieni\w*|"
    r"zaczynam powoli|chwila ciszy)\b"
)


def clean_reply(text):
    # Usunąć znaczniki z ukośnikiem i dosłowne sekwencje nowych linii.
    text = re.sub(r"\\([*_\`])", r"\1", text)
    text = re.sub(r"\\[nrt]", " ", text)

    def unwrap(match):
        content = match.group(2).strip()
        if not content or re.fullmatch(r"[.…\s-]+", content) or STAGE.search(content):
            return " "
        return content

    text = re.sub(r"(\*\*|__|\*|_|\`)(.+?)\1", unwrap, text, flags=re.DOTALL)
    text = re.sub(r"[([]([^()\[\]]+)[)\]]",
                  lambda m: " " if STAGE.search(m.group(1)) else m.group(0), text)
    text = re.sub(r"[*_\`]+", "", text)
    text = re.sub(r"\s+[–—-]\s*(?=[–—-]|[,.!?]|$)", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" –—-")
    return text
