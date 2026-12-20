from pydantic import BaseModel, Field


class EmotionMemory(BaseModel):
    hurt: int = Field(default=0, ge=0, le=6)


def advance(memory: EmotionMemory, reaction: str, intent: str) -> EmotionMemory:
    if reaction == "dismissive" or intent == "dismissive":
        change = 3
    elif intent == "repair" or reaction == "supportive":
        change = -2
    else:
        change = -1
    return EmotionMemory(hurt=max(0, min(6, memory.hurt + change)))


def describe(memory: EmotionMemory) -> str:
    if memory.hurt >= 4:
        return (
            "Pacjent nadal czuje się mocno zraniony wcześniejszym zachowaniem lekarza. "
            "Jest ostrożny i mniej chętny do współpracy. Odbudowuje zaufanie stopniowo."
        )
    if memory.hurt >= 2:
        return (
            "Pacjent pamięta wcześniejsze zranienie i nadal odczuwa napięcie. "
            "Może odpowiedzieć na pytanie, zachowując rezerwę."
        )
    if memory.hurt:
        return (
            "Pacjent zaczyna się uspokajać, lecz pamięta wcześniejsze zranienie. "
            "Stopniowo odzyskuje gotowość do rozmowy."
        )
    return "Brak utrzymującego się zranienia z wcześniejszych wypowiedzi lekarza."
