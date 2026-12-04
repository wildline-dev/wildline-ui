"""The Object card (#5): a record's fields from a dict the view builds, edited in place.

The card only displays. The view builds the dict, takes the POST, validates its own forms and
renders the card again (with ``edit["open"]`` to keep it in edit mode after errors). The dict:

    card = {
        "id": "report-box",               # unique on the page
        "title": "Report",
        "edit": {                          # None (or left out): no pencil
            "action": url,                 # the form posts here
            "hidden": {"version": 7},      # extra hidden inputs
            "multipart": False,            # True when an input takes files
            "label": "Edit report",        # the pencil's name for screen readers
            "open": False,                 # show the form, such as after errors
            "errors": [],                  # messages above the inputs (a form's non-field errors)
            "text": "",                    # a text pencil ("Edit"), for apps without Bootstrap Icons
        },
        "rows": [
            {
                "label": "Species",
                "help": "Shown on hovering the label",
                "text": "Gull",            # empty: "Not answered"
                "hidden": False,           # hidden rows fold under "Show all"; empty ones
                                           # show "Not answered" with the rest (#68)
                "template": None,          # a custom display, given row and value
                "edit_template": None,     # its display while editing, when it has no
                                           # inputs, such as media with Remove buttons and
                                           # an add tile (#64); else its usual display
                "value": None,             # for that template
                "inputs": [bound_field],   # its inputs while editing; [] keeps it read-only
                "edit_only": False,        # only while editing, such as "Add phone"
                "extra": None,             # more for its template, such as a map's points
                "inline": None,            # while empty, its inputs in view mode with their
                                           # own Save (#51), such as a location picker; see
                                           # inline() below
                "related": {               # a related record (a foreign key): an inset box,
                    "url": "/contacts/4/", # with a button to its page
                    "label": "Open contact",
                    "title": "Sam",        # with a title, its body is the standard record
                    "href": "",            # summary (#29), as for a Backlinks item: title (a
                    "lines": [             # link with href), badge, lines and fields. Without,
                        {"text": "(201) 555-0123", "href": "tel:+12015550123"},  # the row's
                    ],                     # value shows as usual.
                    "fields": [{"label": "Pronouns", "text": "they/them"}],
                },
            },
        ],
    }

Rows can be dicts or any object with those attributes; anything left out takes the default.

The Backlinks card (#17) lists the records that link to the one shown, such as the reports a
contact made, from a dict the same way (wildline_ui/cards/backlinks.html):

    card = {
        "id": "contact-reports",
        "title": "Reports",
        "empty_text": "No reports.",
        "items": [
            {
                "title": "26-00001",
                "badge": "Closed",                 # a small label beside the title
                "href": "",                        # makes the title a link, such as tel:
                "lines": ["Nov 27 11:40 PM"],      # under the title, muted; or {"text", "href"}
                "fields": [                        # then "Label: text" lines: the view picks
                    {"label": "Status", "text": "New"},  # them, such as a summary or all
                ],
                "url": "/reports/26-00001/",       # the arrow to its page
                "label": "Open report 26-00001",   # the arrow's name for screen readers
                "template": None,                  # a custom display, given item and value
                "value": None,
                "media": [],                       # its files, under its summary (#48): items
                                                   # from wildline_ui.media.item(), as players
                                                   # and thumbnails like the Media card's
                "edit": None,                      # see below
            },
        ],
        "edit": None,                              # see below
        "add": None,
    }

Records with no page of their own, such as a contact's phone numbers, can be changed on the
card instead (#25). The card's edit, {"label": "Edit contact details", "text": "", "open": False},
puts a pencil in the header. It shows a pencil on each item with an edit, and a full-width
button for the card's add (its label, such as "Add record"). Each opens its form in place, with
all its fields. An item's edit and the card's add take the same dict:

    {
        "action": "/contacts/7/details/12/",   # where the form posts
        "label": "Edit phone",                 # the button's name, for screen readers
        "inputs": [form["detail"]],            # bound fields, one row each
        "hidden": {"next": "..."},             # hidden inputs
        "errors": form.non_field_errors(),
        "open": form.is_bound,                 # open it again when it has errors (open the
        "multipart": False,                    # card's edit too)
        "save_text": "Save",
        "remove": {"text": "Remove", "name": "remove"},  # edit only: a Remove button, which
    }                                                    # posts name=1 with the form

The view saves each form and redirects back, as for the Object card.
"""

