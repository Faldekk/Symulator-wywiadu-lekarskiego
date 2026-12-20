# Dotrenowanie Bielika w Dockerze

Dotrenować Bielika 4.5B-v3.0-Instruct metodą QLoRA na przykładach rozmów w języku polskim. Wykorzystać 30 przypadków z SQLite i osobne wzorcowe reakcje pacjentów.

## Dane

- `training/dialogues.json` — 86 syntetycznych reakcji, w tym obrazy, przeprosiny, cytaty, emocje i rozmowy wieloturowe.
- `training/corpus.yaml` i `training/supportive.yaml` — materiały z pierwszego pilotażu.
- `training/prepare.py` — połączyć dialogi z otwarciami 30 przypadków z SQLite i zapisać JSONL.
- Zbiór drugiej rundy zawiera 96 przykładów treningowych i 20 walidacyjnych. Oddzielić wybrane dialogi i grupy podobnych otwarć od treningu.
- Ocenić naturalność języka i zgodność z rolą pacjenta na nowych rozmowach. Wynik loss nie mierzy jakości rozmowy.


## Przygotowanie

Wymagać Windows z Docker Desktop/WSL2 i GPU NVIDIA, wystarczającego VRAM oraz miejsca na obraz CUDA, pełny model i jego scaloną kopię. Lokalna RTX 3050 ma 6 GB VRAM. Rozpocząć jednym krokiem, aby sprawdzić, czy model mieści się w pamięci. Przy braku VRAM skrócić kontekst treningowy lub wykorzystać większą kartę.

Uzyskać dostęp do [oficjalnego modelu Bielika](https://huggingface.co/speakleash/Bielik-4.5B-v3.0-Instruct) na własnym koncie Hugging Face. W terminalu w katalogu projektu wykonać:

```powershell
docker compose -f compose.yaml -f compose.training.yaml --profile training build trainer
docker compose -f compose.yaml -f compose.training.yaml run --rm trainer hf auth login
```

Wkleić token z uprawnieniami odczytu w interaktywnym terminalu. Zapisać logowanie w wolumenie `hf-training-cache`. Nie zapisywać tokenu w repozytorium lub poleceniach PowerShell.

## Próba i trening

Przed treningiem zatrzymać chwilowo aplikację i Ollamę, aby zwolnić VRAM.

```powershell
docker compose -f compose.yaml -f compose.training.yaml stop app ollama
docker compose -f compose.yaml -f compose.training.yaml run --rm trainer
docker compose -f compose.yaml -f compose.training.yaml run --rm trainer python -m training.train --steps 48 --name round2 --adapter /app/training/artifacts/pilot/adapter --learning-rate 0.00005
```

Pierwsze polecenie wykonuje jeden krok optymalizatora z czterema małymi partiami. Drugie wykonuje około jednej epoki na zbiorze treningowym. Zapisać adapter, tokenizer i metryki w `training/artifacts/smoke` i `training/artifacts/round2`. Nazwać kolejne eksperymenty inaczej, aby zachować poprzednie wyniki.

## Utworzenie modelu w Ollamie

Utworzyć bazowy model z ChatML zgodnym z dokumentacją SpeakLeash. Jeżeli jeszcze nie istnieje, pobrać bazowy GGUF i załadować przygotowany Modelfile.

```powershell
docker compose -f compose.yaml -f compose.training.yaml up -d ollama
Get-Content -Raw training/Modelfile.base | docker compose exec -T ollama sh -c 'cat > /tmp/Modelfile.patient-base; ollama create bielik-patient-base -f /tmp/Modelfile.patient-base'
docker compose -f compose.yaml -f compose.training.yaml run --rm trainer python -m training.merge --name round2
docker compose -f compose.yaml -f compose.training.yaml run --rm converter --convert --outtype f16 --outfile /models/round2/bielik-patient-f16.gguf /models/round2/merged
docker compose -f compose.yaml -f compose.training.yaml run --rm converter --quantize /models/round2/bielik-patient-f16.gguf /models/round2/bielik-patient-q4_k_m.gguf Q4_K_M
docker compose -f compose.yaml -f compose.training.yaml exec ollama ollama create bielik-patient-round2 -f /training/round2/Modelfile.gguf
```

Scalić adapter z wagami bazowymi w małych plikach safetensors. Przekonwertować scalone wagi na GGUF przez osobny kontener llama.cpp, skwantyzować Q4_K_M i zaimportować do Ollamy. W użytej wersji Ollamy bezpośrednia dyrektywa ADAPTER nie jest obsługiwana.

## Porównanie i uruchomienie

```powershell
docker compose -f compose.yaml -f compose.training.yaml run --rm trainer python -m training.compare --url http://ollama:11434 --limit 16
$env:TRAINED_PATIENT_MODEL = 'bielik-patient-round2:latest'
docker compose -f compose.yaml -f compose.training.yaml up -d --build app
```

Porównać odpowiedzi obu modeli w pliku `training/artifacts/compare-*.jsonl`, szczególnie reakcję na słowa lekarza, różnorodność pierwszych zdań, naturalną polszczyznę, pamięć emocji i zgodność z rolą pacjenta. Pozostawić planowanie badań i rozpoznawanie intencji na poprawionym modelu bazowym `bielik-patient-base`.

Aby wrócić do poprawionego modelu bazowego, ustawić `TRAINED_PATIENT_MODEL=bielik-patient-base:latest` w lokalnym `.env` (lub w bieżącym terminalu) i ponownie uruchomić Compose z plikiem `compose.training.yaml`. Standardowy `compose.yaml` nadal pozwala używać oryginalnego modelu.

Wszystkie wagi, dane wygenerowane, adaptery i raporty w `training/artifacts/` pozostają poza Gitem. Zależności treningowe pozostają w oddzielnym obrazie.

Źródła: [Bielik](https://huggingface.co/speakleash/Bielik-4.5B-v3.0-Instruct), [szablon GGUF](https://huggingface.co/speakleash/Bielik-4.5B-v3.0-Instruct-GGUF), [QLoRA](https://huggingface.co/docs/peft/developer_guides/quantization), [import Ollama](https://docs.ollama.com/import).
