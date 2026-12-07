# Czas oczekiwania w przychodni: uwagi techniczne

Przegląd, zrzuty ekranu i scenariusze są w [README](../README.md). Polecenia poniżej uruchamiaj w folderze projektu, poziom wyżej niż ten plik.

Python 3.10+ i `reportlab` (kody QR). Cała reszta to biblioteka standardowa.

    pip install -r requirements.txt
    CLINIC_STAFF_PASSWORD=demo python3 server.py          # domyślnie po polsku; --lang en dla angielskiego
    python3 -m unittest

Otwórz http://127.0.0.1:8000 (użytkownik `staff`). Strony:

| Strona | Dla kogo | Logowanie |
| --- | --- | --- |
| `/` | Recepcja, ekran personelu: zarządzanie kolejką i podgląd tabletu pacjenta na żywo | personel |
| `/tablet` | Tablet pacjenta pokazany na komputerze, w ramce tabletu (do demonstracji i zrzutów ekranu) | personel |
| `/desk` | Sam ekran pacjenta, na pełnym ekranie: otwórz go na prawdziwym tablecie przy recepcji | personel (jednorazowe logowanie na tablecie) |
| `/tv` | Telewizor w poczekalni | brak |
| `/p/<token>` | Telefon pacjenta (kod QR) | brak, kluczem jest token |
| `/sim` | Symulator istniejącego systemu przychodni | personel |

Aby zeskanować kod telefonem w tej samej sieci (tylko dane demo, to zwykły HTTP):

    python3 server.py --host 0.0.0.0 --base-url http://<IP-w-sieci-lokalnej>:8000

## Czas i dane demo

- Zegar to zegar komputera. Kolejka demo powstaje przy uruchomieniu serwera, wokół bieżącej godziny:
  grafik zaczął się 30 minut wcześniej, więc część pacjentów jest już po wizycie, dwóch jest w gabinecie,
  jeden przyszedł wcześniej, a reszta dopiero będzie.
- Demo jest otwarte o każdej porze. Dla prawdziwych godzin otwarcia użyj `--open-hours 8-18`
  (od poniedziałku do piątku).
- Dane są w pamięci i znikają po restarcie.

## Demo

1. Otwórz `/tv` i `/tablet` w dwóch oknach. Na `/` zarejestruj pacjenta bez umówienia albo nagły przypadek
   (zaznacz "nagły przypadek", potem wybierz priorytet): telewizor i tablet zmieniają się w ciągu sekundy.
   Priorytety "Pilny" i "Zagrażający życiu" pokazują OD RAZU i trafiają na górę.
2. Na `/sim` zgłoś pacjenta w recepcji, otwórz kartę i poczekaj 2 minuty (albo kliknij "Przesuń o 2 min"):
   wizyta się rozpocznie. Przyciski przesuwają zegar demo do przodu; czas dalej płynie.
3. "Zepsuj następne zdarzenie", a potem zgłoś kogoś. Ekran personelu pokaże alert; napraw to tam.

## Numery

- Numer pacjenta to kolejny numer porządkowy dnia (001, 002, ...), nadawany przez system.
  Personel niczego nie wpisuje: pacjent bez umówienia wymaga tylko lekarza i rodzaju wizyty.
- Numer nagłego przypadku ma przed sobą literę E (E012). Telewizor, tablet i telefon pokazują go zamiast
  zwykłego numeru. Jeśli personel podniesie priorytet czekającego pacjenta, dostaje on numer E<numer>;
  usunięcie priorytetu zdejmuje literę E.
