# Uruchomienie i konfiguracja

[Wrócić do README](../README.md)

## Przygotowanie Windowsa

1. Zainstalować Python 3.12 i Ollamę.
2. Uruchomić Ollamę i pobrać model:

   ```powershell
   ollama pull hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M
   ```

3. W folderze projektu uruchomić `.\scripts\windows\Przygotuj.cmd`, aby utworzyć `.venv`,
   zainstalować zależności z `requirements.txt` i przygotować `.env`.
4. Uruchomić `.\scripts\windows\Uruchom czat.cmd` i zostawić otwarte okno konsoli.
5. Otworzyć [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

Polecenia poniżej wykonywać w folderze projektu.

## Modele głosowe

Pobrać głos Piper i model Whisper do folderów używanych przez aplikację:

```powershell
.\.venv\Scripts\python.exe -m piper.download_voices --data-dir backend/tts pl_PL-darkman-medium
.\.venv\Scripts\python.exe -c 'from faster_whisper import WhisperModel; WhisperModel("base", device="cpu", compute_type="int8", download_root="backend/conversation/models")'
```

Przy pierwszym nagraniu zezwolić przeglądarce na dostęp do mikrofonu.
Sprawdzić osobno nagrywanie pytania i odczyt odpowiedzi.
Przy dostępie z innego komputera zapewnić HTTPS, aby korzystać z mikrofonu.

## Konfiguracja

Skopiować `.env.example` do `.env`, jeśli plik nie powstał podczas przygotowania.
Edytować tylko ustawienia potrzebne w danym środowisku.

| Zmienna | Domyślna wartość lub znaczenie |
|---|---|
| `APP_HOST` | `127.0.0.1` |
| `APP_PORT` | `8000` |
| `LOG_LEVEL` | `info` |
| `OLLAMA_URL` | `http://127.0.0.1:11434` |
| `PATIENT_MODEL` | Bielik wskazany w `.env.example` |
| `DATABASE_PATH` | `backend/data/scenarios.sqlite3` |
| `WHISPER_DIR` | `backend/conversation/models` |
| `PIPER_MODEL_PATH` | `backend/tts/pl_PL-darkman-medium.onnx` |

Ścieżki względne liczyć od głównego folderu projektu.
Zmienne środowiskowe ustawione poza plikiem `.env` traktować jako nadrzędne.
Po zmianie modelu pobrać go do właściwej Ollamy i ponownie uruchomić aplikację.
Po zmianie zależności ponownie uruchomić `.\scripts\windows\Przygotuj.cmd`.
Nie dodawać `.env` do repozytorium.

## Sprawdzenie gotowości

```powershell
.\.venv\Scripts\python.exe -m backend.main.run --check
```

Sprawdzić proces przez `/health/live`, a bazę, Ollamę i dostępność modelu
przez `/health/ready`. Przy braku gotowości oczekiwać HTTP 503.
Nie traktować tego sprawdzenia jako testu mikrofonu lub syntezy głosu.

## Uruchomienie na serwerze

Przygotować środowisko Python, zainstalować `requirements.txt`, pobrać modele,
udostępnić bazę i ustawić konfigurację. Uruchomić aplikację poleceniem:

```sh
python -m backend.main.run
```

Uruchamiać jeden proces backendu. Przechowywać obecnie stan prób diagnozy
w pamięci procesu, więc po restarcie rozpocząć nową wizytę.
Do automatycznego startu i ponownego uruchomienia wykorzystać menedżer usług.
Przy udostępnianiu poza komputerem skonfigurować adres nasłuchiwania oraz HTTPS
przez reverse proxy. Domyślnie pozostawić dostęp lokalny.
Dla uruchomienia kontenerowego skorzystać z [instrukcji Dockera](docker.md).

## Osoba prowadząca wizytę

Wybrać w nagłówku „Mężczyzna — lekarz” albo „Kobieta — lekarka”.
Zachować wybór w przeglądarce między wizytami. Stosować go do kolejnych odpowiedzi
pacjenta i podpisu nowych wiadomości lekarza, bez przepisywania wcześniejszej rozmowy.
Nie zmieniać ustawienia podczas oczekiwania na odpowiedź.
Nie utożsamiać tego wyboru z płcią pacjenta ani głosem pacjenta.

## Formatowanie frontendu

Zainstalować Node.js z npm, aby korzystać z Prettiera. W folderze projektu wykonać:

```powershell
npm ci
npm run format
npm run format:check
```

Formatować HTML, CSS i JavaScript w `frontend/` oraz konfigurację formatera.
Nie wymagać Node.js do samego uruchomienia aplikacji. Zachować przypiętą wersję
Prettiera i `package-lock.json`; nie dodawać `node_modules/` do repozytorium.
