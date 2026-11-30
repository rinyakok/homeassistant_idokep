# Időkép Android alkalmazás – API-leltár

**Vizsgálat dátuma:** 2026-11-27<br>
**Vizsgált alkalmazás:** Időkép Android APK 4.5.2<br>
**Módszer:** statikus APK-vizsgálat és a JADX-val dekompilált Retrofit-interfészek, válaszmodellek és kapcsolódó adatleképezések elemzése.

> Ez a dokumentum az APK-ban talált API-felületet írja le, nem hivatalos vagy garantált API-specifikáció. A végpontok és válaszok a szerveroldalon változhatnak. A dinamikus `@Url`-es kérések végső URL-je csak futás közben, a hívó kód vagy a szerver által adott adatok alapján határozható meg.

## Alapcím

A Retrofit alapcíme:

```text
https://androidapi.idokep.hu/api/
```

Az alábbi rögzített útvonalak ehhez az alapcímhez relatívak, kivéve ahol teljes URL szerepel. Az APK-ban **27 rögzített útvonal** található az `/api/` alatt, továbbá egy külön hirdetési JSON-végpont. A lista a megtalált Retrofit-interfészeket és azok deklarált metódusait fedi le.

## Időjárás, előrejelzés és pollen

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `GET` | `/weather/{city}/` | `city` útvonalparaméter | `WeatherApiResponse` |
| `GET` | `/current_weather/{city}/` | `city` útvonalparaméter | `LocalWeatherResponse` |
| `GET` | `/radar/{city}` | `city` útvonalparaméter | `LiveRadarResponse` |

### Pollenadat

A `GET /weather/{city}/` válaszában opcionális `pollen` objektum található; önálló `/pollen` végpont nem szerepel az APK Retrofit-interfészei között. A modell mezői:

```text
pollen
├── title: string
├── desc: string
└── stations[]
    ├── pollen: string
    └── value: string
```

Az alkalmazás a pollen címet és leírást, valamint az egyes állomási `pollen`/`value` adatpárokat a helyi időjárási adatbázisba képezi le. Ez bizonyítja, hogy az alkalmazás a pollenadatot az időjárási válasz részeként kezeli; nem bizonyítja, hogy minden településhez vagy minden időpontban érkezik ilyen mező.

### API-riasztások

A `GET /current_weather/{city}/` válasz `alert.now` és `alert.today` listái riasztástípusonként `{ "type": "...", "level": 0..3 }` rekordokat tartalmaznak. A `0` a riasztás hiányát jelenti; az integráció az ismert kilenc API-típushoz akkor is létrehoz szenzort, ha egyik időszakban sincs aktív riasztás.

Az integráció típusonként külön szenzort ad hozzá. Az állapot a `now` és `today` közül a magasabb szintet jelzi (`none`, `yellow`, `orange`, `red`); az attribútumokban a `now_level` és `today_level` külön-külön is elérhető, numerikusan `0`–`3` között. A `level` attribútum a két időszak legmagasabb numerikus szintje, a `periods` pedig az aktív időszakokat sorolja fel.

| API `type` | Szenzor jelentése |
|---|---|
| `zivatar` | zivatar |
| `szel` | szél |
| `eso` | eső |
| `onoseso` | ónos eső |
| `hofuvas` | hófúvás |
| `ho` | hó |
| `kod` | köd |
| `fagy` | fagy |
| `meleg` | meleg |

## Településkeresés és -feloldás

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `POST` | `/closest_city/` | `ClosestCityRequest` JSON-body | `ClosestCityResponse` |
| `GET` | `/cities_coord/{query}/` | `query` útvonalparaméter | `CitySearchResponse` |
| `POST` | `/city/` | `CityLocationResolverRequest` JSON-body | `CityLocationResolverResponse` |

Az integráció település-koordináták lekérésére a `POST /city/` végpontot használja. A kérés body-ja `{"city": "<település>"}`, a válasz `city.latitude` és `city.longitude` mezőit olvassa. A koordinátát a konfigurációs bejegyzés menti; normál induláskor nem kérdezi le újra, csak új település felvételekor vagy újrakonfiguráláskor.

## Állomásmérések és vízhőmérséklet

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `POST` | `/station_measurements/` | `TemperatureStationRequest` JSON-body | `TemperatureStationResponse` |
| `GET` | `/station_measurements/&user={user}&fields={fields}` | `user` és `fields` az APK-ban `@Path`-paraméterként szerepel | `WeatherStationResponse` |

A második állomásútvonalat pontosan az APK annotációja szerint tüntettem fel. Szokatlan, hogy az útvonalban `&user=...&fields=...` szerepel, miközben a két helyettesítő `@Path`, nem pedig `@Query` paraméterként van deklarálva.

