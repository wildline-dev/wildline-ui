# wildline-ui

Shared low-bandwidth styling for Wildline Django apps: a slim Bootstrap 5.3 build (about 7.2 KB gzipped, no JavaScript) and template tags that inline it, so each page loads in a single request. It also has shared cards: a location picker (the only part with JavaScript, loaded only on pages with a map) an Object card for any record's fields, and a Backlinks card for the records that link to one.

## Use it in an app

```sh
uv add "wildline-ui @ git+https://github.com/wildline-dev/wildline-ui@v0.1.0"
```

Add `"wildline_ui"` to `INSTALLED_APPS` (it needs `django.contrib.staticfiles`), then in your base template:

```django
{% load wildline_ui %}
<head>
  ...
  {% wildline_css %}
</head>
```

`{% inline_static "path/in/static.css" %}` inlines any other static file the same way. Use it only for files from the codebase.

## Location picker and Location card

For maps of a location and picking one. A location is a `wildline_ui.location.Location(latitude, longitude, accuracy_m)`; the JSON every app stores and sends is `{"latitude", "longitude", "accuracy_m"}`, with accuracy left out when it isn't known.

In a form, `LocationPickerField` gives you a `Location` (or `None`). Its map shows *points*, location tuples `(latitude, longitude, accuracy_m, label)` such as where a photo was taken or the caller's shared location. Clicking a point sets the pin to it, with its accuracy. Clicking the map places a pin by hand, with no accuracy:

```python
from wildline_ui.forms import LocationPickerField

class PlaceForm(forms.Form):
    location = LocationPickerField(points=[(36.6, -121.9, 12, "Caller's location")], locate=True)
```

`locate=True` adds a "Use my location" button. The pin is a red dot inside a red circle as large as its accuracy; the accuracy slider sets a rough one, anywhere from 10 m to 10 km. The picker's map is square (no taller than 80% of the screen), with a search box across its top and a full-screen button under its zoom buttons ([leaflet.fullscreen](https://github.com/brunob/leaflet.fullscreen), vendored). What it does, such as "Pin placed.", is read out to screen readers but not shown. Drag the dot or click elsewhere to move it. A "Clear pin" button sits under the map; to put it with your form's own buttons instead, pass `clear=False` and add `<button type="button" data-wl-location-clear>Clear pin</button>` anywhere in the form. You can set points per form with `form.fields["location"].points = [...]`. The field's media brings Leaflet and `wildline_ui/js/location-picker.js`, so render `{{ form.media }}`. Pages that swap maps in later, such as with htmx, should load them up front with `{% location_map_assets %}`.

The Location card shows a read-only map, the location as text and, given `field`, the picker:

```django
{% include "wildline_ui/cards/location.html" with location=report.location points=points field=form.location %}
```

To add header buttons or wrap the picker in your own form, extend `wildline_ui/cards/location.html` and fill its `actions` and `editor` blocks. `{% location_map location points=points %}` is the read-only map on its own.

### Map providers and the Map/Satellite switch

Each map has *layers*, such as "Map" and "Satellite", and shows one at a time. Every map has a small switch in the corner, and the last choice is remembered in the browser. Read-only maps can be panned and zoomed too, with their zoom buttons (not the scroll wheel, which scrolls the page); only a picker's pin can be moved. With no settings, Map is OpenStreetMap and Satellite is Esri's World Imagery with place names, and neither needs a key.

Set `WILDLINE_UI_MAP` to change the layers, which layer shows first, or the starting view. It can be a dict, or the dotted path of a function that returns one, so an app can read it from its database:

```python
from wildline_ui import maps

WILDLINE_UI_MAP = {"layers": maps.mapbox_layers(token), "default_layer": maps.SATELLITE, "center": [36.6, -121.9], "zoom": 9}
WILDLINE_UI_MAP = "myapp.maps.map_options"  # a function returning such a dict
```

A map starts on its pin, closed in to `"pin_zoom"` (15), or fitted to its points and the pin's accuracy circle, as close as `"fit_zoom"` (17, two steps closer, so a tight cluster of dots comes apart).

