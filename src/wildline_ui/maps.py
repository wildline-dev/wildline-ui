"""Map settings shared by the location picker and read-only maps (#3), and the map providers
they can show (#40).

A map shows one of its *layers* at a time, such as "Map" and "Satellite". Each layer is one or
more tile sources drawn on top of each other, such as satellite imagery with place names over
it. Every map has a control to switch layers, and can be panned and zoomed (#61).

Set ``WILDLINE_UI_MAP`` in a project's settings to override any of DEFAULTS: a dict, or the
dotted path of a function that returns one, so the options can come from the database (such as
an admin's choice of provider). Build ``layers`` with the provider helpers below. The older
``tile_url`` and ``attribution`` keys still work: on their own they make a single layer.
"""

from django.conf import settings
from django.forms import Media
from django.templatetags.static import static
from django.utils.module_loading import import_string

MAP, SATELLITE = "Map", "Satellite"
VIEWS = (MAP, SATELLITE)

# OSM's tile servers refuse requests without a Referer (wildline-dispatch#59), and Django's
# default Referrer-Policy (same-origin) drops it on cross-origin requests. Send our origin.
REFERRER_POLICY = "strict-origin-when-cross-origin"

OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

ESRI_SERVER = "https://server.arcgisonline.com/ArcGIS/rest/services"
ESRI_IMAGERY_ATTRIBUTION = (
    "Imagery &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community"
)
ESRI_STREETS_ATTRIBUTION = (
    "&copy; Esri, TomTom, Garmin, FAO, NOAA, USGS, &copy; OpenStreetMap contributors, and the "
    "GIS User Community"
)
ARCGIS_STATIC = (
    "https://static-map-tiles-api.arcgis.com/arcgis/rest/services/static-basemap-tiles-service"
    "/v1/arcgis"
)
MAPBOX_ATTRIBUTION = (
    '&copy; <a href="https://www.mapbox.com/about/maps/">Mapbox</a> '
    f"{OSM_ATTRIBUTION} "
    '<a href="https://www.mapbox.com/map-feedback/" target="_blank">Improve this map</a>'
)
MAPTILER_ATTRIBUTION = (
    '&copy; <a href="https://www.maptiler.com/copyright/">MapTiler</a> '
    + OSM_ATTRIBUTION
)
CARTO_ATTRIBUTION = f'{OSM_ATTRIBUTION} &copy; <a href="https://carto.com/attributions">CARTO</a>'
STADIA_ATTRIBUTION = (
    '&copy; <a href="https://www.stadiamaps.com/">Stadia Maps</a> '
    '&copy; <a href="https://openmaptiles.org/">OpenMapTiles</a> '
    + OSM_ATTRIBUTION
)

# Each service's map styles (#103), as (id, label), first the default, for an app to offer as a
# choice. Each is the Map layer; Satellite stays the service's imagery, or Esri's. The ids follow
# each service's docs and leaflet-providers.
MAPBOX_STYLES = (
    ("mapbox/streets-v12", "Streets"),
    ("mapbox/outdoors-v12", "Outdoors"),
    ("mapbox/light-v11", "Light"),
    ("mapbox/dark-v11", "Dark"),
)
MAPTILER_STYLES = (
    ("streets-v4", "Streets"),
    ("base-v4", "Base"),
    ("base-v4-light", "Base light"),
    ("base-v4-dark", "Base dark"),
    ("dataviz-v4", "Dataviz"),
    ("outdoor-v4", "Outdoor"),
    ("topo-v4", "Topo"),
)
CARTO_STYLES = (
    ("light_all", "Positron"),
    ("rastertiles/voyager", "Voyager"),
    ("dark_all", "Dark Matter"),
)
STADIA_STYLES = (
    ("alidade_smooth", "Alidade Smooth"),
    ("alidade_smooth_dark", "Alidade Smooth Dark"),
    ("outdoors", "Outdoors"),
    ("osm_bright", "OSM Bright"),
)

GOOGLE_MUTANT_SCRIPT = "wildline_ui/vendor/googlemutant/Leaflet.GoogleMutant.js"
# The picker's search box (#51): leaflet-control-geocoder, loaded only by maps that search.
GEOCODER_SCRIPT = "wildline_ui/vendor/geocoder/Control.Geocoder.js"
GEOCODER_CSS = "wildline_ui/vendor/geocoder/Control.Geocoder.css"
# The picker's full-screen button (#118): leaflet.fullscreen, loaded only by pickers.
FULLSCREEN_SCRIPT = "wildline_ui/vendor/fullscreen/Control.FullScreen.umd.js"
FULLSCREEN_CSS = "wildline_ui/vendor/fullscreen/Control.FullScreen.css"


