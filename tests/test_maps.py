import json

from django.template import Context, Template
from django.test import SimpleTestCase, override_settings

from wildline_ui import maps
from wildline_ui.maps import MAP, SATELLITE, map_options


def names(options):
    return [layer["name"] for layer in options["layers"]]


def urls(options):
    return [
        source.get("url", "")
        for layer in options["layers"]
        for source in layer["tiles"]
    ]


def chosen_options():
    return {
        "layers": maps.google_layers(),
        "google_api_key": "abc",
        "default_layer": SATELLITE,
    }


class MapOptionsTests(SimpleTestCase):
    def test_default_is_openstreetmap_with_esri_satellite(self):
        options = map_options()
        self.assertEqual(names(options), [MAP, SATELLITE])
        self.assertEqual(options["default_layer"], MAP)
        self.assertTrue(urls(options)[0].startswith("https://tile.openstreetmap.org/"))
        self.assertIn("World_Imagery", urls(options)[1])
        self.assertNotIn("google_api_key", options)
        self.assertNotIn("google_mutant_script", options)

    def test_search_box_defaults_to_nominatim(self):
        # The picker's search box (#51), and the plugin it loads.
        options = map_options()
        self.assertEqual(options["geocoder"], {"kind": "nominatim"})
        self.assertIn("geocoder/Control.Geocoder.js", options["geocoder_script"])
        self.assertIn("geocoder/Control.Geocoder.css", options["geocoder_css"])

    def test_full_screen_button_plugin(self):
        # The picker's full-screen button (#118) loads leaflet.fullscreen.
        options = map_options()
        self.assertIn("fullscreen/Control.FullScreen.umd.js", options["fullscreen_script"])
        self.assertIn("fullscreen/Control.FullScreen.css", options["fullscreen_css"])

    @override_settings(WILDLINE_UI_MAP={"geocoder": maps.google_geocoder("abc")})
    def test_search_box_with_a_provider_key(self):
        self.assertEqual(
            map_options()["geocoder"], {"kind": "google", "api_key": "abc"}
        )

    @override_settings(WILDLINE_UI_MAP={"geocoder": None})
    def test_no_search_box(self):
        options = map_options()
        self.assertIsNone(options["geocoder"])
        self.assertNotIn("geocoder_script", options)

    def test_geocoders(self):
        self.assertEqual(maps.esri_geocoder(), {"kind": "arcgis"})
        self.assertEqual(maps.esri_geocoder("t"), {"kind": "arcgis", "api_key": "t"})
        self.assertEqual(maps.mapbox_geocoder("t"), {"kind": "mapbox", "api_key": "t"})

    @override_settings(
        WILDLINE_UI_MAP={"tile_url": "https://tiles.example/{z}/{x}/{y}.png"}
    )
    def test_old_tile_url_is_a_single_layer(self):
        options = map_options()
        self.assertEqual(names(options), [MAP])
        self.assertEqual(urls(options), ["https://tiles.example/{z}/{x}/{y}.png"])

    @override_settings(WILDLINE_UI_MAP="tests.test_maps.chosen_options")
    def test_options_from_a_function(self):
        options = map_options()
        self.assertEqual(names(options), [MAP, SATELLITE])
        self.assertEqual(options["default_layer"], SATELLITE)
        self.assertEqual(options["google_api_key"], "abc")
        self.assertIn(
            "googlemutant/Leaflet.GoogleMutant.js", options["google_mutant_script"]
        )

    @override_settings(
        WILDLINE_UI_MAP={
            "layers": maps.custom_layers("https://t/{z}/{x}/{y}.png"),
            "default_layer": SATELLITE,
        }
    )
    def test_unknown_default_layer_falls_back_to_the_first(self):
        options = map_options()
        self.assertEqual(names(options), [MAP])
        self.assertEqual(options["default_layer"], MAP)

    def test_providers_put_their_key_in_the_tile_urls(self):
        for found, key in [
            (maps.mapbox_layers("tok"), "access_token=tok"),
            (maps.maptiler_layers("k1"), "key=k1"),
            (maps.arcgis_layers("k2"), "token=k2"),
        ]:
            with self.subTest(key=key):
                self.assertEqual([layer["name"] for layer in found], [MAP, SATELLITE])
                for layer in found:
                    for source in layer["tiles"]:
                        self.assertIn(key, source["url"])
                        self.assertIn("{z}", source["url"])

    def test_every_layer_credits_its_tiles(self):
        for found in [
            maps.openstreetmap_layers(),
            maps.esri_layers(),
            maps.mapbox_layers("t"),
            maps.maptiler_layers("t"),
            maps.arcgis_layers("t"),
            maps.carto_layers("t"),
            maps.stadia_layers("t"),
        ]:
            for layer in found:
                self.assertTrue(layer["tiles"][0]["attribution"], layer)

    def test_carto_and_stadia_maps_use_their_key_and_esri_satellite(self):
        # #103: CARTO's tiles carry a watermark without a key; Stadia can go without one.
        carto = maps.carto_layers("ck", "rastertiles/voyager")
        self.assertEqual([layer["name"] for layer in carto], [MAP, SATELLITE])
        source = carto[0]["tiles"][0]
        self.assertEqual(
            source["url"],
            "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=ck",
        )
        self.assertEqual(source["subdomains"], "abcd")
        self.assertIn("World_Imagery", carto[1]["tiles"][0]["url"])
        self.assertTrue(
            maps.stadia_layers("sk", "alidade_smooth_dark")[0]["tiles"][0]["url"].endswith(
                "/alidade_smooth_dark/{z}/{x}/{y}{r}.png?api_key=sk"
            )
        )
        self.assertNotIn("api_key", maps.stadia_layers()[0]["tiles"][0]["url"])

    def test_each_style_list_starts_with_the_default(self):
        for styles, found in [
            (maps.MAPBOX_STYLES, maps.mapbox_layers("t")),
            (maps.MAPTILER_STYLES, maps.maptiler_layers("t")),
            (maps.CARTO_STYLES, maps.carto_layers("t")),
            (maps.STADIA_STYLES, maps.stadia_layers("t")),
        ]:
            with self.subTest(style=styles[0][0]):
                self.assertIn(f"/{styles[0][0]}/", found[0]["tiles"][0]["url"])

    def test_a_chosen_style_is_the_map_layer(self):
        found = maps.mapbox_layers("t", "mapbox/light-v11")
        self.assertIn("/mapbox/light-v11/", found[0]["tiles"][0]["url"])
        self.assertIn("satellite-streets", found[1]["tiles"][0]["url"])

    def test_custom_satellite_is_optional(self):
        self.assertEqual(len(maps.custom_layers("https://a/{z}/{x}/{y}.png")), 1)
        both = maps.custom_layers(
            "https://a/{z}/{x}/{y}.png", "https://b/{z}/{x}/{y}.jpg", "Us"
        )
        self.assertEqual([layer["name"] for layer in both], [MAP, SATELLITE])
        self.assertEqual(both[1]["tiles"][0]["attribution"], "Us")

    def test_map_options_json_tag(self):
        html = Template(
            '{% load wildline_ui %}<div data-o="{% map_options_json %}">'
        ).render(Context())
        self.assertIn("&quot;layers&quot;", html)
        raw = (
            html.split('data-o="')[1]
            .split('"')[0]
            .replace("&quot;", '"')
            .replace("&amp;", "&")
        )
        raw = raw.replace("&lt;", "<").replace("&gt;", ">").replace("&#x27;", "'")
        self.assertEqual(names(json.loads(raw)), [MAP, SATELLITE])

    def test_map_media_has_the_layers_script_before_the_picker(self):
        js = list(maps.MAP_MEDIA._js)
        self.assertLess(
            js.index("wildline_ui/js/map-layers.js"),
            js.index("wildline_ui/js/location-picker.js"),
        )
