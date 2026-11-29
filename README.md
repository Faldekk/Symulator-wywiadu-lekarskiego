# Symulator wywiadu lekarskiego

## Cel projektu

Przećwiczyć wywiad lekarski w rozmowie z wirtualnym pacjentem. Zebrać objawy, dobrać badania, zaproponować rozpoznanie lub dalszy plan i porównać swoją ocenę z kartą przypadku.

## Co można zrobić

- Wybrać lub wylosować jeden z 30 scenariuszy.
- Zadawać pytania na czacie lub nagrać je mikrofonem. Przed wysłaniem sprawdzić i ewentualnie poprawić rozpoznany tekst.
- Odsłuchać odpowiedzi pacjenta i sprawdzić ustalenia w panelu obok rozmowy.
- Zajrzeć do podstawowych danych pacjenta, a w wybranych przypadkach także do historii wcześniejszych wizyt lub zabiegów.
- Wpisać nazwę badania, odebrać wynik i sprawdzić, czy zebrane informacje dają przesłankę do zlecenia w danym scenariuszu.
- Wybrać trudniejszy tryb i obserwować, jak sposób rozmowy wpływa na zaufanie pacjenta.
- Zakończyć wizytę i zobaczyć rozpoznanie referencyjne wraz z krótkim uzasadnieniem.

## Jak to działa

- Obsługiwać interfejs za pomocą HTML, CSS i JavaScriptu, a zapytania przez Python i FastAPI.
- Generować wypowiedzi pacjenta lokalnie przy użyciu Bielik 4.5B v3.0 Instruct Q4_K_M w Ollamie.
- Rozpoznawać mowę przez faster-whisper i odczytywać odpowiedzi przez Piper.
- Przechowywać karty przypadków w plikach YAML. Korzystać z fikcyjnych wywiadów oraz wybranych syntetycznych wyników i rozpoznań z [Synthea](https://synthetichealth.github.io/downloads.html).
- Traktować projekt jako ćwiczenie. Do oceny używać danych zapisanych w scenariuszu.

## Uruchomienie na Windowsie

1. Zainstalować Python 3.12 i Ollamę. Włączyć Ollamę i pobrać model:

   ```powershell
   ollama pull hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M
   ```

2. W folderze projektu uruchomić dwuklikiem `Uruchom czat.cmd`. Przy pierwszym uruchomieniu skrypt tworzy środowisko `.venv` i instaluje zależności z `requirements.txt`.
3. Zostawić okno konsoli otwarte i przejść w przeglądarce pod adres [http://127.0.0.1:8000/](http://127.0.0.1:8000/).
4. Aby korzystać z mikrofonu i głosu pacjenta, pobrać modele w osobnym PowerShellu otwartym w folderze projektu:

   ```powershell
   .\.venv\Scripts\python.exe -m piper.download_voices --data-dir backend/tts pl_PL-darkman-medium
   .\.venv\Scripts\python.exe -c 'from faster_whisper import WhisperModel; WhisperModel("base", device="cpu", compute_type="int8", download_root="backend/conversation/models")'
   ```

5. Przy pierwszym nagraniu zezwolić przeglądarce na dostęp do mikrofonu.

## Gdzie szukać kodu

- `frontend/` — wygląd aplikacji, czat i obsługa mikrofonu.
- `backend/ai/` — karty przypadków i połączenie z Ollamą.
- `backend/conversation/` — transkrypcja i rejestr badań.
- `backend/tts/` — synteza mowy.
- `backend/main/` — API i uruchamianie aplikacji.


Aby wybrać inny model, ustawić zmienną PATIENT_MODEL przed uruchomieniem serwera.
