# Scenariusze i SQLite

[Wrócić do README](../README.md)

## Źródło danych

Korzystać z `backend/data/scenarios.sqlite3` jako źródła danych działającej aplikacji.
Przechowywać w niej 30 syntetycznych przypadków, dane pacjentów, rozpoznania i wyniki.
Imię oraz inicjał nazwiska zachować jako stałe dane pacjenta w danym scenariuszu.

Zachować pliki `backend/data/seeds/cases/1.yaml`–`30.yaml` jako materiał do odtwarzania bazy,
a rozpoznania źródłowe w `backend/data/seeds/diseases/`.
Nie oczekiwać zmiany działającej aplikacji po samej edycji YAML.

Korzystać z fikcyjnych wywiadów i wybranych syntetycznych danych z
[Synthea](https://synthetichealth.github.io/downloads.html).
Nie traktować wyników ani ocen szkoleniowych jako porady medycznej.

## Organizacja bazy

Przechowywać osobno pacjentów, przypadki, objawy, choroby, aliasy, badania,
wyniki i wskazania. Łączyć je kluczami obcymi i zachować schemat w 3NF.
Strukturę sprawdzić w `backend/data/schema.sql`, a odczyt danych w `repository.py`.
Zachować tabele wskazań jako dane scenariusza, bez automatycznego wyświetlania
oceny „brak przesłanek” przy zlecanym badaniu.

## Zmiana przypadku

1. Wykonać kopię bazy.
2. Zmienić odpowiednie dane przez SQL, zachowując klucze i powiązania.
3. Utrzymać zgodność materiału YAML, jeśli baza ma być później z niego odtworzona.
4. Ponownie uruchomić aplikację, aby wczytać dane.
5. Sprawdzić kartę, rozmowę i wyniki danego przypadku.

Przy uruchomieniu w Dockerze zamontować bazę tylko do odczytu i edytować plik
po stronie hosta. Po zmianie zrestartować aplikację poleceniem
`docker compose restart app`.

## Odtworzenie z YAML

Dla brakującej domyślnej bazy uruchomić:

```powershell
.\.venv\Scripts\python.exe -m backend.data.migrate
```

Oczekiwać błędu, jeśli plik docelowy już istnieje. Nie nadpisywać działającej bazy.
Aby przygotować osobny plik do porównania, wskazać nową ścieżkę:

```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; from backend.data.migrate import migrate; migrate(Path('backend/data/scenarios-new.sqlite3'))"
```

Po sprawdzeniu nowego pliku wybrać go przez `DATABASE_PATH` przy uruchomieniu
bez Dockera. W Compose zmienić również źródło montowania bazy i odpowiadającą
mu ścieżkę kontenerową.
Nie dodawać kopii roboczej `scenarios-new.sqlite3` do commita.
Do repozytorium dołączyć właściwą bazę z fikcyjnymi scenariuszami oraz schemat.
