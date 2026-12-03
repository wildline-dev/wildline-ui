"""#95: any shared card type can show naked: no border, padding or header (title, header buttons,
pencil), so its content fills its container. Naked wins over collapsed, and the card's title
names it for screen readers."""

from django.template.loader import render_to_string
from django.test import SimpleTestCase

from wildline_ui.location import Location

from .test_folded_cards import AUDIO_ITEM, PHOTO_ITEM
from .test_object_card import card


class NakedCardTests(SimpleTestCase):
    def assert_naked(self, html, title):
        self.assertIn("wl-naked-card", html)
        self.assertIn(f'aria-label="{title}"', html)
        self.assertNotIn("wl-card-header", html)
        self.assertNotIn("wl-card-title", html)
        self.assertNotIn("wl-collapsed-card", html)
        self.assertNotIn("wl-fold-toggle", html)

    def test_object(self):
        html = render_to_string(
            "wildline_ui/cards/object.html", {"card": {**card(), "naked": True, "collapsed": True}}
        )
        self.assert_naked(html, "Animal")
        self.assertNotIn("wl-edit-button", html)
        self.assertIn("Gull", html)
        # Its form is still there, behind its unchecked switch, so it shows its values only.
        self.assertIn('class="wl-edit-toggle visually-hidden" id="animal-box-editing"', html)
        self.assertNotIn('id="animal-box-editing" aria-label="Edit animal" checked', html)

    def test_object_follows_the_shared_switch(self):
        html = render_to_string(
            "wildline_ui/cards/object.html", {"card": {**card(scope=True), "naked": True}}
        )
        self.assert_naked(html, "Animal")
        self.assertIn("wl-scoped", html)
        self.assertIn('<form class="wl-object-form"', html)

    def test_object_that_is_always_editing(self):
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {"card": {**card(fixed=True, open=True), "naked": True}},
        )
        self.assert_naked(html, "Animal")
        self.assertIn(">Save</button>", html)

    def test_backlinks(self):
        card = {"id": "reports", "title": "Reports", "naked": True, "collapsed": True,
                "items": [{"title": "Report 1", "url": "/reports/1/"}]}
        html = render_to_string("wildline_ui/cards/backlinks.html", {"card": card})
        self.assert_naked(html, "Reports")
        self.assertNotIn("wl-backlinks-count", html)
        self.assertIn('href="/reports/1/"', html)

    def test_location(self):
        context = {"location": Location(1, 2, 3), "title": "Pickup", "card_id": "card-4",
                   "naked": True, "collapsed": True}
        html = render_to_string("wildline_ui/cards/location.html", context)
        self.assert_naked(html, "Pickup")
        self.assertIn("data-wl-map", html)

    def test_media(self):
        context = {"items": [PHOTO_ITEM], "title": "Photos", "card_id": "card-5", "naked": True}
        html = render_to_string("wildline_ui/cards/media.html", context)
        self.assert_naked(html, "Photos")
        self.assertIn('<img src="/files/7/thumb"', html)

    def test_audio(self):
        context = {"items": [AUDIO_ITEM], "card_id": "card-6", "naked": True}
        html = render_to_string("wildline_ui/cards/audio.html", context)
        self.assert_naked(html, "Recordings")
        self.assertIn('data-src="/files/9"', html)

    def test_timeline(self):
        """#97: just its timeline and tail; its tasks' own cards keep their headers."""
        card = {"id": "tasks", "title": "Timeline", "note": "1 to do", "naked": True,
                "collapsed": True, "cards": True,
                "items": [{"title": "Confirm location", "status": "todo"}]}
        html = render_to_string("wildline_ui/cards/timeline.html", {"card": card})
        self.assertIn("wl-naked-card", html)
        self.assertIn('aria-label="Timeline"', html)
        self.assertNotIn("wl-timeline-note", html)
        self.assertNotIn("Timeline</h3>", html)
        self.assertNotIn('id="tasks-open"', html)
        self.assertIn("Confirm location", html)
