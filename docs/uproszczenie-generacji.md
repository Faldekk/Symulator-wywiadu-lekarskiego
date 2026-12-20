# Uproszczenie rozmowy i audyt kart

Generować w Ollamie wyłącznie JSON z polem reply. Wyliczać ocenę komunikacji z intencji planera w aplikacji.
Uwzględnić, że taka ocena jest uproszczona i nie stanowi walidowanej oceny umiejętności lekarza.
Zachować ustalenia w panelu tylko przy dosłownym potwierdzeniu treści z karty. Parafrazy mogą nie zostać zaznaczone.

Sprawdzić [audyt 30 kart](audyt-kart.csv). Rozróżnić zapis istniejący, brak danych i pole wymagające weryfikacji.
Przy braku danych o lekach nie stwierdzać, że pacjent ich nie bierze.
Nie dopisywać nowych leków ani objawów do kart bez opracowania spójnego scenariusza.
Audyt pól początku i częstotliwości oprzeć na etykietach. Zweryfikować ręcznie pola złożone, które mogą zawierać te dane pod inną nazwą.

Ograniczyć pamięć błędów przez pomijanie wcześniejszych odpowiedzi z wykrytymi niepotwierdzonymi szczegółami.
Nie zmieniać historii przechowywanej przez frontend. Uwzględnić, że kontrola nie wykrywa wszystkich nowych twierdzeń.

W małej próbie porównać model bazowy i round2 na trzech identycznych pytaniach, przy tym samym ziarnie i parametrach.
W dwóch zwykłych pytaniach model round2 lepiej zachować rolę pacjenta, ale oba modele pomylić role po przeprosinach.
Nie wyciągać ogólnego wniosku o przewadze modelu z sześciu odpowiedzi.
Zachować próbkę lokalnie w reports/model-comparison-small.jsonl.

Ponowić cztery znane błędy z oryginalnym kontekstem.
Otrzymać odpowiedzi dla przypadków 8, 17 i 20, a dla przypadku 10 ponownie otrzymać błąd.
Ustalić z logu przyczynę przypadku 10 jako repetition.
Oddzielić odpowiedź HTTP 200 od poprawności treści. Nadal wykryć nietrafione szczegóły i odpowiedź w trzeciej osobie.
Zachować raport w reports/retry-failures.json.

Uruchomić 71 testów kodu. Wynik poprawny.

Sprawdzić [nowsze poprawki i stan wdrożenia](poprawki-wdrozenia.md). Powyższe wyniki opisywać jako wcześniejszą próbę.
