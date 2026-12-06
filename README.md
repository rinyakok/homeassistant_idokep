<div align="center">

<img src="https://raw.githubusercontent.com/rinyakok/homeassistant_idokep/main/custom_components/idokep/idokep.png" alt="Időkép" width="120">

# Időkép Weather for Home Assistant

**Weather, forecasts and weather alerts from [idokep.hu](https://www.idokep.hu) for places in Hungary**


<img width="1286" height="527" alt="Képernyőkép 2026-11-21 220200" src="https://github.com/user-attachments/assets/efe55f26-d4ad-4e1f-aa2b-9030066e48eb" />

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5?logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz)
[![Release](https://img.shields.io/github/v/release/rinyakok/homeassistant_idokep?logo=github)](https://github.com/rinyakok/homeassistant_idokep/releases)
[![CI](https://github.com/rinyakok/homeassistant_idokep/actions/workflows/ci.yml/badge.svg)](https://github.com/rinyakok/homeassistant_idokep/actions/workflows/ci.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io)
[![License: MIT](https://img.shields.io/github/license/rinyakok/homeassistant_idokep)](LICENSE)

🇭🇺 **[Részletes magyar leírás lent ↓](#magyar)** &nbsp;·&nbsp; 🇬🇧 [English documentation ↓](#english)

</div>

---

<a id="magyar"></a>

## 🇭🇺 Magyar dokumentáció

Időjárási adatok, előrejelzés és időjárási riasztások az [idokep.hu](https://www.idokep.hu)-ról, magyarországi településekre, Home Assistanthez.

<details open>
<summary><b>📑 Tartalom</b></summary>

- ✨ [Mit tud?](#mit-tud)
- 📦 [Telepítés](#telepites)
- ⚙️ [Beállítás](#beallitas)
- 🧩 [Entitások](#entitasok)
- ⚠️ [Riasztások](#riasztasok)
- 📈 [Előrejelzés lekérése](#elorejelzes)
- ☁️ [Időjárási állapotok](#allapotok)
- 🖼️ [Radar Lovelace-kártya és vezérlőpult példák](#vezerlopult)
- 🤖 [Automatizálás példák](#automatizalas)
- 🔄 [Átállás a HA-Idokep integrációról](#atallas)
- 🚧 [Korlátok](#korlatok)
- ❓ [Gyakori kérdések](#gyik)
- 🐞 [Hibabejelentés](#hibabejelentes)

</details>

<a id="mit-tud"></a>

### ✨ Mit tud?

| Funkció | Mit kapsz |
|---|---|
| 🌦️ **Weather entitás** | Aktuális időjárás, legfeljebb 21 napos napi és 36 órás óránkénti előrejelzés |
| 🌡️ **Településszenzorok** | Hőmérséklet, állapot, magyar állapotleírás, rövid előrejelzés, napkelte/napnyugta és figyelmeztető előrejelzés |
| 🌧️ **Radarintenzitás** | Helyszínhez becsült aktuális radarintenzitás, valamint 30 és 60 perces radar-előrejelzés |
| 📍 **Időjárás-állomások** | Időkép-felhasználóhoz tartozó állomás nyolc mérési szenzorral |
| 🌧️ **Radar Lovelace-kártya** | Animált radarkép, előrejelzési képkockák, nagyítás, mozgatás és opcionális helyjelölő |
| ⚠️ **Riasztások** | Riasztástípusonként szenzor, súlyossággal és részletes attribútumokkal |
| 🔌 **Kapcsolat** | Jelzi, ha az idokep.hu nem érhető el |
| 📍 **Több helyszín** | Tetszőleges számú település, mindegyik külön eszközként |
| 🗣️ **Két nyelv** | Magyar és angol felület |

<a id="telepites"></a>

### 📦 Telepítés

#### HACS-szal vagy Home Assistant Marketplacen (ajánlott)

Az integráció benne van a **HACS alapértelmezett listájában**, egyéni tárolót (custom repository) nem kell felvenni.

1. Nyisd meg a **HACS**-t vagy a Home Assistant **Marketplace**-et, és keress rá: **Időkép**.
2. Nyisd meg az **Időkép Weather Component**-et, és válaszd a **Letöltés/Telepítés** gombot.
3. Indítsd újra a Home Assistantet.

> [!IMPORTANT]
> Legalább **Home Assistant 2024.1** szükséges. A HACS nem választ automatikusan HA-verzió alapján, ezért kézzel válaszd ki a megfelelő kiadást:
>
> | Home Assistant | HACS release tag |
> | --- | --- |
> | 2024 | `v3.0.0-ha2024` |
> | 2026 | `v3.0.0` |
>
> Előzetes kiadáshoz a tag végére `-rc`, vagy `-dev` írható, opcionális sorszámmal (például `v3.0.0-ha2024-rc.1`); a GitHub Release-nél jelöld be a **Set as a pre-release** opciót, HACS-ban pedig engedélyezd a béta verziókat.

#### Kézzel

Másold a `custom_components/idokep` mappát a Home Assistant `<config>/custom_components` mappájába, majd indítsd újra a Home Assistantet.

<a id="beallitas"></a>

### ⚙️ Beállítás

1. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása**, majd válaszd az **Időkép**-et.
2. Válaszd az **Időjárási helyszín** lehetőséget, majd add meg a település nevét úgy, ahogy az idokep.hu-n szerepel. Például **Pécs** (`https://www.idokep.hu/idojaras/Pécs`).
3. További településekhez ismételd meg.
4. **Időkép-állomás hozzáadásához** add hozzá újra az integrációt, válaszd az **Időjárás-állomás** lehetőséget, majd írd be az állomást birtokló Időkép-felhasználó azonosítóját. Válaszd ki a felhasználóhoz talált állomást. További állomások külön bejegyzésként adhatók hozzá.

> [!TIP]
> Az ékezet elhagyható: az `erd` is Érdet jelenti. Az integráció az idokep.hu írásmódját menti el.

> [!WARNING]
> Ha az idokep.hu nem ismeri a nevet, **Budapestet mutatja helyette**. Ilyenkor a beállítás hibát jelez („Ezt a települést az idokep.hu nem ismeri, helyette ezt mutatja: Budapest”), így nem kapsz véletlenül budapesti adatokat.

- 🔧 **Beállítások (fogaskerék):** a napi előrejelzés lehet 15 napos (alapértelmezett) vagy 21 napos.
- ✏️ **Helyszín módosítása:** az integráció bejegyzésénél válaszd az **Újrakonfigurálás** pontot. Az entitásazonosítók nem változnak, így a vezérlőpultok és az automatizálások tovább működnek.
- 🌧️ A radaradatokat az integráció a településbejegyzés mellett automatikusan lekéri; nincs külön radar-bejegyzés vagy radar-kép entitás. A Lovelace-kártyához lásd a [Radar Lovelace-kártya](#radar-kartya) útmutatót.

<a id="entitasok"></a>

### 🧩 Entitások

Egy „Érd” nevű helyszínnél, angol nyelvű Home Assistantben:

| Entitás | Leírás |
|---|---|
| 🖼️ `image.idokep_radar_latest_radar_image` | A legfrissebb Időkép-radarkép, minden helyszínnel közös |
| 🎞️ `camera.idokep_radar_radar_image_stream` | Az előző órában letöltött radarképeket ciklikusan megjelenítő kamera; újraindítás után fokozatosan telik fel a képtörténet |
| 🌦️ `weather.idokep_erd` | Aktuális időjárás, napi és óránkénti előrejelzés |
| 🌡️ `sensor.idokep_erd_temperature` | Aktuális hőmérséklet (°C) |
| ☁️ `sensor.idokep_erd_condition` | Aktuális állapot Home Assistant formában (pl. `rainy`, `partlycloudy`) |
| 🇭🇺 `sensor.idokep_erd_condition_hungarian` | Aktuális állapot úgy, ahogy az idokep.hu írja (pl. „Erősen felhős”) |
| 📝 `sensor.idokep_erd_short_forecast` | Rövid előrejelzés az API `today.title` mezőjéből |
| 🌧️ `sensor.idokep_erd_radar_intensity` | Becsült aktuális radarintenzitás: nincs csapadék, gyenge, közepes vagy erős |
| 🌧️ `sensor.idokep_erd_radar_intensity_in_30_minutes` / `_in_60_minutes` | Becsült radarintenzitás 30, illetve 60 perc múlva |
| 🌅 `sensor.idokep_erd_sunrise` / 🌇 `_sunset` | Mai napkelte és napnyugta |
| 📅 `sensor.idokep_erd_warning_forecast` | A mai figyelmeztetés (pl. „Szeles nap”); az összes nap a `days` attribútumban |
| ⚠️ `sensor.idokep_erd_thunderstorm_alert` stb. | Típusonkénti riasztásszenzor, állapota `none`, `yellow`, `orange` vagy `red` |
| ⚠️ `sensor.idokep_erd_other_alerts` | Ismeretlen riasztástípusok legmagasabb szintje és részletei |
| ⛈️ `binary_sensor.idokep_erd_storm_in_the_next_hour` | Bekapcsol, ha az aktuális vagy a következő órára zivatart jeleznek |
| 🔌 `binary_sensor.idokep_erd_connection` | Kikapcsol, ha az Időkép adatai nem frissülnek (diagnosztikai) |

Az időjárás-állomás külön eszköz, amely nyolc szenzort tartalmaz: hőmérséklet (°C), légnyomás (hPa), szélirány (°), szélerő és széllökés (m/s), páratartalom (%), csapadékintenzitás (mm/h) és 24 órás csapadék (mm). A mérési idő és az állomás adatai attribútumként érhetők el. Nem minden állomás szolgáltat minden mérési értéket.

> [!NOTE]
> Az entitásazonosítók a Home Assistant nyelvét követik az entitás létrehozásakor. Magyar nyelvnél például `sensor.idokep_erd_napkelte` lesz. A pontos azonosítót az entitás beállításainál látod.

A **weather entitás** további attribútumai: `short_forecast` (az API `today.title` mezője), `precipitation` és `precipitation_probability` (a következő órára jelzett mennyiség mm-ben és csapadékesély %-ban). A radarintenzitás-szenzorok képpontszínből becsült kategóriát adnak, nem hitelesített mm/h értéket; a 30 és 60 perces szenzor ismeretlen, ha nincs hozzá megfelelő előrejelzési képkocka. A radarintenzitás-szenzorok csak akkor jönnek létre, ha a település koordinátái elérhetők; régebbi bejegyzés újrakonfigurálásával tölthetők le.

<a id="riasztasok"></a>

### ⚠️ Riasztások

Az idokep.hu kétféle figyelmeztetést mutat:

#### 🟡 🟠 🔴 Típusonkénti riasztásszenzorok

Minden ismert riasztástípus külön szenzort kap (zivatar, szél, eső, ónos eső, hófúvás, hó, köd, fagy és meleg). Az állapot a legsúlyosabb szint: `none`, `yellow`, `orange` vagy `red`. Az attribútumok: `type`, `description`, `level`, `now_level`, `today_level` és `periods`. Az `other_alerts` szenzor az ismeretlen, aktív típusokat foglalja össze; az `alerts` attribútum részletezi őket.

#### 📅 Figyelmeztető előrejelzés

A napi előrejelzésben, szín nélkül, például „Sok eső”, „Szeles nap” vagy „Hidegfront erős széllel”. Ezt a `warning_forecast` szenzor mutatja: az állapota a mai figyelmeztetés (ha nincs, ismeretlen), a `days` attribútumban pedig az összes nap szerepel (`date`, `description`, `icon_url`).

<a id="elorejelzes"></a>

### 📈 Előrejelzés lekérése

A Home Assistant az előrejelzést nem attribútumként tárolja, hanem a `weather.get_forecasts` művelettel lehet lekérni:

```yaml
action: weather.get_forecasts
target:
  entity_id: weather.idokep_erd
data:
  type: daily   # vagy: hourly
response_variable: elorejelzes
```

| Előrejelzés | Mezők |
|---|---|
| 📅 Napi | `datetime`, `condition`, `temperature` (max), `templow` (min) |
| 🕐 Óránkénti | `datetime`, `condition`, `temperature`, `wind_speed` (km/h), `wind_bearing` (fok), `precipitation` (mm), `precipitation_probability` (%) |

<a id="allapotok"></a>

### ☁️ Időjárási állapotok

Az idokep.hu magyar leírásait az integráció Home Assistant állapotokra fordítja:

| | Home Assistant | idokep.hu |
|:---:|---|---|
| ☀️ | `sunny` (éjjel 🌙 `clear-night`) | napos, derült |
| ⛅ | `partlycloudy` | gyengén felhős, közepesen felhős |
| ☁️ | `cloudy` | erősen felhős, borult |
| 🌧️ | `rainy` | gyenge eső, eső, zápor, szitálás, eső viharos széllel |
| 🌊 | `pouring` | erős eső |
| ⛈️ | `lightning-rainy` | zivatar |
| 🌩️ | `lightning` | villámlás, száraz zivatar |
| 🧊 | `hail` | jégeső |
| 🌫️ | `fog` | köd, ködös, ködszitálás, pára, párás |
| ❄️ | `snowy` | havazás, intenzív havazás, hószállingózás, hózápor, hófúvás, hófúvás havazással |
| 🌨️ | `snowy-rainy` | havas eső, fagyott eső, ónos eső |
| 💨 | `windy` | szeles |
| ⚠️ | `exceptional` | porvihar |

> [!TIP]
> Ha egy leírás még nincs a listában, az állapot ismeretlen lesz, és a naplóban egyszer megjelenik egy figyelmeztetés („Unknown idokep.hu weather condition …”). Kérlek, jelezd [hibajegyben](https://github.com/rinyakok/homeassistant_idokep/issues), és felvesszük.

<a id="vezerlopult"></a>

### 🖼️ Vezérlőpult példák

<a id="radar-kartya"></a>

#### 🌧️ Az Időkép radar Lovelace-kártya felvétele

1. Először adj hozzá legalább egy Időkép-települést az integrációhoz; a radaradatok ehhez a bejegyzéshez kapcsolódnak.
2. Nyisd meg: **Beállítások → Irányítópultok → Erőforrások → Erőforrás hozzáadása**.
3. URL: `/idokep/idokep-radar-card.js`; típus: **JavaScript-modul**. Mentsd el, majd frissítsd a böngészőt.
4. Az irányítópulton válaszd a **Kártya hozzáadása → Manuális** lehetőséget, és add meg:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
view: default
```

Az `entity` opcionális; a megadott időjárás-entitás koordinátái alapján jelenik meg a helyjelölő. A `view` lehet `default` (színes alaptérkép) vagy `idokep` (Időkép-stílusú térkép). A kártya automatikusan elindítja a mérések animációját, a gombokkal szüneteltethető, és átválthatsz az előrejelzés képkockáira. Az egérgörgővel a kurzor alatti pontra nagyíthatsz; a `+`/`−` gombok a térkép közepére nagyítanak. Nagyítás után húzással mozgatható a térkép.

Az index ötpercenként frissül. A kártya Időkép-, HungaroMet- és EUMETNET OPERA-radaradatokat, valamint OpenStreetMap-alaptérképet használ; a kártya feltünteti a forrásokat és a licenceket.

<details>
<summary><b>🌦️ Időjárás kártya</b> – napi előrejelzéssel</summary>

```yaml
type: weather-forecast
entity: weather.idokep_erd
forecast_type: daily
show_forecast: true
```

</details>

<details>
<summary><b>📋 Részletek kártya</b> – előrejelzés, figyelmeztetés, napkelte</summary>

```yaml
type: entities
title: Időkép Érd
entities:
  - entity: sensor.idokep_erd_short_forecast
    name: Előrejelzés
  - entity: sensor.idokep_erd_condition_hungarian
    name: Most
  - entity: sensor.idokep_erd_warning_forecast
    name: Figyelmeztetés
  - entity: sensor.idokep_erd_sunrise
    format: time
  - entity: sensor.idokep_erd_sunset
    format: time
```

</details>

<details>
<summary><b>⚠️ Riasztások</b> – típusonkénti állapotok</summary>

```yaml
type: entities
title: Időkép-riasztások
entities:
  - sensor.idokep_erd_thunderstorm_alert
  - sensor.idokep_erd_wind_alert
  - sensor.idokep_erd_rain_alert
  - sensor.idokep_erd_other_alerts
```

</details>

<a id="automatizalas"></a>

### 🤖 Automatizálás példák

<details>
<summary><b>🟠 🔴 Értesítés narancs vagy piros szélriasztásnál</b></summary>

```yaml
alias: Időjárási riasztás
triggers:
  - trigger: state
    entity_id: sensor.idokep_erd_wind_alert
    to: "orange"
  - trigger: state
    entity_id: sensor.idokep_erd_wind_alert
    to: "red"
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.to_state.attributes.description }}"
```

</details>

<details>
<summary><b>⛈️ Zivatar érkezik</b></summary>

```yaml
alias: Zivatar érkezik
triggers:
  - trigger: state
    entity_id: binary_sensor.idokep_erd_storm_in_the_next_hour
    to: "on"
actions:
  - action: notify.notify
    data:
      message: Zivatar várható a következő órában Érden.
```

</details>

<details>
<summary><b>🌧️ Következő óra csapadék-előrejelzése</b></summary>

```yaml
alias: Következő óra csapadéka
triggers:
  - trigger: time
    at: "20:00:00"
actions:
  - action: weather.get_forecasts
    target:
      entity_id: weather.idokep_erd
    data:
      type: hourly
    response_variable: elorejelzes
  - variables:
      kovetkezo_ora: "{{ elorejelzes['weather.idokep_erd'].forecast[0] }}"
  - action: notify.notify
    data:
      message: >
        A következő órára {{ kovetkezo_ora.precipitation }} mm csapadék és
        {{ kovetkezo_ora.precipitation_probability }}% esély várható.
```

</details>

<a id="atallas"></a>

### 🔄 Átállás a HA-Idokep integrációról

#### Home Assistant 2026.11 vagy újabb (Marketplace)

A HACS helyett itt a beépített **Marketplace** van. Ez a HA-Idokep-et csak a bejegyzéseivel együtt engedi eltávolítani, és amíg a HA-Idokep telepítve van, ezt az integrációt nem engedi telepíteni. Ezért a helyszíneket újra fel kell venni, az entitásokat pedig vissza kell nevezni a régi azonosítóra. Az előzmények és a hosszú távú statisztikák így megmaradnak.

1. 📝 Írd fel a régi entitásazonosítókat: **Beállítások → Eszközök és szolgáltatások → Entitások**, keress rá: `idokep`. Jellemzően ilyenek: `weather.idokep_<hely>`, `sensor.idokep_temperature`, `sensor.idokep_weather_condition`, `binary_sensor.idokep_weather_alert`.
2. 🗑️ **Beállítások → Marketplace →** nyisd meg az **Időkép** (FabianGabor) oldalát, a jobb felső **⋮** menüben válaszd az **Uninstall**, majd a **Delete and uninstall** pontot.
3. 📦 Telepítsd ezt az integrációt (**Időkép Weather Component**), majd indítsd újra a Home Assistantet.
4. 📍 **Integráció hozzáadása → Időkép**, és add meg ugyanazt a települést, mint korábban.
5. ✏️ Az új entitásoknál (pl. `sensor.idokep_<hely>_temperature`) az entitás **Beállítások** ablakában írd át az **Entitásazonosítót** a régire (pl. `sensor.idokep_temperature`), majd **Frissítés**.

> [!NOTE]
> Átnevezéskor a naplóban ilyen figyelmeztetés jelenik meg: *„Cannot migrate history … because the new entity_id is already in use”*. Ez rendben van: a régi előzmények megmaradnak, csak az új azonosítón töltött néhány perc nem kerül át.

A `weather` entitás azonosítója általában eleve egyezik, azt nem kell átnevezni. Az automatizálások és a vezérlőpultok a régi azonosítókkal tovább működnek.

#### Régebbi Home Assistant HACS-szal

1. 🗑️ A HACS-ban nyisd meg a **HA-Idokep**-et, és válaszd az **Eltávolítás** pontot.
2. 🧹 Ha a HA-Idokep egyéni tárolóként (custom repository) volt felvéve, azt is törölheted a HACS **Egyéni tárolók** listájából.
3. 📦 Telepítsd ezt az integrációt a HACS-ból (**Időkép Weather Component**), majd indítsd újra a Home Assistantet.

> [!CAUTION]
> Az integráció bejegyzéseit (**Beállítások → Eszközök és szolgáltatások → Időkép**) **ne töröld**, különben az entitások újra létrejönnek, új azonosítóval.

✅ A bejegyzéseket az integráció automatikusan átveszi, az entitásazonosítók nem változnak. Megmarad:

- a weather entitás, a hőmérséklet és az állapot (angolul és magyarul),
- a rövid előrejelzés, a napkelte és a napnyugta,
- a zivatar- és kapcsolat-bináris szenzor,
- a riasztásszenzorok; a korábbi összesítő/szintenkénti riasztás-bináris szenzorokat az új típusonkénti szenzorok váltják fel.

🆕 Új entitásként jelenik meg a figyelmeztető előrejelzés (`warning_forecast`), továbbá a radarintenzitás és a 30/60 perces radar-előrejelzés, ha elérhetők a helyszín koordinátái.

Ha valami mégsem jelenik meg, nézd meg a **Beállítások → Rendszer → Naplók** oldalt, és [jelezd a hibát](https://github.com/rinyakok/homeassistant_idokep/issues).

<a id="korlatok"></a>

### 🚧 Korlátok

- 🌐 **Az időjárási adatok:** ez egy nem hivatalos, az Időkép által nem támogatott integráció. Az elérhetőség és az adatok pontossága nem garantált.
- ⏱️ **A településadatok 20 percenként frissülnek**, két API-kéréssel. Az állomásmérések 10 percenként, a radarindex 5 percenként frissül.
- 🇭🇺 **Csak magyarországi települések**, és csak azok, amelyeket az idokep.hu ismer.
- 💧 **Napi csapadékmennyiség nincs az API-ban.** Az órás előrejelzés csapadékmennyiséget és csapadékesélyt ad.
- 🌧️ **A radarintenzitás becslés:** a radarkép képpontszínéből számított kategória, nem hitelesített mm/h mérés.
- 🏠 **Az állomások adatköre eltérő lehet.** Nem minden állomás küld minden mérési típust.

<a id="gyik"></a>

### ❓ Gyakori kérdések

<details>
<summary><b>Budapesti adatokat kapok, pedig más települést adtam meg.</b></summary>

Az idokep.hu a számára ismeretlen nevekre Budapestet mutatja. Új beállításnál ezt az integráció kiszűri; régebbi bejegyzésnél a naplóban figyelmeztetés jelenik meg. Javítsd a nevet az **Újrakonfigurálás** ponttal.

</details>

<details>
<summary><b>Miért <code>unknown</code> az állapot?</b></summary>

Az idokep.hu olyan leírást adott, ami még nincs a fordítási listában. A naplóban látod, melyik az; jelezd hibajegyben.

</details>

<details>
<summary><b>Hol van a napi előrejelzés a weather entitás attribútumai között?</b></summary>

A Home Assistant nem tárolja attribútumként. A `weather.get_forecasts` művelettel kérhető le, lásd: [Előrejelzés lekérése](#elorejelzes). Napi csapadékmennyiséget az Időkép API nem ad.

</details>

<details>
<summary><b>Miért nem frissül gyakrabban?</b></summary>

Az integráció kíméli az Időképet: a településadatokat 20 percenként, az állomásméréseket 10 percenként kéri le. A radarkép-index 5 percenként frissül.

</details>

<a id="hibabejelentes"></a>

### 🐞 Hibabejelentés

Hibát vagy hiányzó időjárási állapotot a [GitHub hibajegyek](https://github.com/rinyakok/homeassistant_idokep/issues) között jelezhetsz. Hasznos, ha megadod:

- 📍 a település nevét,
- 🏠 a Home Assistant verzióját,
- 📜 a napló idevágó sorait (**Beállítások → Rendszer → Naplók**, szűrés: `idokep`).

---

<div align="center">

Az adatok forrása: [idokep.hu](https://www.idokep.hu) &nbsp;·&nbsp; Data provided by idokep.hu

</div>

---

<a id="english"></a>

## 🇬🇧 English documentation

<details>
<summary><b>📑 Contents</b></summary>

- ✨ [Features](#english-features)
- 📦 [Installation](#english-installation)
- ⚙️ [Setup](#english-setup)
- 🧩 [Entities](#english-entities)
- ⚠️ [Alerts](#english-alerts)
- 📈 [Getting the forecast](#english-forecast)
- ☁️ [Weather conditions](#english-conditions)
- 🌧️ [Radar Lovelace card](#english-radar-card)
- 🤖 [Automation examples](#english-automations)
- 🔄 [Migration](#english-migration)
- 🚧 [Limits](#english-limits)
- ❓ [Frequently asked questions](#english-faq)
- 🐞 [Reporting issues](#english-issues)

</details>

<a id="english-features"></a>

### ✨ Features

| Feature | What you get |
|---|---|
| 🌦️ **Weather entity** | Current conditions, up to 21 daily forecasts and a 36-hour hourly forecast |
| 🌡️ **Location sensors** | Temperature, condition (including the Hungarian description), short forecast, sunrise/sunset and warning forecast |
| 🌧️ **Radar intensity** | Estimated current intensity at the location and radar estimates for 30 and 60 minutes ahead |
| 📍 **Weather stations** | Eight measurements for each station added as a separate entry |
| 🌧️ **Radar Lovelace card** | Animated radar observations and forecast, zoom, pan and an optional location marker |
| ⚠️ **Weather alerts** | One severity sensor per alert type, with details in attributes |
| ⛈️ **Storm warning** | Thunderstorm forecast for the current or next hour |
| 🔌 **Connection status** | Indicates when Időkép data is not updating |
| 📍 **Multiple locations** | Any number of places, each as a separate device |
| 🗣️ **Languages** | Hungarian and English translations |

<a id="english-installation"></a>

### 📦 Installation

The integration is available in the **HACS default list** and Home Assistant **Marketplace**. No custom repository is needed.

1. Find **Időkép Weather Component** in HACS or Marketplace.
2. Download/install it and restart Home Assistant.

For Home Assistant 2024, select release tag `v3.0.0-ha2024`; for Home Assistant 2026, use `v3.0.0`. HACS does not automatically select a release for your HA version. For manual installation, copy `custom_components/idokep` into `<config>/custom_components` and restart.

For a pre-release, append `-rc` or `-dev`, optionally followed by a number (for example, `v3.0.0-ha2024-rc.1`), mark the GitHub release as a pre-release, and enable beta versions in HACS.

<a id="english-setup"></a>

### ⚙️ Setup

1. Go to **Settings → Devices & services → Add integration → Időkép**.
2. Choose **Location weather**, then enter the place name as shown on idokep.hu, e.g. **Pécs**. Accents are optional: `erd` resolves to `Érd`.
3. To add a weather station, add Időkép again, choose **Weather station**, enter the Időkép user ID that owns the station, then select the station found for that user. Add further stations as separate entries.

If Időkép does not recognize a place name, it may return Budapest instead. The integration detects this and reports a configuration error rather than silently setting up Budapest. Older entries with an unrecognized place name show a warning in the log; use **Reconfigure** to correct the name.

The daily forecast defaults to 15 days; use the location entry's **Options** to choose 21 days. **Reconfigure** changes a location while preserving entity IDs. Radar data is fetched automatically when a location is configured; there is no separate radar config entry. The radar sensors are created when usable location coordinates are available.

<a id="english-entities"></a>

### 🧩 Entities (for a place called Érd)

| Entity | Description |
|---|---|
| 🌦️ `weather.idokep_erd` | Current weather; daily and hourly forecasts via `weather.get_forecasts` |
| 🌡️ `sensor.idokep_erd_temperature` | Temperature (°C) |
| ☁️ `sensor.idokep_erd_condition` | Home Assistant condition, e.g. `rainy` |
| 🇭🇺 `sensor.idokep_erd_condition_hungarian` | Hungarian condition text from Időkép |
| 📝 `sensor.idokep_erd_short_forecast` | Short forecast title from the API's `today.title` |
| 🌧️ `sensor.idokep_erd_radar_intensity` | Estimated current radar intensity: no precipitation, light, moderate or heavy |
| 🌧️ `sensor.idokep_erd_radar_intensity_in_30_minutes` / `_in_60_minutes` | Estimated radar intensity 30 or 60 minutes ahead |
| 🌅 `sensor.idokep_erd_sunrise` / `_sunset` | Today's sunrise and sunset |
| 📅 `sensor.idokep_erd_warning_forecast` | Today's warning; all available days in the `days` attribute |
| ⚠️ `sensor.idokep_erd_thunderstorm_alert` and other per-type alert sensors | Severity: `none`, `yellow`, `orange` or `red` |
| ⚠️ `sensor.idokep_erd_other_alerts` | Highest severity and details for active, unrecognized alert types |
| ⛈️ `binary_sensor.idokep_erd_storm_in_the_next_hour` | Thunderstorm in the current or next hour |
| 🔌 `binary_sensor.idokep_erd_connection` | Diagnostic: off when Időkép data updates fail |

An added station is a separate device with eight sensors: temperature (°C), pressure (hPa), wind direction (°), wind speed and gust (m/s), humidity (%), rain intensity (mm/h) and daily rainfall (mm). The station timestamp and identity are available as attributes. Some stations may not provide every measurement.

Entity IDs follow the Home Assistant language selected when entities are created. Use the actual IDs shown in **Settings → Devices & services → Entities** if your language differs.

Radar intensity categories are estimated from radar image pixel colors, not calibrated mm/h values. The 30- and 60-minute sensors are unknown when the feed has no matching forecast frame. Radar sensors are created only when the configured location has usable coordinates; reconfigure older location entries once to fetch them.

<a id="english-alerts"></a>

### ⚠️ Alerts

Each known alert type has its own sensor: thunderstorm, wind, rain, freezing rain, blowing snow, snow, fog, frost and heat. The sensor state is the highest severity: `none`, `yellow`, `orange` or `red`. Attributes include `type`, `description`, `level`, `now_level`, `today_level` and `periods`. The `other_alerts` sensor summarizes active, unrecognized alert types and lists them in its `alerts` attribute.

The separate `warning_forecast` sensor reports today's text warning, if any; its `days` attribute contains the available dates, descriptions and icon URLs.

<a id="english-forecast"></a>

### 📈 Getting the forecast

Home Assistant exposes forecasts through the `weather.get_forecasts` action, not as weather entity attributes:

```yaml
action: weather.get_forecasts
target:
  entity_id: weather.idokep_erd
data:
  type: hourly  # or daily
response_variable: forecast_data
```

Daily records include date, condition and high/low temperature; daily precipitation is not provided. Hourly records include time, condition, temperature, wind speed (km/h) and direction (degrees), precipitation (mm) and precipitation probability (%).

<a id="english-conditions"></a>

### ☁️ Weather conditions

Időkép's Hungarian condition descriptions are mapped to Home Assistant states:

| Home Assistant | Időkép descriptions |
|---|---|
| `sunny` (`clear-night` at night) | sunny, clear |
| `partlycloudy` | slightly or partly cloudy |
| `cloudy` | mostly cloudy, overcast |
| `rainy` | light rain, rain, showers, drizzle, rain with strong wind |
| `pouring` | heavy rain |
| `lightning-rainy` | thunderstorm |
| `lightning` | lightning, dry thunderstorm |
| `hail` | hail |
| `fog` | fog, mist, drizzle with fog |
| `snowy` | snowfall, heavy snowfall, flurries, snow showers, blowing snow |
| `snowy-rainy` | sleet, freezing rain |
| `windy` | windy |
| `exceptional` | dust storm |

An unrecognized description produces an unknown state and a warning in the log. Please report missing mappings in the [issue tracker](https://github.com/rinyakok/homeassistant_idokep/issues).

<a id="english-radar-card"></a>

### 🌧️ Adding the radar Lovelace card

1. Configure at least one Időkép location first; its config entry starts the shared radar feed.
2. Go to **Settings → Dashboards → Resources → Add Resource**.
3. Set the URL to `/idokep/idokep-radar-card.js`, choose **JavaScript Module**, save, then refresh the browser.
4. Add a **Manual** card to a dashboard:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
view: default
```

`entity` is optional and supplies the weather entity coordinates for the location marker. `view` can be `default` (colored basemap) or `idokep` (Időkép-style map). The card autoplays radar observations, lets you pause/play and switch to forecast frames, zooms toward the mouse pointer with the wheel, and supports dragging to pan when zoomed in. The `+`/`−` buttons zoom toward the map center.

The shared radar index refreshes every five minutes. The card displays Időkép, HungaroMet and EUMETNET OPERA radar data over OpenStreetMap; provider, basemap and license attributions are shown on the card.

#### Dashboard card examples

<details>
<summary><b>🌦️ Weather forecast card</b> – with daily forecast</summary>

```yaml
type: weather-forecast
entity: weather.idokep_erd
forecast_type: daily
show_forecast: true
```

</details>

<details>
<summary><b>📋 Details card</b> – forecast, warning and sunrise/sunset</summary>

```yaml
type: entities
title: Időkép Érd
entities:
  - entity: sensor.idokep_erd_short_forecast
    name: Forecast
  - entity: sensor.idokep_erd_condition_hungarian
    name: Current conditions
  - entity: sensor.idokep_erd_warning_forecast
    name: Warning
  - entity: sensor.idokep_erd_sunrise
    format: time
  - entity: sensor.idokep_erd_sunset
    format: time
```

</details>

<details>
<summary><b>⚠️ Alerts</b> – per-type severity</summary>

```yaml
type: entities
title: Időkép alerts
entities:
  - sensor.idokep_erd_thunderstorm_alert
  - sensor.idokep_erd_wind_alert
  - sensor.idokep_erd_rain_alert
  - sensor.idokep_erd_other_alerts
```

</details>

<a id="english-automations"></a>

### 🤖 Automation examples

<details>
<summary><b>🟠 🔴 Notify on orange or red wind alert</b></summary>

```yaml
alias: Weather alert
triggers:
  - trigger: state
    entity_id: sensor.idokep_erd_wind_alert
    to: "orange"
  - trigger: state
    entity_id: sensor.idokep_erd_wind_alert
    to: "red"
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.to_state.attributes.description }}"
```

</details>

<details>
<summary><b>⛈️ Thunderstorm approaching</b></summary>

```yaml
alias: Thunderstorm approaching
triggers:
  - trigger: state
    entity_id: binary_sensor.idokep_erd_storm_in_the_next_hour
    to: "on"
actions:
  - action: notify.notify
    data:
      message: A thunderstorm is expected in Érd within the next hour.
```

</details>

<details>
<summary><b>🌧️ Precipitation forecast for the next hour</b></summary>

```yaml
alias: Next hour precipitation
triggers:
  - trigger: time
    at: "20:00:00"
actions:
  - action: weather.get_forecasts
    target:
      entity_id: weather.idokep_erd
    data:
      type: hourly
    response_variable: forecast_data
  - variables:
      next_hour: "{{ forecast_data['weather.idokep_erd'].forecast[0] }}"
  - action: notify.notify
    data:
      message: >
        {{ next_hour.precipitation }} mm of precipitation and a
        {{ next_hour.precipitation_probability }}% chance are expected in the next hour.
```

</details>

<a id="english-migration"></a>

### 🔄 Switching from FabianGabor/HA-Idokep

Both integrations use the `idokep` domain, so only one can be installed at a time. The migration steps depend on your Home Assistant version.

#### Home Assistant 2026.11 or newer (Marketplace)

Marketplace removal also deletes the old integration's entries, and the new integration cannot be installed while the old one is present. Add locations again, then rename entities back to their previous IDs to preserve history and long-term statistics.

1. Record the old entity IDs under **Settings → Devices & services → Entities** by searching for `idokep`. Common examples include `weather.idokep_<place>`, `sensor.idokep_temperature`, `sensor.idokep_weather_condition` and `binary_sensor.idokep_weather_alert`.
2. Open **Settings → Marketplace**, select **Időkép** (FabianGabor), then use the top-right **⋮** menu to choose **Uninstall** and **Delete and uninstall**.
3. Install **Időkép Weather Component** and restart Home Assistant.
4. Add the **Időkép** integration and configure the same locations as before.
5. In each new entity's settings, change its entity ID back to the old one (for example, `sensor.idokep_<place>_temperature` to `sensor.idokep_temperature`).

> [!NOTE]
> A history migration warning such as *“Cannot migrate history … because the new entity_id is already in use”* is expected. Existing history remains; only a few minutes of data under the new ID are not moved.

The weather entity ID usually matches already and does not need renaming. Automations and dashboards continue to work when their old entity IDs are restored.

#### Older Home Assistant versions with HACS

1. In HACS, open **HA-Idokep** and select **Remove**.
2. If HA-Idokep was added as a custom repository, you can also remove it from HACS **Custom repositories**.
3. Install **Időkép Weather Component** from HACS and restart Home Assistant.

> [!CAUTION]
> Do **not** delete the existing Időkép entries under **Settings → Devices & services → Időkép**; otherwise, entities will be recreated with new IDs.

The integration automatically adopts the existing entries and keeps entity IDs. The weather entity, temperature, conditions, short forecast, sunrise/sunset, storm and connection binary sensors, and alert sensors remain. Old summary/per-severity alert binary sensors are replaced by per-type alert sensors. The warning forecast and radar intensity sensors (including 30/60-minute estimates, when coordinates are available) are new.

If an entity is missing, check **Settings → System → Logs** and report it in the [issue tracker](https://github.com/rinyakok/homeassistant_idokep/issues).

➡️ [Hungarian step-by-step guide](#atallas)

<a id="english-limits"></a>

### 🚧 Limits

This is not an official integration and is not supported by Időkép. Availability and data accuracy are not guaranteed.

Location weather refreshes every 20 minutes (two API requests), station measurements every 10 minutes and the radar index every five minutes.

Daily precipitation is not available. Radar intensity categories are estimated from image pixel colors, not calibrated mm/h values. Station measurements vary by station. The integration supports Hungarian locations.

<a id="english-faq"></a>

### ❓ Frequently asked questions

<details>
<summary><b>I get Budapest data even though I configured another place.</b></summary>

Időkép may return Budapest for an unrecognized place name. The integration reports a configuration error rather than setting up Budapest; older entries show a warning in the log. Correct the name using **Reconfigure**.

</details>

<details>
<summary><b>Why is the condition <code>unknown</code>?</b></summary>

Időkép returned a description that is not mapped yet. Check the log for the description and report it in the issue tracker.

</details>

<details>
<summary><b>Why isn't the daily forecast in the weather entity attributes?</b></summary>

Home Assistant exposes forecasts through the `weather.get_forecasts` action, not as attributes. See [Getting the forecast](#english-forecast). Időkép's API does not provide daily precipitation.

</details>

<details>
<summary><b>Why doesn't the data refresh more often?</b></summary>

To avoid excessive requests, location weather refreshes every 20 minutes, station measurements every 10 minutes and the radar index every five minutes.

</details>

<a id="english-issues"></a>

### 🐞 Reporting issues

Report bugs or missing weather condition mappings in the [GitHub issue tracker](https://github.com/rinyakok/homeassistant_idokep/issues). Please include:

- 📍 The place name.
- 🏠 Your Home Assistant version.
- 📜 Relevant lines from **Settings → System → Logs** (filter for `idokep`).

---