from dataclasses import dataclass, field, fields

from django.forms import Media

OBJECT_CARD_MEDIA = Media(
    css={"all": ["wildline_ui/css/cards.css", "wildline_ui/css/object-card.css"]}
)


@dataclass
class Row:
    label: str = ""
    help: str = ""
    text: str = ""
    hidden: bool = False
    template: str | None = None
    edit_template: str | None = None
    value: object = None
    inputs: list = field(default_factory=list)
    related: dict | None = None
    edit_only: bool = False
    inline: dict | None = None
    extra: dict | None = None

    @classmethod
    def coerce(cls, row):
        if isinstance(row, cls):
            return row
        get = (
            row.get
            if isinstance(row, dict)
            else lambda name, default: getattr(row, name, default)
        )
        values = {f.name: get(f.name, None) for f in fields(cls)}
        values = {name: value for name, value in values.items() if value is not None}
        values["inputs"] = list(values.get("inputs") or ())
        return cls(**values)

    @property
    def empty(self):
        return self.text in ("", [], ())

    @property
    def folded(self):
        # Only hidden rows fold under "Show all": an empty one shows with the rest, as "Not
        # answered" (or its inline editor, #51), so it's clear what still needs filling in (#68).
        return self.hidden

    @property
    def folded_editing(self):
        """Whether it stays under "Show all" while editing too (#64): as in view mode, unless
        it's only for editing, or an input needs filling in (a required one, or one with
        errors), which mustn't hide."""
        if self.edit_only or not self.folded:
            return False
        return not any(
            getattr(bound, "errors", None) or getattr(getattr(bound, "field", None), "required", False)
            for bound in self.inputs
        )


@dataclass
class Parts:
    shown: list  # rows that aren't hidden, with a value or not (#68)
    folded: list  # hidden ones: under "Show all (N more)"
    editing: list  # rows the form shows: with inputs or an edit_template, with a value, or
    # empty but not hidden, as in view mode (#68)
    editing_shown: list = field(default_factory=list)  # of those, the ones shown at first
    editing_folded: list = field(default_factory=list)  # and those under "Show all" (#64)


def inline(
    action,
    inputs,
    hidden=None,
    attrs=None,
    save_text="Save",
    multipart=False,
    buttons=(),
):
    """A row's inline editor (#51): while the row is empty, its inputs show in view mode with a
    Save button of their own, posting only them to ``action`` with the ``hidden`` inputs (and
    the CSRF token). ``attrs`` are more attributes for its form, such as htmx's to save it in
    place. ``buttons`` go beside Save, each {"text", "attrs"}, such as a location picker's
    Clear pin ({"data-wl-location-clear": ""}, with the field's clear=False). Once the row has
    a value it shows as usual, and the card's pencil edits it. Render
    the inputs with their own ids (such as a form with another auto_id), since the card's edit
    form has them too."""
    return {
        "action": action,
        "inputs": list(inputs),
        "hidden": hidden or {},
        "attrs": attrs or {},
        "save_text": save_text,
        "multipart": multipart,
        "buttons": list(buttons),
    }


def parts(rows):
    """Split a card's rows for display and editing, keeping their order."""
    rows = [Row.coerce(row) for row in rows or ()]
    editing = [
        row
        for row in rows
        if row.inputs or row.edit_template or not row.empty or not row.hidden
    ]
    return Parts(
        shown=[row for row in rows if not row.folded and not row.edit_only],
        folded=[row for row in rows if row.folded and not row.edit_only],
        editing=editing,
        editing_shown=[row for row in editing if not row.folded_editing],
        editing_folded=[row for row in editing if row.folded_editing],
    )