`wildline_ui.maps` builds layers for `openstreetmap_layers()`, `esri_layers()` (keyless), `google_layers()` (also set `"google_api_key"`; it needs the Maps JavaScript API), `mapbox_layers(token, map_style)`, `maptiler_layers(key, map_style)`, `carto_layers(key, map_style)` (CARTO's free key removes its watermark), `stadia_layers(key, map_style)` (the key is optional with Stadia's domain authentication), `arcgis_layers(key)` and `custom_layers(map_url, satellite_url, attribution)`. `MAPBOX_STYLES`, `MAPTILER_STYLES`, `CARTO_STYLES` and `STADIA_STYLES` list each one's styles as `(id, label)`, the default first, such as CARTO's Positron and Voyager; the style is the Map layer, and CARTO and Stadia use Esri's imagery for Satellite. Google maps load [GoogleMutant](https://gitlab.com/IvanSanchez/Leaflet.GridLayer.GoogleMutant) and Google's script only on pages whose map uses Google, which keeps them within Google's terms. A key in these options reaches the browser, as every tile key must, so restrict it to your site's address. The older `{"tile_url": ..., "attribution": ...}` settings still work and give a single layer.

### Search box

The picker has a search box at the top of the map, above the zoom buttons ([leaflet-control-geocoder](https://github.com/perliedman/leaflet-control-geocoder), bundled and loaded only by pickers). It searches when Enter is pressed, never while typing, and moves the map to the place chosen; the pin is still placed by hand. Set `"geocoder"` in `WILDLINE_UI_MAP` to match your map provider: `maps.nominatim_geocoder()` (the default, OpenStreetMap's), `maps.esri_geocoder(token="")`, `maps.google_geocoder(key)` (the key needs the Geocoding API) or `maps.mapbox_geocoder(token)`, or `None` for no search box. Like a tile key, its key reaches the browser.

### Points tied to things on the page

A point can carry a key, such as `(location, "Photo seal.jpg", "photo", "media-12")` or `{"latitude": ..., "key": "media-12"}`. Anything on the page with `data-wl-point="media-12"`, such as a Media card item with `point="media-12"`, is tied to its dot: hovering either highlights both.

A point given as a dict can also be context, with `"fit": False`: it's drawn, but the map's starting view comes from the pin and the other points. Dispatch uses this for nearby open strandings (kind `"stranding"`, orange). With a `"url"`, clicking its dot on a read-only map opens that page. In a picker, choosing the dot still sets the pin.

To choose a record from its dot instead, mark the page's element for it with `data-wl-point-select` beside its `data-wl-point`, such as a radio's label: clicking the dot on a read-only map clicks that element. A dot with no such element still opens its `"url"`.

Your own map scripts can use the same layers: load them after `{% location_map_assets %}`, pass `{% map_options_json %}` in a `data-` attribute, and call `WildlineMap.addLayers(map, options, {toggle: true})`.

## Card headers

Every shared card starts with a header: its title, with any buttons on the right. To give headers a lightly shaded strip with a thin line under it that runs to the card's edges, add `wl-ruled-cards` to any element around the cards, such as a page's pane or `<body>`. The header then fills the top of the card, with the title and buttons centered between the card's top edge and the line, and is the same height with or without a button. Your own cards get the same header with `<div class="wl-card-header"><h3 class="h5 wl-card-title">Title</h3> ...buttons</div>` as the first thing in their `.card-body`.

## Striped rows

For a very faint gray on every other row, add `wl-striped-rows` to any element around them, such as `<body>`, and load `wildline_ui/css/rows.css` (`<link rel="stylesheet" href="{% static 'wildline_ui/css/rows.css' %}">`, or `{% inline_static "wildline_ui/css/rows.css" %}` in a `<style>`). It stripes a table's body rows (`.table`), a list group's items (`.list-group-item`) and the Object card's rows, which then run to the card's edges and carry on across "Show all". Rows in a related record's box stay plain. The first row is plain, so it doesn't run into a shaded header, and the shade is fainter than a ruled card header's so the two stay distinguishable. Tables use Bootstrap's own striping variable, so hover, `.table-active` and your own row highlights still show over it. Set `--wl-stripe-bg` to change the shade.

## Object card

Shows a record's fields and edits them in place, for any kind of record. The card only displays a dict; the view builds it, takes the POST, validates its own forms and renders the card again. Every row shows, an empty one as "Not answered", so it's clear what's still missing; hidden ones fold under "Show all (N more)". With `edit`, a pencil turns each row's value into its inputs in the same row, saved with one Save. Hovering a label shows its help. It needs no JavaScript: the pencil and "Show all" are checkboxes. "Show all" sits in a footer under a line that runs to the card's edges, and stays there once the rows are open.

```python
form = AnimalForm(instance=animal)
card = {
    "id": "animal-box",
    "title": "Animal",
    "edit": {"action": url, "hidden": {"version": animal.version}, "label": "Edit animal"},
    "rows": [
        {"label": "Species", "help": "What kind of animal", "text": animal.species, "inputs": [form["species"]]},
        {"label": "Band", "text": animal.band, "hidden": True},  # read-only while editing
    ],
}
```

```django
{% load wildline_ui %}
{% object_card_assets %}  {# in the page's head #}
{% include "wildline_ui/cards/object.html" with card=card %}
```

Each row takes `label`, `help`, `text` (empty shows "Not answered"), `hidden`, `template` and `value` (a custom display, such as a map, given `row` and `value`), `extra` (anything more that template needs, such as a map's points), `inputs` (bound form fields) and `edit_only` (a row only the form shows, such as "Add phone"). `edit` takes `action`, `hidden` (extra hidden inputs), `multipart`, `label` (the pencil's name), `open` (show the form, such as after errors), `errors` (messages above the inputs) and `text` (a text button, for apps without Bootstrap Icons). Rows can be dicts or objects; see `wildline_ui/cards.py`.

A row for a related record (a foreign key) takes `related`, `{"url": ..., "label": "Open contact"}`: its value shows in an inset box with an arrow to the record's page (`label` names the arrow for screen readers). Give `related` a `title`, `lines` or `fields` and its box uses the standard record summary, the same as a Backlinks item: `title` (a link with `href`, such as `tel:`), `badge`, `lines` (each a string or `{"text", "href"}`) and `fields` (`{"label", "text"}`, such as the record's summary fields; they show as the Object card's rows, label above value), so apps need no template of their own. Such a row is one box (#126): its label is the box's header, with the arrow at the header's right, and the summary is under it, rather than a label over a box that has labels of its own; the label stays in the row's `<dt>` for screen readers. A `related` with none of them keeps its label above a one-line box. To pick another one while editing, give the row a `RecordSearchField`:

```python
from wildline_ui.forms import RecordSearchField

reporting_party = RecordSearchField(ContactDetail.objects.all(), search_url=reverse("contacts:search"))
```

It's a `ModelChoiceField` whose widget is a search box: as you type, `wildline_ui/js/record-search.js` asks `search_url` for `?q=<text>`, which answers `{"results": [{"id", "label", "detail"}]}`. Render `{{ form.media }}` (or load the script up front on pages that swap the form in). To offer records before anyone types, such as the nearest ones, set the form's copy of the field's `suggestions`: each `{"id", "label", "record", "note"}`, where `record` is the standard record summary (as `related` takes) and `note` is optional, such as "0.4 mi away". They show under the search box as inset boxes, each picked with a radio button (no JavaScript needed), under `suggestions_label` ("Suggested" by default). Picking a search result clears them. A suggestion can also have an `"image"`, a thumbnail's URL shown beside it, and a `"point"`, a map point's key: hovering either highlights the other, and clicking the dot picks it (#93).

A form outside an Object card, such as an inline form for a new record, gets the card's editing rows (small label above full-width inputs) with `{% include "wildline_ui/cards/_object_form_rows.html" with rows=rows %}`, where each row has `label`, `help` and `inputs` (or `text`). To add header buttons or something under the rows, extend `wildline_ui/cards/object.html` and fill its `actions` and `footer` blocks. `{{ field|object_card_input }}` renders any field's input the same small way.

While editing, the hidden rows that fold in view mode stay folded under a "Show all" of their own, unless an input is required or has errors. A row with no inputs shows as it does in view mode, such as its map, or with `edit_template` its own display for editing, such as media with Remove buttons and an add tile. Dispatch uses that for a report's Attachments row.

An empty row can be filled in without the pencil: give it `inline`, from `wildline_ui.cards.inline(action, inputs, hidden=..., attrs=...)`. While the row has no value its inputs show in view mode in place of "Not answered" (under "Show all" if it's hidden), with a Save of their own that posts only them to `action`. `attrs` are more attributes for that form, such as htmx's. Once the row has a value it shows as usual. Since the card's edit form has the same inputs, render these from a form with another `auto_id` so their ids differ. Dispatch uses it for a location picker in an empty Location row.

A card that stays in edit mode, such as one that is the body of a task to check or fill it in, gets `"fixed": True` in its `edit`: no pencil and no Cancel (the Object, Media and Backlinks cards). `save_text` renames Save, such as "Save and Complete", and `buttons` adds buttons beside it, each `{"text", "attrs"}` with optional `"type"` (`"button"` unless set; `"submit"` with a `"form"` attribute sends another form on the page), `"style"` (`"outline-secondary"` unless set) and `"end"` (at the row's end). `inline()`'s `buttons` take the same keys. Your own cards' button rows get them with `{% include "wildline_ui/cards/_buttons.html" with buttons=edit.buttons %}`.

### Folded cards

A card that isn't relevant any more, such as a form whose answers are already on the record, can show folded to its header, with a chevron at the right that points down while folded and up once open. Clicking anywhere on the header opens it; its buttons show once it's open. Give the Object, Backlinks or Timeline card `"collapsed": True`, or include the Location, Media or Audio card `with collapsed=True` and a `card_id` (#83); the Backlinks, Media and Audio cards show their count beside the chevron, and the Timeline its note. A map in a folded card fits its view the first time the card opens. While a page's shared edit switch is on, a folded card shows open, so its inputs can be filled in. Your own cards fold the same way: put the switch first in the `.card-body` and the folded title in place of the `<h3>`, both with the card's `id` and `title`. `note` adds text beside the chevron, such as a count (`note_id` gives it an id, to update it):

```django
<section class="card" id="follow-up">
  <div class="card-body">
    {% include "wildline_ui/cards/_fold_toggle.html" with id="follow-up" title="Follow-up" %}
    <div class="wl-card-header">
      {% include "wildline_ui/cards/_fold_title.html" with id="follow-up" title="Follow-up" %}
      ...buttons
    </div>
    ...
  </div>
</section>
```

It needs no JavaScript: the switch is a checkbox, so a card is folded again each time the page draws it. Its styles are in `cards.css`, which every shared card's assets load.

### Naked cards

A card can show naked (#95): no border, background, padding or header, so its content fills its container, such as a map or photos running edge to edge. Give the Object, Backlinks or Timeline card `"naked": True`, or include the Location, Media or Audio card `with naked=True`. With the header go its title, its buttons (the `actions` block) and its pencil, so a naked card has no controls of its own: it shows its values, an `edit` with `scope` still switches with the page's shared edit switch, and `edit.fixed` still shows its form. Naked wins over `collapsed`, as a folded card needs its title to open. The title stays as the card's `aria-label`. Footers such as "Show all" stay, without the line across the card. Its styles are in `cards.css`.

## One Edit for a page's cards

Some pages want one Edit button for all of their cards instead of a pencil on each one, such as a report page. Put the shared edit switch first in a container around the cards and your page's buttons, and make your Edit button its label:

```django
<section id="report-pane">
  {% include "wildline_ui/cards/_edit_scope.html" with id="report-editing" label="Edit report" open=has_errors %}
  <header>
    <label for="report-editing" class="btn btn-sm btn-outline-primary wl-scope-button wl-when-viewing" aria-hidden="true">Edit</label>
    <span class="wl-when-editing"><button type="submit" form="report-edit" class="btn btn-sm btn-primary">Save</button> <a href="...">Cancel</a></span>
  </header>
  <form id="report-edit" method="post" action="...">{% csrf_token %}...</form>
  ...cards...
</section>
```

Give each card's `edit` `"scope": True` and it follows the switch, with no pencil of its own. An Object card's rows turn into inputs, a Media card shows Remove and its add tile, and a Backlinks card shows its items' pencils and its add button. Add `"form": "report-edit"` to an Object card's `edit` and its inputs join that form through the `form` attribute. The card then has no `<form>`, Save or Cancel of its own, so one Save posts every card's fields together. Without `form`, a card keeps its own form and Save. Media uploads and removals, and Backlinks items, still save on their own. `wl-when-editing` and `wl-when-viewing` show your own elements, such as Save and Cancel or a custom card's editor, in one mode or the other. Like the pencils, it needs no JavaScript.

## Backlinks card

Lists the records that link to the one shown, such as the reports a contact made or a stranding's assessments. Like the Object card, it shows a dict the view builds. Each item is an inset box in the same record summary as a related record's (`title`, `href`, `badge`, `lines`, `fields`), with an arrow to its page:

```python
card = {
    "id": "contact-reports",
    "title": "Reports",
    "empty_text": "No reports.",
    "items": [{"title": "26-00001", "badge": "Closed", "lines": ["Nov 27 11:40 PM"], "url": report_url, "label": "Open report 26-00001"}],
}
```

```django
{% include "wildline_ui/cards/backlinks.html" with card=card %}
```

An item's `fields` show as the Object card's rows under its title, and take the same keys, such as `template` and `value` for a custom display, or `related` for a related record's box nested inside the item. An item with only `fields`, no `title` or `lines`, shows just them. The view decides which, such as a record's summary fields or all of them. An item can take `template` and `value` for a custom display. It uses the Object card's stylesheet, `{% object_card_assets %}`.

An item's `media`, a list of Media card items (see below), shows under its summary the same way the Media card shows them: recordings as players, photos and videos as thumbnails that open full screen. Use it for a related record's files, such as a call's recording on a report. Pages with it also need `{% media_viewer_assets %}`.

Records with no page of their own, such as a contact's phone numbers, can be changed on the card instead. The card's `edit` puts a pencil in the header, which shows a pencil on each item with an `edit` and a full-width button for the card's `add` ("Add record"). Each opens its form in place with all its fields, and saving collapses it again. They are dicts like the Object card's `edit`, with the bound fields in `inputs` (an item's can add `remove`, a Remove button); the view saves each form. No JavaScript is needed: the pencils and the add button are checkboxes.

## Timeline card

For a record's task list: each task is a step on a line down the card, its dot showing whether it's done, to do, waiting on another task, or skipped. The view builds the dict and sorts the items; see `wildline_ui/cards.py` for every key:

```django
{% load wildline_ui %}
{% timeline_card_assets %}
{% include "wildline_ui/cards/timeline.html" with card=card %}
```

```python
card = {
    "id": "report-tasks",
    "title": "Tasks",
    "note": "1 of 3 done",
    "items": [
        {"status": "done", "title": "Take the report", "lines": ["Done Nov 29, 3:10 PM by Sam"]},
        {"status": "todo", "title": "Text the reporting party", "template": "tasks/_text.html", "value": form},
        {"status": "future", "title": "Pick up the seal", "lines": ["Waiting on: Text the reporting party"]},
    ],
}
```

An item with a `template` opens in place, such as a form to do the task right there. It's a `<details>`, so it needs no JavaScript; `open` opens it, such as after errors. An item with a `url` shows an arrow to the page where it's done instead, for pages where every byte counts. `status_label` replaces the status's own word ("Done", "To do", "Waiting", "Skipped"). To add header buttons, extend the template and fill its `actions` block; its `footer` block goes under the list, such as a form to add a task.

Leave out `title` and `note` for a card with no header, just its timeline (#76), such as on a page whose own heading already says what it is. `intro` is plain text above the timeline, with or without a header.

With `"cards": True`, each item is a card of its own beside its dot on the timeline's line (#73, #75, #79). Its ruled header has its title and its `badge` (a small grey tag, such as "Public"); its dot shows its status, and `status_label` is only for screen readers in this style (#85). Its lines, body and template are its body; and its `footer`, such as "Completed by Sam on December 1, 2026 at 7:34am", sits under a line at its foot. It folds with the same chevron as a folded card (#39): open while it's to do or waiting, folded to its header once it's done or skipped; `open` overrides that either way. An item with nothing under its title is just a header, with nothing to open. An item's `tone`, a Bootstrap colour (`primary`, `success`, `danger`, `secondary`, `warning` or `info`), colours its dot, its card's border and its header's tint, such as for who a task is for. With `attached`, an item's card hangs under the item before it (#99): it has no dot or time of its own, sharing that item's, and sits a little indented, joined to it by a short elbow, such as a card that item sent.

With `hidden`, an item in the cards style is tucked away (#114): each run of hidden items in a row shows as one gap on the line, a dashed stretch with an "N more" button, and clicking it opens the run in place (a `<details>`, so no JavaScript). N counts the run's items that aren't attached: an attached item is hidden with the item it hangs under. Under a shown item, attached items that are hidden form a gap of their own on its tree line, counting those. Each gap is a `<details data-timeline-gap>` whose id is its first item's id plus `-gap`, so a page that redraws the card can open the same gaps again.

With `"large": True`, the plain style's items are big boxes with large text and a bigger dot (#87), for pages anyone might use, such as the public site's task list. In the plain and large styles an item's `tone` is a `wl-tone-<tone>` class on it, for the page to colour (`timeline-cards.css` colours its dot), and `"dot": "filled"` makes its dot solid with no check (#105), such as for information sent to someone, which isn't a step that was done. In the large style an item's title is a header ruled off from what's under it, and its `footer` (such as "Sent at Dec 2, 11:45 PM") sits under a rule at the box's foot (#109); leave `footer` empty for none, such as on a pending item. An item with a `url` is one tap target over its whole box, with hover, pressed and focus states, and still no JavaScript. The cards style's CSS is in `timeline-cards.css`, which `{% timeline_card_assets %}` loads with `timeline.css`; a page that uses only the plain style, such as one that inlines its CSS, can load `timeline.css` alone.

For a form laid out as a timeline, such as the public site's (#120): an item with `"inline": True` holds its `template` inside its box as it is, with nothing to open; the template draws its own header with the `wl-timeline-header` class, so it can be a `<label>`. With `"answer": True` its dot becomes a check once it's answered: CSS (`:has()`) sees typed text and chosen buttons with no JavaScript (give text inputs a `placeholder`, even `" "`), and the optional `{% timeline_answers_assets %}` (`inline=True` to inline it) adds a tiny script for dates, files and a shared location. With `"capped": True` on the card, the line runs from the top of the list to its foot, to meet a wide `.wl-timeline-cap` box the page puts above and below it, such as the form's title and its Send button. With `"capped": "top"` there's a box above only, such as a page's title, and the line ends at the last item's dot (#124).

With `"tail": True` too, the template's `tail` block is a last step on the line with a grey dashed ring of its own (#79), like a waiting item's, such as a button to add another item; extend the template to fill it.

Two pieces are shared by any card: `.wl-card-badge`, a small grey tag beside a title (`_fold_title.html` takes `badge`, and `level` for its heading level), and `.wl-card-footer`, muted text under a line at a card's foot.

## Media and Audio cards

For a record's photos, videos and recordings. The cards take a list of item dicts that the view builds (see `wildline_ui/media.py`):

```python
from wildline_ui.media import PHOTO, item, remove

items = [
    item(7, PHOTO, photo.url, "seal.jpg", thumbnail_url=..., preview_url=..., caption="seal.jpg · 9:10 PM",
         remove=remove(remove_url, version=report.version)),
]
```

```django
{% include "wildline_ui/cards/media.html" with items=items card_id="media" %}
{% include "wildline_ui/cards/audio.html" with items=voicemails title="Voicemail" %}
```

- **Media card**: photos and videos show as a grid of thumbnails. Each opens a full-screen viewer, a native `<dialog>`; the full-size photo loads only when it's opened, and a video stops when it closes. Without JavaScript, a thumbnail is a link to the original. Recordings show as players. Any element with `data-wl-media-open="#<card_id>-<key>"` opens an item's viewer. Extend it to fill the `actions` and `editor` blocks, such as an upload form.
- **Audio card** and `{% audio_player src duration label error %}`: play/pause, a waveform and the time, drawn by wavesurfer.js (vendored). The waveform draws as the page loads, before play is pressed. Audio over 10 minutes gets a plain progress bar and downloads only when played. Playing one player pauses the others. Without JavaScript, the browser's own player shows.
- An audio item's `text`, such as a voicemail's transcript, shows in its own box under the player in either card, with its line breaks kept. The caption, such as the date and time, is the item's footer. Give it `caption=None` and it has no footer, only the player and its text, such as a recording among a related record's fields.
- Recordings in the Audio card are read-only: it shows no Remove button, even for an item with `remove`. The Media card keeps Remove for every item.
- **Editing the Media card** (#43): give it `edit` and it edits like the Object card. A pencil in the header switches it to edit mode, and only then do items' Remove buttons show. With `add`, the grid ends with an add tile the size of a thumbnail, a dashed outline with a plus, like a photo not yet uploaded. It opens the file picker, and the files upload as soon as they're chosen (without JavaScript, an Upload button shows under it). Pass `open=True` to start in edit mode, such as right after a remove or upload, so several can be removed in a row:

  ```python
  from wildline_ui.media import add, edit

  media_edit = edit("Edit media", add=add(upload_url, accept="image/*,video/*,audio/*", version=report.version), open=just_changed)
  ```

  ```django
  {% include "wildline_ui/cards/media.html" with items=items edit=media_edit %}
  ```

- **Choosing media** (#93): `_media_select.html` shows photos and videos as a grid of thumbnails that are checkboxes, inside your own form, such as the photos an assessment is based on. Each posts its item's key under `name`. They all start ticked, or with `selected` (keys as text) only those; unticked ones fade. Audio items are left out, and `point` ties a tile to its map dot as on the Media card. It needs no JavaScript:

  ```django
  {% include "wildline_ui/cards/_media_select.html" with items=items name="media" id="assess-media" label="Photos" %}
  ```

Load the scripts with `{% media_viewer_assets %}` (the Media card) or `{% audio_player_assets %}` (players only). Neither needs Bootstrap's JavaScript; icons are inline SVG.

## Upload fields

For forms that take a location or files from the person filling them in (`wildline_ui/uploads.py`):

```python
from wildline_ui.media import PHOTO, VIDEO
from wildline_ui.uploads import MB, LocationUploaderField, MediaUploaderField

class ReportForm(forms.Form):
    location = LocationUploaderField(required=False)  # a Location, or None
    files = MediaUploaderField(kinds=(PHOTO, VIDEO), limits={VIDEO: 50 * MB}, max_files=10, required=False)
```

- **LocationUploaderField**: a "Share my location" button that asks the device where it is and fills in hidden latitude, longitude and accuracy inputs. The button shows only where the browser can share a location. `required=True` asks for it with "Tap Share my location first." `submit=True` sends the form as soon as the location is shared, for a form that asks for nothing else (#90): its own submit buttons hide while the button shows, and stay as the fallback where the browser can't share a location. Store `location.to_dict()` or its three numbers.
- **MediaUploaderField**: one picker for several files. Each chosen file shows with a preview, its size and a Remove button, and a warning straight away if it's too large or not a kind the field takes. The server checks each file's type from its contents (never its name) and its size by kind; `clean` returns a list of files with `content_type` and `kind` set. Saving them is the app's job.

Both bring `form.media` (a small script and stylesheet, no Bootstrap JavaScript). Pages that should load in one request can inline it with `{% inline_media form.media %}`.

## Change the styles

The compiled CSS in `src/wildline_ui/static/wildline_ui/css/` is committed, so apps don't need Node. To add a Bootstrap component or utility, edit `assets/scss/wildline-slim.scss`, then:

```sh
npm ci
npm run build:css
```

Bump `version` in `pyproject.toml`, tag the release (e.g. `v0.2.0`), and update the tag in each app.

## Tests

```sh
DJANGO_SETTINGS_MODULE=tests.settings uv run python -m django test --pythonpath=.
```
