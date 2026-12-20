# Wyniki pełnego polskiego benchmarku

Wykonać 65 rozmów obejmujących 30 przypadków, z lekarką jako osobą prowadzącą, bez pomiaru czasu.

| Etap | Wywołania | Odpowiedzi API | Błędy API |
| --- | --- | --- | --- |
| Pełny przebieg | 158 | 139 | 19 |
| Ponowienie błędów po poprawkach | 19 | 15 | 4 |
| Uzupełnienie tur pominiętych po błędach | 7 | 7 | 0 |
| Ostatnia kontrola czterech błędów | 4 | 0 | 4 |

Uwzględnić wszystkie 165 zaplanowanych pozycji w przebiegu głównym i uzupełnieniu.
Nie sumować ponowień jako nowych pozycji benchmarku. Uwzględnić zmiany wersji między etapami.
Nie traktować tych liczb jako wyniku jakości semantycznej lub porównania statystycznego.

Zachować pełne raporty lokalnie w `reports/chat-eval/full-after/`.
Raport główny zapisać jako `20261220-024000-658408.json`, ponowienia jako
`retry-failures.json` i `final-regression.json`, uzupełnienie jako `remaining-turns.json`.

## Wykryte problemy

- Dopisywanie czasu i częstotliwości bez oparcia w karcie.
- Zaprzeczanie przyjmowaniu leków przy braku danych.
- Powtarzanie obawy lub prośby o skierowanie po odpowiedzi na pytanie.
- Ujawnianie fragmentów JSON i przejmowanie roli lekarza.
- Błędy generowania w dopowiedzeniach dla przypadków 8, 10, 17 i 20.

## Wprowadzone poprawki

Sprawdzać liczby, okresy i częstotliwość względem karty oraz informacji lekarza.
Nie używać wcześniejszych wypowiedzi modelu jako źródła nowych faktów.
Przy ponownym niepotwierdzonym szczególe zwrócić krótkie przyznanie niewiedzy.
Przy braku informacji o lekach odesłać do sprawdzenia dokumentacji, bez stwierdzania, że pacjent ich nie bierze.
Zachować powód wizyty w promptach emocjonalnych.
Ograniczyć powtarzanie tych samych próśb i dopuścić krótkie potwierdzenie faktu przy dopytaniu.
Odrzucać techniczne fragmenty wewnątrz wypowiedzi.

Uwzględnić ograniczenia. Reguły nie rozpoznają wszystkich parafraz i wszystkich nowych twierdzeń medycznych.
Przy ręcznym przeglądzie nadal znaleźć odpowiedzi nie na temat i sztuczne sformułowania.
Nie używać statusu `needs_review` jako potwierdzenia poprawnej odpowiedzi.
Ostatnią kontrolę częstotliwości dziennej sprawdzić testami kodu po zakończeniu pełnego przebiegu.