Az APK állomásadatokat lekérő kódja ezt a mezőlistát használja:

```text
hom,p,szelirany,szelero,szellokes,rh,csap1,csap24
```

Az integráció állomás-config flow-ja a `POST /station_measurements/` kérést használja `{"user": "<Időkép user>", "fields": "hom"}` body-val az állomás feloldására. A feltárt APK-modell és a kipróbált válasz egyetlen állomásobjektumot ad vissza felhasználónként; a `data` lista mérési idősor, nem állomáslista. A flow az API által talált állomást választólistában jeleníti meg, majd eltárolja a usert és az állomásazonosítót.

Az élő `GET` végpont válasza a település- és állomásmetaadatokat (`helyseg`, `fullnev`, `honlap`, `id`, `cam_jog`), valamint egy `data` tömböt ad. A tömb időbélyeggel ellátott mérési rekordokat tartalmaz; a legfrissebb adat a legnagyobb `timestamp` értékű rekordból olvasható ki.

Az integráció a mentett user azonosítóval 10 percenként kéri le a mezőlistában szereplő mérési adatokat, és a legnagyobb időbélyegű rekord értékeit teszi elérhetővé állomási szenzorokként.

Az időbélyeg feldolgozásakor az integráció nemnegatív egész Unix-másodpercet
fogad el (egész számként vagy számjegyeket tartalmazó szövegként), és kihagyja
a tört, nem numerikus, illetve a dátumként nem reprezentálható értékeket.

| API-mező | Jelentés | Példaérték egy visszakapott rekordban | APK-válaszmodell |
|---|---|---:|---|
| `hom` | hőmérséklet | `-0.16` | `temperature` |
| `p` | légnyomás | `1011.79` | `airPressure` |
| `szelirany` | szélirány | `269` | `windDirection` |
| `szelero` | szélerő | `2.22222` | A kérés és az élő nyers válasz tartalmazza; a típusos válaszmodellben nincs hozzá külön mező |
| `szellokes` | széllökés | `4.44444` | A modell `windSpeed` néven képezi le |
| `rh` | relatív páratartalom | `90.9` | `relativeHumidity` |
| `csap1` | csapadékintenzitás | `0` | `rainIntensity` |
| `csap24` | 24 órás csapadék | `9` | `dailyRain` |

A `szellokes` mező `windSpeed` névre térképezése eltérés a mező magyar jelentéséhez képest; a nyers válaszban a `szelero` és a `szellokes` külön értékként szerepel. Az APK-ban nem találtam harmatpont-mezőt sem a kérés mezőlistájában, sem a típusos állomás-válaszmodellben.

Példa egy tényleges mérési rekordra a tesztválaszból (nem feltétlenül a legfrissebb adat):

```json
{
  "timestamp": 1795707388,
  "hom": -0.16,
  "p": 1011.79,
  "szelirany": 269,
  "szelero": 2.22222,
  "szellokes": 4.44444,
  "rh": 90.9,
  "csap1": 0,
  "csap24": 9
}
```

Az APK `WeatherStationDataResponse` típusos modellje leképezi a fenti mezőket a `szelero` kivételével; a nyers API-válaszban azonban a `szelero` is jelen van. A dokumentált modellből a mértékegységek nem állapíthatók meg.

A vízhőmérsékleti kérés dinamikus:

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `GET` | `@Url` – futás közben megadott URL | teljes URL string | `WaterTemperatureResponse` |

## Térképek és térképi adatok

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `GET` | `/maps_int/` | — | `InternationalMapsResponse` |
| `GET` | `/maps` | — | `MapsResponse` |
| `GET` | `/globalHoterkep/` | `a`, `b`, `c`, `d` query-paraméterek | `MapOverlayResponse` |
| `GET` | `/globalIdokep/` | `a`, `b`, `c`, `d` query-paraméterek | `MapOverlayResponse` |
| `GET` | `@Url` – futás közben megadott URL | teljes URL string | `TransparentImageApiResponse` |

A két `global...` metódus paraméternevei a forrásban `west`, `south`, `east`, `north`; ezek rendre az `a`, `b`, `c`, `d` query-kulcsokat kapják. Az `@Url`-es térképkérés nem rögzített útvonal, ezért az interfészből önmagában nem állapítható meg a pontos URL.

