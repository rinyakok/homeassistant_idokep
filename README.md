<div align="center">

<img src="https://raw.githubusercontent.com/rinyakok/homeassistant_idokep/main/custom_components/idokep/idokep.png" alt="Időkép" width="120">

# Időkép Weather for Home Assistant

**Weather, forecasts and weather alerts from [idokep.hu](https://www.idokep.hu) for places in Hungary**

[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5?logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz)
[![Release](https://img.shields.io/github/v/release/rinyakok/homeassistant_idokep?logo=github)](https://github.com/rinyakok/homeassistant_idokep/releases)
[![CI](https://github.com/rinyakok/homeassistant_idokep/actions/workflows/ci.yml/badge.svg)](https://github.com/rinyakok/homeassistant_idokep/actions/workflows/ci.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.11%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io)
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
| 🌡️ **Sensors** | Temperature, condition (also as the Hungarian text), sunrise, sunset, warning forecast; short text forecast is temporarily disabled |
| ⚠️ **Weather alerts** | Any alert, plus yellow, orange and red alert sensors with details |
| ⛈️ **Storm warning** | Thunderstorm forecast for the current or next hour |
| 📍 **Many places** | Any number of places, one device per place |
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
2. Type the place name as written on idokep.hu, e.g. **Pécs**. Accents are optional: `erd` is saved as `Érd`.
3. Add more places the same way.

- 🔧 **Options** (gear icon): daily forecast of 15 days (default) or 21 days.
- ✏️ **Reconfigure** changes the place; entity IDs stay the same.

### 🧩 Entities (for a place called Érd)

| Entity | Description |
|---|---|
| 🌦️ `weather.idokep_erd` | Current weather; daily and hourly forecast via `weather.get_forecasts` |
| 🌡️ `sensor.idokep_erd_temperature` | Temperature (°C) |
| ☁️ `sensor.idokep_erd_condition` | Condition, e.g. `rainy` |
| 🇭🇺 `sensor.idokep_erd_condition_hungarian` | Hungarian condition label, e.g. "erősen felhős" |
| 📝 `sensor.idokep_erd_short_forecast` | Temporarily disabled; entity is retained for compatibility |
| 🌅 `sensor.idokep_erd_sunrise` / 🌇 `_sunset` | Today's sunrise and sunset |
| 📅 `sensor.idokep_erd_warning_forecast` | Today's warning note, e.g. "Szeles nap"; all days in the `days` attribute |
| ⚠️ `binary_sensor.idokep_erd_weather_alert` | Any weather alert; details in the attributes |
| 🟡 🟠 🔴 `binary_sensor.idokep_erd_yellow_alert` / `_orange_alert` / `_red_alert` | Alert of that level |
| ⛈️ `binary_sensor.idokep_erd_storm_in_the_next_hour` | Thunderstorm in the current or next hour |
| 🔌 `binary_sensor.idokep_erd_connection` | Diagnostic: off when idokep.hu can't be reached |

Entity IDs follow the Home Assistant language at the time the entity is created. The examples are for English.

### 🔄 Switching from FabianGabor/HA-Idokep

Both use the `idokep` domain, so only one can be installed.

- **Home Assistant 2026.11 or newer** (HACS is now the built-in **Marketplace**): the Marketplace removes HA-Idokep only together with its integration entries. Write down your old entity IDs, use **Delete and uninstall** on HA-Idokep, install this integration, restart, add your places again, then rename the new entities to the old entity IDs. History and long-term statistics continue under the old IDs.
- **Older Home Assistant with HACS:** remove HA-Idokep in HACS but **keep its integration entries**, install this integration and restart. The entries are taken over and the entity IDs stay the same.

➡️ [Step-by-step guide (Hungarian)](#atallas)

### 🚧 Limits

Current temperature, condition, sunrise/sunset, resolved place name, hourly/daily forecasts and coloured alerts use the Időkép Android app's API. The short text forecast is temporarily disabled, but its entity is retained for compatibility. The API provides up to 21 daily forecasts and does not provide daily precipitation amounts. Changes to the API can affect the relevant data; problems are logged. 🐞 Please report missing sky mappings or other problems in the [issue tracker](https://github.com/rinyakok/homeassistant_idokep/issues).

### Radar data for custom Lovelace cards

The integration exposes the cached, normalized Időkép radar index at the authenticated `GET /api/idokep/radar` endpoint. Radar images and WebP tiles in that response are rewritten to the authenticated same-origin `GET /api/idokep/radar/tile?path=...` proxy, so the included custom card can display them without making cross-origin requests. The index refreshes every five minutes; index responses are limited to 2 MiB and proxied radar assets to 4 MiB. The card resource is served by the integration and can be added to a dashboard as described below.

After adding an Időkép location, add the card resource under **Settings → Dashboards → Resources** as a **JavaScript module** with URL `/idokep/idokep-radar-card.js`. Then add this card to a dashboard:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
```

The `view` option accepts `default` (the existing fixed view, also the default when omitted) or `idokep` (fit to the same Hungary bounds as Időkép's radar page):

```yaml
type: custom:idokep-radar
view: idokep
```

The card shows the latest hour of radar observations, playback controls, and available forecast frames. OpenStreetMap provides the background map; the card includes map attribution and an Időkép data-provider link. The `idokep` view also uses a subdued, highlighted Hungary map and the Időkép wordmark watermark.
Set the optional `entity` to an Időkép weather entity to show its configured location on the map. Coordinates are fetched and saved when adding or reconfiguring a location; existing entries need to be reconfigured once to populate them. They are not fetched during normal weather updates or Home Assistant restarts. If the location page has no usable coordinates, the marker remains hidden.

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
| 🌡️ **Szenzorok** | Hőmérséklet, időjárási állapot (az idokep.hu magyar szövegével is), napkelte, napnyugta, figyelmeztető előrejelzés; a rövid szöveges előrejelzés ideiglenesen kikapcsolva |
| ⚠️ **Riasztások** | Bármilyen riasztás, valamint sárga, narancs és piros riasztás szenzor, részletekkel |
| ⛈️ **Zivatar** | Zivatar az aktuális vagy a következő órában |
| 🔌 **Kapcsolat** | Jelzi, ha az idokep.hu nem érhető el |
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
2. Add meg a település nevét úgy, ahogy az idokep.hu-n szerepel. Például **Pécs** (`https://www.idokep.hu/idojaras/Pécs`).
3. További településekhez ismételd meg.

> [!TIP]
> Az ékezet elhagyható: az `erd` is Érdet jelenti. Az integráció az idokep.hu írásmódját menti el.

> [!WARNING]
> Ha az idokep.hu nem ismeri a nevet, **Budapestet mutatja helyette**. Ilyenkor a beállítás hibát jelez („Ezt a települést az idokep.hu nem ismeri, helyette ezt mutatja: Budapest”), így nem kapsz véletlenül budapesti adatokat.

- 🔧 **Beállítások (fogaskerék):** a napi előrejelzés lehet 15 napos (alapértelmezett) vagy 21 napos.
- ✏️ **Helyszín módosítása:** az integráció bejegyzésénél válaszd az **Újrakonfigurálás** pontot. Az entitásazonosítók nem változnak, így a vezérlőpultok és az automatizálások tovább működnek.

<a id="entitasok"></a>

### 🧩 Entitások

Egy „Érd” nevű helyszínnél, angol nyelvű Home Assistantben:

| Entitás | Leírás |
|---|---|
| 🌦️ `weather.idokep_erd` | Aktuális időjárás, napi és óránkénti előrejelzés |
| 🌡️ `sensor.idokep_erd_temperature` | Aktuális hőmérséklet (°C) |
| ☁️ `sensor.idokep_erd_condition` | Aktuális állapot Home Assistant formában (pl. `rainy`, `partlycloudy`) |
| 🇭🇺 `sensor.idokep_erd_condition_hungarian` | Aktuális állapot magyar megnevezése (pl. „erősen felhős”) |
| 📝 `sensor.idokep_erd_short_forecast` | Ideiglenesen kikapcsolva; az entitás a kompatibilitás miatt megmarad |
| 🌅 `sensor.idokep_erd_sunrise` / 🌇 `_sunset` | Mai napkelte és napnyugta |
| 📅 `sensor.idokep_erd_warning_forecast` | A mai figyelmeztetés (pl. „Szeles nap”); az összes nap a `days` attribútumban |
| ⚠️ `binary_sensor.idokep_erd_weather_alert` | Bekapcsol, ha az idokep.hu bármilyen színes riasztást mutat |
| 🟡 🟠 🔴 `binary_sensor.idokep_erd_yellow_alert` / `_orange_alert` / `_red_alert` | Bekapcsol, ha van ilyen szintű riasztás |
| ⛈️ `binary_sensor.idokep_erd_storm_in_the_next_hour` | Bekapcsol, ha az aktuális vagy a következő órára zivatart jeleznek |
| 🔌 `binary_sensor.idokep_erd_connection` | Kikapcsol, ha az idokep.hu nem érhető el (diagnosztikai) |

> [!NOTE]
> Az entitásazonosítók a Home Assistant nyelvét követik az entitás létrehozásakor. Magyar nyelvnél például `sensor.idokep_erd_napkelte` lesz. A pontos azonosítót az entitás beállításainál látod.

A **weather entitás** további attribútumai: `short_forecast` (jelenleg `null`), `precipitation` és `precipitation_probability` (a következő óra csapadéka mm-ben és csapadékesélye %-ban).

<a id="riasztasok"></a>

### ⚠️ Riasztások

Az idokep.hu kétféle figyelmeztetést mutat:

#### 🟡 🟠 🔴 Színes riasztások

Az API a riasztásokat az `alert.now` (jelenleg aktív) és az `alert.today` (a mai napra) listában adja meg. A `level` értéke `0` esetén nincs riasztás, `1` sárga, `2` narancssárga, `3` vörös. Ezeket a `weather_alert` és a szintenkénti szenzorok jelzik. Az azonos típusú és szintű riasztások egyesítve jelennek meg; a `periods` attribútum tartalmazza a `now` és/vagy `today` értéket.

| Attribútum (`weather_alert`) | Jelentés |
|---|---|
| `alert_count` | A riasztások száma |
| `yellow_alerts`, `orange_alerts`, `red_alerts` | Szintenkénti darabszám |
| `alerts` | Lista, elemenként `level` (szint), `type` (típus), `description`, `icon_url` és `periods` |

A szintenkénti szenzorok attribútumai: `alert_count` és `alerts`.

A `type` értékei közé tartozik: 💨 `wind` (szél), ⛈️ `thunderstorm` (zivatar), 🌧️ `rain` (eső), ❄️ `snow` (hó vagy hófúvás), 🧊 `freezing_rain` (ónos eső), 🌫️ `fog` (köd), 🔥 `heat` (meleg), ❄️ `frost` (fagy). Ismeretlen API-típusnál az integráció `general` típust ad, és naplózza az új kódot.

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

Az Időkép Android-alkalmazás API-ja adja az aktuális hőmérsékletet és állapotot, a riasztásokat, a napkelte/napnyugta adatokat, a településnév feloldását, valamint az órás és napi előrejelzést. A rövid szöveges előrejelzés ideiglenesen kikapcsolva marad, az entitás a kompatibilitás miatt megmarad. Az API legfeljebb 21 napi előrejelzést és nem tartalmaz napi csapadékmennyiséget.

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
<summary><b>⚠️ Riasztás kártya</b> – csak riasztáskor látszik</summary>

```yaml
type: conditional
conditions:
  - condition: state
    entity: binary_sensor.idokep_erd_weather_alert
    state: "on"
card:
  type: markdown
  content: >
    {% for a in state_attr('binary_sensor.idokep_erd_weather_alert', 'alerts') %}
    **{{ a.description }}**
    {% endfor %}
```

</details>

<a id="automatizalas"></a>

### 🤖 Automatizálás példák

<details>
<summary><b>🟠 🔴 Értesítés narancs vagy piros riasztásnál</b></summary>

```yaml
alias: Időjárási riasztás
triggers:
  - trigger: state
    entity_id:
      - binary_sensor.idokep_erd_orange_alert
      - binary_sensor.idokep_erd_red_alert
    to: "on"
actions:
  - action: notify.notify
    data:
      message: >
        {{ state_attr(trigger.entity_id, 'alerts')
           | map(attribute='description') | join(', ') }}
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
- a zivatar és a kapcsolat szenzor,
- a riasztás szenzorok (`weather_alert`, `alert_yellow`, `alert_orange`, `alert_red`), ugyanazokkal az attribútumokkal.

🆕 Új entitásként jelenik meg a figyelmeztető előrejelzés (`warning_forecast`).

Ha valami mégsem jelenik meg, nézd meg a **Beállítások → Rendszer → Naplók** oldalt, és [jelezd a hibát](https://github.com/rinyakok/homeassistant_idokep/issues).

<a id="korlatok"></a>

### 🚧 Korlátok

- 🌐 **Az aktuális hőmérsékletet és állapotot, a riasztásokat, a napkelte/napnyugta adatokat, a településnév feloldását, valamint az órás és napi előrejelzést az Időkép Android-alkalmazás API-ja adja.** A rövid szöveges előrejelzés ideiglenesen ki van kapcsolva. A nem ismert `sky` kódok naplózódnak; kérjük, jelentsd őket a [hibajegykezelőben](https://github.com/rinyakok/homeassistant_idokep/issues). Az API legfeljebb 21 napot és nem tartalmaz napi csapadékmennyiséget.
- ⏱️ **Frissítés 20 percenként**, településenként két API-kérés. A zivatar szenzor is ilyenkor frissül.
- 🇭🇺 **Csak magyarországi települések**, és csak azok, amelyeket az idokep.hu ismer.
- 💧 **Páratartalom, légnyomás és aktuális szél nincs.** Napi csapadékmennyiség sem érkezik az API-ból; az órás előrejelzésben csapadék és csapadékesély van.
- 💨 **Az órás szélsebességet és -irányt az API adja.**
- ⚠️ **Színes riasztások:** ezeket a `current_weather` API `alert.now` és `alert.today` mezőiből olvassa az integráció.

### Radarkép adatok egyéni Lovelace-kártyához

Az integráció az Időkép normalizált, cache-elt radarindexét a hitelesítést igénylő `GET /api/idokep/radar` végponton teszi elérhetővé. A válaszban található radar-kép- és WebP-csempe URL-eket az integráció ugyanazon hitelesített HA-végpontra írja át: `GET /api/idokep/radar/tile?path=...`. Az index ötpercenként frissül. Az integráció a Lovelace-kártya JavaScript-erőforrását is kiszolgálja; az erőforrást egyszer hozzá kell adni az irányítópulthoz.

A kártya használatához először adj hozzá egy Időkép-helyszínt. Ezután a **Beállítások → Irányítópultok → Erőforrások** oldalon adj hozzá egy **JavaScript-modul** erőforrást `/idokep/idokep-radar-card.js` URL-lel. Az irányítópulthoz ezt a kártyát add hozzá:

```yaml
type: custom:idokep-radar
entity: weather.idokep_erd
```

Alapértelmezés szerint a kártya megtartja a korábbi, fix nézetet. Ha az Időkép radartérképéhez hasonlóan Magyarországra szeretnéd illeszteni a térképet, add meg a `view: idokep` beállítást:

```yaml
type: custom:idokep-radar
view: idokep
```

A kártya az elmúlt óra radarképeit, lejátszásvezérlőt és az elérhető előrejelzett képkockákat jeleníti meg. Az alaptérkép OpenStreetMap, a kártya feltünteti a térképadat és a radarinformáció szolgáltatóját is. Az `idokep` nézet visszafogottabb, Magyarországot kiemelő alaptérképet és Időkép-vízjelet használ.
Az `entity` beállítással megadható a település Időkép weather entitása (például `weather.idokep_erd`); a kártya az entitás koordinátáinál helyjelölőt jelenít meg. A koordinátát az integráció a település hozzáadásakor vagy újrakonfigurálásakor olvassa ki és elmenti; a már meglévő bejegyzéseket egyszer újra kell konfigurálni. Normál időjárás-frissítéskor és HA-újraindításkor nem kérdezi le újra. Ha a településoldalról nem olvasható ki koordináta, a jelölő rejtve marad.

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
