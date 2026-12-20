# Prototyp v0.1.0-alpha.1

Przećwiczyć wywiad z wirtualnym pacjentem na 30 syntetycznych przypadkach.
Korzystać z czatu, karty pacjenta, badań i pola rozpoznania.
Traktować wydanie jako prototyp edukacyjny. Uwzględnić błędy językowe, powtórzenia i możliwe nieprawdziwe wypowiedzi modelu.

## Uruchomienie paczki

1. Rozpakować ZIP do osobnego katalogu.
2. Zainstalować i uruchomić Docker z obsługą kontenerów Linux i Docker Compose.
3. Otworzyć terminal w rozpakowanym katalogu.
4. Uruchomić:

```sh
docker compose -f compose.deploy.yaml up -d --build --wait --wait-timeout 1800
```

5. Poczekać na zbudowanie obrazów i pobranie publicznego modelu Bielika. Wymagać internetu, miejsca na dysku i pamięci do uruchomienia modelu.
6. Otworzyć http://localhost:8080/.

Na systemie z NVIDIA i NVIDIA Container Toolkit dodać GPU:

```sh
docker compose -f compose.deploy.yaml -f compose.gpu.yaml up -d --build --wait --wait-timeout 1800
```

## Głos i model po treningu

Pobrać modele Whisper i Piper według docs/uruchomienie.md. Następnie dołączyć compose.voice.yaml.
Dla Maca rozważyć natywną Ollamę według docs/macos.md.
Wagi dotrenowanego modelu nie wchodzą w skład paczki. Skorzystać z publicznego modelu domyślnego albo zaimportować własny GGUF według docs/trening.md.

## Sprawdzenie i zatrzymanie

```sh
docker compose -f compose.deploy.yaml ps
docker compose -f compose.deploy.yaml logs --tail 50 app model-init
docker compose -f compose.deploy.yaml down
```

Przy GPU i głosie używać tych samych dodatkowych plików Compose przy kolejnych poleceniach.
Zachować wolumen modeli. Nie używać down -v, jeśli model ma pozostać na dysku.

## Ograniczenia

Uruchamiać lokalnie. Przed wystawieniem w internecie przygotować HTTPS i kontrolę dostępu na reverse proxy.
Nie oczekiwać programu EXE ani gotowego obrazu kontenera w paczce. Zbudować obrazy z dołączonego kodu.
Przeczytać docs/deployment.md, docs/docker-scout.md i docs/poprawki-wdrozenia.md.
