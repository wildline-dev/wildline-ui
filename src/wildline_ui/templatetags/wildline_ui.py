import json
import re
from functools import cache

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from .. import cards
from ..cards import OBJECT_CARD_MEDIA, TIMELINE_ANSWERS_MEDIA, TIMELINE_MEDIA
from ..location import Location
from ..location import legend as location_legend
from ..location import points as location_points
from ..maps import MAP_MEDIA, map_options
from ..media import AUDIO_MEDIA, VIEWER_MEDIA

register = template.Library()

WILDLINE_CSS = "wildline_ui/css/wildline-slim.css"


@cache
def _read(path):
    found = finders.find(path)
    if not found:
        raise template.TemplateSyntaxError(f"inline_static: {path!r} not found")
    with open(found, encoding="utf-8") as fh:
        text = fh.read()
    return _compact_css(text) if path.endswith(".css") else text


def _compact_css(css):
    """*css* without its comments and the spaces around its braces, semicolons and commas
    (#109), so inlining it costs the page less. Not a full minifier: what's left is the same
    CSS."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r" ?([{},]) ?", r"\1", css)
    # Keeping "--x: ;" (an empty custom property, as Bootstrap's) as it is.
    return re.sub(r"(?<!:) ?; ?", ";", css).strip()


@register.simple_tag
def inline_static(path):
    """Return a static file's contents for inlining, e.g. CSS in a <style> tag.

    Inlining saves a round trip, which is the slow part on a weak signal.
    Only use it with files from the codebase, never user-supplied content.
    """
    if settings.DEBUG:
        _read.cache_clear()
    return mark_safe(_read(path))


@register.simple_tag
def wildline_css():
    """Return the shared Wildline stylesheet as an inline <style> element."""
    return format_html("<style>{}</style>", inline_static(WILDLINE_CSS))


@register.inclusion_tag("wildline_ui/map.html")
def location_map(
    location=None, points=(), picker=False, label="Map", css_class="", legend=None
):
    """A map of a location (a red pin, with its accuracy as a circle) and points (location
    tuples, as dots coloured by kind), with a legend when it has points (#14). ``legend``
    renames the legend's entries, such as {"location": "Report location"}. Needs the map's
    scripts on the page: a form's media, or {% location_map_assets %}.
    """
    location = Location.from_tuple(location) if location else None
    return {
        "picker": picker,
        "label": label,
        "class": css_class,
        "options_json": json.dumps(map_options()),
        "value_json": json.dumps(location.to_dict() if location else None),
        "points_json": json.dumps(location_points(points)),
        "legend": location_legend(
            points, has_pin=picker or bool(location), words=legend
        ),
    }


@register.simple_tag
def map_options_json():
    """The map options (wildline_ui.maps.map_options) as JSON, for an app's own map scripts to
    give WildlineMap.addLayers, such as in a data- attribute. Escaped for an attribute."""
    return json.dumps(map_options())


@register.simple_tag
def location_map_assets():
    """Leaflet and the picker script, for pages that swap maps in later (such as with htmx)."""
    return MAP_MEDIA.render()


@register.filter
def object_card_parts(rows):
    """An Object card's rows, split into shown, folded and editing (wildline_ui.cards.parts)."""
    return cards.parts(rows)


@register.filter
def has_record_summary(related):
    """Whether a related record's box uses the standard record summary: a title, lines or fields
    (#63). Such a box takes its row's label as its header (#126)."""
    return bool(
        isinstance(related, dict)
        and (related.get("title") or related.get("lines") or related.get("fields"))
    )


@register.filter
def object_card_input(bound_field, form_id=""):
    """A form field's input alone, small, for editing a value in its row of an Object card.
    With a form id, such as a page-wide edit form's (#52), it belongs to that form."""
    return cards.inline_input(bound_field, form_id)


@register.filter
def timeline_items(items):
    """A Timeline card's items (#71), as wildline_ui.cards.TimelineItem."""
    return cards.timeline_items(items)


@register.filter
def timeline_runs(items, card_id=""):
    """A cards-style Timeline card's items (#114), each run of hidden ones as one gap
    (wildline_ui.cards.TimelineGap)."""
    return cards.timeline_runs(items, card_id)


@register.simple_tag
def timeline_card_assets():
    """The Timeline card's stylesheets (#71)."""
    return TIMELINE_MEDIA.render()


@register.simple_tag
def timeline_answers_assets(inline=False):
    """The answered dot's script (#120), inlined with inline=True, for the public site."""
    if inline:
        return inline_media(TIMELINE_ANSWERS_MEDIA)
    return TIMELINE_ANSWERS_MEDIA.render()


@register.filter
def backlink_toggle(card_id, number):
    """The id of the checkbox that opens a Backlinks item's form (#25), from the card's id and
    the item's place in the list."""
    return f"{card_id}-item-{number}-editing"


@register.simple_tag
def object_card_assets():
    """The Object card's stylesheet."""
    return OBJECT_CARD_MEDIA.render()


@register.inclusion_tag("wildline_ui/audio_player.html")
def audio_player(src, duration=None, label="", error=""):
    """A voicemail's or recording's player (#7). Needs {% audio_player_assets %} on the page."""
    return {"src": src, "duration": duration, "label": label, "error": error}


@register.simple_tag
def audio_player_assets():
    """wavesurfer.js and the player script, for pages with audio players (#7)."""
    return AUDIO_MEDIA.render()


@register.simple_tag
def media_viewer_assets():
    """The Media card's viewer and its audio players (#6, #7)."""
    return VIEWER_MEDIA.render()


@register.simple_tag
def inline_media(media):
    """A form's or widget's Media inlined as <style> and <script> elements, for pages that
    should load in one request on a weak signal (the public site). Codebase files only."""

    def path(asset):
        return getattr(
            asset, "_path", asset
        )  # Django 6 wraps paths in Script and Stylesheet

    parts = [
        format_html("<style>{}</style>", inline_static(path(asset)))
        for medium in sorted(media._css)
        for asset in media._css[medium]
    ]
    parts += [
        format_html("<script>{}</script>", inline_static(path(asset)))
        for asset in media._js
    ]
    return mark_safe("\n".join(parts))
