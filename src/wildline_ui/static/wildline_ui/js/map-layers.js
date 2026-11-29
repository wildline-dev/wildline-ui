// A map's base layers (wildline-ui#40): Map, Satellite, or whatever the options list, each one
// or more tile sources drawn on top of each other. Load after Leaflet, before the scripts that
// draw maps. Options come from wildline_ui.maps.map_options():
//   layers          [{name, tiles: [{kind: "xyz", url, attribution, max_zoom, ...} or
//                                   {kind: "google", type}]}, ...]
//   default_layer   the name of the layer a map starts on
//   google_api_key, google_mutant_script   for maps that use Google
// WildlineMap.addLayers(map, options, {toggle: true}) adds the starting layer, and with toggle a
// control to switch layers; the choice is remembered in this browser for the next map.
(function () {
  const STORED = "wl-map-layer";

  // Old options, from before layers: one tile URL.
  function layersOf(options) {
    if (options.layers && options.layers.length) return options.layers;
    return [{
      name: "Map",
      tiles: [{
        kind: "xyz",
        url: options.tile_url || "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        attribution: options.attribution || "",
        max_zoom: options.max_zoom || 19,
        referrer_policy: options.referrer_policy || "strict-origin-when-cross-origin",
      }],
    }];
  }

  function remembered() {
    try { return window.localStorage.getItem(STORED); } catch (error) { return null; }
  }
  function remember(name) {
    try { window.localStorage.setItem(STORED, name); } catch (error) { /* private mode */ }
  }

  // Load a script once, whichever map asks first. Calls back once it has run.
  const loading = {};
  function load(src, ready) {
    if (!loading[src]) {
      loading[src] = { done: false, waiting: [] };
      const script = document.createElement("script");
      script.src = src;
      script.async = true;
      script.onload = function () {
        loading[src].done = true;
        loading[src].waiting.splice(0).forEach(function (callback) { callback(); });
      };
      document.head.appendChild(script);
    }
    if (loading[src].done) ready();
    else loading[src].waiting.push(ready);
  }

  // Google's script needs a callback with loading=async; GoogleMutant waits for it on its own.
  window.wlGoogleMapsReady = window.wlGoogleMapsReady || function () {};
  function googleLayer(source, options, group) {
    if (!options.google_api_key || !options.google_mutant_script) return;
    if (!(window.google && window.google.maps)) {
      load("https://maps.googleapis.com/maps/api/js?key=" + encodeURIComponent(options.google_api_key) +
        "&loading=async&callback=wlGoogleMapsReady", function () {});
    }
    load(options.google_mutant_script, function () {
      group.addLayer(L.gridLayer.googleMutant({ type: source.type || "roadmap", maxZoom: source.max_zoom || 21 }));
    });
  }

  function tileLayer(source) {
    const extra = {
      maxZoom: source.max_zoom || 19,
      attribution: source.attribution || "",
      referrerPolicy: source.referrer_policy || "strict-origin-when-cross-origin",
    };
    if (source.max_native_zoom) extra.maxNativeZoom = source.max_native_zoom;
    if (source.tile_size) extra.tileSize = source.tile_size;
    if (source.zoom_offset) extra.zoomOffset = source.zoom_offset;
    if (source.subdomains) extra.subdomains = source.subdomains;
    return L.tileLayer(source.url, extra);
  }

  // One layer as a group of its tile sources. Google's arrive once its scripts load.
  function build(layer, options) {
    const group = L.layerGroup();
    let maxZoom = 0;
    layer.tiles.forEach(function (source) {
      maxZoom = Math.max(maxZoom, source.max_zoom || 19);
      if (source.kind === "google") googleLayer(source, options, group);
      else group.addLayer(tileLayer(source));
    });
    group.maxZoom = maxZoom;
    return group;
  }

  function addLayers(map, options, settings) {
    options = options || {};
    const toggle = settings && settings.toggle;
    const layers = layersOf(options);
    const built = {};
    layers.forEach(function (layer) { built[layer.name] = build(layer, options); });
    const names = Object.keys(built);
    const stored = toggle ? remembered() : null;
    const first = built[stored] ? stored : (built[options.default_layer] ? options.default_layer : names[0]);
    built[first].addTo(map);
    map.setMaxZoom(built[first].maxZoom);
    map.on("baselayerchange", function (event) {
      if (event.layer.maxZoom) map.setMaxZoom(event.layer.maxZoom);
      if (toggle) remember(event.name);
    });
    if (toggle && names.length > 1) {
      L.control.layers(built, null, { collapsed: false, position: "topright" }).addTo(map);
      map.getContainer().classList.add("wl-map-has-layers");
    }
    return built;
  }

  // A stylesheet, once, such as the search box's (#51).
  function loadCss(href) {
    if (document.querySelector('link[data-wl-css="' + href + '"]')) return;
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = href;
    link.dataset.wlCss = href;
    document.head.appendChild(link);
  }

  window.WildlineMap = { addLayers: addLayers, load: load, loadCss: loadCss };
})();