- Pacjenci bez umówienia dostają też wewnętrzny identyfikator (kolejny P###), żeby pasowali do reszty
  systemu. Widzi go tylko personel.

## Recepcja

- **Ekran personelu (`/`)**: formularz pacjenta bez umówienia (priorytet jest szary, dopóki nie zaznaczysz
  "nagły przypadek"), kolejka z listą priorytetu w każdym wierszu (aktywną, gdy pacjent się zgłosi) oraz
  podgląd tabletu pacjenta na żywo, w ramce tabletu, żeby personel widział dokładnie to, co pacjenci,
  z przyciskiem wracającym do ekranu powitalnego.
  Podniesienie priorytetu pacjenta z rezerwacją robi z niego nagły przypadek; "Brak" przywraca go na miejsce.
- **Przenieś** otwiera okno wyboru godziny na dziś: wpisz GG:MM albo użyj tarczy zegara (najpierw godzina, potem minuty).
- **Tablet pacjenta (`/desk`)**: poziomy, 4:3 (skaluje się do każdego ekranu; w pionie elementy układają się jeden pod drugim).
  Kod QR leży na białym panelu o szerokości 70% ekranu (na tablecie 4:3 sam kod ma 70% szerokości;
  na szerszym ekranie ogranicza go wysokość). Reszta to lekarz, numer pacjenta, przewidywany czas oczekiwania
  na żółto oraz na górze "Czas przyjęcia: Zgodnie z planem" (zielony ptaszek) albo "Opóźnienie N minut"
  (czerwona ikona alarmu). Nigdy nie pokazuje identyfikatora pacjenta. Kolejna rejestracja zastępuje
  widok automatycznie; personel może też wybrać "Pokaż pacjentowi" w wierszu albo wrócić do ekranu powitalnego.

## Ekran w poczekalni

- Kolumny: Numer pacjenta, Status, Przewidywany czas przyjęcia, Priorytet.
- Status to NAGŁY PRZYPADEK, W GABINECIE, Zgodnie z planem (zielony ptaszek) albo Opóźnienie N minut
  (czerwona ikona alarmu). Przewidywany czas to godzina albo OD RAZU dla priorytetów "Pilny" i "Zagrażający życiu".
- Obok tytułu, "(nieplanowe dzisiaj: N)": pacjenci zarejestrowani dziś bez umówienia, w tym nagłe przypadki.
  Pacjent z rezerwacją, któremu podniesiono priorytet, nie jest liczony, usunięty wpis też nie, a przeniesienie
  pacjenta bez umówienia na inną godzinę nie odlicza go (`unplanned_on` w tabeli wizyt; `unplanned_today`
  w danych tablicy). Licznik zaczyna od zera każdego dnia.
- Stopka: kiedy ekran ostatnio się zaktualizował (po lewej) i numer strony (po prawej). Żółty pasek wzdłuż dolnej
  krawędzi kurczy się od prawej do lewej przez czas strony (`PAGE_SECONDS`, 17 s) i startuje od nowa przy każdej
  zmianie strony; przy jednej stronie jest ukryty.
- Zmienia się natychmiast po każdej zmianie w recepcji (połączenie na żywo), a dodatkowo co 30 sekund.
  Strony zmieniają się co 17 sekund. Zmienione wiersze, zmiana strony i "Ostatnia aktualizacja"
  znikają i pojawiają się razem (po 1,25 s w każdą stronę); żółty zegar nigdy nie przygasa.
- Pokazuje wszystkich obecnych i wszystkich zaplanowanych pacjentów na następne 90 minut.
- Kolejność: pacjenci OD RAZU na górze (najpierw zagrażający życiu, potem pilni), reszta według przewidywanej
  godziny. Nagłe przypadki niepilne i umiarkowane to czerwone wiersze, ale stoją w kolejności czasu.
  Lista jest cięta na strony, więc wiersze OD RAZU są tylko na pierwszej stronie. Nowy pacjent OD RAZU
  natychmiast przełącza telewizor na pierwszą stronę.
- OD RAZU i priorytet w wierszach OD RAZU powoli pulsują od bieli do żółci i z powrotem
  (2,5 s w każdą stronę, dwa razy wolniej niż zanikanie).
- "Opóźnienie N minut" = przewidywana godzina minus planowa godzina (albo godzina przybycia, jeśli późniejsza).
  Poniżej 5 minut to "Zgodnie z planem" (`DELAY_TOLERANCE`). Pacjenci bez umówienia nie mają planu, więc bez etykiety.

## Język

Wszystkie teksty są w `clinicwait/messages.py`, po jednym bloku na język. Strony używają `{{klucz}}`, skrypty
`T.klucz` i `plural("klucz", n)` (serwowane przez `/i18n.js`). `--lang pl` (domyślnie w tej paczce) albo `--lang en`.
Test sprawdza, że oba języki mają te same klucze i że każdy używany klucz istnieje.
Czas zanikania jest w jednym miejscu: `--fade` w `static/app.css`.

Kody wewnętrzne (stany, rodzaje wizyt, priorytety) zostają angielskie we wszystkich językach; tłumaczony jest
tylko wyświetlany tekst. Priorytety: Niepilny (`low`), Umiarkowany (`medium`), Pilny (`high`),
Zagrażający życiu (`critical`). Lekarze w danych demo to "lek. A" i "lek. B".

## Układ (nazwy zgodne ze specyfikacją)

| Komponent specyfikacji | Plik |
| --- | --- |
| Clinic System (atrapa, zmyślone API) | `clinicwait/clinic_system.py` |
| Event Collector | `clinicwait/collector.py` |
| Queue Service | `clinicwait/queue_service.py` |
| Estimator | `clinicwait/estimator.py` |
| Queue DB | `clinicwait/db.py` |
| Tablet, TV, Patient Page | `static/`, `server.py`; teksty w `clinicwait/messages.py` |

## Decyzje podjęte tam, gdzie specyfikacja milczy

- Spóźniony pacjent, który się nie zgłosił, nie opóźnia innych; usuwany jest 90 min po planowej godzinie.
- Minuty :50 do :59 to bufor. Rezerwacje w nim są odrzucane; pacjenci bez umówienia trafiają właśnie tam.
- Tylko nagłe przypadki "Pilny" i "Zagrażający życiu" idą przed wszystkimi czekającymi (najpilniejsze pierwsze);
  nigdy nie przerywają trwającej wizyty. Niepilne i umiarkowane ustawiają się według czasu przybycia.
- Wizyta kończy się przy zamknięciu karty, jeśli było, a w przeciwnym razie przy starcie następnej wizyty.
- Wizyty zamknięte automatycznie i zresetowane nie wchodzą do mediany. Brak historii: 15 min.
- Dodano `checkInManually` i `startVisitManually`, żeby personel mógł naprawić nieudane zdarzenia.
- Lekarze i pacjenci to dane zastępcze.

## Nie gotowe na produkcję

- Brak HTTPS, jedno wspólne hasło personelu (administrator też), brak dziennika audytu i zasad przechowywania danych.
- RODO: nie są zapisywane imiona i nazwiska, ale identyfikatory pacjentów i dane wizyt nadal są danymi osobowymi.
- Test akceptacyjny 6 (błąd najwyżej 5 min) nie jest sprawdzony: wymaga prawdziwych danych o wizytach.
- Czytelność telewizora z każdego miejsca i test kodu QR w 30 sekund trzeba sprawdzić na miejscu.
