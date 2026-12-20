# Poprawki rozmowy i wdrożenia

Sprawdzić 74 testy kodu lokalnie i w kontenerze aplikacji.
Ponowić cztery wcześniejsze błędne wywołania. Otrzymać cztery odpowiedzi API.
W przypadku 10 przy braku daty początku odpowiedzieć „Nie pamiętam dokładnie, kiedy to się zaczęło”.
Nie wymuszać nowej informacji, gdy lekarz ponownie pyta o ten sam fakt.
Odróżniać poprawną odpowiedź HTTP od naturalności i zgodności całej wypowiedzi.

Przy przeprosinach zachować zwykłą historię ról. Usunąć powtarzany przykład z promptu.
Po dwóch odrzuconych generacjach użyć krótkiej odpowiedzi awaryjnej zgodnej z osobowością.
Nie dopisywać w niej faktów medycznych. W logach oznaczyć patient_repair_fallback.
W trzech sprawdzonych osobowościach otrzymać różne odpowiedzi i zmianę urazy z 3 do 1.
Uwzględnić, że część poprawnych reakcji pochodzi z odpowiedzi awaryjnej, a jakość samego Bielika pozostaje ograniczona.

Uruchamiać wdrożenie według [instrukcji](deployment.md).
Budować obraz aplikacji bez pip i perl-base. Perl w dystrybucji jest oznaczony jako pakiet essential,
ale nie jest używany przez tę aplikację. Usunąć go dopiero po utworzeniu użytkownika.
Instalować nowe zależności przez przebudowę obrazu. Nie wykonywać instalacji pakietów w działającym kontenerze.

Zachować przygotowaną bazę w obrazie, model językowy w trwałym wolumenie, a głos podłączać opcjonalnie.
Poczekać na model-init i poprawną gotowość usług. Nie wystawiać Ollamy poza sieć kontenerów.
Przed publicznym udostępnieniem skonfigurować HTTPS i kontrolę dostępu na reverse proxy.