def tiles(url, attribution="", max_zoom=19, **extra):
    """One XYZ tile source. ``extra`` are more Leaflet TileLayer options, such as tile_size,
    zoom_offset or max_native_zoom, in snake_case."""
    return {
        "kind": "xyz",
        "url": url,
        "attribution": attribution,
        "max_zoom": max_zoom,
        **extra,
    }


def google(map_type):
    """Google's own tiles, through the Maps JavaScript API: roadmap, satellite, hybrid or
    terrain. The options need google_api_key (see google_layers)."""
    return {"kind": "google", "type": map_type, "max_zoom": 21}


def layer(name, *sources):
    return {"name": name, "tiles": list(sources)}


def osm_map():
    return layer(
        MAP, tiles(OSM_TILE_URL, OSM_ATTRIBUTION, referrer_policy=REFERRER_POLICY)
    )


def esri_satellite():
    """Esri's World Imagery with its place names over it. Free without a key, with attribution."""
    return layer(
        SATELLITE,
        tiles(
            f"{ESRI_SERVER}/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}",
            ESRI_IMAGERY_ATTRIBUTION,
            max_native_zoom=18,
        ),
        tiles(
            f"{ESRI_SERVER}/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}",
            max_native_zoom=18,
        ),
    )


def openstreetmap_layers():
    """The default: OpenStreetMap, and Esri's imagery for Satellite. Neither needs a key."""
    return [osm_map(), esri_satellite()]


def esri_layers():
    """Esri's World Street Map and World Imagery, without a key."""
    return [
        layer(
            MAP,
            tiles(
                f"{ESRI_SERVER}/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}",
                ESRI_STREETS_ATTRIBUTION,
                max_native_zoom=19,
            ),
        ),
        esri_satellite(),
    ]


def google_layers():
    """Google's road map, and its satellite imagery with labels (hybrid)."""
    return [layer(MAP, google("roadmap")), layer(SATELLITE, google("hybrid"))]


def mapbox_layers(
    token,
    map_style=MAPBOX_STYLES[0][0],
    satellite_style="mapbox/satellite-streets-v12",
):
    def style(name):
        return tiles(
            f"https://api.mapbox.com/styles/v1/{name}/tiles/512/{{z}}/{{x}}/{{y}}@2x"
            f"?access_token={token}",
            MAPBOX_ATTRIBUTION,
            max_zoom=22,
            tile_size=512,
            zoom_offset=-1,
        )

    return [layer(MAP, style(map_style)), layer(SATELLITE, style(satellite_style))]


def maptiler_layers(key, map_style=MAPTILER_STYLES[0][0], satellite_style="hybrid-v4"):
    def style(name, extension):
        return tiles(
            f"https://api.maptiler.com/maps/{name}/256/{{z}}/{{x}}/{{y}}.{extension}?key={key}",
            MAPTILER_ATTRIBUTION,
            max_zoom=22,
        )

    return [
        layer(MAP, style(map_style, "png")),
        layer(SATELLITE, style(satellite_style, "jpg")),
    ]


def arcgis_layers(token):
    """Esri's basemaps with an ArcGIS API key: the static basemap tiles service, 512 px tiles."""

    def style(name, attribution=""):
        return tiles(
            f"{ARCGIS_STATIC}/{name}/static/tile/{{z}}/{{y}}/{{x}}?token={token}",
            attribution,
            max_zoom=22,
            tile_size=512,
            zoom_offset=-1,
        )

    return [
        layer(MAP, style("streets", ESRI_STREETS_ATTRIBUTION)),
        layer(
            SATELLITE,
            style("imagery", ESRI_IMAGERY_ATTRIBUTION),
            style("imagery/labels"),
        ),
    ]


def carto_layers(key, map_style=CARTO_STYLES[0][0]):
    """CARTO's basemaps, such as Positron and Voyager, with Esri's imagery for Satellite. CARTO's
    tiles need a free key (since 2026 they carry a watermark without one). {r} asks for 2x
    tiles on high-density screens."""
    return [
        layer(
            MAP,
            tiles(
                f"https://{{s}}.basemaps.cartocdn.com/{map_style}/{{z}}/{{x}}/{{y}}{{r}}.png?key={key}",
                CARTO_ATTRIBUTION,
                max_zoom=20,
                subdomains="abcd",
            ),
        ),
        esri_satellite(),
    ]


def stadia_layers(key="", map_style=STADIA_STYLES[0][0]):
    """Stadia Maps' styles, such as Alidade Smooth, with Esri's imagery for Satellite. Without a
    key, Stadia serves only the sites listed for the account (domain authentication)."""
    query = f"?api_key={key}" if key else ""
    return [
        layer(
            MAP,
            tiles(
                f"https://tiles.stadiamaps.com/tiles/{map_style}/{{z}}/{{x}}/{{y}}{{r}}.png{query}",
                STADIA_ATTRIBUTION,
                max_zoom=20,
            ),
        ),
        esri_satellite(),
    ]


