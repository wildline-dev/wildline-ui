from django.template import Context, Template
from django.test import SimpleTestCase

from wildline_ui.media import AUDIO, PHOTO, VIDEO, add, edit, item, remove


def render(source, **context):
    return Template("{% load wildline_ui %}" + source).render(Context(context))


PHOTO_ITEM = item(
    7,
    PHOTO,
    "/files/7",
    "seal.jpg",
    thumbnail_url="/files/7/thumb",
    preview_url="/files/7/preview",
    caption="seal.jpg · 9:10 PM",
    remove=remove("/reports/1/files/7/remove/", version=3),
)
VIDEO_ITEM = item(8, VIDEO, "/files/8", "beach.mp4")
AUDIO_ITEM = item(9, AUDIO, "/files/9", "call.m4a", duration=900, error="Gone.")


class ItemTests(SimpleTestCase):
    def test_defaults(self):
        self.assertEqual(
            item(1, AUDIO, "/a"),
            {
                "key": 1,
                "kind": "audio",
                "url": "/a",
                "name": "",
                "thumbnail_url": "",
                "preview_url": "",
                "caption": "",
                "duration": None,
                "error": "",
                "text": "",
                "remove": None,
                "point": "",
            },
        )


class AudioPlayerTests(SimpleTestCase):
    def test_player(self):
        html = render('{% audio_player "/v.mp3" 42 "Voicemail" "Gone." %}')
        self.assertIn('data-wl-audio data-src="/v.mp3" data-duration="42"', html)
        self.assertIn('aria-label="Play Voicemail"', html)
        self.assertIn(
            '<audio controls preload="none" src="/v.mp3"', html
        )  # without JavaScript
        self.assertIn("Gone.", html)
        self.assertIn('data-wl-audio-icon="pause"', html.replace("=pause", '="pause"'))

    def test_unknown_duration(self):
        self.assertIn('data-duration=""', render('{% audio_player "/v.mp3" %}'))

    def test_assets(self):
        html = render("{% audio_player_assets %}")
        self.assertIn("wavesurfer.min.js", html)
        self.assertIn("audio-player.js", html)
        self.assertNotIn("media-viewer.js", html)
        viewer = render("{% media_viewer_assets %}")
        self.assertIn("wavesurfer.min.js", viewer)
        self.assertIn("media-viewer.js", viewer)
        self.assertIn("cards.css", viewer)


class AudioCardTests(SimpleTestCase):
    def test_items(self):
        html = render(
            '{% include "wildline_ui/cards/audio.html" with title="Voicemail" %}',
            items=[AUDIO_ITEM],
        )
        self.assertIn("Voicemail</h3>", html)
        self.assertIn('data-src="/files/9" data-duration="900"', html)
        self.assertIn("call.m4a", html)

    def test_text(self):
        voicemail = item(10, AUDIO, "/files/10", "vm.mp3", text="Seal on the beach.\nCall back.")
        for card in ("audio", "media"):
            html = render(f'{{% include "wildline_ui/cards/{card}.html" %}}', items=[voicemail])
            self.assertIn('<p class="wl-audio-text">Seal on the beach.\nCall back.</p>', html)
        self.assertNotIn("wl-audio-text", render('{% include "wildline_ui/cards/audio.html" %}', items=[AUDIO_ITEM]))

    def test_text_between_player_and_caption(self):
        # The text sits in its own box under the player, and the caption is the footer (#33).
        voicemail = item(10, AUDIO, "/files/10", "vm.mp3", text="Seal.", caption="9:10 PM")
        html = render('{% include "wildline_ui/cards/audio.html" %}', items=[voicemail])
        self.assertLess(html.index("data-wl-audio"), html.index("wl-audio-text"))
        self.assertLess(html.index("wl-audio-text"), html.index("9:10 PM"))

    def test_no_caption(self):
        # With caption None, only the player and its text show: no footer, not even the name (#63).
        bare = item(12, AUDIO, "/files/12", "Voicemail", text="Seal.", caption=None)
        html = render('{% include "wildline_ui/cards/audio.html" %}', items=[bare])
        self.assertIn("data-wl-audio", html)
        self.assertIn('<p class="wl-audio-text">Seal.</p>', html)
        self.assertNotIn("wl-audio-meta", html)
        self.assertNotIn('<span class="wl-caption">', html)
        # An empty caption still shows the name.
        named = item(13, AUDIO, "/files/13", "Voicemail")
        html = render('{% include "wildline_ui/cards/audio.html" %}', items=[named])
        self.assertIn('<span class="wl-caption">Voicemail</span>', html)

    def test_no_remove_button(self):
        # Recordings in the Audio card are read-only: its remove is ignored (#33).
        removable = item(11, AUDIO, "/files/11", "vm.mp3", remove=remove("/x/remove/"))
        html = render('{% include "wildline_ui/cards/audio.html" %}', items=[removable])
        self.assertNotIn("/x/remove/", html)
        self.assertNotIn("Remove vm.mp3", html)

    def test_empty(self):
        html = render('{% include "wildline_ui/cards/audio.html" %}', items=[])
        self.assertIn("No recordings.", html)


