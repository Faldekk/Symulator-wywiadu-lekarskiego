# Testy kodu i rozmów

[Wrócić do README](../README.md)

Polecenia wykonywać w głównym folderze projektu, po przygotowaniu `.venv`.
Oddzielić szybkie testy kodu od rozmów z prawdziwym modelem.

## Szybkie testy

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Sprawdzić API, zaufanie, trzy próby diagnozy, obsługę błędów i narzędzie oceniające.
Nie wymagać uruchomionej Ollamy ani aplikacji; odpowiedzi modeli zastępować w testach.
Uruchamiać ten zestaw również w GitHub Actions.

## Testy zachowania modelu

Włączyć aplikację i wyświetlić dostępne zestawy:

```powershell
.\.venv\Scripts\python.exe -m evals.run --list
```

Sprawdzać wybrane przypadki w sześciu grupach: rolę pacjenta, krótkie dopytania,
naprawę relacji, historię leczenia, pamięć wyników oraz brak danych.
Korzystać z trzech sformułowań pytań zamiast wymagać identycznych odpowiedzi.
Edytować zestawy w `evals/conversations.yaml` bez zmiany kodu testera.

Na początek uruchomić jedną rozmowę z podstawowymi kontrolami:

```powershell
.\.venv\Scripts\python.exe -m evals.run --scenario unknown_information --cases 1 --limit 1
```

Domyślnie łączyć się z wersją Dockerową pod `http://localhost:8080`.
Bez sędziego AI wykrywać pustą odpowiedź, dopisany dialog i kopiowanie poprzedniej
wypowiedzi. Pozostałe odpowiedzi oznaczać jako `needs_review`, nie jako zaliczone.

## Sędzia AI i kalibracja

Użyć innego modelu niż pacjent, aby ograniczyć ocenianie własnych odpowiedzi.
Pobrać wybrany model do Ollamy używanej przez sędziego.
Przykładowo wskazać `qwen3.5:4b` w lokalnej Ollamie na Windowsie:

```powershell
.\.venv\Scripts\python.exe -m evals.run --calibrate-only --judge-model qwen3.5:4b
```

Przed ocenianiem rozmów sprawdzić sędziego na trzech znanych odpowiedziach:
poprawnej, udzielającej zaleceń i napisanej po czesku z odwróceniem pytania.
Po nieudanej kalibracji zapisać raport i zakończyć kodem 2.
Nie traktować samej obecności modelu jako potwierdzenia jakości jego ocen.

Do oceny rozmowy użyć:

```powershell
.\.venv\Scripts\python.exe -m evals.run --scenario unknown_information --cases 1 --limit 1 --judge-model qwen3.5:4b
```

Ocenić rolę pacjenta, zgodność z jego wiedzą, kontekst, emocje i naturalność.
Dla każdej oceny wymagać uzasadnienia i dosłownego cytatu z odpowiedzi.
Traktować wynik AI jako wskazówkę do przeglądu, także po udanej kalibracji.

## Większy zestaw i opcje

Porównać trzy wersje pytań i powtórzyć rozmowy dwukrotnie:

```powershell
.\.venv\Scripts\python.exe -m evals.run --variants 3 --repeats 2 --limit 0 --judge-model qwen3.5:4b
```

Uwzględnić, że pełny zestaw wykonuje wiele zapytań i może długo działać.

| Opcja | Zastosowanie |
|---|---|
| `--scenario unknown_information` | Wybrać jeden zestaw. |
| `--cases 1,2,9` | Filtrować przypadki objęte zestawami. |
| `--variants 3` | Użyć trzech sformułowań pytań. |
| `--repeats 2` | Powtórzyć rozmowy, aby sprawdzić zmienność modelu. |
| `--limit 3` | Ograniczyć liczbę rozmów; domyślnie 3, wartość 0 oznacza wszystkie. |
| `--url http://localhost:8000` | Testować aplikację uruchomioną bez Dockera. |
| `--judge-model NAZWA` | Włączyć ocenę wskazanym modelem. |
| `--judge-url http://localhost:11434` | Wskazać Ollamę sędziego. |
| `--output ŚCIEŻKA` | Wybrać folder raportów. |

## Raporty

Odczytać JSON i Markdown z `reports/chat-eval/`.
Sprawdzić odpowiedzi, cytaty, kopię faktów pacjenta oraz ocenę kalibracji.

| Status | Interpretacja |
|---|---|
| `pass` | Sędzia i kontrole nie wykryły błędu. |
| `fail` | Wykryto naruszenie kryterium lub kontroli automatycznej. |
| `error` | Wystąpił błąd API albo brak prawidłowej oceny. |
| `needs_review` | Brak oceny semantycznej; przejrzeć odpowiedź ręcznie. |

Porównać liczbę naruszeń każdego kryterium oraz średni i 95. percentyl czasu
odpowiedzi. Nie wliczać czasu sędziego do czasu odpowiedzi pacjenta.
Przy błędach API sprawdzić logi aplikacji według [instrukcji Dockera](docker.md).
Nie dodawać raportów ani logów do Git. Zachować w repozytorium definicje zestawów
oraz testy kodu. Nie utożsamiać zaliczonych testów kodu z poprawnością wszystkich
rozmów z prawdziwym modelem.
