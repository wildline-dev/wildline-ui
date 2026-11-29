"""The shared edit switch (#52): one Edit for several cards on a page."""

from django.template.loader import render_to_string
from django.test import SimpleTestCase

from wildline_ui.media import edit as media_edit

from .test_media import PHOTO_ITEM
from .test_object_card import card


class EditScopeTests(SimpleTestCase):
    def test_switch(self):
        html = render_to_string("wildline_ui/cards/_edit_scope.html", {"id": "report-editing"})
        self.assertIn('class="wl-scope-toggle wl-visually-hidden" id="report-editing"', html)
        self.assertIn('aria-label="Edit"', html)
        self.assertNotIn(" checked", html)
        html = render_to_string(
            "wildline_ui/cards/_edit_scope.html",
            {"id": "x", "label": "Edit report", "open": True},
        )
        self.assertIn('aria-label="Edit report" checked', html)

    def object_card(self, **edit):
        return render_to_string("wildline_ui/cards/object.html", {"card": card(**edit)})

    def test_object_card_follows_the_switch(self):
        html = self.object_card(scope=True)
        self.assertIn("wl-scoped", html)
        self.assertNotIn("wl-edit-toggle", html)
        self.assertNotIn("wl-edit-button", html)
        # Its own form and Save, without a Cancel: the page's Edit switch has that.
        self.assertIn('<form class="wl-object-form" method="post" action="/save/"', html)
        self.assertIn(">Save</button>", html)
        self.assertNotIn(">Cancel<", html)

    def test_object_card_joins_a_page_form(self):
        html = self.object_card(scope=True, form="report-edit")
        self.assertNotIn("<form", html)
        self.assertIn('<div class="wl-object-form">', html)
        self.assertNotIn(">Save</button>", html)
        self.assertNotIn('name="version"', html)  # the page's form has its hidden fields
        self.assertIn('name="species"', html)
        self.assertEqual(html.count('form="report-edit"'), 3)  # species, notes, add tag

    def test_object_card_without_scope_is_unchanged(self):
        html = self.object_card()
        self.assertIn("wl-edit-toggle", html)
        self.assertNotIn("wl-scoped", html)
        self.assertNotIn('form="', html)

    def test_media_card(self):
        html = render_to_string(
            "wildline_ui/cards/media.html",
            {"items": [PHOTO_ITEM], "edit": {**media_edit("Edit media"), "scope": True}},
        )
        self.assertIn("wl-media-card wl-scoped", html)
        self.assertNotIn("wl-edit-toggle", html)
        self.assertNotIn("bi-pencil", html)
        self.assertIn("Remove seal.jpg", html)  # hidden by CSS until the page is in edit mode

    def test_backlinks_card(self):
        html = render_to_string(
            "wildline_ui/cards/backlinks.html",
            {
                "card": {
                    "id": "calls",
                    "title": "Calls",
                    "edit": {"scope": True},
                    "items": [{"title": "Call", "edit": {"action": "/c/", "inputs": []}}],
                }
            },
        )
        self.assertIn("wl-backlinks-card wl-scoped", html)
        self.assertNotIn('id="calls-editing"', html)
        self.assertIn('<label for="calls-item-1-editing"', html)  # the item's own pencil