class MediaCardTests(SimpleTestCase):
    def html(self, items, **context):
        return render(
            '{% include "wildline_ui/cards/media.html" %}', items=items, **context
        )

    def test_photo_opens_its_viewer(self):
        html = self.html([PHOTO_ITEM])
        self.assertIn('id="media"', html)
        self.assertIn(
            'href="/files/7" data-wl-media-open="#media-7"', html
        )  # a link without JS
        self.assertIn('<img src="/files/7/thumb" alt="" loading="lazy">', html)
        self.assertIn('<dialog class="wl-media-dialog" id="media-7"', html)
        self.assertIn('data-src="/files/7/preview"', html)  # loaded when it's opened
        self.assertIn('<form method="dialog">', html)

    def test_point_ties_the_tile_to_its_dot(self):
        # Hovering it highlights the photo's dot on the map, and back (#51).
        self.assertIn(
            '<div class="wl-media-tile" data-wl-point="media-7">',
            self.html([{**PHOTO_ITEM, "point": "media-7"}]),
        )
        self.assertIn('<div class="wl-media-tile">', self.html([PHOTO_ITEM]))

    def test_remove(self):
        html = self.html([PHOTO_ITEM])
        self.assertIn('action="/reports/1/files/7/remove/"', html)
        self.assertIn('name="version" value="3"', html)
        self.assertIn("Remove seal.jpg", html)
        self.assertNotIn("Remove beach.mp4", self.html([VIDEO_ITEM]))

    def test_remove_audio(self):
        # Unlike the Audio card, the Media card keeps Remove for uploaded recordings (#33).
        removable = item(11, AUDIO, "/files/11", "rec.m4a", remove=remove("/x/remove/"))
        self.assertIn('action="/x/remove/"', self.html([removable]))

    def test_video_and_audio(self):
        html = self.html([VIDEO_ITEM, AUDIO_ITEM], card_id="report-media")
        self.assertIn('<video controls preload="none" src="/files/8">', html)
        self.assertIn('id="report-media-8"', html)
        self.assertIn("data-wl-audio", html)
        self.assertNotIn("report-media-9", html)  # audio plays in place

    def test_empty(self):
        self.assertIn("No photos, videos or recordings.", self.html([]))

    def test_blocks_extend(self):
        html = Template(
            '{% extends "wildline_ui/cards/media.html" %}'
            "{% block actions %}<button>Add files</button>{% endblock %}"
            "{% block editor %}<form>upload</form>{% endblock %}"
        ).render(Context({"items": [PHOTO_ITEM]}))
        self.assertIn("<button>Add files</button>", html)
        self.assertIn("<form>upload</form>", html)
        self.assertIn('id="media-7"', html)