def inline_input(bound_field, form_id=""):
    """A form field's input alone, small, for editing a value where it's shown: its label is the
    placeholder and the name screen readers read, its help text the tooltip. With ``form_id``
    it belongs to that ``<form>`` elsewhere on the page (#52), through the form attribute."""
    widget = bound_field.field.widget
    input_type = getattr(widget, "input_type", "")
    if input_type == "checkbox":
        css = "form-check-input"
    elif input_type == "select" or widget.__class__.__name__.endswith("Select"):
        css = "form-select form-select-sm"
    else:
        css = "form-control form-control-sm"
    if bound_field.errors:
        css += " is-invalid"
    existing = widget.attrs.get("class")
    attrs = {
        "class": f"{existing} {css}" if existing else css,
        "aria-label": bound_field.label,
    }
    if input_type not in ("checkbox", "file", "select") and not hasattr(
        widget, "widgets"
    ):
        attrs["placeholder"] = bound_field.label
    if bound_field.help_text:
        attrs["title"] = bound_field.help_text
    if (
        widget.__class__.__name__ == "Textarea"
        and str(widget.attrs.get("rows")) == "10"
    ):
        attrs["rows"] = (
            2  # Django's default is 10: short in a row; drag its corner for more
        )
    if form_id:
        attrs["form"] = form_id
    return bound_field.as_widget(attrs=attrs)


# The Timeline card (#71): a record's task list, in wildline_ui/cards/timeline.html.
#
#     card = {
#         "id": "report-tasks",
#         "title": "Tasks",                    # with no title or note, no header (#76)
#         "note": "2 of 5 done",               # beside the title
#         "intro": "",                         # plain text above the timeline (#76)
#         "empty_text": "No tasks.",
#         "large": False,                     # big boxes, each with a url one tap target (#87)
#         "capped": False,                    # the line meets boxes above and below (#120);
#                                             # "top": a box above only (#124)
#         "items": [
#             {
#                 "id": "task-12",             # the item's element id
#                 "status": "todo",            # done, todo, future or skipped
#                 "status_label": "",          # instead of its status's own word
#                 "title": "Call the reporting party",
#                 "badge": "Public",           # a small label beside the title
#                 "lines": ["Done Nov 29, 3:10 PM by Sam"],  # muted, under it; or {"text", "href"}
#                 "body": "",                  # plain text under the lines
#                 "template": None,            # opens in place: given item and value, such as
#                 "value": None,               # a form to do it there
#                 "open": False,               # open it, such as after errors
#                 "url": "",                   # or an arrow to the page where it's done
#                 "label": "",                 # the arrow's name for screen readers
#                 "inline": False,             # large style: template inside its box (#120)
#                 "answer": False,             # large style: checked once answered (#120)
#             },
#         ],
#     }
#
# Items show in the order given: the view sorts them (done by when, then to do, then future).

TIMELINE_MEDIA = Media(
    css={
        "all": [
            "wildline_ui/css/cards.css",
            "wildline_ui/css/object-card.css",
            "wildline_ui/css/timeline.css",
            # The cards style (#73), in a file of its own (#87).
            "wildline_ui/css/timeline-cards.css",
        ]
    }
)

# The answered dot's script (#120): marks an answer item once anything in it has a value,
# where CSS can't see it (dates, files, a shared location). Optional: without it, CSS alone checks
# the dot for typed text and chosen buttons.
TIMELINE_ANSWERS_MEDIA = Media(js=["wildline_ui/js/timeline-answers.js"])

TIMELINE_STATUSES = {
    "done": "Done",
    "todo": "To do",
    "future": "Waiting",
    "skipped": "Skipped",
}


TIMELINE_TONES = ("primary", "success", "danger", "secondary", "warning", "info")


