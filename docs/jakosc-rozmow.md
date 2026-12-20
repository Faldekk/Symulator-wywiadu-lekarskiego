# Sprawdzanie jakości rozmów

Uruchomić w katalogu projektu.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -q
.\.venv\Scripts\python.exe -B -m evals.run --suite evals/polish.yaml --limit 0 --doctor-gender female --no-timing
```

Powtórzyć benchmark z `--doctor-gender male`. Użyć `--cases 1,2,9 --limit 6` do krótszej próby.

Sprawdzić 65 rozmów i 165 wypowiedzi w polskim zestawie przy jednym wariancie. Uwzględnić kontekst, leki, zachowanie roli i przeprosiny. Zachować pamięć emocji między turami. Raporty zapisywać w `reports/chat-eval`, poza Gitem. Flaga `--no-timing` wyłącza pomiar czasu.

Oceniać każdy raport pod kątem zgodności z kartą, kontekstu, płci, emocji i powtórzeń. Status `needs_review` oznacza brak oceny semantycznej. Nie traktować go jako zaliczenia. Opcjonalny sędzia AI wymaga kalibracji przez istniejący mechanizm `--judge-model`.

Przed zmianą SQLite zachować kopię w `reports`. Utrzymywać zgodność plików seed i bazy. Dane pacjentów pozostają syntetyczne. Dodano kontekst rozmowy do 30 kart i notatki kliniczne do przypadków 1, 2, 4, 5, 6, 7, 8, 13, 29. Notatki rozpoznań pozostają poza promptem pacjenta.

Wykorzystać źródła do weryfikacji spójności przypadku. Nie przypisywać pacjentowi każdego typowego objawu choroby. Brak zapisanego faktu nie oznacza zaprzeczenia.

Źródła

- [NICE — bóle głowy](https://www.nice.org.uk/guidance/cg150/chapter/Recommendations)
- [NHS — cukrzyca typu 2](https://www.nhs.uk/conditions/type-2-diabetes/symptoms/)
- [NHS — niedokrwistość z niedoboru żelaza](https://www.nhs.uk/conditions/iron-deficiency-anaemia/)
- [NHS — astma](https://www.nhs.uk/conditions/asthma/)
- [NHS — zakrzepica](https://www.nhs.uk/conditions/deep-vein-thrombosis-dvt/)

## Próba lokalna

W pierwszej próbie sześciu rozmów otrzymać 14 odpowiedzi i dwa błędy z 16 wywołań. Jeden błąd wynikać z restartu podczas benchmarku. Przy ręcznym przeglądzie wykryć dopisane daty, zaprzeczenie przyjmowania leków bez danych, powtórzenia prośby o skierowanie i nowe objawy po przeprosinach. Nie traktować tego wyniku jako potwierdzenia jakości modelu. Po próbie usunąć przykład konkretnej daty z promptu, aby ograniczyć kopiowanie go do innych kart.

Zobaczyć [wyniki pełnego benchmarku](benchmark-wyniki.md). Ponowić błędy poleceniem `python -m evals.retry sciezka-do-raportu.json`. Nie dodawać lokalnych raportów i wag do repozytorium.