class MediaCardEditTests(SimpleTestCase):
    """Edit mode (#43): a pencil, Remove buttons only while it's on, and an add tile."""

    def html(self, items, **context):
        return render('{% include "wildline_ui/cards/media.html" %}', items=items, **context)

    def test_no_edit_no_pencil(self):
        html = self.html([PHOTO_ITEM])
        self.assertNotIn("wl-edit-toggle", html)
        self.assertNotIn("wl-media-add", html)
        self.assertIn("Remove seal.jpg", html)  # shows all the time, as before

    def test_pencil(self):
        html = self.html([PHOTO_ITEM], edit=edit("Edit media"), card_id="report-media")
        self.assertIn('class="wl-edit-toggle visually-hidden" id="report-media-editing"', html)
        self.assertIn('<label for="report-media-editing"', html)
        self.assertIn('title="Edit media"', html)
        self.assertIn("bi-pencil", html)
        self.assertNotIn(" checked", html)
        self.assertIn("Remove seal.jpg", html)  # hidden by CSS until editing
        self.assertNotIn("wl-media-add", html)  # no add without edit.add
        # The switch comes before the header and grid, which its CSS reaches as siblings.
        self.assertLess(html.index("wl-edit-toggle"), html.index("wl-card-header"))

    def test_open_and_text(self):
        html = self.html([], edit=edit(open=True, text="Edit"))
        self.assertIn(" checked>", html)
        self.assertIn(">Edit</label>", html)
        self.assertNotIn("bi-pencil", html)

    def test_add_tile(self):
        media_edit = edit(add=add("/reports/1/files/add/", accept="image/*", version=3))
        html = self.html([PHOTO_ITEM], edit=media_edit)
        self.assertIn('action="/reports/1/files/add/" enctype="multipart/form-data" data-wl-media-add', html)
        self.assertIn('name="version" value="3"', html)
        self.assertIn('type="file" class="wl-visually-hidden" name="files" multiple accept="image/*" required', html)
        self.assertIn("Add files", html)
        self.assertIn("<noscript>", html)
        # The last tile in the grid, after the thumbnails.
        self.assertLess(html.index('id="media-7"'), html.index("data-wl-media-add"))

    def test_add_tile_when_empty(self):
        html = self.html([], edit=edit(add=add("/up/", name="photo", single=True, label="Add a photo")))
        self.assertIn("No photos, videos or recordings.", html)  # hidden by CSS while editing
        self.assertIn('name="photo" required', html)
        self.assertIn("Add a photo", html)



class BacklinkMediaTests(SimpleTestCase):
    """A Backlinks item's media (#48): the Media card's players and thumbnails, from the same
    partial, under the item's summary."""

    def card(self, media):
        return {
            "id": "report-calls",
            "title": "Calls",
            "items": [{"title": "Sam", "url": "/calls/4/", "label": "Open call", "media": media}],
        }

    def test_audio_and_photo(self):
        html = render(
            '{% include "wildline_ui/cards/backlinks.html" %}',
            card=self.card([AUDIO_ITEM, PHOTO_ITEM]),
        )
        self.assertIn('class="wl-backlink-media"', html)
        self.assertIn('data-wl-audio data-src="/files/9"', html)
        self.assertIn('data-wl-media-open="#report-calls-7"', html)
        self.assertIn('id="report-calls-7"', html)

    def test_no_media(self):
        html = render(
            '{% include "wildline_ui/cards/backlinks.html" %}', card=self.card([])
        )
        self.assertNotIn("wl-backlink-media", html)
        self.assertNotIn("No photos", html)


class MediaSelectTests(SimpleTestCase):
    INCLUDE = '{% include "wildline_ui/cards/_media_select.html" with items=items name="media" id="pick" selected=selected %}'

    def test_all_ticked_to_start(self):
        html = render(self.INCLUDE, items=[PHOTO_ITEM, VIDEO_ITEM, AUDIO_ITEM])
        self.assertIn('id="pick-7" name="media" value="7" checked', html)
        self.assertIn('id="pick-8" name="media" value="8" checked', html)
        self.assertIn('<label class="wl-media-thumb" for="pick-7"', html)
        self.assertIn('src="/files/7/thumb"', html)
        # Audio is left out.
        self.assertNotIn('value="9"', html)
        # No viewer or Remove: the tile is the checkbox's label.
        self.assertNotIn("wl-remove", html)
        self.assertNotIn("<dialog", html)

    def test_selected(self):
        html = render(self.INCLUDE, items=[PHOTO_ITEM, VIDEO_ITEM], selected=["8"])
        self.assertIn('value="7">', html)
        self.assertIn('value="8" checked', html)

    def test_none_selected(self):
        html = render(self.INCLUDE, items=[PHOTO_ITEM], selected=[])
        self.assertIn('value="7">', html)

    def test_point(self):
        html = render(self.INCLUDE, items=[{**PHOTO_ITEM, "point": "media-7"}])
        self.assertIn('class="wl-media-tile" data-wl-point="media-7"', html)

    def test_empty(self):
        html = render(self.INCLUDE, items=[])
        self.assertIn("No photos or videos.", html)
