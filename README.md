<div align="center">

<img src="https://raw.githubusercontent.com/rinyakok/homeassistant_idokep/main/custom_components/idokep/idokep.png" alt="Időkép" width="120">

# Időkép Weather for Home Assistant

**Weather, forecasts, alerts and weather-station measurements from [idokep.hu](https://www.idokep.hu) in Hungary**

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5?logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz)
[![Release](https://img.shields.io/github/v/release/rinyakok/homeassistant_idokep?logo=github)](https://github.com/rinyakok/homeassistant_idokep/releases)
[![CI](https://github.com/rinyakok/homeassistant_idokep/actions/workflows/ci.yml/badge.svg)](https://github.com/rinyakok/homeassistant_idokep/actions/workflows/ci.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io)
[![License: MIT](https://img.shields.io/github/license/rinyakok/homeassistant_idokep)](LICENSE)

🇬🇧 English summary below &nbsp;·&nbsp; 🇭🇺 **[Részletes magyar leírás lent ↓](#magyar)**

</div>

> [!NOTE]
> 🇬🇧 This page starts with a short English summary. **The full documentation is in Hungarian: [Magyar dokumentáció ↓](#magyar)**
>
> 🇭🇺 Az oldal elején egy rövid angol összefoglaló áll. **A részletes leírás magyarul lent található: [Magyar dokumentáció ↓](#magyar)**

---

## 🇬🇧 English summary

### ✨ Features

| Feature | What you get |
|---|---|
| 🌦️ **Weather entity** | Current weather, 15-day (optionally 21-day) daily and 36-hour hourly forecast: temperature, wind, precipitation and precipitation chance |
| 🌡️ **Sensors** | Temperature, condition (also as Hungarian text), short forecast title, current and 30/60-minute estimated radar intensity, sunrise, sunset and warning forecast |
| ⚠️ **Weather alerts** | One multi-state sensor per alert type, plus an "Other alerts" sensor for new API types |
| ⛈️ **Storm warning** | Thunderstorm forecast for the current or next hour |
| 🌡️ **Weather stations** | Add a station by Időkép user ID; eight measurement sensors update every 10 minutes |
| 📍 **Many locations** | Any number of locations and stations, each as a separate device |
| 🗣️ **Two languages** | English and Hungarian user interface |

### 📦 Installation (HACS)

This integration is in the **HACS default list**, no custom repository needed.

1. Open **HACS**, search for **Időkép** and open **Időkép Weather Component**.
2. Select **Download**, then restart Home Assistant.

![HACS](https://github.com/user-attachments/assets/3d409403-e481-4b48-a9b8-7c2794d578a1)

Requires Home Assistant **2024.1** or newer. HACS cannot select a release based on the HA version, so choose the matching release manually:

| Home Assistant | HACS release tag | Source branch |
| --- | --- | --- |
| 2024 | `v2.0.0-ha2024` | `compat/ha-2024-support` |
| 2026 | `v2.0.0` | `main` |

For pre-releases, append `-alpha`, `-beta`, `-rc`, or `-dev`, optionally followed by a number (e.g. `v2.0.0-ha2024-rc.1`), and mark the GitHub release as a pre-release. HACS beta versions must be enabled to install it. Manual installation: copy `custom_components/idokep` to `<config>/custom_components` and restart.

### ⚙️ Setup

1. **Settings → Devices & services → Add integration → Időkép**.
2. Choose a **location** or a **weather station**.
3. For a location, enter its name as written on idokep.hu, e.g. **Pécs**. Accents are optional: `erd` is saved as `Érd`.
4. For a station, enter the Időkép username that owns it, then select the station found for that user.
5. Add more locations or stations the same way.

- 🔧 **Options** (gear icon, locations): daily forecast of 15 days (default) or 21 days.
- ✏️ **Reconfigure** changes a location or station user; existing entity IDs stay the same.

### 🧩 Entities (for a place called Érd)

| Entity | Description |
|---|---|
| 🌦️ `weather.idokep_erd` | Current weather; daily and hourly forecast via `weather.get_forecasts` |
| 🌡️ `sensor.idokep_erd_temperature` | Temperature (°C) |
| ☁️ `sensor.idokep_erd_condition` | Condition, e.g. `rainy` |
| 🇭🇺 `sensor.idokep_erd_condition_hungarian` | Hungarian condition label, e.g. "erősen felhős" |
| 📝 `sensor.idokep_erd_short_forecast` | Short forecast title from the API's `today.title` field |
| 🌧️ `sensor.idokep_erd_radar_intensity` | Estimated intensity at the configured location: no precipitation, light, moderate or heavy |
| 🌧️ `sensor.idokep_erd_radar_intensity_in_30_minutes` / `_in_60_minutes` | Estimated intensity at the location 30 or 60 minutes after the latest radar frame |
| 🌅 `sensor.idokep_erd_sunrise` / 🌇 `_sunset` | Today's sunrise and sunset |
| 📅 `sensor.idokep_erd_warning_forecast` | Today's warning note, e.g. "Szeles nap"; all days in the `days` attribute |
| ⚠️ `sensor.idokep_erd_<alert_type>` | One sensor for each alert type; state is `none`, `yellow`, `orange` or `red` |
| ⚠️ `sensor.idokep_erd_<other_alerts>` | Highest active severity for unrecognized alert types; details in `alerts` |
| ⛈️ `binary_sensor.idokep_erd_storm_in_the_next_hour` | Thunderstorm in the current or next hour |
| 🔌 `binary_sensor.idokep_erd_connection` | Diagnostic: off when idokep.hu can't be reached |

Entity IDs follow the Home Assistant language at the time the entity is created. The examples are for English.

### Weather-station sensors

A station entry provides eight measurement sensors and does not create a weather/forecast entity. The sensors update every 10 minutes; `measurement_timestamp` is available as an attribute.

| Measurement | Unit |
|---|---|
| Temperature | °C |
| Air pressure | hPa |
| Wind direction | ° |
| Wind speed and gust | m/s |
| Relative humidity | % |
| Rain intensity | mm/h |
| 24-hour rainfall | mm |

### 🔄 Switching from FabianGabor/HA-Idokep

Both use the `idokep` domain, so only one can be installed.

- **Home Assistant 2026.11 or newer** (HACS is now the built-in **Marketplace**): the Marketplace removes HA-Idokep only together with its integration entries. Write down your old entity IDs, use **Delete and uninstall** on HA-Idokep, install this integration, restart, add your places again, then rename the new entities to the old entity IDs. History and long-term statistics continue under the old IDs.
- **Older Home Assistant with HACS:** remove HA-Idokep in HACS but **keep its integration entries**, install this integration and restart. The entries are taken over and the entity IDs stay the same.

The old alert binary sensors are not carried over: they are replaced by one multi-state sensor per alert type and an "Other alerts" sensor. Update dashboards and automations that referenced the old alert binary sensors.

➡️ [Step-by-step guide (Hungarian)](#atallas)

### 🚧 Limits

Current temperature, condition, short forecast title, sunrise/sunset, resolved place name, hourly/daily forecasts and coloured alerts use the Időkép Android app's API. The short forecast sensor maps the title from the API's `today.title` field. The API provides up to 21 daily forecasts and does not provide daily precipitation amounts. Changes to the API can affect the relevant data; problems are logged. 🐞 Please report missing sky mappings or other problems in the [issue tracker](https://github.com/rinyakok/homeassistant_idokep/issues).

Pollen and smog sensors are not provided.

The radar intensity sensor samples the nearest pixel in the latest central-Europe radar image and refreshes with the shared radar feed every five minutes. Its categories are estimates from the image colors, not calibrated precipitation rates in mm/h. The 30- and 60-minute forecast sensors classify the corresponding forecast radar images in the same way; they are unknown if the feed has no matching forecast frame. All three sensors are created only when the location has usable coordinates; reconfigure older entries once to fetch them. Attributes include the source frame time and sampled pixel color.

### Radar data for custom Lovelace cards

The integration exposes the cached, normalized Időkép radar index at the authenticated `GET /api/idokep/radar` endpoint. Radar images and WebP tiles in that response are rewritten to the authenticated same-origin `GET /api/idokep/radar/tile?path=...` proxy, so the included custom card can display them without making cross-origin requests. The index refreshes every five minutes; index responses are limited to 2 MiB and proxied radar assets to 4 MiB. The card resource is served by the integration and can be added to a dashboard as described below.

To use the card, first configure at least one Időkép location. Then:

1. Open **Settings → Dashboards → Resources → Add Resource**.
2. Set the URL to `/idokep/idokep-radar-card.js`, choose **JavaScript Module**, and save. Refresh the browser after adding the resource.
3. Open the dashboard, choose **Edit Dashboard → Add Card → Manual**, and paste:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
```

The custom card may not appear in the visual card picker; use **Manual**. Replace `weather.idokep_erd` with your location's weather entity ID. The `entity` option is optional; when set, the card marks that location on the map.

The optional `view` setting accepts `default` (also used when omitted) or `idokep`. Both views use the same zoom and Hungary bounds. The `idokep` view adds a darkened grayscale OpenStreetMap basemap, highlights Hungary, and displays the Időkép wordmark; it does not use Időkép's proprietary basemap:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
view: idokep
```

The card shows the latest hour of radar observations, playback controls, and available forecast frames. Animation starts automatically after the radar frames load; use the play/pause button to control it. The mouse wheel zooms toward the pointer; the `+`/`−` buttons zoom toward the map center. Drag the map to pan when zoomed in. OpenStreetMap is credited as © OpenStreetMap contributors. Radar data attribution links to Időkép, HungaroMet, and EUMETNET OPERA under CC BY 4.0. Location coordinates are fetched when adding or reconfiguring an entry; existing entries need to be reconfigured once to populate them. If no usable coordinates are available, the marker remains hidden.

---

<a id="magyar"></a>

## 🇭🇺 Magyar dokumentáció

Időjárási adatok, előrejelzés, riasztások és állomási mérések az [idokep.hu](https://www.idokep.hu)-ról, Home Assistanthez.

<details open>
<summary><b>📑 Tartalom</b></summary>

- ✨ [Mit tud?](#mit-tud)
- 📦 [Telepítés](#telepites)
- ⚙️ [Beállítás](#beallitas)
- 🧩 [Entitások](#entitasok)
- ⚠️ [Riasztások](#riasztasok)
- 📈 [Előrejelzés lekérése](#elorejelzes)
- ☁️ [Időjárási állapotok](#allapotok)
- 🖼️ [Vezérlőpult példák](#vezerlopult)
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
| 🌦️ **Weather entitás** | Aktuális időjárás, 15 napos (választhatóan 21 napos) napi és 36 órás óránkénti előrejelzés: hőmérséklet, szél, csapadék és csapadékesély |
| 🌡️ **Szenzorok** | Hőmérséklet, időjárási állapot (az idokep.hu magyar szövegével is), rövid előrejelzés címe, aktuális és 30/60 perces becsült radarintenzitás, napkelte, napnyugta és figyelmeztető előrejelzés |
| ⚠️ **Riasztások** | Típusonként többállapotú szenzor (`none`/sárga/narancs/piros), valamint gyűjtőszenzor az új API-típusokhoz |
| ⛈️ **Zivatar** | Zivatar az aktuális vagy a következő órában |
| 🔌 **Kapcsolat** | Jelzi, ha az idokep.hu nem érhető el |
| 🌡️ **Időjárás-állomás** | Felhasználónév alapján felvett állomás, nyolc mérési szenzorral és 10 perces frissítéssel |
| 📍 **Több helyszín** | Tetszőleges számú település, mindegyik külön eszközként („Időkép Érd”) |
| 🗣️ **Két nyelv** | Magyar és angol felület |

<a id="telepites"></a>

### 📦 Telepítés

#### HACS-szal (ajánlott)

Az integráció benne van a **HACS alapértelmezett listájában**, egyéni tárolót (custom repository) nem kell felvenni.

1. Nyisd meg a **HACS**-t, és keress rá: **Időkép**.
2. Nyisd meg az **Időkép Weather Component**-et, és válaszd a **Letöltés** gombot.
3. Indítsd újra a Home Assistantet.

> [!IMPORTANT]
> Legalább **Home Assistant 2024.1** szükséges. A HACS nem választ automatikusan HA-verzió alapján, ezért kézzel válaszd ki a megfelelő kiadást:
>
> | Home Assistant | HACS release tag | Forráság |
> | --- | --- | --- |
> | 2024 | `v2.0.0-ha2024` | `compat/ha-2024-support` |
> | 2026 | `v2.0.0` | `main` |
>
> Előzetes kiadáshoz a tag végére `-rc`, `-beta`, `-alpha` vagy `-dev` írható, opcionális sorszámmal (például `v2.0.0-ha2024-rc.1`); a GitHub Release-nél jelöld be a **Set as a pre-release** opciót, HACS-ban pedig engedélyezd a béta verziókat.

#### Kézzel

Másold a `custom_components/idokep` mappát a Home Assistant `<config>/custom_components` mappájába, majd indítsd újra a Home Assistantet.

<a id="beallitas"></a>

### ⚙️ Beállítás

1. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása**, majd válaszd az **Időkép**-et.
2. Válaszd a **Település** vagy **Időjárás-állomás** lehetőséget.
3. Településnél add meg a nevét úgy, ahogy az idokep.hu-n szerepel (például **Pécs**). Állomásnál add meg az állomás tulajdonosának Időkép-felhasználónevét, majd válaszd ki a felismert állomást.
4. További településekhez vagy állomásokhoz ismételd meg.

> [!TIP]
> Az ékezet elhagyható: az `erd` is Érdet jelenti. Az integráció az idokep.hu írásmódját menti el.

> [!WARNING]
> Ha az idokep.hu nem ismeri a nevet, **Budapestet mutatja helyette**. Ilyenkor a beállítás hibát jelez („Ezt a települést az idokep.hu nem ismeri, helyette ezt mutatja: Budapest”), így nem kapsz véletlenül budapesti adatokat.

- 🔧 **Beállítások (fogaskerék, településes bejegyzés):** a napi előrejelzés lehet 15 napos (alapértelmezett) vagy 21 napos.
- ✏️ **Újrakonfigurálás:** településnél a helyszín, állomásnál az Időkép-felhasználó módosítható. A meglévő entitásazonosítók nem változnak.

<a id="entitasok"></a>

### 🧩 Entitások

Egy „Érd” nevű helyszínnél (az entitásazonosítók a Home Assistant nyelvétől függően eltérhetnek):

| Entitás | Leírás |
|---|---|
| 🌦️ `weather.idokep_erd` | Aktuális időjárás, napi és óránkénti előrejelzés |
| 🌡️ `sensor.idokep_erd_temperature` | Aktuális hőmérséklet (°C) |
| ☁️ `sensor.idokep_erd_condition` | Aktuális állapot Home Assistant formában (pl. `rainy`, `partlycloudy`) |
| 🇭🇺 `sensor.idokep_erd_condition_hungarian` | Aktuális állapot magyar megnevezése (pl. „erősen felhős”) |
| 📝 `sensor.idokep_erd_short_forecast` | Rövid előrejelzés címe az API `today.title` mezőjéből |
| 🌧️ `sensor.idokep_erd_radar_intensity` | Becsült intenzitás a beállított helyszínen: nincs csapadék, gyenge, közepes vagy erős |
| 🌧️ `sensor.idokep_erd_radar_intensity_in_30_minutes` / `_in_60_minutes` | A legfrissebb radar-képkocka után 30 vagy 60 perccel várható becsült intenzitás |
| 🌅 `sensor.idokep_erd_sunrise` / 🌇 `_sunset` | Mai napkelte és napnyugta |
| 📅 `sensor.idokep_erd_warning_forecast` | A mai figyelmeztetés (pl. „Szeles nap”); az összes nap a `days` attribútumban |
| ⚠️ `sensor.idokep_erd_zivatar_riasztas` és a többi riasztásszenzor | Típusonként külön szenzor; állapota `none`, `yellow`, `orange` vagy `red` |
| ⚠️ `sensor.idokep_erd_egyeb_riasztas` | Ismeretlen API-típusok legmagasabb aktív szintje és részletei |
| ⛈️ `binary_sensor.idokep_erd_storm_in_the_next_hour` | Bekapcsol, ha az aktuális vagy a következő órára zivatart jeleznek |
| 🔌 `binary_sensor.idokep_erd_connection` | Kikapcsol, ha az idokep.hu nem érhető el (diagnosztikai) |

> [!NOTE]
> Az entitásazonosítók a Home Assistant nyelvét követik az entitás létrehozásakor. A riasztás- és automatizálási példákban használt pontos azonosítókat a Beállítások → Eszközök és szolgáltatások → Entitások oldalon ellenőrizd.

A **weather entitás** további attribútumai: `short_forecast` (az API `today.title` mezőjéből), `precipitation` és `precipitation_probability` (a következő óra csapadéka mm-ben és csapadékesélye %-ban).

#### 🌡️ Időjárás-állomás szenzorai

Az állomásbejegyzés nem hoz létre `weather` entitást vagy előrejelzést, hanem nyolc mérési szenzort. Az adatokat 10 percenként frissíti; az egyes szenzorok `measurement_timestamp` attribútuma a mérés időpontját adja meg.

| Mérés | Mértékegység |
|---|---|
| Hőmérséklet | °C |
| Légnyomás | hPa |
| Szélirány | ° |
| Szélerő és széllökés | m/s |
| Páratartalom | % |
| Csapadékintenzitás | mm/h |
| 24 órás csapadék | mm |

<a id="riasztasok"></a>

### ⚠️ Riasztások

Az idokep.hu kétféle figyelmeztetést mutat:

#### 🟡 🟠 🔴 Színes riasztások

Az API a riasztásokat az `alert.now` (jelenleg aktív) és az `alert.today` (a mai napra) listában adja meg. A `level` értéke `0` esetén nincs riasztás, `1` sárga, `2` narancssárga, `3` vörös. Az integráció a kilenc ismert típus mindegyikéhez külön szenzort hoz létre; az állapot a `now` és `today` közül a magasabb szint (`none`, `yellow`, `orange`, `red`).

| Attribútum | Jelentés |
|---|---|
| `level` | A két időszak legmagasabb numerikus szintje (`0`–`3`) |
| `now_level`, `today_level` | Az aktuális és mai szint külön, numerikusan (`0`–`3`) |
| `type`, `description` | A riasztástípus és magyar megnevezése |
| `periods` | Az aktív időszakok: `now`, `today` vagy mindkettő |

Az ismert típusok: `zivatar`, `szel`, `eso`, `onoseso`, `hofuvas`, `ho`, `kod`, `fagy` és `meleg`. Az ismeretlen API-típusokat az **Egyéb riasztás** szenzor foglalja össze: állapota a legmagasabb aktív szint, az `alerts` attribútum pedig felsorolja az ismeretlen típuskódokat, szinteket és időszakokat. Ha az API riasztásadata hiányzik vagy hibás, a riasztásszenzorok `unknown` állapotúak (`alert_data_available: false`), nem jelzik tévesen, hogy nincs riasztás.

#### 📅 Figyelmeztető előrejelzés

A napi előrejelzésben, szín nélkül, például „Sok eső”, „Szeles nap” vagy „Hidegfront erős széllel”. Ezt a `warning_forecast` szenzor mutatja: az állapota a budapesti időzóna szerinti mai figyelmeztetés (ha nincs, ismeretlen), a `days` attribútumban pedig az összes nap szerepel (`date`, `description`, `icon_url`).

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

Az Időkép Android-alkalmazás API-ja adja az aktuális hőmérsékletet és állapotot, a `today.title` mezőből képzett rövid előrejelzést, a riasztásokat, a napkelte/napnyugta adatokat, a településnév feloldását, valamint az órás és napi előrejelzést. Az API legfeljebb 21 napi előrejelzést és nem tartalmaz napi csapadékmennyiséget.

A radarintenzitás-szenzor a legfrissebb közép-európai radarkép helyszínhez legközelebbi képpontját értékeli, és az ötpercenként frissülő közös radaradattal frissül. A 30 és 60 perces előrejelző szenzorok az ezekhez tartozó radar-előrejelzési képkockák képpontját osztályozzák ugyanígy; ha a forrásban nincs megfelelő előrejelzési képkocka, az állapotuk ismeretlen. A kategóriák a képpont színéből becsültek, nem hitelesített mm/h értékek. Mindhárom szenzor csak használható koordinátájú helyszínhez jön létre; régebbi bejegyzéseknél egyszeri újrakonfigurálás szükséges. Attribútumaik között a forrásképkocka időpontja és a mintavételezett képpont színe szerepel.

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
<summary><b>⚠️ Riasztások</b> – típusonkénti szintek</summary>

```yaml
type: entities
title: Időkép riasztások
entities:
  - sensor.idokep_erd_zivatar_riasztas
  - sensor.idokep_erd_szelriasztas
  - sensor.idokep_erd_egyeb_riasztas
```

</details>

<a id="automatizalas"></a>

### 🤖 Automatizálás példák

<details>
<summary><b>🟠 🔴 Értesítés narancs vagy piros zivatarriasztásnál</b></summary>

```yaml
alias: Időkép zivatarriasztás
triggers:
  - trigger: state
    entity_id: sensor.idokep_erd_zivatar_riasztas
    to:
      - orange
      - red
actions:
  - action: notify.notify
    data:
      message: >
        {{ trigger.to_state.attributes.description }} riasztás:
        {{ trigger.to_state.state }} szint.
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
<summary><b>🌧️ Este 8-kor: várható-e eső a következő 36 órában?</b></summary>

```yaml
alias: Eső a következő 36 órában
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
      varhato_csapadek: >-
        {{ elorejelzes['weather.idokep_erd'].forecast
           | map(attribute='precipitation') | map('float', 0) | sum }}
  - condition: template
    value_template: "{{ varhato_csapadek > 0 }}"
  - action: notify.notify
    data:
      message: "A következő 36 órában {{ varhato_csapadek }} mm eső várható."
```

</details>

<a id="atallas"></a>

### 🔄 Átállás a HA-Idokep integrációról

A [FabianGabor/HA-Idokep](https://github.com/FabianGabor/HA-Idokep) és ez az integráció ugyanazt az `idokep` azonosítót használja, ezért egyszerre csak az egyik lehet telepítve. Az átállás attól függ, melyik Home Assistant verziót használod.

#### Home Assistant 2026.11 vagy újabb (Marketplace)

A HACS helyett itt a beépített **Marketplace** van. Ez a HA-Idokep-et csak a bejegyzéseivel együtt engedi eltávolítani, és amíg a HA-Idokep telepítve van, ezt az integrációt nem engedi telepíteni. Ezért a helyszíneket újra fel kell venni, az entitásokat pedig vissza kell nevezni a régi azonosítóra. Az előzmények és a hosszú távú statisztikák így megmaradnak.

1. 📝 Írd fel a régi entitásazonosítókat: **Beállítások → Eszközök és szolgáltatások → Entitások**, keress rá: `idokep`. Jellemzően ilyenek: `weather.idokep_<hely>`, `sensor.idokep_temperature`, `sensor.idokep_weather_condition`.
2. 🗑️ **Beállítások → Marketplace →** nyisd meg az **Időkép** (FabianGabor) oldalát, a jobb felső **⋮** menüben válaszd az **Uninstall**, majd a **Delete and uninstall** pontot.
3. 📦 Telepítsd ezt az integrációt (**Időkép Weather Component**), majd indítsd újra a Home Assistantet.
4. 📍 **Integráció hozzáadása → Időkép**, és add meg ugyanazt a települést, mint korábban.
5. ✏️ Az új entitásoknál (pl. `sensor.idokep_<hely>_temperature`) az entitás **Beállítások** ablakában írd át az **Entitásazonosítót** a régire (pl. `sensor.idokep_temperature`), majd **Frissítés**.

> [!NOTE]
> Átnevezéskor a naplóban ilyen figyelmeztetés jelenik meg: *„Cannot migrate history … because the new entity_id is already in use”*. Ez rendben van: a régi előzmények megmaradnak, csak az új azonosítón töltött néhány perc nem kerül át.

A `weather` entitás azonosítója általában eleve egyezik, azt nem kell átnevezni. Az egyéb, megmaradó entitásokra hivatkozó automatizálások és vezérlőpultok tovább működnek.

#### Régebbi Home Assistant HACS-szal

1. 🗑️ A HACS-ban nyisd meg a **HA-Idokep**-et, és válaszd az **Eltávolítás** pontot.
2. 🧹 Ha a HA-Idokep egyéni tárolóként (custom repository) volt felvéve, azt is törölheted a HACS **Egyéni tárolók** listájából.
3. 📦 Telepítsd ezt az integrációt a HACS-ból (**Időkép Weather Component**), majd indítsd újra a Home Assistantet.

> [!CAUTION]
> Az integráció bejegyzéseit (**Beállítások → Eszközök és szolgáltatások → Időkép**) **ne töröld**, különben az entitások újra létrejönnek, új azonosítóval.

✅ A bejegyzéseket az integráció automatikusan átveszi. A még létező entitások azonosítói megmaradnak, kivéve a riasztásokat, amelyek megjelenítése megváltozott:

- a weather entitás, a hőmérséklet és az állapot (angolul és magyarul),
- a rövid előrejelzés, a napkelte és a napnyugta,
- a zivatar és a kapcsolat szenzor,
- a figyelmeztető előrejelzés.

> [!NOTE]
> A régi riasztás-binary_sensoroknak nincs azonos működésű új entitásuk. Helyettük riasztástípusonként többállapotú szenzorok és egy „Egyéb riasztás” gyűjtőszenzor jön létre; az ezekre hivatkozó automatizálásokat és vezérlőpultokat frissítsd.

Ha valami mégsem jelenik meg, nézd meg a **Beállítások → Rendszer → Naplók** oldalt, és [jelezd a hibát](https://github.com/rinyakok/homeassistant_idokep/issues).

<a id="korlatok"></a>

### 🚧 Korlátok

- 🌐 **A település időjárását, előrejelzését és riasztásait az Időkép Android-alkalmazás API-ja adja.** A rövid előrejelzést az API `today.title` mezőjéből olvassa. A nem ismert `sky` kódok naplózódnak; kérjük, jelentsd őket a [hibajegykezelőben](https://github.com/rinyakok/homeassistant_idokep/issues). Az API legfeljebb 21 napot és nem tartalmaz napi csapadékmennyiséget.
- 🌾 **Pollen- és szmogadatokhoz nem hoz létre szenzorokat.**
- ⏱️ **Település-adatok frissítése 20 percenként** (két időjárási API-kérés); az állomási mérések 10 percenként frissülnek. A radarindex frissítése 5 percenként történik.
- 🇭🇺 **Csak magyarországi települések**, és csak azok, amelyeket az idokep.hu ismer.
- 💧 **A településes időjárási API nem ad páratartalmat, légnyomást vagy aktuális szelet.** Ezek az adatok külön Időkép időjárás-állomás hozzáadásával érhetők el. Napi települési csapadékmennyiség nincs; az órás előrejelzésben csapadék és csapadékesély van.
- 💨 **Az órás szélsebességet és -irányt az API adja.**
- ⚠️ **Színes riasztások:** ezeket a `current_weather` API `alert.now` és `alert.today` mezőiből olvassa az integráció. Hibás vagy hiányzó riasztásadatnál a riasztásszenzor `unknown`, nem `none`.
### Radarkép adatok egyéni Lovelace-kártyához

Az integráció az Időkép normalizált, cache-elt radarindexét a hitelesítést igénylő `GET /api/idokep/radar` végponton teszi elérhetővé. A válaszban található radar-kép- és WebP-csempe URL-eket az integráció ugyanazon hitelesített HA-végpontra írja át: `GET /api/idokep/radar/tile?path=...`. Az index ötpercenként frissül; a JSON-index legfeljebb 2 MiB, a proxyzott radar-eszközök legfeljebb 4 MiB méretűek lehetnek. Az integráció a Lovelace-kártya JavaScript-erőforrását is kiszolgálja; az erőforrást egyszer hozzá kell adni az irányítópulthoz.

A kártya használatához először állíts be legalább egy Időkép-helyszínt. Ezután:

1. Nyisd meg a **Beállítások → Irányítópultok → Erőforrások → Erőforrás hozzáadása** oldalt.
2. Az URL legyen `/idokep/idokep-radar-card.js`, a típus pedig **JavaScript-modul**. Mentsd el, majd frissítsd a böngészőt.
3. Az irányítópulton válaszd az **Irányítópult szerkesztése → Kártya hozzáadása → Manuális** lehetőséget, és illeszd be:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
```

A kártya nem feltétlenül jelenik meg a vizuális kártyaválasztóban; a **Manuális** lehetőséget használd. A `weather.idokep_erd` értékét cseréld a saját településed weather entitására. Az `entity` megadása nem kötelező; ha beállítod, a kártya jelölőt mutat a térképen.

A `view` beállítás értéke `default` (ez az alapértelmezés, ha elhagyod) vagy `idokep` lehet. Mindkét nézet azonos nagyítást és Magyarország-kivágást használ. Az `idokep` mód sötétített, szürkeárnyalatos OpenStreetMap-alaptérképet, Magyarország-kiemelést és Időkép-vízjelet ad; nem az Időkép saját alaptérképét használja:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
view: idokep
```

A kártya az elmúlt óra radarképeit, lejátszásvezérlőt és az elérhető előrejelzett képkockákat jeleníti meg. A képkockák betöltése után az animáció automatikusan elindul; a lejátszás/szünet gombbal vezérelheted. Az egérgörgő a kurzor alatti pontra nagyít vagy kicsinyít, a térkép jobb felső sarkában lévő `+`/`−` gombok pedig a térkép középpontjára. Nagyítás után húzd a térképet az egérrel vagy érintőképernyőn az ujjaddal a mozgatáshoz. Az alaptérkép az OpenStreetMap, feltüntetése: © OpenStreetMap contributors. A radar adatforrása az Időkép, a HungaroMet és az EUMETNET OPERA, CC BY 4.0 licenc alatt. A helyjelölő koordinátáit az integráció a település hozzáadásakor vagy újrakonfigurálásakor kéri le; a régi bejegyzéseket egyszer újra kell konfigurálni. Ha nincs használható koordináta, a jelölő rejtve marad.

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
<summary><b>Használható egyszerre a HA-Idokep-pel?</b></summary>

Nem, mert mindkettő ugyanazt az `idokep` azonosítót használja. Lásd: [Átállás a HA-Idokep integrációról](#atallas).

</details>

<details>
<summary><b>Hol van a napi előrejelzés a weather entitás attribútumai között?</b></summary>

A Home Assistant 2024 óta nem tárolja attribútumként. A `weather.get_forecasts` művelettel kérhető le, lásd: [Előrejelzés lekérése](#elorejelzes).

</details>

<details>
<summary><b>Miért nem frissül gyakrabban?</b></summary>

Az integráció kíméli az idokep.hu-t: 20 percenként, egyértelmű azonosítóval (User-Agent) kér adatot.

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
