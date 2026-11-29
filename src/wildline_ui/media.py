"""Photos, videos and recordings in the shared Media and Audio cards (#6, #7).

The cards take a list of item dicts that the view builds, so they know nothing about any
app's models. ``item()`` builds one with the defaults filled in:

``key``            unique within the card, for the viewer's id (#<card_id>-<key>)
``kind``           "photo", "video" or "audio"
``name``           the file's name, for labels and alt text
``url``            the original
``thumbnail_url``  a small square image for the grid (photos; a play icon shows without one)
``preview_url``    a larger image for the full-screen viewer (photos; the original without one)
``caption``        a line under or above it, such as "seal.jpg · 9:10 PM · Sam"; empty shows the
                   name, and None leaves an audio item with no caption at all (#63)
``duration``       seconds (audio): over 10 minutes, the player skips drawing a waveform
``error``          what the player says if the audio won't load
``text``           a longer text shown under an audio item, such as a transcript (line breaks kept)
``remove``         {"action": url, "hidden": {name: value}} for a Remove button, or None
``point``          the key of its dot on a map on the page (#51), such as where a photo was
                   taken: hovering the thumbnail highlights the dot, and the other way round
"""

from django.forms import Media

PHOTO, VIDEO, AUDIO = "photo", "video", "audio"

# The audio player (#7) and the Media card's full-screen viewer (#6). The viewer's page needs
# both, since the Media card shows recordings as players.
AUDIO_MEDIA = Media(
    css={"all": ["wildline_ui/css/cards.css", "wildline_ui/css/media.css"]},
    js=[
        "wildline_ui/vendor/wavesurfer/wavesurfer.min.js",
        "wildline_ui/js/audio-player.js",
    ],
)
VIEWER_MEDIA = AUDIO_MEDIA + Media(js=["wildline_ui/js/media-viewer.js"])


def item(key, kind, url, name="", **extra):
    return {
        "key": key,
        "kind": kind,
        "url": url,
        "name": name,
        "thumbnail_url": "",
        "preview_url": "",
        "caption": "",
        "duration": None,
        "error": "",
        "text": "",
        "remove": None,
        "point": "",
        **extra,
    }


def remove(action, **hidden):
    """An item's Remove button: posts the hidden fields (and the CSRF token) to action."""
    return {"action": action, "hidden": hidden}


def edit(label="Edit", add=None, open=False, text=""):
    """The Media card's edit mode (#43): a pencil in its header (or ``text``, such as "Edit",
    for apps without Bootstrap Icons) shows items' Remove buttons and, with ``add`` (from
    add()), an add tile at the end of the grid. ``open`` starts it in edit mode, such as right
    after a remove or upload."""
    return {"label": label, "add": add, "open": open, "text": text}


def add(action, accept="", name="files", label="Add files", single=False, **hidden):
    """The Media card's add tile: uploads the chosen files (field ``name``; one file with
    ``single``) to action, with the hidden fields and the CSRF token. ``accept`` is the file
    picker's accept attribute."""
    return {
        "action": action,
        "accept": accept,
        "name": name,
        "label": label,
        "single": single,
        "hidden": hidden,
    }
