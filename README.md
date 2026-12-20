# Symulator wywiadu lekarskiego

Przećwiczyć rozmowę z wirtualnym pacjentem: zebrać wywiad, zlecić badania,
wpisać rozpoznanie i porównać je z kartą przypadku.

## Możliwości

- Wybrać lub wylosować jeden z 30 syntetycznych przypadków.
- Wybrać lekarza lub lekarkę i dopasować formy zwrotu pacjenta do osoby prowadzącej.
- Rozmawiać tekstowo albo nagrać pytanie i odsłuchać odpowiedź pacjenta.
- Sprawdzić dane pacjenta, historię leczenia i ustalenia z wywiadu.
- Zlecić badania i odczytać syntetyczne wyniki wraz z zakresem norm.
- Podać rozpoznanie w osobnym polu, korzystając z trzech prób.
- Wybrać trudność rozmowy i obserwować zmianę zaufania pacjenta.
- Korzystać z widoku komputerowego lub mobilnego oraz jasnego albo ciemnego motywu.

## Szybki start na Windowsie

1. Zainstalować Python 3.12 i Ollamę.
2. Pobrać model:

   ```powershell
   ollama pull hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M
   ```

3. W folderze projektu uruchomić `.\scripts\windows\Przygotuj.cmd`, a następnie `.\scripts\windows\Uruchom czat.cmd`.
4. Otworzyć [aplikację lokalną](http://127.0.0.1:8000/).

Aby włączyć głos, pobrać dodatkowo modele Whisper i Piper według
[instrukcji uruchomienia](docs/uruchomienie.md).
Aby korzystać z kontenerów, przejść do [instrukcji Dockera](docs/docker.md).

## Uruchomienie na macOS

Skorzystać z [instrukcji dla Maca](docs/macos.md). Uruchomić aplikację w Dockerze,
a Bielika w Ollamie na macOS. Wykorzystać skrypty w `scripts/macos/`.

## Dokumentacja

| Instrukcja | Zakres |
|---|---|
| [Uruchomienie i konfiguracja](docs/uruchomienie.md) | Przygotować środowisko, modele głosowe i ustawienia serwera. |
| [macOS](docs/macos.md) | Przygotować i uruchomić aplikację na Macu. |
| [Docker](docs/docker.md) | Zbudować obraz, uruchomić kontenery i sprawdzić logi. |
| [Scenariusze i SQLite](docs/scenariusze.md) | Edytować przypadki, zachować 3NF i odtworzyć bazę. |
| [Dotrenowanie Bielika](docs/trening.md) | Przygotować dane, dotrenować adapter i porównać odpowiedzi. |
| [Jakość rozmów i benchmark](docs/jakosc-rozmow.md) | Uruchomić polskie rozmowy, sprawdzić kontekst, emocje, płeć i zgodność z kartą. |
| [Testy kodu i rozmów](docs/testy.md) | Uruchomić testy, skalibrować sędziego AI i odczytać raport. |

## Stos i pliki projektu

Korzystać z Pythona i FastAPI na backendzie oraz HTML, CSS i JavaScriptu na froncie.
Generować wypowiedzi lokalnie przez Bielika w Ollamie, rozpoznawać mowę przez
faster-whisper i odczytywać odpowiedzi przez Piper. Przechowywać scenariusze w SQLite.

```text
backend/
  ai/             # Rozmowa pacjenta
  conversation/   # Dobór faktów, nazwy badań i rozpoznawanie mowy
  data/           # SQLite, schemat i migracja
    seeds/cases/  # Źródłowe przypadki YAML
    seeds/diseases/ # Źródłowe rozpoznania YAML
  main/           # API, konfiguracja i uruchamianie
  tts/            # Głos pacjenta
frontend/
  index.html      # Strona aplikacji
  css/            # Style
  js/             # Czat, głos i ustawienia
scripts/windows/  # Przygotowanie i uruchamianie na Windowsie
scripts/macos/    # Przygotowanie i uruchamianie na Macu
tests/            # Szybkie testy kodu
evals/            # Zestawy rozmów i narzędzie oceniające
training/         # Przykłady i osobny kontener QLoRA
docs/             # Szczegółowe instrukcje
```

Korzystać z fikcyjnych wywiadów oraz wybranych syntetycznych danych z
[Synthea](https://synthetichealth.github.io/downloads.html).
Traktować projekt jako ćwiczenie, a wyniki ocen jako pomoc w treningu.
Do repozytorium dodawać kod i syntetyczną bazę. Pomijać `.env`, modele, logi
oraz raporty zgodnie z `.gitignore`.

## Sprawdzanie odpowiedzi

Uruchomić testy kodu i pełny polski benchmark w katalogu projektu.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -q
.\.venv\Scripts\python.exe -B -m evals.run --suite evals/polish.yaml --limit 0 --doctor-gender female --no-timing
```

Powtórzyć z `--doctor-gender male`, aby sprawdzić obie formy zwrotu.
Zestaw obejmuje 65 rozmów i do 165 odpowiedzi przy jednym wariancie.
Sprawdzić raport w `reports/chat-eval`. Odczytać `needs_review` jako konieczność oceny treści.
Przy błędzie API uwzględnić niepełną rozmowę w wynikach.
Porównać odpowiedzi z kartą, zwrócić uwagę na dopisane daty, leki, objawy i powtórzenia.

## Korzystanie z modelu po treningu

Przygotować model według [instrukcji treningu](docs/trening.md).
Ustawić `TRAINED_PATIENT_MODEL` w lokalnym pliku `.env` na nazwę modelu dostępnego w Ollamie.
Uruchomić oba pliki Compose.

```powershell
docker compose -f compose.yaml -f compose.training.yaml up -d --build app
```

Otworzyć [wersję Docker](http://localhost:8080/).
Używać tego samego modelu do planowania i wypowiedzi przy obecnej konfiguracji jednej instancji na GPU.
Zachować wagi i adaptery w `training/artifacts`, poza repozytorium.

Uwzględnić ograniczenia Bielika. Kontrola liczb, płci i powtórzeń wykrywa część błędów.
Ocenić także sens wypowiedzi. Nie uznawać przejścia testów kodu za potwierdzenie poprawności wszystkich rozmów.

Przeczytać [wyniki pełnego benchmarku](docs/benchmark-wyniki.md), aby poznać sprawdzone przypadki i pozostałe błędy.

Sprawdzić [uproszczenie generowania i audyt kart](docs/uproszczenie-generacji.md). Generować samą wypowiedź pacjenta, a uproszczoną ocenę obliczać w aplikacji. Rozróżniać brak danych o lekach od potwierdzonego niestosowania leków.

Sprawdzić [wdrożenie na serwerze](docs/deployment.md). Użyć compose.deploy.yaml, automatycznie przygotować model i opcjonalnie dołączyć GPU oraz modele głosowe.

Przeczytać [wyniki poprawek rozmowy i wdrożenia](docs/poprawki-wdrozenia.md). Zachować świadomość ograniczeń modelu i odpowiedzi awaryjnych przy przeprosinach.

Sprawdzić [wyniki Docker Scout](docs/docker-scout.md). Odczytać pozostałe zgłoszenia bez dostępnych poprawek i ponawiać skan po aktualizacjach.

## Wydanie prototypowe

Pobrać paczkę z [GitHub Releases](https://github.com/Faldekk/Symulator-wywiadu-lekarskiego/releases). Uruchomić według [START_PROTOTYP.md](START_PROTOTYP.md). Wymagać Dockera i pobrania modelu. Uwzględnić ograniczenia wydania alpha.
