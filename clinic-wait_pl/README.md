# Czas oczekiwania w przychodni

**Każdy pacjent wie, ile będzie czekał, a personel nie musi robić nic ekstra, żeby tak było.**

Polski | [English](../clinic-wait/README.md)

To działający prototyp systemu czasu oczekiwania dla przychodni. Pokazuje pacjentom uczciwą, stale aktualizowaną prognozę, kiedy wejdą do lekarza: na telewizorze w poczekalni, na tablecie przy recepcji i na własnym telefonie. Uczy się z tego, co personel i tak robi w swoim zwykłym oprogramowaniu, więc recepcja i lekarze nie dostają żadnych nowych obowiązków.

Nie trzeba być informatykiem, żeby przeczytać tę stronę. Wyjaśnia ona cel projektu, co widzi każda osoba w przychodni, i pokazuje na zrzutach ekranu codzienne sytuacje. Jeśli chcesz to wypróbować, na dole jest krótka instrukcja.

![Jak elementy współpracują](docs/images/overview.png)

## Spis treści

1. [Problem](#problem)
2. [Pomysł](#pomysł)
3. [Co zyskuje każdy](#co-zyskuje-każdy)
4. [Jak powstaje prognoza](#jak-powstaje-prognoza)
5. [Co widzi każdy](#co-widzi-każdy)
6. [Codzienne sytuacje](#codzienne-sytuacje)
7. [Prywatność](#prywatność)
8. [Zasady w skrócie](#zasady-w-skrócie)
9. [Czym to jest, a czym jeszcze nie](#czym-to-jest-a-czym-jeszcze-nie)
10. [Wypróbuj sam](#wypróbuj-sam)
11. [Historia prac](#historia-prac)

## Problem

Samo czekanie jest męczące. Czekanie bez wiedzy, jak długo, jest gorsze. W typowej przychodni:

- pacjenci wciąż pytają w recepcji "ile jeszcze?", a nikt nie potrafi odpowiedzieć z pewnością;
- gdy lekarz się spóźnia, opóźnienie narasta przez cały dzień, a odczuwają je tylko osoby w poczekalni;
- gdy pojawia się nagły przypadek, wszyscy inni po cichu czekają dłużej i nie wiedzą dlaczego;
- nie każdy pacjent ma smartfon, więc sama aplikacja pominęłaby część osób.

## Pomysł

Pokazywać prawdę, na widoku, przez cały dzień.

- **Telewizor w poczekalni** wyświetla każdego pacjenta według numeru, ze statusem ("Zgodnie z planem", "Opóźnienie 10 minut", "Nagły przypadek") i przewidywanym czasem przyjęcia.
- **Tablet przy recepcji** pokazuje świeżo przybyłemu pacjentowi jego numer, lekarza, czas oczekiwania i kod QR.
- **Kod QR** pozwala sprawdzić kolejkę na własnym telefonie w dowolnej chwili, nawet z kawiarni obok. Bez aplikacji, konta i logowania.
- **Ekran recepcji** daje personelowi całą kolejkę i narzędzia do poprawiania wszystkiego.

Prognozy nie wymagają od personelu dodatkowych kliknięć. System nasłuchuje zdarzeń, które oprogramowanie przychodni i tak wytwarza: pacjent się zgłasza, lekarz otwiera kartę pacjenta, lekarz ją zamyka. Na tej podstawie wylicza, jak długo naprawdę trwają wizyty, i utrzymuje wszystkie prognozy na bieżąco.

## Co zyskuje każdy

| Kto | Co dostaje | Co musi zrobić |
| --- | --- | --- |
| **Pacjent w poczekalni** | Uczciwy czas oczekiwania na telewizorze i tablecie, wyjaśnienie, gdy jest opóźnienie, i kod QR do telefonu | Spojrzeć na ekran. Zeskanować kod QR, jeśli chce wyjść i wrócić |
| **Pacjent bez smartfona** | Te same informacje na telewizorze, według numeru | Zapamiętać swój numer |
| **Recepcja** | Całą kolejkę na jednym ekranie, podgląd na żywo tego, co pacjenci widzą na tablecie, i poprawki jednym kliknięciem (zgłoszenie, przeniesienie na inną godzinę, zmiana priorytetu, usunięcie) | Rejestrować pacjentów bez umówienia. Nic innego nie jest nowe |
| **Lekarze** | Nic nowego na swoich ekranach. Powinno ubyć przerw w stylu "kiedy mnie wywołają?" | Nic. Nadal otwierają i zamykają karty pacjentów jak zawsze |
| **Kierownik przychodni** | Spokojniejszą poczekalnię, uczciwą informację o opóźnieniach i dzienny licznik nieplanowych przyjęć na telewizorze | Nic |
| **IT** | Mały system bez zewnętrznych usług, czytelny kod i testy (zob. [uwagi techniczne](docs/TECHNICAL.md)) | Podłączyć go do prawdziwego oprogramowania przychodni, które prototyp naśladuje |

## Jak powstaje prognoza

Prostymi słowami, w czterech krokach:

1. **System zauważa, co się dzieje.** Zgłoszenie przy recepcji, otwarcie karty pacjenta przez lekarza, jej zamknięcie. To pochodzi ze zwykłego oprogramowania przychodni.
2. **Zapamiętuje, jak długo trwają wizyty.** Dla każdego lekarza i każdego rodzaju wizyty (np. "konsultacja" lub "wizyta kontrolna") trzyma typowy czas, jako medianę dotychczasowych wizyt. Krótkie zajrzenie do karty, poniżej 2 minut, nie jest wizytą.
3. **Wylicza kolej każdego pacjenta.** Prognoza to reszta trwającej wizyty plus typowe czasy pacjentów przed nim. Pacjenta z rezerwacją nigdy nie wywołuje się przed jego godziną, więc wolny czas pochłania drobne opóźnienia.
4. **Pokazuje wynik wszędzie naraz.** Ekrany zmieniają się w ciągu sekundy od zdarzenia w recepcji i i tak odświeżają się co 30 sekund.

Opóźnienie jest ogłaszane tylko wtedy, gdy jest istotne: mniej niż 5 minut nadal liczy się jako "Zgodnie z planem".

## Co widzi każdy

### Telewizor w poczekalni

Telewizor wyświetla wszystkich obecnych oraz wszystkich z rezerwacją na najbliższe 90 minut. Strony listy zmieniają się co 17 sekund. Widać tylko numery, nigdy nazwiska.

![Telewizor w poczekalni, zwykły dzień](docs/images/tv-overview.png)

Obok tytułu: ilu pacjentów przyszło dziś bez umówienia. Na dole po lewej: kiedy ekran ostatnio się zaktualizował. Na dole po prawej: numer strony. Cienki żółty pasek wzdłuż dolnej krawędzi płynnie kurczy się od prawej do lewej, dopóki bieżąca strona jest na ekranie, więc każdy widzi, kiedy pojawi się następna.

### Tablet przy recepcji

Pokazuje tylko pacjenta, który został właśnie zarejestrowany lub zgłoszony. Kod QR zajmuje 70% szerokości, żeby łatwo go było zeskanować telefonem. Gdy nikt nie jest obsługiwany, tablet pokazuje powitanie, żeby jeden pacjent nigdy nie zobaczył danych innego.

| Ekran powitalny | Pacjent z rezerwacją |
| --- | --- |
| ![Ekran powitalny](docs/images/tablet-welcome.png) | ![Pacjent z rezerwacją](docs/images/tablet-planned.png) |

### Telefon pacjenta

Otwierany po zeskanowaniu kodu QR. Pokazuje tylko wizytę tego pacjenta i stale się aktualizuje. Konto nie jest potrzebne.

<img src="docs/images/phone.png" alt="Strona pacjenta w telefonie" width="260">

### Ekran recepcji

Cała kolejka dla każdego lekarza. Obok kolejki podgląd tabletu pacjenta na żywo, w ramce tabletu, żeby personel zawsze wiedział, co widzą pacjenci. W każdym wierszu są przyciski: zgłoś przybycie, rozpocznij wizytę, przenieś na inną godzinę, usuń lub pokaż na tablecie, oraz lista priorytetu.

![Ekran recepcji](docs/images/staff-screen.png)

Przenoszenie pacjenta na inną godzinę działa jak w telefonie: tarcza zegara, najpierw godzina, potem minuty. Można też wpisać godzinę z klawiatury.

<img src="docs/images/time-picker.png" alt="Wybór godziny" width="260">

## Codzienne sytuacje

### 1. Przychodzi pacjent z rezerwacją

Pacjent zgłasza się jak zwykle. Tablet od razu pokazuje jego lekarza, numer, przewidywany czas oczekiwania i kod QR, a na górze zielone "Zgodnie z planem" albo czerwone "Opóźnienie N minut". Pacjent skanuje kod i siada albo wychodzi na zewnątrz i śledzi kolejkę w telefonie.

![Tablet po zgłoszeniu](docs/images/tablet-planned.png)

### 2. Przychodzi pacjent bez umówienia

Recepcja wybiera lekarza i rodzaj wizyty i naciska jeden przycisk. System nadaje pacjentowi kolejny numer i wstawia go w rezerwę czasu lekarza, czyli ostatnie 10 minut każdej godziny, trzymane wolne właśnie na takie sytuacje. Telewizor i tablet aktualizują się od razu, a licznik obok tytułu na telewizorze, "(nieplanowe dzisiaj: N)", rośnie o jeden.

![Tablet dla pacjenta bez umówienia](docs/images/tablet-walkin.png)

### 3. Nagły przypadek

Recepcja zaznacza "nagły przypadek" i wybiera priorytet: niepilny, umiarkowany, pilny albo zagrażający życiu. Pacjent dostaje numer zaczynający się od **E** i pojawia się na telewizorze w czerwonym wierszu.

- Pacjenci **pilni i zagrażający życiu** są oznaczeni **OD RAZU**. Idą na samą górę, przed wszystkich czekających, i zostają na pierwszej stronie telewizora. "OD RAZU" i tekst priorytetu powoli pulsują, żeby nikt tego nie przeoczył. Nigdy nie przerywają wizyty, która już trwa.
- Nagłe przypadki **niepilne i umiarkowane** też są czerwone, ale czekają na swoją kolej według kolejności przybycia.

Wszyscy pozostali od razu widzą, dlaczego ich godzina się przesunęła, bo ich prognoza i adnotacja "Opóźnienie" aktualizują się na telewizorze.

![Telewizor z nagłymi przypadkami](docs/images/tv-emergency.png)

![Tablet dla nagłego przypadku zagrażającego życiu](docs/images/tablet-emergency.png)

### 4. Lekarz się spóźnia

Nikt nie musi niczego ogłaszać. Gdy wizyta trwa dłużej niż zwykle, prognozy wszystkich za nią się przesuwają, a telewizor pokazuje na czerwono "Opóźnienie N minut" obok godziny. Gdy lekarz nadrobi, adnotacje wracają do zielonego "Zgodnie z planem". Opóźnienie liczy się od planowej godziny wizyty albo od przybycia pacjenta, jeśli przyszedł późno, więc ani pacjent nie jest obwiniany za opóźnienie przychodni, ani odwrotnie.

### 5. Pacjent wychodzi na chwilę

Odpowiedzią jest kod QR. Pacjent skanuje go raz i trzyma stronę w telefonie. Pokazuje ona przewidywaną godzinę i ile minut zostało, i informuje, gdy nadchodzi jego kolej. Pacjenci bez telefonu po prostu patrzą na telewizor, czekając na swój numer.

### 6. Pacjent nie przychodzi albo się spóźnia

Pacjent, który jeszcze się nie zgłosił, jest w recepcji oznaczony jako "oczekiwany" i nie opóźnia nikogo innego. Jeśli nie pojawi się w ciągu 90 minut od godziny wizyty, wypada z kolejki. Jeśli przyjdzie późno, trafia do kolejki od chwili przybycia, a recepcja może też przenieść go na nową godzinę.

### 7. Recepcja coś poprawia

Personel może zmienić priorytet dowolnego czekającego pacjenta z listy w kolejce. Podniesienie priorytetu pacjenta z rezerwacją do nagłego przypadku nadaje mu numer E i przesuwa go wyżej; wybranie "Brak" przywraca go na dawne miejsce. Zawieszoną wizytę administrator może zresetować przyciskiem, bez dotykania pozostałych pacjentów. Jeśli połączenie z oprogramowaniem przychodni zawiedzie trzy razy z rzędu, ekran recepcji pokazuje alert, a personel może zgłosić pacjenta albo rozpocząć wizytę ręcznie.

### 8. Wypróbowanie wszystkiego bez prawdziwej przychodni

Prototyp zawiera stronę symulatora, który naśladuje oprogramowanie przychodni: zgłaszanie pacjentów, otwieranie i zamykanie kart, przesuwanie zegara do przodu. Dzięki niemu można wypróbować wszystko z tej strony bez prawdziwego systemu przychodni.

![Symulator](docs/images/simulator.png)

## Prywatność

- Telewizor pokazuje tylko numery. Bez nazwisk, bez diagnoz.
- Tablet nigdy nie pokazuje identyfikatora pacjenta ani nazwiska, a po zresetowaniu przez personel wraca do powitania albo automatycznie pokazuje kolejnego pacjenta.
- Strona w telefonie otwiera się długim, losowym linkiem zapisanym w kodzie QR. Otworzyć ją może tylko osoba, która ma kod, i widać na niej tylko tę jedną wizytę.
- System przechowuje identyfikatory pacjentów i godziny wizyt, bez nazwisk i danych medycznych. Identyfikatory pacjentów i dane wizyt mogą nadal być danymi osobowymi w rozumieniu RODO, więc wdrożenie wymaga porządnej oceny ochrony danych. Prototyp nie ma jeszcze dziennika audytu ani zasad przechowywania danych.

## Zasady w skrócie

| Zasada | Wartość |
| --- | --- |
| Rezerwa czasu lekarza | Ostatnie 10 minut każdej godziny, :50 do :59, nie można rezerwować. Pacjenci bez umówienia czekają właśnie tam |
| Opóźnienie liczy się jako "Zgodnie z planem" | Do 5 minut |
| Pacjenci z rezerwacją na telewizorze | Ci, którzy mają wizytę w ciągu najbliższych 90 minut, oraz wszyscy obecni |
| Pacjent, który nie przychodzi | Usuwany z kolejki 90 minut po godzinie wizyty |
| Początek wizyty | Gdy lekarz miał kartę pacjenta otwartą przez 2 minuty |
| Koniec zapomnianej wizyty | 90 minut po jej rozpoczęciu; nie jest używana do uczenia się czasów wizyt |
| Typowy czas wizyty | Mediana dotychczasowych wizyt lekarza tego rodzaju. Bez historii: 15 minut |
| Odświeżanie ekranów | W ciągu sekundy od zmiany i dodatkowo co 30 sekund |
| Strony telewizora | Zmieniają się co 17 sekund. Żółty pasek na dole pokazuje, ile czasu zostało do końca bieżącej strony |
| Licznik nieplanowych przyjęć | Pacjenci zarejestrowani dziś bez umówienia, w tym nagłe przypadki. Usunięte wpisy nie są liczone |

## Czym to jest, a czym jeszcze nie

To **prototyp**: pokazuje cały pomysł w działaniu, na danych demo zbudowanych wokół aktualnej godziny Twojego komputera. Jest dobrą podstawą do rozmowy z przychodnią i do prawdziwego projektu, ale nie jest gotowym produktem.

- Oprogramowanie przychodni jest naśladowane przez symulator, a połączenie z prawdziwym trzeba dopiero zbudować.
- Dane są w pamięci i znikają po restarcie serwera.
- Brak szyfrowanego połączenia, jedno wspólne hasło personelu, brak dziennika audytu i zasad przechowywania danych.
- Celu dokładności (prognozy w granicach 5 minut) nie da się sprawdzić bez prawdziwych danych o wizytach z prawdziwej przychodni.
- Czytelność telewizora z każdego miejsca i szybkość skanowania kodu QR przez pacjentów trzeba przetestować na miejscu.

## Historia prac

Autor udostępnia osobno zapis tego, jak projekt był dopracowywany: opis problemu, plan delegowania, testy akceptacyjne, notatki projektowe oraz wcześniejsze iteracje prototypu z notatkami o udoskonaleniach. Zob. [Historia prac](../README.md#historia-prac) w głównym README. Nie jest on potrzebny do uruchomienia ani zrozumienia projektu.

## Wypróbuj sam

Potrzebny jest komputer z Pythonem 3.10 lub nowszym. Następnie, w terminalu, w tym folderze:

    pip install -r requirements.txt
    CLINIC_STAFF_PASSWORD=demo python3 server.py

W Windows PowerShell najpierw ustaw hasło poleceniem `$env:CLINIC_STAFF_PASSWORD="demo"`, a potem uruchom `python server.py`.

Otwórz te adresy w przeglądarce (użytkownik `staff`, hasło `demo`, poza telewizorem):

| Adres | Co to jest |
| --- | --- |
| http://127.0.0.1:8000/ | Ekran recepcji dla personelu |
| http://127.0.0.1:8000/tablet | Tablet pacjenta, pokazany w ramce tabletu |
| http://127.0.0.1:8000/tv | Telewizor w poczekalni (bez logowania) |
| http://127.0.0.1:8000/sim | Symulator oprogramowania przychodni |

Dobre pierwsze pięć minut:

1. Ustaw obok siebie telewizor i stronę tabletu. Na ekranie recepcji dodaj pacjenta bez umówienia, a potem nagły przypadek z priorytetem "Zagrażający życiu". Obserwuj reakcję obu ekranów.
2. Na stronie symulatora zgłoś pacjenta. Tablet go pokaże. Kliknij kilka razy "Przesuń o 5 min" i obserwuj, jak przesuwają się prognozy.
3. Na ekranie recepcji kliknij "Przenieś" przy pacjencie, żeby wypróbować tarczę zegara.

Aby użyć wersji angielskiej, użyj folderu `clinic-wait`, albo uruchom tę wersję poleceniem `python3 server.py --lang en`.

Szczegóły techniczne (komponenty, zasady, uruchamianie testów, tłumaczenie tekstów) są w [docs/TECHNICAL.md](docs/TECHNICAL.md).
