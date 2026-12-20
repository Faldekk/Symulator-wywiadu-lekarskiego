# Uruchomienie na serwerze

Zainstalować Docker Engine i Docker Compose. Pobrać repozytorium i wykonać w jego katalogu.

```sh
docker compose -f compose.deploy.yaml up -d --build --wait --wait-timeout 1800
```

Przy pierwszym uruchomieniu poczekać na pobranie modelu przez model-init. Zachować wolumen patient-simulator-models. Korzystać z bazy dołączonej do obrazu. Po zmianie scenariuszy ponownie zbudować obraz.

Na serwerze z NVIDIA i skonfigurowanym NVIDIA Container Toolkit dodać GPU.

```sh
docker compose -f compose.deploy.yaml -f compose.gpu.yaml up -d --build --wait --wait-timeout 1800
```

Wybrać model zmienną DEPLOY_PATIENT_MODEL w pliku .env. Użyć nazwy dostępnej w Ollamie. Dla dotrenowanego modelu najpierw zaimportować GGUF według instrukcji treningu. model-init wykorzysta istniejący model. Nie zakładać, że lokalne wagi są częścią repozytorium.

Dołączyć compose.voice.yaml po przygotowaniu modeli Whisper i Piper według instrukcji uruchomienia. Bez tego pliku korzystać z czatu tekstowego. Nie tworzyć pustych katalogów zamiast plików modeli.

Domyślnie udostępnić aplikację pod 127.0.0.1:8080. Skonfigurować przed nią reverse proxy z HTTPS i kontrolą dostępu, zanim udostępni się ją w internecie. Aplikacja nie zawiera logowania ani limitów użytkowników. Zachować port Ollamy wyłącznie w sieci kontenerów. Dla innego portu ustawić DEPLOY_PORT. BIND_ADDRESS zmienia interfejs nasłuchiwania.

```sh
docker compose -f compose.deploy.yaml ps
docker compose -f compose.deploy.yaml logs --tail 50 app model-init
curl --fail http://127.0.0.1:8080/health/ready
```

Po aktualizacji wykonać ponownie up z --build i tymi samymi plikami Compose. Pozostawić wolumen modeli podczas zatrzymywania. Użyć docker compose -f compose.deploy.yaml down bez opcji -v. Nie uruchamiać jednocześnie dwóch instancji Ollamy na małej karcie GPU.

Uwzględnić, że sesje diagnozy są przechowywane w pamięci i znikają po restarcie. Używać jednego procesu aplikacji. Uruchomienie kontenera nie potwierdza jakości wszystkich rozmów modelu.

Budować Ollamę przez Dockerfile.ollama, aby uwzględnić aktualizacje systemowych pakietów, w tym login, passwd, perl-base i dpkg. Przy przeglądzie bezpieczeństwa przebudować obrazy z --pull --no-cache i ponowić Docker Scout. Aktualizować przypięty digest obrazu bazowego po sprawdzeniu nowego wydania.
