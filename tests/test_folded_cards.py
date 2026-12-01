"""#83: every shared card type folds to its header, as the Object card does (#39), so an app can
show any card collapsed: the fold's checkbox before the header, unchecked, and the title as
its label, with the card's content still there for when it's opened."""

from django.template.loader import render_to_string
from django.test import SimpleTestCase

from wildline_ui.location import Location
from wildline_ui.media import AUDIO, PHOTO, item

PHOTO_ITEM = item(7, PHOTO, "/files/7", "seal.jpg", thumbnail_url="/files/7/thumb")
AUDIO_ITEM = item(9, AUDIO, "/files/9", "call.m4a", duration=900)


class FoldedCardTests(SimpleTestCase):
    def assert_folded(self, html, card_id, title, note=None):
        self.assertIn("wl-collapsed-card", html)
        self.assertIn(
            f'<input type="checkbox" class="wl-fold-toggle wl-visually-hidden" '
            f'id="{card_id}-open" aria-label="Show {title}">',
            html,
        )
        self.assertLess(html.index("wl-fold-toggle"), html.index("wl-card-header"))
        self.assertIn(
            f'<label for="{card_id}-open" class="wl-fold-title"><span class="h5 wl-card-title" '
            f'role="heading" aria-level="3">{title}</span>',
            html,
        )
        self.assertNotIn(f"{title}</h3>", html)
        if note is not None:
            self.assertIn(f'<span class="wl-fold-note">{note}</span>', html)

    def assert_open(self, html, title):
        self.assertNotIn("wl-collapsed-card", html)
        self.assertNotIn("wl-fold-toggle", html)
        self.assertIn(f"{title}</h3>", html)

    def test_backlinks(self):
        card = {
            "id": "reports",
            "title": "Reports",
            "items": [{"title": "Report 1", "url": "/reports/1/"}],
        }
        self.assert_open(render_to_string("wildline_ui/cards/backlinks.html", {"card": card}), "Reports")
        html = render_to_string(
            "wildline_ui/cards/backlinks.html", {"card": {**card, "collapsed": True}}
        )
        # Its count beside the chevron, and its items still there.
        self.assert_folded(html, "reports", "Reports", note="1")
        self.assertNotIn("wl-backlinks-count", html)
        self.assertIn('href="/reports/1/"', html)

    def test_timeline(self):
        card = {"id": "tasks", "title": "Timeline", "note": "1 to do", "items": []}
        self.assert_open(render_to_string("wildline_ui/cards/timeline.html", {"card": card}), "Timeline")
        html = render_to_string(
            "wildline_ui/cards/timeline.html", {"card": {**card, "collapsed": True}}
        )
        self.assert_folded(html, "tasks", "Timeline", note="1 to do")
        self.assertNotIn("wl-timeline-note", html)

    def test_location(self):
        context = {"location": Location(1, 2, 3), "title": "Pickup", "card_id": "card-4"}
        html = render_to_string("wildline_ui/cards/location.html", context)
        self.assert_open(html, "Pickup")
        self.assertIn('id="card-4"', html)
        html = render_to_string("wildline_ui/cards/location.html", {**context, "collapsed": True})
        self.assert_folded(html, "card-4", "Pickup")
        # The map is still there, and sizes itself once the card opens.
        self.assertIn("data-wl-map", html)

    def test_media(self):
        context = {"items": [PHOTO_ITEM], "title": "Photos", "card_id": "card-5"}
        self.assert_open(render_to_string("wildline_ui/cards/media.html", context), "Photos")
        html = render_to_string("wildline_ui/cards/media.html", {**context, "collapsed": True})
        self.assert_folded(html, "card-5", "Photos", note="1")
        self.assertIn('<img src="/files/7/thumb"', html)

    def test_audio(self):
        context = {"items": [AUDIO_ITEM], "title": "Voicemail", "card_id": "card-6"}
        self.assert_open(render_to_string("wildline_ui/cards/audio.html", context), "Voicemail")
        html = render_to_string("wildline_ui/cards/audio.html", {**context, "collapsed": True})
        self.assert_folded(html, "card-6", "Voicemail", note="1")
        self.assertIn('data-src="/files/9"', html)
