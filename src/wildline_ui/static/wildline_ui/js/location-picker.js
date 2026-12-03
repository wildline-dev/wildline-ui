// Maps for the location picker and Location card (wildline-ui#3). Load after Leaflet and
// map-layers.js.
//   [data-wl-map]         a read-only map: the value's red dot and circle, and the points' dots,
//                         to pan and zoom around, with the Map/Satellite switch (#61); clicking
//                         a keyed dot clicks the page's [data-wl-point-select] element with its
//                         key (#93), else opens the point's url
//   [data-wl-map-picker]  inside [data-wl-location-picker]: click (or drag the red dot) to set the
//                         picker's hidden latitude/longitude/accuracy inputs; a dot sets them
//                         to that point, with its accuracy; the accuracy slider sets a rough
//                         accuracy for a pin placed by hand: the size of its circle
// Each map reads data-wl-map-options, -value ({latitude, longitude, accuracy_m} or null) and
// -points ([{latitude, longitude, accuracy_m, label, kind, key}, ...]). A picker with a geocoder in
// its options has a search box (#51) and every picker a full-screen button (#118); a point's key ties its dot to data-wl-point elements. Runs on page load and whenever
// htmx swaps in new content. A picker fires "wl:location-change" with the new value (or null).
(function () {
  function read(el, name) {
    try { return JSON.parse(el.dataset[name] || "null"); } catch (error) { return null; }
  }

  function latLng(value) { return L.latLng(value.latitude, value.longitude); }

  function setUp(el, interactive) {
    const options = read(el, "wlMapOptions") || {};
    // Every map can be panned and zoomed, with its zoom buttons and the Map/Satellite switch
    // (#61). Only a picker's pin moves. A read-only map leaves the scroll wheel to the page.
    const map = L.map(el, interactive ? {} : { scrollWheelZoom: false });
    // Map, Satellite and the like (#40), from map-layers.js.
    WildlineMap.addLayers(map, options, { toggle: true });
    // Maps often start hidden (a collapsed box, a folded card, a tab); size them once they show,
    // and fit them then if they were fitted while hidden (#83): fitBounds can't pick a zoom for a
    // map with no size.
    if (window.ResizeObserver) new ResizeObserver(function () {
      if (!el.offsetWidth || !el.offsetHeight) return;
      map.invalidateSize();
      const pending = map._wlPendingFit;
      if (pending) { map._wlPendingFit = null; pending(); }
    }).observe(el);
    return { map: map, options: options };
  }

  // Each kind of point has its colour (#14), set in location-picker.css: --wl-point-<kind>.
  const FALLBACK = { photo: "#0d6efd", shared: "#198754", other: "#6c757d", stranding: "#fd7e14", location: "#dc3545" };
  function colour(map, kind) {
    const name = FALLBACK[kind] ? kind : "other";
    return getComputedStyle(map.getContainer()).getPropertyValue("--wl-point-" + name).trim() || FALLBACK[name];
  }

  // Dots with a key (#51), such as "media-12", and whatever on the page carries
  // data-wl-point="media-12", such as the photo's thumbnail: hovering either highlights both.
  const linked = {}; // key: [dot, ...], on every map on the page
  const NORMAL = { radius: 7, weight: 2, color: "#fff" };
  // Photos are small points with no border (#118): there can be many, close together.
  const SMALL = { radius: 4, weight: 0, color: "#fff" };
  const HIGHLIGHTED = { radius: 10, weight: 3, color: "#212529" };
  function normal(kind) { return kind === "photo" ? SMALL : NORMAL; }

  function others(key) {
    return document.querySelectorAll('[data-wl-point="' + (window.CSS && CSS.escape ? CSS.escape(key) : key) + '"]');
  }

  function highlight(key, on) {
    // Maps swapped out by htmx leave their dots behind: drop those.
    linked[key] = (linked[key] || []).filter(function (dot) { return dot._map && dot._map.getContainer().isConnected; });
    linked[key].forEach(function (dot) {
      dot.setStyle(on ? HIGHLIGHTED : dot._wlNormal || NORMAL);
      if (on) { dot.bringToFront(); dot.openTooltip(); } else dot.closeTooltip();
    });
    others(key).forEach(function (el) { el.classList.toggle("wl-point-highlight", on); });
  }

  function hovered(event, on) {
    const el = event.target.closest && event.target.closest("[data-wl-point]");
    if (!el || (event.relatedTarget && el.contains(event.relatedTarget))) return;
    highlight(el.dataset.wlPoint, on);
  }
  document.addEventListener("mouseover", function (event) { hovered(event, true); });
  document.addEventListener("mouseout", function (event) { hovered(event, false); });
  document.addEventListener("focusin", function (event) { hovered(event, true); });
  document.addEventListener("focusout", function (event) { hovered(event, false); });

  function dots(map, points, onChoose) {
    return (points || []).map(function (point) {
      const color = colour(map, point.kind);
      const at = latLng(point);
      const layers = [];
      if (point.accuracy_m) {
        layers.push(L.circle(at, { radius: point.accuracy_m, color: color, weight: 1, fillOpacity: 0.08, interactive: false }));
      }
      const dot = L.circleMarker(at, Object.assign({}, normal(point.kind), { fillColor: color, fillOpacity: 0.9 }));
      dot._wlNormal = normal(point.kind);
      if (point.label) dot.bindTooltip(onChoose ? "Use " + point.label : point.label);
      if (onChoose) dot.on("click", function (event) { L.DomEvent.stop(event); onChoose(point); });
      else dot.on("click", function (event) {
        // A keyed dot chooses its record on the page (#93), such as a stranding card's radio:
        // the element with data-wl-point-select and its key, if there is one; else its url.
        const choice = point.key && document.querySelector('[data-wl-point-select][data-wl-point="' + (window.CSS && CSS.escape ? CSS.escape(point.key) : point.key) + '"]');
        if (choice) { L.DomEvent.stop(event); choice.click(); }
        else if (point.url) window.location.href = point.url;
      });
      if (point.key) {
        (linked[point.key] = linked[point.key] || []).push(dot);
        dot.on("mouseover", function () { highlight(point.key, true); });
        dot.on("mouseout", function () { highlight(point.key, false); });
      }
      layers.push(dot);
      return L.featureGroup(layers).addTo(map);
    });
  }

  // The picker's search box (#51), across the top of the map above the zoom buttons (#118):
  // leaflet-control-geocoder with the options' geocoder, loaded the first time a picker needs
  // it. It searches on Enter only, never while typing. A result moves the map there; the
  // dispatcher still places the pin.
  function search(map, options, status) {
    const settings = options.geocoder;
    if (!settings || !options.geocoder_script || !window.WildlineMap.load) return;
    WildlineMap.loadCss(options.geocoder_css);
    WildlineMap.load(options.geocoder_script, function () {
      const Geocoder = L.Control.Geocoder;
      if (!Geocoder || typeof Geocoder[settings.kind] !== "function" || !map.getContainer().isConnected) return;
      const service = Geocoder[settings.kind](settings.api_key ? { apiKey: settings.api_key } : {});
      const control = L.Control.geocoder({
        geocoder: { geocode: function (query, context) { return service.geocode(query, context); } },
        collapsed: false,
        defaultMarkGeocode: false,
        position: "topleft",
        placeholder: "Search for a place",
        errorMessage: "No places found.",
        iconLabel: "Search",
      });
      control.on("markgeocode", function (event) {
        map.fitBounds(event.geocode.bbox, { maxZoom: options.pin_zoom || 15 });
        if (status) status("Showing " + event.geocode.name + ".");
      });
      control.addTo(map);
      const box = control.getContainer();
      box.parentNode.insertBefore(box, box.parentNode.firstChild);
      L.DomEvent.disableScrollPropagation(box);
      map.getContainer().classList.add("wl-map-has-search");
    });
  }

  // The picker's full-screen button (#118), under the zoom buttons: leaflet.fullscreen, loaded
  // the first time a picker needs it. Where the browser has no Fullscreen API, such as on an
  // iPhone, it fills the window instead.
  function fullScreen(map, options) {
    if (!options.fullscreen_script || !window.WildlineMap.load) return;
    WildlineMap.loadCss(options.fullscreen_css);
    WildlineMap.load(options.fullscreen_script, function () {
      if (!L.Control.FullScreen || !map.getContainer().isConnected) return;
      new L.Control.FullScreen({
        position: "topleft",
        title: "Full screen",
        titleCancel: "Exit full screen",
      }).addTo(map);
    });
  }

  // Bounds of a point and its accuracy circle, worked out from the numbers: a circle's own
  // getBounds() needs the map's view, which isn't set until this runs (wildline-ui#10).
  function around(point) { return latLng(point).toBounds((point.accuracy_m || 0) * 2); }

  function fit(map, options, value, points) {
    const el = map.getContainer();
    // Hidden, such as in a folded card (#83): fit again the first time it shows.
    map._wlPendingFit = el.offsetWidth && el.offsetHeight ? null : function () { fit(map, options, value, points); };
    // Context points, such as nearby open strandings (#58), don't set the view.
    points = (points || []).filter(function (point) { return point.fit !== false; });
    // The whole accuracy circle, or close in on a pin without one.
    // Fitting may go closer than a lone pin (#101), so a tight cluster comes apart.
    const fitZoom = options.fit_zoom || (options.pin_zoom || 15) + 2;
    if (value && value.accuracy_m) map.fitBounds(around(value), { padding: [20, 20], maxZoom: fitZoom });
    else if (value) map.setView(latLng(value), options.pin_zoom || 15);
    else if (points && points.length) {
      const bounds = L.latLngBounds([]);
      points.forEach(function (point) { bounds.extend(around(point)); });
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: fitZoom });
    } else map.setView(options.center || [39.5, -98.35], options.zoom || 4);
  }

  // The location's pin (#14, #21): a red dot like the points', in a red circle as large as its
  // accuracy. On a picker the dot can be dragged with a mouse; a click or tap anywhere on the
  // map moves it too.
  function pin(map, value) {
    const at = latLng(value);
    const color = colour(map, "location");
    const circle = L.circle(at, { radius: value.accuracy_m || 0, color: color, weight: 2, fillOpacity: 0.15, interactive: false });
    if (value.accuracy_m) circle.addTo(map);
    const dot = L.circleMarker(at, { radius: 8, color: "#fff", weight: 2, fillColor: color, fillOpacity: 1 }).addTo(map);
    return { dot: dot, circle: circle };
  }

  function draggable(map, shown, onDrop) {
    shown.dot.on("mousedown", function (event) {
      L.DomEvent.stop(event);
      map.dragging.disable();
      map.getContainer().classList.add("wl-map-pin-dragging");
      function move(e) { shown.dot.setLatLng(e.latlng); shown.circle.setLatLng(e.latlng); }
      function drop(e) {
        map.off("mousemove", move);
        map.off("mouseup", drop);
        map.dragging.enable();
        map.getContainer().classList.remove("wl-map-pin-dragging");
        onDrop(e.latlng);
      }
      map.on("mousemove", move);
      map.on("mouseup", drop);
    });
    // The click that ends a drag isn't a new pin.
    shown.dot.on("click", function (event) { L.DomEvent.stop(event); });
  }

  function showMap(el) {
    const setup = setUp(el, false);
    const value = read(el, "wlMapValue");
    const points = read(el, "wlMapPoints") || [];
    // Set the view before adding layers: Leaflet only places them once the map has one.
    fit(setup.map, setup.options, value, points);
    if (value) pin(setup.map, value);
    dots(setup.map, points);
  }

  function pickerMap(el) {
    const box = el.closest("[data-wl-location-picker]");
    const inputs = {};
    ["latitude", "longitude", "accuracy_m"].forEach(function (key) {
      inputs[key] = box.querySelector('[data-wl-input="' + key + '"]');
    });
    // What the picker did, such as "Pin placed.", for screen readers only (#118); what the
    // dispatcher must act on, such as a failed "Use my location", shows too.
    const statusEl = box.querySelector("[data-wl-location-status]");
    function status(text, visible) {
      if (!statusEl) return;
      statusEl.textContent = text;
      statusEl.classList.toggle("visually-hidden", !visible);
    }
    const slider = box.querySelector("[data-wl-accuracy-slider]");
    const sliderText = box.querySelector("[data-wl-accuracy-text]");
    // The slider runs 0 (not set) to 1000, on a log scale from the smallest accuracy to the largest.
    const low = slider ? Number(slider.dataset.wlAccuracyMin) || 10 : 10;
    const high = slider ? Number(slider.dataset.wlAccuracyMax) || 10000 : 10000;
    const span = Math.log(high / low);
    // "Clear pin": the picker's own, or one in its form, such as between Save and Cancel.
    const form = box.closest("form");
    const clears = Array.from((form || box).querySelectorAll("[data-wl-location-clear]"));
    const setup = setUp(el, true);
    const map = setup.map;
    let shown = null;
    let current = null;
    let guess = null; // the slider's accuracy, for a pin placed or moved by hand

    function metres(value) {
      if (value == null) return "not set";
      return value >= 1000 ? "\u00b1" + (value / 1000).toLocaleString() + " km" : "\u00b1" + Math.round(value) + " m";
    }

    // The slider's position for an accuracy, and back: 0 is "not set".
    function position(accuracy) {
      if (accuracy == null) return 0;
      const clamped = Math.min(high, Math.max(low, accuracy));
      return Math.max(1, Math.round(1000 * Math.log(clamped / low) / span));
    }
    function accuracyAt(at) {
      if (!at) return null;
      const metres = low * Math.exp(span * at / 1000);
      // Two significant figures: 10, 11, …, 99, 100, 110, … 9,900, 10,000 m.
      const unit = Math.pow(10, Math.floor(Math.log10(metres)) - 1);
      return Math.round(metres / unit) * unit;
    }

    function showSlider(value) {
      if (!slider) return;
      slider.disabled = !value;
      slider.value = value ? position(value.accuracy_m) : 0;
      sliderText.textContent = value ? metres(value.accuracy_m) : "not set";
    }

    function draw(value) {
      if (shown) { map.removeLayer(shown.dot); map.removeLayer(shown.circle); shown = null; }
      showSlider(value);
      clears.forEach(function (button) { button.disabled = !value; });
      if (!value) return;
      shown = pin(map, value);
      draggable(map, shown, function (at) {
        set({ latitude: at.lat, longitude: at.lng, accuracy_m: guess });
      });
    }

    function set(value) {
      current = value;
      inputs.latitude.value = value ? value.latitude.toFixed(6) : "";
      inputs.longitude.value = value ? value.longitude.toFixed(6) : "";
      inputs.accuracy_m.value = value && value.accuracy_m != null ? Math.round(value.accuracy_m) : "";
      draw(value);
      status(value ? "Pin placed." : "Pin cleared.");
      Object.values(inputs).forEach(function (input) { input.dispatchEvent(new Event("change", { bubbles: true })); });
      box.dispatchEvent(new CustomEvent("wl:location-change", { bubbles: true, detail: value }));
    }

    slider?.addEventListener("input", function () {
      if (!current) return;
      const accuracy = accuracyAt(Number(slider.value));
      guess = accuracy;
      current = Object.assign({}, current, { accuracy_m: accuracy });
      inputs.accuracy_m.value = accuracy == null ? "" : accuracy;
      sliderText.textContent = metres(accuracy);
      shown.circle.setRadius(accuracy || 0);
      if (accuracy && !map.hasLayer(shown.circle)) shown.circle.addTo(map);
      if (!accuracy && map.hasLayer(shown.circle)) map.removeLayer(shown.circle);
      inputs.accuracy_m.dispatchEvent(new Event("change", { bubbles: true }));
      box.dispatchEvent(new CustomEvent("wl:location-change", { bubbles: true, detail: current }));
    });
    // Leave the map where the dispatcher put it: changing the accuracy only resizes the circle.
    // If the dot itself is off screen, bring it into view without zooming (#23).
    slider?.addEventListener("change", function () {
      if (current) map.panInside(latLng(current), { padding: [20, 20] });
    });

    const value = inputs.latitude.value && inputs.longitude.value ? {
      latitude: parseFloat(inputs.latitude.value),
      longitude: parseFloat(inputs.longitude.value),
      accuracy_m: inputs.accuracy_m.value ? parseFloat(inputs.accuracy_m.value) : null,
    } : null;
    current = value;
    const points = read(el, "wlMapPoints") || [];
    // Set the view before adding layers: Leaflet only places them once the map has one.
    fit(map, setup.options, value, points);
    draw(value);
    // A dot sets the pin to that point, with its accuracy. A click or a drag is a guess: it
    // takes the slider's accuracy, if the dispatcher set one.
    dots(map, points, function (point) {
      guess = null;
      set(point);
      if (point.label) status("Pin placed at " + point.label + ".");
    });
    search(map, setup.options, status);
    fullScreen(map, setup.options);
    map.on("click", function (event) {
      set({ latitude: event.latlng.lat, longitude: event.latlng.lng, accuracy_m: guess });
    });

    clears.forEach(function (button) {
      button.addEventListener("click", function () { guess = null; set(null); });
    });
    box.querySelector("[data-wl-location-locate]")?.addEventListener("click", function () {
      if (!navigator.geolocation) { status("This device can't share its location.", true); return; }
      status("Finding your location…", true);
      navigator.geolocation.getCurrentPosition(function (position) {
        const here = { latitude: position.coords.latitude, longitude: position.coords.longitude, accuracy_m: position.coords.accuracy };
        guess = null;
        set(here);
        status("Pin placed at your location.");
        map.setView(latLng(here), setup.options.pin_zoom || 15);
      }, function () {
        status("Couldn't get your location. Place the pin on the map instead.", true);
      }, { enableHighAccuracy: true, timeout: 15000 });
    });
  }

  function init(root) {
    root.querySelectorAll("[data-wl-map]:not(.leaflet-container)").forEach(showMap);
    root.querySelectorAll("[data-wl-map-picker]:not(.leaflet-container)").forEach(pickerMap);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { init(document); });
  else init(document);
  document.addEventListener("htmx:load", function (event) { init(event.target); });
})();
