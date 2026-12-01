# Symulator wywiadu lekarskiego

## Cel projektu

Przećwiczyć wywiad lekarski w rozmowie z wirtualnym pacjentem. Zebrać objawy, dobrać badania, zaproponować rozpoznanie lub dalszy plan i porównać swoją ocenę z kartą przypadku.

## Co można zrobić

- Wybrać lub wylosować jeden z 30 scenariuszy.
- Zadawać pytania na czacie lub nagrać je mikrofonem. Przed wysłaniem sprawdzić i ewentualnie poprawić rozpoznany tekst.
- Odsłuchać odpowiedzi pacjenta i sprawdzić ustalenia w panelu obok rozmowy.
- Zajrzeć do podstawowych danych pacjenta, a w wybranych przypadkach także do historii wcześniejszych wizyt lub zabiegów.
- Wpisać nazwę badania i odebrać syntetyczny wynik wraz z zakresem norm.
- Wybrać trudniejszy tryb i obserwować, jak sposób rozmowy wpływa na zaufanie pacjenta.
- Zakończyć wizytę i zobaczyć rozpoznanie referencyjne wraz z krótkim uzasadnieniem.

## Jak to działa

- Obsługiwać interfejs za pomocą HTML, CSS i JavaScriptu, a zapytania przez Python i FastAPI.
- Generować wypowiedzi pacjenta lokalnie przy użyciu Bielik 4.5B v3.0 Instruct Q4_K_M w Ollamie.
- Rozpoznawać mowę przez faster-whisper i odczytywać odpowiedzi przez Piper.
- Przechowywać scenariusze w SQLite w bazie backend/data/scenarios.sqlite3. Korzystać z fikcyjnych wywiadów oraz wybranych syntetycznych wyników i rozpoznań z [Synthea](https://synthetichealth.github.io/downloads.html).
- Traktować projekt jako ćwiczenie. Do oceny używać danych zapisanych w scenariuszu.

## Uruchomienie na Windowsie

1. Zainstalować Python 3.12 i Ollamę. Włączyć Ollamę i pobrać model:

   ```powershell
   ollama pull hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M
   ```

2. W folderze projektu uruchomić `Przygotuj.cmd`, aby utworzyć środowisko i zainstalować przypięte wersje zależności. Następnie uruchomić `Uruchom czat.cmd`.
3. Zostawić okno konsoli otwarte i przejść w przeglądarce pod adres [http://127.0.0.1:8000/](http://127.0.0.1:8000/).
4. Aby korzystać z mikrofonu i głosu pacjenta, pobrać modele w osobnym PowerShellu otwartym w folderze projektu:

   ```powershell
   .\.venv\Scripts\python.exe -m piper.download_voices --data-dir backend/tts pl_PL-darkman-medium
   .\.venv\Scripts\python.exe -c 'from faster_whisper import WhisperModel; WhisperModel("base", device="cpu", compute_type="int8", download_root="backend/conversation/models")'
   ```

5. Przy pierwszym nagraniu zezwolić przeglądarce na dostęp do mikrofonu.

## Gdzie szukać kodu

- `frontend/` — wygląd aplikacji, czat i obsługa mikrofonu.
- `backend/ai/` — połączenie z modelem i źródłowe karty do migracji.
- `backend/data/` — baza SQLite, schemat tabel i migracja.
- `backend/conversation/` — transkrypcja i rejestr badań.
- `backend/tts/` — synteza mowy.
- `backend/main/` — API i uruchamianie aplikacji.


Aby wybrać inny model, ustawić zmienną PATIENT_MODEL przed uruchomieniem serwera.


## Dane scenariuszy

Korzystać z bazy `backend/data/scenarios.sqlite3` jako źródła danych aplikacji.
Edytować dane przez SQL i ponownie uruchomić serwer, aby wczytać zmiany.
Zachować pliki YAML jako materiał źródłowy migracji.

Przy odtwarzaniu bazy z plików źródłowych uruchomić `python -m backend.data.migrate`.
Wykonać wcześniej kopię istniejącej bazy. Migracja tworzy nową bazę i zgłasza błąd,
jeśli docelowy plik już istnieje.

Przechowywać osobno pacjentów, scenariusze, objawy, choroby, aliasy, badania,
wyniki i wskazania. Łączyć je kluczami obcymi. Utrzymywać schemat w 3NF.
Bazę z fikcyjnymi scenariuszami dołączyć do repozytorium.


## Uruchomienie na serwerze

Zainstalować zależności podczas przygotowania wdrożenia. Uruchamiać aplikację jednym poleceniem:

```sh
python -m backend.main.run
```

Skopiować `.env.example` do `.env` i ustawić port, adres Ollamy oraz ścieżki modeli.
Ścieżki względne liczyć od folderu projektu. W systemie wdrożeniowym ustawić te same
zmienne środowiskowe, aby nadpisać wartości z pliku.
Przy aktualizacji zależności ponownie uruchomić `Przygotuj.cmd`.

Sprawdzić gotowość poleceniem `python -m backend.main.run --check`.
Odczytać `/health/live`, aby sprawdzić proces, a `/health/ready`, aby sprawdzić
bazę, Ollamę i dostępność wybranego modelu. Przy braku gotowości oczekiwać HTTP 503.
Modele głosowe przygotować poleceniami opisanymi wyżej.

Uruchamiać jeden proces serwera. Stan trzech prób diagnozy przechowywać obecnie
w pamięci procesu, więc restart rozpoczyna nowe sesje.
Do uruchamiania jako usługa wykorzystać powyższe polecenie w menedżerze usług.
Przy dostępie z innego komputera ustawić `APP_HOST=0.0.0.0` i zapewnić HTTPS
przez reverse proxy, aby przeglądarka mogła udostępnić mikrofon.
Domyślnie korzystać z adresu lokalnego `127.0.0.1`.

W interfejsie wpisywać pytania w czacie. Końcowe rozpoznanie wprowadzić w osobnym
polu „Diagnoza lekarza” w panelu po prawej stronie.


## Docker lokalnie

Zainstalować i uruchomić Docker Desktop z kontenerami Linux.
Przed startem przygotować modele Whisper i Piper poleceniami z sekcji uruchomienia
na Windowsie. W obecnym projekcie są już pobrane. Udostępnić je kontenerowi
przez montowania tylko do odczytu. Tak samo udostępnić bazę scenariuszy.

Uruchomić w folderze projektu:

```powershell
docker compose up -d --build
docker compose exec ollama ollama pull hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M
```

Przy zmienionym PATIENT_MODEL pobrać dokładnie model wskazany w tej zmiennej.
Otworzyć http://localhost:8080/. Podczas pierwszego pobierania modelu oczekiwać
braku gotowości rozmowy. Sprawdzić stan poleceniem `docker compose ps`,
a gotowość aplikacji przez http://localhost:8080/health/ready.
Modele głosowe sprawdzić osobno przez nagranie i odczyt odpowiedzi.

- Dockerfile — zbudować obraz Pythona z zależnościami i kodem.
- compose.yaml — uruchomić aplikację i Ollamę, połączyć je po nazwie usługi.
- .dockerignore — pominąć lokalne środowisko, sekrety i duże modele przy budowie.
- ollama-data — zachować pobrany model między restartami kontenera.

Ollama w kontenerze ma osobny magazyn od Ollamy zainstalowanej na Windowsie.
Pobrać do niego Bielika tylko raz. Domyślna konfiguracja korzysta z CPU;
obsługę GPU skonfigurować osobno po sprawdzeniu sprzętu.
Port 8080 udostępnić tylko na tym komputerze. Pozostawić obecną aplikację na
porcie 8000 bez zmian. Portu Ollamy nie wystawiać poza sieć kontenerów.

Podejrzeć logi: `docker compose logs -f app`.
Zatrzymać kontenery: `docker compose down`.
Nie dodawać `-v` do polecenia zatrzymania, aby nie usuwać wolumenu z Bielikiem.
Po zmianie kodu ponownie wykonać `docker compose up -d --build`.

## Sprawdzanie jakości rozmów

Oddzielić szybkie testy kodu od rozmów z prawdziwym modelem.
Uruchomić istniejące testy przez `python -m unittest discover -s tests -v`.
Nie wymagać wtedy Ollamy ani działającej aplikacji.

Do oceny rozmów włączyć aplikację i wyświetlić zestawy:

```powershell
.\.venv\Scripts\python.exe -m evals.run --list
```

Rozpocząć od jednej rozmowy na wersji Dockerowej. Ocenić ją innym lokalnym
modelem, np. już pobranym Qwenem (Ollama na Windowsie, port 11434):

```powershell
.\.venv\Scripts\python.exe -m evals.run --scenario unknown_information --cases 1 --limit 1 --judge-model qwen3.5:4b
```

Sprawdzać rolę pacjenta, zgodność z jego wiedzą, kontekst, emocje i naturalność.
Dla każdej oceny wymagać od sędziego uzasadnienia i dosłownego cytatu z odpowiedzi.
Traktować ocenę AI jako wskazówkę do przejrzenia rozmowy, a nie nieomylną ocenę.
Użyć innego modelu niż pacjent, aby ograniczyć ocenianie własnych odpowiedzi.
Przed rozmowami automatycznie skalibrować sędziego na trzech znanych odpowiedziach:
poprawnej, udzielającej zaleceń i napisanej po czesku z odwróceniem pytania.
Po nieudanej kalibracji zapisać raport i zakończyć kodem 2 zamiast oceniać rozmowy.
Przejrzeć błędy kalibracji w JSON i wybrać lepszy model lub ocenę ręczną.

Porównać trzy wersje pytań i powtórzyć każdą rozmowę dwukrotnie:

```powershell
.\.venv\Scripts\python.exe -m evals.run --variants 3 --repeats 2 --limit 0 --judge-model qwen3.5:4b
```

Uwzględnić, że pełny zestaw wykonuje wiele zapytań i może długo działać.
Domyślnie ograniczyć uruchomienie do trzech rozmów; limit 0 oznacza wszystkie.
Filtrować przypadki przez `--cases 1,2,9`, zestaw przez `--scenario`,
a adres aplikacji przez `--url http://localhost:8000` lub port 8080 dla Dockera.
Podawać adres sędziego przez `--judge-url`, jeśli Ollama działa gdzie indziej.

Bez `--judge-model` wykonywać tylko podstawowe kontrole: pustą odpowiedź,
dopisany dialog i kopiowanie poprzedniej wypowiedzi. Oznaczyć takie wyniki
jako `needs_review`, bez deklarowania poprawności semantycznej.

Zapisać raporty JSON i Markdown w `reports/chat-eval/`. Odczytać statusy:
`pass` — sędzia i kontrole nie wykryły błędu, `fail` — wykryte naruszenie,
`error` — błąd API lub brak prawidłowej oceny, `needs_review` — brak oceny AI.
Porównać liczbę naruszeń każdego kryterium oraz średni i 95. percentyl czasu
odpowiedzi. Nie wliczać czasu sędziego do czasu odpowiedzi pacjenta.
Przejrzeć pełne odpowiedzi i cytaty w raporcie. Nie dodawać raportów do Git.

Edytować zestawy i warianty w `evals/conversations.yaml` bez zmiany kodu testera.
Przechowywać te definicje w repozytorium. Zachować syntetyczną bazę SQLite,
Dockerfile i compose.yaml w Git; ignorować sekrety, modele, raporty i logi.

Sprawdzić samą kalibrację bez wywoływania aplikacji:

```powershell
.\.venv\Scripts\python.exe -m evals.run --calibrate-only --judge-model qwen3.5:4b
```
