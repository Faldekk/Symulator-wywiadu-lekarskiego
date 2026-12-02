# Docker lokalnie

[Wrócić do README](../README.md)

Na macOS skorzystać z [osobnej instrukcji](macos.md), aby użyć natywnej Ollamy.

## Przygotowanie

1. Zainstalować i uruchomić Docker Desktop z kontenerami Linux.
2. Sprawdzić instalację w nowym PowerShellu:

   ```powershell
   docker --version
   docker compose version
   docker info
   ```

3. Przygotować środowisko i pobrać modele Whisper oraz Piper według
   [instrukcji uruchomienia](uruchomienie.md). Zachować bazę SQLite dołączoną do projektu.

Korzystać z dwóch kontenerów: `app` do aplikacji i `ollama` do Bielika.
Podłączyć bazę i modele głosowe z folderu projektu tylko do odczytu.
Przechowywać model Bielika w osobnym wolumenie `ollama-data`.

## Budowanie i start

Polecenia wykonywać w folderze z `compose.yaml`:

```powershell
docker compose build
docker compose up -d
docker compose exec ollama ollama pull hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M
```

Przy pierwszym kroku zbudować obraz, przy drugim uruchomić kontenery w tle,
a przy trzecim pobrać model do kontenerowej Ollamy.
Przy zmienionym `PATIENT_MODEL` pobrać dokładnie model wskazany w tej zmiennej.
Nie zakładać, że Ollama w kontenerze widzi modele zainstalowane na Windowsie.

Otworzyć [http://localhost:8080/](http://localhost:8080/).
Przed zakończeniem pobierania modelu oczekiwać braku gotowości rozmowy.

## Stan i logi

```powershell
docker compose ps
docker compose logs --tail 50 app
docker compose logs -f app
```

Sprawdzić gotowość przez [http://localhost:8080/health/ready](http://localhost:8080/health/ready).
Sprawdzić listę modeli poleceniem `docker compose exec ollama ollama list`.
Nagranie i odczyt głosu przetestować osobno w interfejsie.

## Aktualizacja i zatrzymanie

Po zmianie kodu ponownie zbudować obraz i odtworzyć kontener:

```powershell
docker compose up -d --build
```

Aby zatrzymać i usunąć kontenery:

```powershell
docker compose down
```

Pozostawić wolumen z modelem. Nie dodawać `-v`, jeśli model ma być zachowany.
Pliki podłączone z folderu projektu zachować niezależnie od kontenerów.

## Pliki i ograniczenia

| Plik lub zasób | Zastosowanie |
|---|---|
| `Dockerfile` | Zbudować obraz z Pythonem, zależnościami i kodem. |
| `compose.yaml` | Opisać kontenery, ich sieć, porty i podłączone pliki. |
| `.dockerignore` | Pominąć środowisko lokalne, sekrety, modele i raporty przy budowie. |
| `ollama-data` | Zachować pobranego Bielika między restartami kontenera. |

Wewnątrz aplikacji łączyć się z Ollamą przez `http://ollama:11434`.
Nie używać tam `localhost` do wskazania drugiego kontenera.
Port 8080 udostępnić tylko na tym komputerze. Pozostawić lokalną aplikację
na porcie 8000 bez zmian i nie wystawiać portu Ollamy poza sieć kontenerów.

Domyślnie korzystać z CPU. Obsługę GPU skonfigurować osobno po sprawdzeniu sprzętu.
Nie zakładać, że samo użycie Dockera przyspieszy generowanie odpowiedzi.
Po odtworzeniu kontenera rozpocząć nową wizytę, ponieważ sesje diagnozy są w pamięci.

## Aktualizacja wyglądu

Edytować aktywne style w `frontend/css/style.css`, skrypty w `frontend/js/`,
a układ w `frontend/index.html`. Nie korzystać z kopii plików w starych lokalizacjach.
Frontend jest kopiowany do obrazu podczas budowania. Dla domyślnej konfiguracji po zmianach wykonać:

```powershell
docker compose up -d --build app
```

W wariancie macOS ponownie wykonać `bash scripts/macos/uruchom.sh`, aby zachować połączenie z natywną Ollamą.

Otworzyć wersję Dockerową pod `http://localhost:8080/` i odświeżyć stronę.
Jeśli przeglądarka nadal pokazuje stary wygląd, wykonać pełne odświeżenie
`Ctrl+Shift+R` na Windowsie albo `Cmd+Shift+R` na Macu.
Nie pomylić portu 8080 z wersją uruchomioną bez Dockera na porcie 8000.