@dataclass
class TimelineItem:
    status: str = "todo"
    title: str = ""
    id: str = ""
    status_label: str = ""
    badge: str = ""
    lines: list = field(default_factory=list)
    body: str = ""
    template: str | None = None
    value: object = None
    # Whether it starts open. Left None, a card (the cards style, #73) is open while it's to do
    # or waiting, and folded to its title once it's done or skipped.
    open: bool | None = None
    url: str = ""
    label: str = ""
    # The cards style's footer (#75): text under a line at the card's foot, such as who did it
    # and when.
    footer: str = ""
    # The cards style's colour (#79): a Bootstrap colour name (primary, success, danger,
    # secondary, warning, info) for its dot, border and header, such as who it's for.
    tone: str = ""
    # When it happened, for the cards style (#79): short, beside its dot ("7:34am", or
    # "Dec 1\n7:34am" on two lines), and in full for a tooltip and screen readers.
    when: str = ""
    when_label: str = ""
    # The cards style (#99): hung under the item before it, sharing its dot and time, such as a
    # card that item sent.
    attached: bool = False
    # "filled" (#105): a solid dot with no check, such as for information, which isn't a step
    # that was done. "" for the dot its status gives it.
    dot: str = ""
    # The cards style (#114): tucked away behind an "N more" gap on the line with the hidden items
    # next to it, opened by clicking the gap. An attached item goes with the item it hangs under,
    # whatever its own hidden says.
    hidden: bool = False
    # The large style (#120): its template inside its box, with nothing to open, such as a form's
    # question, which draws its own header.
    inline: bool = False
    # The large style (#120): its dot turns to a check once something in it is answered.
    answer: bool = False

    @property
    def expanded(self):
        if self.open is not None:
            return self.open
        return self.status in ("todo", "future")

    @property
    def has_panel(self):
        """Whether there's anything under its title, for the cards style."""
        return bool(self.lines or self.body or self.template or self.footer)

    def __post_init__(self):
        if self.status not in TIMELINE_STATUSES:
            raise ValueError(f"A timeline item's status is one of {', '.join(TIMELINE_STATUSES)}.")
        if self.tone and self.tone not in TIMELINE_TONES:
            raise ValueError(f"A timeline item's tone is one of {', '.join(TIMELINE_TONES)}.")
        if not self.status_label:
            self.status_label = TIMELINE_STATUSES[self.status]

    @classmethod
    def coerce(cls, item):
        if isinstance(item, cls):
            return item
        get = (
            item.get
            if isinstance(item, dict)
            else lambda name, default: getattr(item, name, default)
        )
        values = {f.name: get(f.name, None) for f in fields(cls)}
        values = {name: value for name, value in values.items() if value is not None}
        values["lines"] = list(values.get("lines") or ())
        return cls(**values)


def timeline_items(items):
    """A Timeline card's items as TimelineItems, with each status's word filled in."""
    return [TimelineItem.coerce(item) for item in items or ()]


@dataclass
class TimelineGap:
    """A run of hidden items in the cards style (#114): one gap on the line, "N more". A gap of
    top-level items counts those, not the attached items that go with them; a gap of attached
    items, under a shown item (attached), counts those, and sits indented on its tree line. Its
    id comes from its first item's, so a page can open it again after it redraws the card."""

    id: str
    items: list
    attached: bool = False
    gap: bool = True

    @property
    def count(self):
        return sum(1 for item in self.items if self.attached or not item.attached)


def timeline_runs(items, card_id=""):
    """A Timeline card's items for the cards style (#114): each shown item as it is, and each run
    of hidden ones in a row as a TimelineGap. An attached item is hidden with the item it hangs
    under; under a shown one, its own hidden tucks it into a gap of attached items there."""
    runs, parent_hidden = [], False
    for number, item in enumerate(timeline_items(items), start=1):
        if not item.attached:
            parent_hidden = item.hidden
        hidden = parent_hidden or item.hidden
        attached = item.attached and not parent_hidden
        if not hidden:
            runs.append(item)
            continue
        last = runs[-1] if runs else None
        if not (isinstance(last, TimelineGap) and last.attached == attached):
            first = item.id or f"{card_id or 'timeline'}-item-{number}"
            last = TimelineGap(id=f"{first}-gap", items=[], attached=attached)
            runs.append(last)
        last.items.append(item)
    return runs