## Kamerák, hírek, történetek és képtár

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `GET` | `/cameras/` | — | `CameraListResponse` |
| `POST` | `/camera_details/` | kameraadatokat tartalmazó JSON-body | `CameraDetailResponse` |
| `GET` | `/news/` | — | `NewsResponse` |
| `GET` | `/stories/` | `user`, `location` query-paraméterek | `StoryResponse` |
| `GET` | `/photos/` | — | `GalleryResponse` |
| `POST` | `/photo_report/` | `GalleryItemRequest` JSON-body | üres (`Unit`) válasz |
| `POST` | `/photo_like/` | `GalleryItemRequest` JSON-body | üres (`Unit`) válasz |

## Észlelés- és fotóbeküldés

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `POST` | `/sight_report/` | `CognitionReportRequest` JSON-body | `CognitionReportResponse` |
| `POST` | `/sight_lists/` | `CognitionListRequest` JSON-body és `Cache-Control` fejléc | `CognitionListResponse` |
| `POST` | `/sight_send/` | `SendCognitionRequest` JSON-body | `CognitionResultResponse` |

A videófeltöltés külön, dinamikus URL-es multipart-kérés:

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `POST` | `@Url` – futás közben megadott URL | multipart fájl és query-paraméterek: `title`, `lang`, `sky_type`, `username`, `password`, `comment`, `latitude`, `longitude` | `CognitionResultResponse` |

## Felhasználói fiók

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `POST` | `/sight_login/` | `LoginRequest` JSON-body | `LoginResponse` |
| `POST` | `/lostpass/` | `ForgotPasswordRequest` JSON-body | `ForgotPasswordResponse` |
| `POST` | `/sight_registration/` | `RegistrationRequest` JSON-body | `RegistrationResponse` |

## Push és nowcast

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `POST` | `/android_push/` | `PushRequest` JSON-body | `PushResponse` |
| `POST` | `/nowcast/` | `NowCastApiRequest` JSON-body | `Map<String, Integer>` |

## Hirdetési adat

Ez a kérés a `/api/` alapcímen kívülre mutat:

| HTTP | URL | Válasz |
|---|---|---|
| `GET` | `https://androidapi.idokep.hu/rss/android_ads.json` | `AdvertResponse` |

## Dinamikus fájlletöltés

| HTTP | Útvonal | Kérés | Válasz |
|---|---|---|---|
| `GET` | `@Url` – futás közben megadott URL | teljes URL string; streamelt válasz | `Response<ResponseBody>` |

## Pollen- és szmogtérkép: mit támaszt alá az APK?

- **Pollenadat az időjárási API-ban van:** a `weather/{city}/` válaszmodell tartalmazza az opcionális `pollen` objektumot, és az alkalmazás ezt adatbázisba menti.
- **Külön pollen API-t nem találtam:** nincs külön rögzített pollenútvonal a Retrofit-interfészek között. Az Időkép [pollenoldalának](https://www.idokep.hu/pollen) térképi megjelenítése ettől különálló; a korábbi webes vizsgálat kép- és HTML-alapú térképi megjelenítést jelzett.
- **Külön szmog API-t nem találtam:** nincs rögzített `smog` vagy `szmog` útvonal, illetve név szerint azonosítható szmog-válaszmodell. Az APK a szmog menüpontot belső térképnavigációként kezeli (`SMOG_MAP_ID = 7`), nem egyszerű WebView-hivatkozásként. Elképzelhető, hogy az általános térképvégpontok vagy dinamikus URL-ek közvetítenek térképréteget, de a statikus interfészekből ez nem igazolható.
- **Webes szmogadat külön forrásból:** az Időkép [szmogtérképén](https://www.idokep.hu/szmog) a korábbi webes vizsgálat `window.szmogTerkepek` nevű beágyazott tömböt talált állomásazonosítókkal, koordinátákkal, település- és állomásnevekkel, mérési idővel, PM10-, esetenként PM2.5-adatokkal és forrással. Ez nem az APK-ban feltárt, dokumentált natív JSON-végpont.

**Következtetés:** pollenadat kinyeréséhez elsőként a `GET /api/weather/{city}/` válasz `pollen` mezőjét érdemes vizsgálni. Szmogadat API-alapú integrálásához az APK statikus végpontlistája önmagában nem elegendő; a webes térkép adatbetöltését vagy a dinamikus térkép-URL-ek hívási útját külön kell elemezni.

## További, nem a Retrofit API-katalógusba sorolt URL-ek

Az APK-ban webes tartalomra mutató URL-ek is vannak, például a percről percre oldal, a friss képek albuma, illetve az égkép lekérésére használt `https://www.idokep.hu/getEgkep.php?time=...` sablon. Ezeket nem vettem fel a fenti JSON/API-végpontlistába. A külső SDK-k (például hirdetési és analitikai SDK-k) saját hálózati kérései szintén kívül esnek az Időkép alkalmazás Retrofit API-leltárának hatókörén.