def custom_layers(map_url, satellite_url="", attribution="", max_zoom=19):
    """Any XYZ tile server, such as a self-hosted one, with an optional satellite layer."""
    found = [layer(MAP, tiles(map_url, attribution, max_zoom))]
    if satellite_url:
        found.append(layer(SATELLITE, tiles(satellite_url, attribution, max_zoom)))
    return found


# Where the picker's search box looks places up (#51), one per provider, for the options'
# "geocoder". Each is a leaflet-control-geocoder geocoder. It searches only when Enter is
# pressed, never while typing, which keeps within Nominatim's usage policy. Like a tile key,
# a key here reaches the browser: restrict it to your site's address.


def nominatim_geocoder():
    """OpenStreetMap's Nominatim. Free without a key, for light use with attribution."""
    return {"kind": "nominatim"}


def esri_geocoder(token=""):
    """Esri's World Geocoder, without a key or with an ArcGIS API key."""
    return {"kind": "arcgis", "api_key": token} if token else {"kind": "arcgis"}


def google_geocoder(key):
    """Google's Geocoding API. The key needs it enabled, besides the Maps JavaScript API."""
    return {"kind": "google", "api_key": key}


def mapbox_geocoder(token):
    return {"kind": "mapbox", "api_key": token}


GEOCODER_KINDS = ("nominatim", "arcgis", "google", "mapbox")


DEFAULTS = {
    "layers": None,  # None: OpenStreetMap and Esri's imagery, or a single layer from tile_url
    "default_layer": MAP,
    "google_api_key": "",
    # A single layer, for settings from before layers (#3).
    "tile_url": OSM_TILE_URL,
    "attribution": OSM_ATTRIBUTION,
    "max_zoom": 19,
    "referrer_policy": REFERRER_POLICY,
    "center": [39.5, -98.35],  # the continental US, until there's a pin
    "zoom": 4,
    "pin_zoom": 15,
    # How close a map fitted to its points, or to a pin's accuracy circle, may zoom (#101): two
    # steps closer than a pin on its own, so a tight cluster of dots comes apart.
    "fit_zoom": 17,
    # The picker's search box (#51): a geocoder above, or None for no search box.
    "geocoder": nominatim_geocoder(),
}


def _overrides():
    found = getattr(settings, "WILDLINE_UI_MAP", {})
    if isinstance(found, str):
        found = import_string(found)
    if callable(found):
        found = found()
    return found or {}


def uses_google(layers):
    return any(
        source["kind"] == "google" for found in layers for source in found["tiles"]
    )


def map_options():
    """The options every map reads (as data-wl-map-options): its layers, which one shows first,
    and where the map starts."""
    overrides = _overrides()
    options = {**DEFAULTS, **overrides}
    if not options["layers"]:
        if "tile_url" in overrides:
            single = tiles(
                options["tile_url"],
                options["attribution"],
                options["max_zoom"],
                referrer_policy=options["referrer_policy"],
            )
            options["layers"] = [layer(MAP, single)]
        else:
            options["layers"] = openstreetmap_layers()
    names = [found["name"] for found in options["layers"]]
    if options["default_layer"] not in names:
        options["default_layer"] = names[0]
    if uses_google(options["layers"]):
        options["google_mutant_script"] = static(GOOGLE_MUTANT_SCRIPT)
    else:
        options.pop("google_api_key", None)  # only pages with a Google map get the key
    geocoder = options.get("geocoder")
    if geocoder and geocoder.get("kind") in GEOCODER_KINDS:
        options["geocoder_script"] = static(GEOCODER_SCRIPT)
        options["geocoder_css"] = static(GEOCODER_CSS)
    else:
        options["geocoder"] = None
    options["fullscreen_script"] = static(FULLSCREEN_SCRIPT)
    options["fullscreen_css"] = static(FULLSCREEN_CSS)
    return options


# Leaflet and the map scripts, only on pages with a map. Pages that swap maps in with htmx
# should load these up front with {% location_map_assets %}. GoogleMutant and Google's own
# script are loaded by map-layers.js, only when a map uses Google.
MAP_MEDIA = Media(
    css={
        "all": [
            "wildline_ui/vendor/leaflet/leaflet.css",
            "wildline_ui/css/cards.css",
            "wildline_ui/css/location-picker.css",
        ]
    },
    js=[
        "wildline_ui/vendor/leaflet/leaflet.js",
        "wildline_ui/js/map-layers.js",
        "wildline_ui/js/location-picker.js",
    ],
)
