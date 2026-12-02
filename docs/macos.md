# Uruchomienie na macOS

[Wrócić do README](../README.md)

## Przygotowanie

1. Zainstalować aktualny [Docker Desktop dla Maca](https://docs.docker.com/desktop/setup/install/mac-install/)
   odpowiedni dla Apple Silicon albo Intela i uruchomić go.
2. Sprawdzić wymagania [Ollamy dla macOS](https://docs.ollama.com/macos), następnie zainstalować i otworzyć [Ollamę](https://ollama.com/download/mac).
3. Pobrać projekt z GitHuba przez Download ZIP i rozpakować albo sklonować repozytorium.
4. Otworzyć Terminal i przejść do folderu projektu, np.:

   ```bash
   cd ~/Downloads/Symulator-wywiadu-lekarskiego-main
   ```

Dopasować ścieżkę do miejsca pobrania. Po instalacji aplikacji otworzyć nowy Terminal,
jeśli polecenie `docker` lub `ollama` nie jest jeszcze dostępne.
Nie instalować osobno Pythona ani Node.js do tego wariantu uruchomienia.

## Pierwsze uruchomienie

```bash
bash scripts/macos/przygotuj.sh
bash scripts/macos/uruchom.sh
```

Przygotować obraz aplikacji, pobrać Whisper i Piper do folderu projektu oraz Bielika
do Ollamy na Macu. Uwzględnić, że pierwsze pobieranie modeli może długo potrwać.
Przy kolejnych uruchomieniach wykonać tylko drugi skrypt.
Otworzyć [http://localhost:8080/](http://localhost:8080/), jeśli przeglądarka nie otworzyła się sama.
Przy pierwszym nagraniu zezwolić przeglądarce na dostęp do mikrofonu.

## Podział pracy

Uruchamiać stronę, API, Whisper i Piper w Dockerze. Bielika uruchamiać w natywnej
Ollamie na Macu, aby umożliwić korzystanie z Metal na obsługiwanym sprzęcie.
Nie zakładać konkretnej szybkości bez sprawdzenia procesora i pamięci komputera.
Łączyć kontener z Maciem przez `host.docker.internal`.

Korzystać łącznie z `compose.yaml` i `compose.macos.yaml`.
W wariancie macOS nie uruchamiać kontenerowej Ollamy; zachować ją dla domyślnego wariantu.
Po zmianie modelu ustawić `PATIENT_MODEL` w `.env` albo przez `export PATIENT_MODEL=...`
i ponownie wykonać przygotowanie oraz uruchomienie.

## Zatrzymanie i logi

```bash
bash scripts/macos/zatrzymaj.sh
docker compose -f compose.yaml -f compose.macos.yaml logs --tail 50 app
```

Zachować pliki modeli i scenariuszy. Zatrzymanie aplikacji nie zamyka Ollamy na Macu.
Po restarcie kontenera rozpocząć nową wizytę, ponieważ próby diagnozy są w pamięci.

## Sprawdzenie połączenia

Sprawdzić lokalną Ollamę:

```bash
curl http://127.0.0.1:11434/api/tags
```

Sprawdzić jej dostępność z kontenera:

```bash
docker compose -f compose.yaml -f compose.macos.yaml exec app python -m backend.main.run --check
```

Jeśli lokalna Ollama działa, ale kontener nie może się połączyć, sprawdzić ustawienia
sieci Dockera i zaporę. Zmianę adresu nasłuchiwania Ollamy wykonać według
[oficjalnego FAQ](https://docs.ollama.com/faq). Nie udostępniać jej portu publicznie.
Sprawdzić osobno czat, mikrofon i odczyt odpowiedzi.

Konfigurację Compose i składnię skryptów sprawdzić niezależnie od sprzętu.
Działanie aplikacji oraz wydajność potwierdzić na docelowym Macu.
