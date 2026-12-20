# Docker Scout

Sprawdzić końcowe obrazy Linux amd64 przez Docker Scout 1.28.0.

| Obraz | Krytyczne | Wysokie | Średnie | Niskie | Dostępne poprawki według Scout |
| --- | --- | --- | --- | --- | --- |
| patient-simulator:local | 0 | 0 | 1 | 26 | 0 |
| patient-simulator-ollama:local | 0 | 0 | 30 | 3 | 0 |

Pozostawić widoczne zgłoszenia bez dostępnych poprawek. Nie traktować wyniku jako braku wszystkich podatności.
Zachować pełne raporty lokalnie w reports/scout-app-final.sarif i reports/scout-ollama-final.sarif.

W obrazie aplikacji zmniejszyć liczbę zgłoszeń z 42 do 27.
Usunąć nieużywane w runtime perl-base i pip oraz zaktualizować python-dotenv do 1.2.2.
W obrazie Ollamy zaktualizować oficjalną bazę do przypiętego digestu i zastosować aktualizacje systemowe.
Zaktualizować login i passwd do 1:4.13+dfsg1-4ubuntu3.4, perl-base do 5.38.2-3.2ubuntu0.9,
a dpkg do 1.22.6ubuntu6.7. Zachować oficjalne pliki wykonywalne Ollamy i biblioteki GPU.

Uruchomić ponownie skan po przebudowie.

```sh
docker scout cves patient-simulator:local
docker scout cves patient-simulator-ollama:local
docker scout cves patient-simulator:local --only-severity critical,high --exit-code
docker scout cves patient-simulator-ollama:local --only-severity critical,high --exit-code
```

Odczytać pola fixed_version i severity, a nie sam kod wyjścia.
Nie wykluczać zgłoszeń bez poprawek z pełnego raportu.
Przy aktualizacji obrazu lub bazy podatności ponowić ocenę.
Zweryfikować 74 testy w kontenerze oraz gotowość API i wybrane rozmowy na zaktualizowanej Ollamie.
Zakres obejmuje obrazy uruchomieniowe aplikacji i Ollamy. Osobno ocenić obraz treningowy przed jego użyciem.
