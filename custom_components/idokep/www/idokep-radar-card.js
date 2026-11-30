const IDOKEP_RADAR_BOUNDS = {
  west: 16.11,
  south: 45.74,
  east: 22.9,
  north: 48.59,
};
const MIN_MAP_ZOOM = 2;
const MAX_MAP_ZOOM = 19;
const RADAR_COUNTRY_MASK_URL =
  "/api/idokep/radar/tile?path=%2Fassets%2Fradarterkep%2Fhungary-inverse.geojson";

class IdokepRadarCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._frames = [];
    this._forecast = false;
    this._frameIndex = 0;
    this._autoPlay = true;
    this._playing = false;
    this._timer = null;
    this._zoomOffset = 0;
    this._panX = 0;
    this._panY = 0;
    this._basePanX = 0;
    this._basePanY = 0;
    this._layerPanX = 0;
    this._layerPanY = 0;
    this._objectUrls = new Map();
    this._urlOrder = [];
    this._coverageUrls = new Map();
    this._coverageSignature = "";
    this._countryRings = null;
    this._countryOutline = null;
    this._boundaryError = "";
    this._resizeObserver = null;
    this._frameRenderId = 0;
  }

  setConfig(config) {
    const unknownOptions = Object.keys(config || {}).filter(
      (key) => !["entity", "type", "view"].includes(key),
    );
    if (unknownOptions.length) {
      throw new Error(
        `Unsupported Időkép radar card option(s): ${unknownOptions.join(", ")}.`,
      );
    }
    const view = config?.view || "default";
    if (view !== "default" && view !== "idokep") {
      throw new Error(
        `Unsupported Időkép radar view "${view}". Use "default" or "idokep".`,
      );
    }
    if (
      config?.entity !== undefined &&
      (typeof config.entity !== "string" ||
        !/^[a-z0-9_]+\.[a-z0-9_]+$/.test(config.entity))
    ) {
      throw new Error('The Időkép radar "entity" must be a Home Assistant entity ID.');
    }
    this._config = { entity: config?.entity, view };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._drawLocationMarker();
    if (!this._loaded) {
      this._loaded = true;
      this._refresh();
    }
    this._startRefreshTimer();
  }

  connectedCallback() {
    this._startRefreshTimer();
    if (this._map && !this._resizeObserver) {
      this._observeMap();
    }
    if (this._data && this._autoPlay && !this._playing) {
      this._showFrameAndMaybePlay();
    }
  }

  disconnectedCallback() {
    this._stop();
    if (this._refreshTimer) {
      window.clearInterval(this._refreshTimer);
      this._refreshTimer = null;
    }
    this._resizeObserver?.disconnect();
    this._resizeObserver = null;
    for (const objectUrl of this._objectUrls.values()) URL.revokeObjectURL(objectUrl);
    for (const objectUrl of this._coverageUrls.values()) URL.revokeObjectURL(objectUrl);
    this._objectUrls.clear();
    this._coverageUrls.clear();
    this._urlOrder = [];
  }

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, rows: 7, min_rows: 5 };
  }

  _startRefreshTimer() {
    if (this._hass && !this._refreshTimer) {
      this._refreshTimer = window.setInterval(
        () => this._refresh(),
        5 * 60 * 1000,
      );
    }
  }

  async _refresh() {
    if (!this._hass) return;
    try {
      const response = await this._fetch("/api/idokep/radar");
      if (!response.ok) {
        throw new Error(`Radar API returned HTTP ${response.status}`);
      }
      const data = await response.json();
      const coverageSignature = JSON.stringify(data.coverage || {});
      if (coverageSignature !== this._coverageSignature) {
        for (const objectUrl of this._coverageUrls.values()) {
          URL.revokeObjectURL(objectUrl);
        }
        this._coverageUrls.clear();
        this._coverageSignature = coverageSignature;
      }
      this._data = data;
      this._frames = (this._data.frames || []).slice(-13);
      this._forecast = false;
      this._frameIndex = Math.max(0, this._frames.length - 1);
      if (!this._countryRings) {
        try {
          await this._loadCountryBoundary();
          this._boundaryError = "";
        } catch (error) {
          this._boundaryError = this._t("boundaryError");
          console.error("Unable to load Hungary boundary for Időkép radar", error);
        }
      }
      this._render();
    } catch (error) {
      this._render(error.message || this._t("noData"));
    }
  }

  async _fetch(url) {
    const token = this._hass?.auth?.data?.access_token;
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    return fetch(url, { headers, credentials: "same-origin" });
  }

  _currentFrames() {
    return this._forecast ? (this._data?.forecast || []) : this._frames;
  }

  async _loadCountryBoundary() {
    const response = await this._fetch(RADAR_COUNTRY_MASK_URL);
    if (!response.ok) {
      throw new Error(`Radar boundary returned HTTP ${response.status}`);
    }
    const geojson = await response.json();
    this._countryRings = (geojson.features || []).flatMap((feature) =>
      feature.geometry?.type === "Polygon"
        ? feature.geometry.coordinates
        : [],
    );
    this._countryOutline = this._countryRings.reduce(
      (largest, ring) =>
        ring.length > (largest?.length || 0) ? ring : largest,
      null,
    );
    if (!this._countryOutline || this._countryOutline.length <= 10) {
      this._countryRings = null;
      this._countryOutline = null;
      throw new Error("Radar boundary contains no Hungary polygon");
    }
  }

  _t(key) {
    const language = (this._hass?.locale?.language || "hu").split("-")[0];
    const strings = {
      hu: {
        title: "Időkép radarkép",
        loading: "Betöltés…",
        observed: "Mérések",
        forecast: "Előrejelzés",
        play: "Lejátszás",
        pause: "Szünet",
        latest: "Most",
        zoomControls: "Térkép nagyítása",
        zoomIn: "Nagyítás",
        zoomOut: "Kicsinyítés",
        map: "Időkép radartérkép",
        provider: "Adatforrások:",
        basemap: "Alaptérkép:",
        license: "Licenc:",
        noData: "Nem sikerült betölteni a radart.",
        imageError: "A radarkép nem érhető el.",
        boundaryError: "Az országhatár-maszk nem érhető el.",
        locationMarker: "Beállított település",
      },
      en: {
        title: "Időkép radar",
        loading: "Loading…",
        observed: "Observations",
        forecast: "Forecast",
        play: "Play",
        pause: "Pause",
        latest: "Latest",
        zoomControls: "Map zoom",
        zoomIn: "Zoom in",
        zoomOut: "Zoom out",
        map: "Időkép radar map",
        provider: "Data sources:",
        basemap: "Base map:",
        license: "License:",
        noData: "Could not load radar data.",
        imageError: "Radar image is unavailable.",
        boundaryError: "The country boundary mask is unavailable.",
        locationMarker: "Configured location",
      },
    };
    return strings[language]?.[key] || strings.hu[key] || key;
  }

  _activeFrame() {
    const frames = this._currentFrames();
    return frames[Math.min(this._frameIndex, Math.max(0, frames.length - 1))];
  }

  async _imageUrl(path) {
    if (!path) return null;
    if (this._objectUrls.has(path)) return this._objectUrls.get(path);
    const response = await this._fetch(path);
    if (!response.ok) throw new Error(`Radar image returned HTTP ${response.status}`);
    const objectUrl = URL.createObjectURL(await response.blob());
    this._objectUrls.set(path, objectUrl);
    this._urlOrder.push(path);
    while (this._urlOrder.length > 6) {
      const expiredPath = this._urlOrder.shift();
      URL.revokeObjectURL(this._objectUrls.get(expiredPath));
      this._objectUrls.delete(expiredPath);
    }
    return objectUrl;
  }

  async _coverageImageUrl(path) {
    if (!path) return null;
    if (this._coverageUrls.has(path)) return this._coverageUrls.get(path);
    const response = await this._fetch(path);
    if (!response.ok) {
      throw new Error(`Radar coverage returned HTTP ${response.status}`);
    }
    const objectUrl = URL.createObjectURL(await response.blob());
    this._coverageUrls.set(path, objectUrl);
    return objectUrl;
  }

  async _showFrame() {
    if (!this._data) return false;
    const frame = this._activeFrame();
    if (!frame) return false;
    const renderId = ++this._frameRenderId;
    try {
      const [coverageImages, images] = await Promise.all([
        Promise.all(
          ["eu", "ce"].map(async (gridName) => {
            const path = this._data.coverage?.[gridName];
            if (!path) return null;
            return {
              gridName,
              src: await this._coverageImageUrl(path),
              grid: this._data.grids[gridName],
            };
          }),
        ),
        Promise.all(
          (this._needsEuGrid() ? ["eu", "ce"] : ["ce"]).map(
            async (gridName) => {
              if (!frame[gridName]) return null;
              return {
                gridName,
                src: await this._imageUrl(frame[gridName]),
                grid: this._data.grids[gridName],
              };
            },
          ),
        ),
      ]);
      if (!this.isConnected || renderId !== this._frameRenderId) return false;
      const coverageLayer = this.shadowRoot.querySelector(".coverage-layers");
      const layer = this.shadowRoot.querySelector(".radar-layers");
      if (!coverageLayer || !layer) return false;
      coverageLayer.replaceChildren();
      for (const imageInfo of coverageImages) {
        if (!imageInfo) continue;
        const img = document.createElement("img");
        img.alt = "";
        img.draggable = false;
        img.dataset.grid = imageInfo.gridName;
        img.src = imageInfo.src;
        coverageLayer.append(img);
      }
      layer.replaceChildren();
      for (const imageInfo of images) {
        if (!imageInfo) continue;
        const img = document.createElement("img");
        img.alt = "";
        img.draggable = false;
        img.dataset.grid = imageInfo.gridName;
        img.src = imageInfo.src;
        layer.append(img);
      }
      this.shadowRoot.querySelector(".radar-time").textContent =
        this._formatTime(frame.time);
      this.shadowRoot.querySelector(".map-timestamp").textContent =
        this._formatTimestamp(frame.time);
      this.shadowRoot.querySelector(".radar-error").textContent =
        this._boundaryError;
      this.shadowRoot.querySelector(".radar-status").textContent = this._forecast
        ? this._t("forecast")
        : this._t("observed");
      this._positionLayers();
      this._updateControls();
      return true;
    } catch (error) {
      this.shadowRoot.querySelector(".radar-error").textContent =
        error.message || this._t("imageError");
      return false;
    } finally {
      if (renderId === this._frameRenderId) {
        this._updateControls();
      }
    }
  }

  _render(error = "") {
    if (!this.shadowRoot) return;
    this._resizeObserver?.disconnect();
    this._resizeObserver = null;
    const hasData = Boolean(this._data);
    const idokepView = this._config?.view === "idokep";
    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; color:var(--primary-text-color); font-family:var(--paper-font-body1_-_font-family, Roboto, sans-serif); }
        ha-card { display:block; overflow:hidden; border-radius:var(--ha-card-border-radius, 12px); box-shadow:var(--ha-card-box-shadow, 0 2px 8px rgba(0,0,0,.16)); background:var(--ha-card-background, var(--card-background-color, #fff)); }
        .heading { display:flex; align-items:center; gap:10px; padding:14px 16px 10px; }
        .heading-icon { display:block; width:22px; height:22px; color:var(--primary-color, #03a9f4); }
        .title { flex:1; font-size:16px; font-weight:600; }
        .status { padding:4px 8px; border-radius:12px; background:var(--secondary-background-color, #eef2f5); color:var(--secondary-text-color); font-size:11px; }
        .map { position:relative; overflow:hidden; width:100%; height:clamp(280px, 52vw, 520px); background:#dce4e7; isolation:isolate; }
        .map.can-pan { cursor:grab; touch-action:none; }
        .map.dragging { cursor:grabbing; }
        .base, .coverage-layers, .radar-layers { position:absolute; inset:0; overflow:hidden; }
        .base { background:#e8ece8; }
        .base img { position:absolute; width:256px; height:256px; max-width:none; user-select:none; }
        .map.idokep-view .base img { filter:grayscale(1) brightness(.72) contrast(1.08); }
        .coverage-layers img, .radar-layers img { position:absolute; max-width:none; user-select:none; pointer-events:none; }
        .country-highlight { position:absolute; inset:0; width:100%; height:100%; pointer-events:none; }
        .country-mask { position:absolute; inset:0; width:100%; height:100%; pointer-events:none; }
        .location-marker { position:absolute; z-index:4; width:10.5px; height:10.5px; border:1.5px solid #fff; border-radius:50%; background:rgba(3,169,244,.35); box-shadow:0 0 0 1.5px #0288d1, 0 .75px 3.75px rgba(0,0,0,.8); transform:translate(-50%,-50%); pointer-events:none; }
        .location-marker[hidden] { display:none; }
        .controls { display:grid; grid-template-columns:auto 1fr auto; align-items:center; gap:12px; padding:12px 16px 8px; }
        button { border:0; border-radius:8px; padding:8px 11px; background:var(--secondary-background-color, #eef2f5); color:var(--primary-text-color); font:inherit; cursor:pointer; }
        button[aria-pressed="true"], .play { background:var(--primary-color, #03a9f4); color:#fff; }
        .timeline { display:flex; align-items:center; gap:8px; min-width:0; }
        input[type=range] { width:100%; accent-color:var(--primary-color, #03a9f4); }
        .time { min-width:44px; text-align:right; font-size:13px; font-variant-numeric:tabular-nums; }
        .mode { display:flex; justify-content:center; gap:8px; padding:0 12px 10px; }
        .error { min-height:18px; padding:0 16px 4px; color:var(--error-color, #db4437); font-size:12px; }
        .attribution { border-top:1px solid var(--divider-color, rgba(127,127,127,.2)); padding:8px 12px 10px; text-align:center; color:var(--secondary-text-color); font-size:11px; }
        .attribution a { color:var(--primary-color, #03a9f4); text-decoration:none; }
        .attribution a:hover { text-decoration:underline; }
        .map-credit { position:absolute; z-index:2; left:5px; bottom:4px; padding:2px 5px; border-radius:3px; background:rgba(255,255,255,.82); color:#333; font-size:9px; }
        .map-credit a { color:#245b79; text-decoration:none; }
        .map-timestamp { position:absolute; z-index:3; top:12px; left:12px; padding:5px 8px; border-radius:4px; background:rgba(255,255,255,.88); color:#263238; box-shadow:0 1px 4px rgba(0,0,0,.25); font-size:13px; font-weight:600; font-variant-numeric:tabular-nums; pointer-events:none; }
        .zoom-controls { position:absolute; z-index:5; top:12px; right:12px; display:flex; flex-direction:column; gap:4px; }
        .zoom-controls button { width:32px; height:32px; padding:0; border-radius:4px; background:rgba(255,255,255,.92); color:#263238; box-shadow:0 1px 4px rgba(0,0,0,.25); font-size:22px; line-height:1; }
        .zoom-controls button:disabled { opacity:.5; cursor:default; }
        .watermark { position:absolute; z-index:3; right:12px; bottom:10px; display:flex; align-items:center; gap:4px; color:#fff; font-size:19px; font-weight:700; letter-spacing:-.6px; text-shadow:0 1px 4px rgba(0,0,0,.8); opacity:.9; pointer-events:none; }
        .watermark svg { width:24px; height:24px; filter:drop-shadow(0 1px 2px rgba(0,0,0,.65)); }
        .watermark img { display:block; width:106px; height:auto; filter:drop-shadow(0 1px 3px rgba(0,0,0,.8)); }
        @media (max-width:520px) { .map { height:280px; } .controls { gap:7px; padding-left:10px; padding-right:10px; } .mode { padding-bottom:8px; } }
      </style>
      <ha-card>
        <div class="heading">
          <svg class="heading-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M12 12 19 5M12 3v3M21 12h-3M12 21v-3M3 12h3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><circle cx="12" cy="12" r="2" fill="currentColor"/></svg>
          <span class="title">${this._t("title")}</span>
          <span class="status radar-status">${hasData ? this._t("observed") : this._t("loading")}</span>
        </div>
        <div class="map${idokepView ? " idokep-view" : ""}" role="region" aria-label="${this._t("map")}">
          <div class="base"></div>
          <canvas class="country-highlight" aria-hidden="true"></canvas>
          <div class="coverage-layers"></div>
          <div class="radar-layers"></div>
          <canvas class="country-mask" aria-hidden="true"></canvas>
          <div class="location-marker" role="img" aria-label="${this._t("locationMarker")}" hidden></div>
          <div class="map-timestamp" aria-live="polite">--</div>
          <div class="watermark" aria-hidden="true">
            ${idokepView ? '<img src="https://www.idokep.hu/assets/idokep_wordmark_logo_lockup_revD-no-pad-wht.svg" alt="">' : '<svg viewBox="0 0 24 24" focusable="false"><circle cx="12" cy="12" r="5" fill="currentColor"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4.22 4.22l2.12 2.12m11.32 11.32 2.12 2.12m0-15.56-2.12 2.12M6.34 17.66l-2.12 2.12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg><span>időkép</span>'}
          </div>
          <div class="map-credit">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a></div>
          <div class="zoom-controls" role="group" aria-label="${this._t("zoomControls")}">
            <button class="zoom-in" type="button" aria-label="${this._t("zoomIn")}" title="${this._t("zoomIn")}">+</button>
            <button class="zoom-out" type="button" aria-label="${this._t("zoomOut")}" title="${this._t("zoomOut")}">−</button>
          </div>
        </div>
        <div class="controls">
          <button class="play" type="button" aria-label="${this._t("play")}">▶</button>
          <div class="timeline">
            <input type="range" min="0" max="${Math.max(0, this._currentFrames().length - 1)}" value="${this._frameIndex}" aria-label="Radar időpont">
            <span class="time radar-time">--:--</span>
          </div>
          <button class="latest" type="button" aria-label="${this._t("latest")}">${this._t("latest")}</button>
        </div>
        <div class="mode">
          <button class="observed" type="button" aria-pressed="${!this._forecast}">${this._t("observed")}</button>
          <button class="prediction" type="button" aria-pressed="${this._forecast}">${this._t("forecast")}</button>
        </div>
        <div class="error radar-error"></div>
        <div class="attribution">
          ${this._t("provider")}
          <a href="https://www.idokep.hu" target="_blank" rel="noopener noreferrer">Időkép</a>,
          <a href="https://www.met.hu/" target="_blank" rel="noopener noreferrer">HungaroMet</a>,
          <a href="https://www.eumetnet.eu/observations/weather-radar-network/" target="_blank" rel="noopener noreferrer">EUMETNET OPERA</a>.
          ${this._t("basemap")}
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>.
          ${this._t("license")}
          <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>
        </div>
      </ha-card>
    `;
    this._map = this.shadowRoot.querySelector(".map");
    this.shadowRoot.querySelector(".radar-error").textContent = error;
    this._map.addEventListener("load", () => this._positionLayers(), true);
    this._map.addEventListener(
      "wheel",
      (event) => {
        if (event.ctrlKey || event.deltaY === 0) return;
        if (
          event.target instanceof Element &&
          event.target.closest(".zoom-controls, .map-credit")
        ) {
          return;
        }
        event.preventDefault();
        const bounds = this._map.getBoundingClientRect();
        this._zoomBy(event.deltaY < 0 ? 1 : -1, {
          x: event.clientX - bounds.left,
          y: event.clientY - bounds.top,
        });
      },
      { passive: false },
    );
    let drag = null;
    this._map.addEventListener("pointerdown", (event) => {
      if (
        event.button !== 0 ||
        !event.isPrimary ||
        !this._canPan() ||
        !(event.target instanceof Element) ||
        event.target.closest(".zoom-controls, .map-credit")
      ) {
        return;
      }
      drag = {
        pointerId: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        panX: this._panX,
        panY: this._panY,
      };
      this._map.setPointerCapture(event.pointerId);
      this._map.classList.add("dragging");
      event.preventDefault();
    });
    this._map.addEventListener("pointermove", (event) => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      this._panX = drag.panX + event.clientX - drag.startX;
      this._panY = drag.panY + event.clientY - drag.startY;
      const base = this.shadowRoot.querySelector(".base");
      if (base) {
        base.style.transform = `translate(${this._panX - this._basePanX}px, ${this._panY - this._basePanY}px)`;
      }
      const layerOffsetX = this._panX - this._layerPanX;
      const layerOffsetY = this._panY - this._layerPanY;
      for (const layer of this.shadowRoot.querySelectorAll(
        ".coverage-layers, .radar-layers, .country-highlight, .country-mask",
      )) {
        layer.style.transform = `translate(${layerOffsetX}px, ${layerOffsetY}px)`;
      }
      this._drawLocationMarker();
    });
    const finishPan = (event) => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      const moved = this._panX !== drag.panX || this._panY !== drag.panY;
      const pointerId = drag.pointerId;
      drag = null;
      this._map.classList.remove("dragging");
      if (moved) this._renderBaseTiles();
      if (this._map.hasPointerCapture(pointerId)) {
        this._map.releasePointerCapture(pointerId);
      }
    };
    this._map.addEventListener("pointerup", finishPan);
    this._map.addEventListener("pointercancel", finishPan);
    this._map.addEventListener("lostpointercapture", finishPan);
    this.shadowRoot.querySelector(".zoom-in").addEventListener("click", () => {
      this._zoomBy(1);
    });
    this.shadowRoot.querySelector(".zoom-out").addEventListener("click", () => {
      this._zoomBy(-1);
    });
    this.shadowRoot.querySelector(".play").addEventListener("click", () => {
      if (this._playing) {
        this._autoPlay = false;
        this._stop();
      } else {
        this._autoPlay = true;
        this._play();
      }
    });
    this.shadowRoot.querySelector(".latest").addEventListener("click", () => {
      this._autoPlay = false;
      this._stop();
      this._forecast = false;
      this._frameIndex = Math.max(0, this._frames.length - 1);
      this._render();
    });
    this.shadowRoot.querySelector(".observed").addEventListener("click", () => {
      this._setMode(false);
    });
    this.shadowRoot.querySelector(".prediction").addEventListener("click", () => {
      this._setMode(true);
    });
    this.shadowRoot
      .querySelector('input[type="range"]')
      .addEventListener("input", (event) => {
        this._autoPlay = false;
        this._stop();
        this._frameIndex = Number(event.target.value);
        this._showFrame();
      });
    this._updateControls();
    if (hasData) {
      this._observeMap();
      this._showFrameAndMaybePlay();
    }
  }

  async _showFrameAndMaybePlay() {
    const rendered = await this._showFrame();
    if (rendered && this._autoPlay && !this._playing && this.isConnected) {
      this._play();
    }
  }

  _setMode(forecast) {
    const frames = forecast ? this._data?.forecast || [] : this._frames;
    if (!frames.length) return;
    this._stop();
    this._forecast = forecast;
    this._frameIndex = forecast ? 0 : frames.length - 1;
    this._render();
  }

  _formatTime(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? "--:--"
      : new Intl.DateTimeFormat("hu-HU", {
          hour: "2-digit",
          minute: "2-digit",
          timeZone: "Europe/Budapest",
        }).format(date);
  }

  _formatTimestamp(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? "--"
      : new Intl.DateTimeFormat("hu-HU", {
          year: "numeric",
          month: "long",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
          timeZone: "Europe/Budapest",
        }).format(date);
  }

  _play() {
    const frames = this._currentFrames();
    if (frames.length < 2) return;
    this._autoPlay = true;
    this._playing = true;
    this._updateControls();
    this._advancePlayback();
  }

  async _advancePlayback() {
    if (!this._playing) return;
    this._frameIndex = (this._frameIndex + 1) % this._currentFrames().length;
    this._updateControls();
    const rendered = await this._showFrame();
    if (!this._playing) return;
    if (!rendered) {
      this._stop();
      return;
    }
    this._timer = window.setTimeout(() => this._advancePlayback(), 650);
  }

  _stop() {
    this._playing = false;
    if (this._timer) window.clearTimeout(this._timer);
    this._timer = null;
    this._updateControls();
  }

  _updateControls() {
    const play = this.shadowRoot?.querySelector(".play");
    const range = this.shadowRoot?.querySelector('input[type="range"]');
    const zoomIn = this.shadowRoot?.querySelector(".zoom-in");
    const zoomOut = this.shadowRoot?.querySelector(".zoom-out");
    const frames = this._currentFrames();
    if (play) {
      play.textContent = this._playing ? "Ⅱ" : "▶";
      play.setAttribute("aria-label", this._t(this._playing ? "pause" : "play"));
      play.setAttribute("aria-pressed", String(this._playing));
    }
    if (range) {
      range.max = String(Math.max(0, frames.length - 1));
      range.value = String(Math.min(this._frameIndex, Math.max(0, frames.length - 1)));
      range.disabled = frames.length < 2;
    }
    const origin = this._viewOrigin();
    if (zoomIn) zoomIn.disabled = origin.zoom >= MAX_MAP_ZOOM;
    if (zoomOut) zoomOut.disabled = origin.zoom <= MIN_MAP_ZOOM;
    this._map?.classList.toggle(
      "can-pan",
      origin.zoom > Math.max(MIN_MAP_ZOOM, origin.fitZoom) + 0.01,
    );
  }

  _canPan() {
    const origin = this._viewOrigin();
    return origin.zoom > Math.max(MIN_MAP_ZOOM, origin.fitZoom) + 0.01;
  }

  _observeMap() {
    if (!this._map || typeof ResizeObserver === "undefined") return;
    this._resizeObserver = new ResizeObserver(() => {
      this._renderBaseTiles();
      this._positionLayers();
      this._drawLocationMarker();
      this._updateControls();
    });
    this._resizeObserver.observe(this._map);
    this._renderBaseTiles();
  }

  _worldPixel(lon, lat, zoom) {
    const scale = 256 * 2 ** zoom;
    const limitedLat = Math.max(-85.05112878, Math.min(85.05112878, lat));
    const sin = Math.sin((limitedLat * Math.PI) / 180);
    return {
      x: ((lon + 180) / 360) * scale,
      y: (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * scale,
    };
  }

  _viewOrigin(ignorePan = false) {
    const width = this._map?.clientWidth || 900;
    const height = this._map?.clientHeight || 440;
    const { west, south, east, north } = IDOKEP_RADAR_BOUNDS;
    const northWest = this._worldPixel(west, north, 0);
    const southEast = this._worldPixel(east, south, 0);
    const padding = 10;
    const fitZoom = Math.max(
      0,
      Math.min(
        MAX_MAP_ZOOM,
        Math.log2((width - padding * 2) / (southEast.x - northWest.x)),
        Math.log2((height - padding * 2) / (southEast.y - northWest.y)),
      ),
    );
    const zoom = Math.max(
      MIN_MAP_ZOOM,
      Math.min(MAX_MAP_ZOOM, fitZoom + this._zoomOffset),
    );
    const scale = 2 ** zoom;
    const center = {
      x: ((northWest.x + southEast.x) / 2) * scale,
      y: ((northWest.y + southEast.y) / 2) * scale,
    };
    const panX = ignorePan ? 0 : this._panX;
    const panY = ignorePan ? 0 : this._panY;
    return {
      x: center.x - width / 2 - panX,
      y: center.y - height / 2 - panY,
      width,
      height,
      zoom,
      fitZoom,
    };
  }

  _zoomBy(delta, anchor) {
    const origin = this._viewOrigin();
    const currentZoom = origin.zoom;
    const nextZoom = Math.max(
      MIN_MAP_ZOOM,
      Math.min(MAX_MAP_ZOOM, currentZoom + delta),
    );
    if (nextZoom === currentZoom) return;
    const point = anchor || {
      x: origin.width / 2,
      y: origin.height / 2,
    };
    const scale = 2 ** (nextZoom - currentZoom);
    const worldX = (origin.x + point.x) * scale;
    const worldY = (origin.y + point.y) * scale;
    this._zoomOffset = nextZoom - origin.fitZoom;
    const baseOrigin = this._viewOrigin(true);
    if (nextZoom <= Math.max(MIN_MAP_ZOOM, origin.fitZoom) + 0.01) {
      this._panX = 0;
      this._panY = 0;
    } else {
      this._panX = baseOrigin.x - (worldX - point.x);
      this._panY = baseOrigin.y - (worldY - point.y);
    }
    this._renderBaseTiles();
    this._positionLayers();
    this._drawCountryHighlight();
    this._drawCountryMask();
    this._drawLocationMarker();
    this._updateControls();
  }

  _needsEuGrid() {
    if (!this._map || !this._data?.grids?.ce) return false;
    const origin = this._viewOrigin();
    const north = this._worldPixelToGeo(origin.x, origin.y, origin.zoom);
    const south = this._worldPixelToGeo(
      origin.x + origin.width,
      origin.y + origin.height,
      origin.zoom,
    );
    const coordinates = this._data.grids.ce.coordinates;
    return (
      north.longitude < coordinates[0][0] ||
      south.longitude > coordinates[1][0] ||
      north.latitude > coordinates[0][1] ||
      south.latitude < coordinates[2][1]
    );
  }

  _worldPixelToGeo(x, y, zoom) {
    const scale = 256 * 2 ** zoom;
    const n = Math.PI - (2 * Math.PI * y) / scale;
    return {
      longitude: (x / scale) * 360 - 180,
      latitude: (180 / Math.PI) * Math.atan(Math.sinh(n)),
    };
  }

  _renderBaseTiles() {
    if (!this._map) return;
    const base = this.shadowRoot.querySelector(".base");
    if (!base) return;
    base.replaceChildren();
    base.style.transform = "";
    this._basePanX = this._panX;
    this._basePanY = this._panY;
    const origin = this._viewOrigin();
    const zoom = origin.zoom;
    const tileZoom = Math.floor(zoom);
    const tileScale = 2 ** (zoom - tileZoom);
    const firstX = Math.floor(origin.x / tileScale / 256);
    const lastX = Math.floor((origin.x + origin.width) / tileScale / 256);
    const firstY = Math.floor(origin.y / tileScale / 256);
    const lastY = Math.floor((origin.y + origin.height) / tileScale / 256);
    for (let tileY = firstY; tileY <= lastY; tileY += 1) {
      for (let tileX = firstX; tileX <= lastX; tileX += 1) {
        const img = document.createElement("img");
        img.alt = "";
        img.loading = "lazy";
        img.referrerPolicy = "origin";
        img.src = `https://tile.openstreetmap.org/${tileZoom}/${tileX}/${tileY}.png`;
        img.style.width = `${256 * tileScale}px`;
        img.style.height = `${256 * tileScale}px`;
        img.style.left = `${tileX * 256 * tileScale - origin.x}px`;
        img.style.top = `${tileY * 256 * tileScale - origin.y}px`;
        base.append(img);
      }
    }
  }

  _positionLayers() {
    if (!this._map || !this._data) return;
    const origin = this._viewOrigin();
    const zoom = origin.zoom;
    const layers = this.shadowRoot.querySelectorAll(
      ".coverage-layers, .radar-layers",
    );
    if (!layers.length) return;
    for (const layer of layers) layer.style.transform = "";
    for (const canvas of this.shadowRoot.querySelectorAll(
      ".country-highlight, .country-mask",
    )) {
      canvas.style.transform = "";
    }
    this._layerPanX = this._panX;
    this._layerPanY = this._panY;
    for (const img of [...layers].flatMap((layer) =>
      [...layer.querySelectorAll("img")],
    )) {
      const grid = this._data.grids[img.dataset.grid];
      const coordinates = grid?.coordinates;
      if (!coordinates || coordinates.length < 4) continue;
      const northWest = this._worldPixel(
        coordinates[0][0],
        coordinates[0][1],
        zoom,
      );
      const southEast = this._worldPixel(
        coordinates[2][0],
        coordinates[2][1],
        zoom,
      );
      img.style.left = `${northWest.x - origin.x}px`;
      img.style.top = `${northWest.y - origin.y}px`;
      img.style.width = `${southEast.x - northWest.x}px`;
      img.style.height = `${southEast.y - northWest.y}px`;
    }
    this._drawCountryHighlight();
    this._drawCountryMask();
    this._drawLocationMarker();
  }

  _drawLocationMarker() {
    const marker = this.shadowRoot?.querySelector(".location-marker");
    if (!marker || !this._map) return;
    const entityId = this._config?.entity;
    const attributes = entityId
      ? this._hass?.states?.[entityId]?.attributes
      : null;
    const latitude = attributes?.latitude;
    const longitude = attributes?.longitude;
    if (
      typeof latitude !== "number" ||
      typeof longitude !== "number" ||
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude) ||
      Math.abs(latitude) > 90 ||
      Math.abs(longitude) > 180
    ) {
      marker.hidden = true;
      return;
    }

    const origin = this._viewOrigin();
    const point = this._worldPixel(longitude, latitude, origin.zoom);
    const x = point.x - origin.x;
    const y = point.y - origin.y;
    if (x < 0 || y < 0 || x > origin.width || y > origin.height) {
      marker.hidden = true;
      return;
    }
    marker.style.left = `${x}px`;
    marker.style.top = `${y}px`;
    marker.hidden = false;
  }

  _drawCountryHighlight() {
    const canvas = this.shadowRoot.querySelector(".country-highlight");
    const width = this._map?.clientWidth || 0;
    const height = this._map?.clientHeight || 0;
    if (!canvas || !width || !height) return;
    const pixelRatio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * pixelRatio);
    canvas.height = Math.round(height * pixelRatio);
    const context = canvas.getContext("2d");
    context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    context.clearRect(0, 0, width, height);
    if (this._config?.view !== "idokep" || !this._countryOutline) return;

    const origin = this._viewOrigin();
    context.beginPath();
    this._countryOutline.forEach(([longitude, latitude], index) => {
      const point = this._worldPixel(longitude, latitude, origin.zoom);
      const x = point.x - origin.x;
      const y = point.y - origin.y;
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
    context.closePath();
    context.fillStyle = "rgba(232, 239, 242, 0.32)";
    context.fill();
    context.strokeStyle = "#2e3c3e";
    context.lineWidth = 1;
    context.stroke();
  }

  _drawCountryMask() {
    const canvas = this.shadowRoot.querySelector(".country-mask");
    const width = this._map?.clientWidth || 0;
    const height = this._map?.clientHeight || 0;
    if (!canvas || !width || !height) return;
    const pixelRatio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * pixelRatio);
    canvas.height = Math.round(height * pixelRatio);
    const context = canvas.getContext("2d");
    context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    context.clearRect(0, 0, width, height);
    if (!this._countryRings) return;
    context.fillStyle = "rgba(0, 0, 0, 0.3)";
    const origin = this._viewOrigin();
    context.beginPath();
    this._countryRings.forEach((ring) => {
      ring.forEach(([longitude, latitude], index) => {
        const point = this._worldPixel(longitude, latitude, origin.zoom);
        const x = point.x - origin.x;
        const y = point.y - origin.y;
        if (index === 0) context.moveTo(x, y);
        else context.lineTo(x, y);
      });
      context.closePath();
    });
    context.fill("evenodd");
  }
}

if (!customElements.get("idokep-radar")) {
  customElements.define("idokep-radar", IdokepRadarCard);
}
