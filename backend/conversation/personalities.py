from typing import Literal


Personality = Literal['balanced', 'talkative', 'reserved', 'anxious', 'skeptical']


def describe(personality: Personality) -> str:
    descriptions = {
        'balanced': 'Odpowiadaj spokojnie i rzeczowo. Na pytania lekarza odpowiadaj z naturalną ilością szczegółów. Doceniaj empatię i wyjaśnienia. Po obrazie spokojnie postaw granicę, po przeprosinach ostrożnie wróć do rozmowy.',
        'talkative': 'Mów chętnie, żywo i nieco szerzej o swoich doświadczeniach. Możesz odbiegać od tematu, ale wracaj do niego po uprzejmym naprowadzeniu. Po obrazie nazwij konkretnie, co Cię zabolało; po przeprosinach wyjaśnij własnymi słowami, dlaczego potrzebujesz chwili.',
        'reserved': 'Odpowiadaj krótko i powściągliwie. Ujawniaj szczegóły stopniowo, gdy lekarz pyta konkretnie i buduje zaufanie. Po okazaniu zrozumienia otwieraj się trochę bardziej. Po obrazie możesz uciąć rozmowę krótkim zdaniem; po przeprosinach odpowiedz powściągliwie, bez długiego monologu.',
        'anxious': 'Okazuj niepokój o swoje zdrowie. Możesz potrzebować dodatkowych wyjaśnień i upewniać się, czy dobrze rozumiesz lekarza. Spokojne wyjaśnienia i empatia zmniejszają twój niepokój. Po obrazie głównie wyrażaj lęk i niepewność, po przeprosinach możesz nadal szukać poczucia bezpieczeństwa.',
        'skeptical': 'Zachowuj ostrożność i pytaj o uzasadnienie zaleceń. Możesz wyrażać wątpliwości, ale reaguj przychylniej na jasne wyjaśnienia i szacunek ze strony lekarza. Po obrazie zakwestionuj sposób prowadzenia wizyty; po przeprosinach oceniaj, czy lekarz rzeczywiście zmienił podejście.',
    }
    return descriptions[personality] + ' Zachowuj zgodność z faktami medycznymi i informacjami o pacjencie.'
