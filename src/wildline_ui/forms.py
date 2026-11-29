"""The location picker as a form field (#3): a map to place a pin on, and any points (such as
where a photo was taken) to choose from. Its value is a ``Location``, or None."""

from django import forms

from .location import KEYS, Location, points
from .maps import MAP_MEDIA, map_options

# The accuracy slider's steps, in metres (#3): from a pin on the spot to "somewhere in town".
# The accuracy slider's range, in metres. It moves smoothly on a log scale, so the small
# values stay as easy to set as the large ones.
ACCURACY_RANGE = (10, 10000)


class LocationPickerWidget(forms.MultiWidget):
    """Hidden latitude, longitude and accuracy inputs, and the map that sets them.

    ``points`` are location tuples to show and choose from (see ``location.Point``).
    ``locate`` adds a "Use my location" button that asks the device for its position.
    ``clear`` adds a "Clear pin" button under the map. Leave it out when the form has its own
    button with ``data-wl-location-clear``, such as between Save and Cancel.
    Its accuracy slider sets a rough accuracy, shown as a circle, for a pin placed by hand.
    """

    template_name = "wildline_ui/widgets/location_picker.html"

    def __init__(
        self,
        attrs=None,
        *,
        points=(),
        locate=False,
        clear=True,
        help_text=None,
        legend=None,
    ):
        self.points = points
        self.clear = clear
        self.legend = legend
        self.locate = locate
        self.help_text = help_text
        super().__init__(
            {key: forms.HiddenInput(attrs={"data-wl-input": key}) for key in KEYS},
            attrs,
        )

    @property
    def is_hidden(self):
        return False  # its inputs are hidden, but the map shows

    @property
    def media(self):
        return MAP_MEDIA

    def decompress(self, value):
        location = Location.from_tuple(value)
        if not location:
            return [None, None, None]
        return [location.latitude, location.longitude, location.accuracy_m]

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        if not isinstance(value, list | tuple):
            value = self.decompress(value)
        context["widget"].update(
            location=Location.from_tuple(list(value)),
            points=points(self.points),
            options=map_options(),
            locate=self.locate,
            clear=self.clear,
            help_text=self.help_text,
            legend=self.legend,
            accuracy_min=ACCURACY_RANGE[0],
            accuracy_max=ACCURACY_RANGE[1],
        )
        return context


class LocationPickerField(forms.MultiValueField):
    widget = LocationPickerWidget

    def __init__(
        self,
        *,
        points=(),
        locate=False,
        clear=True,
        legend=None,
        required=False,
        **kwargs,
    ):
        fields = (
            forms.FloatField(min_value=-90, max_value=90, required=False),
            forms.FloatField(min_value=-180, max_value=180, required=False),
            forms.FloatField(min_value=0, required=False),
        )
        kwargs.setdefault(
            "widget",
            LocationPickerWidget(
                points=points, locate=locate, clear=clear, legend=legend
            ),
        )
        super().__init__(fields, required=required, require_all_fields=False, **kwargs)
        self.error_messages["required"] = "Place the pin on the map."
        self.error_messages["incomplete"] = (
            "Set the pin again: its position was incomplete."
        )

    @property
    def points(self):
        return self.widget.points

    @points.setter
    def points(self, value):
        self.widget.points = value

    @property
    def legend(self):
        return self.widget.legend

    @legend.setter
    def legend(self, value):
        self.widget.legend = value

    def compress(self, data_list):
        latitude, longitude, accuracy = (list(data_list) + [None] * 3)[:3]
        if latitude is None and longitude is None:
            return None
        if latitude is None or longitude is None:
            raise forms.ValidationError(
                self.error_messages["incomplete"], code="incomplete"
            )
        return Location(latitude, longitude, accuracy)

    def has_changed(self, initial, data):
        if self.disabled:
            return False
        return Location.from_tuple(initial) != Location.from_tuple(data)


# A related record (a foreign key), picked by searching (#5).

RECORD_SEARCH_MEDIA = forms.Media(
    css={"all": ["wildline_ui/css/cards.css", "wildline_ui/css/object-card.css"]},
    js=["wildline_ui/js/record-search.js"],
)


class RecordSearchWidget(forms.Widget):
    """A hidden input with the record's ID, and a search box that sets it.

    As you type, ``wildline_ui/js/record-search.js`` asks ``search_url`` for ``?q=<text>`` and
    lists what it answers: JSON ``{"results": [{"id", "label", "detail"}]}``. Choosing one sets
    the ID. Without JavaScript the record stays as it was.

    ``suggestions`` (#57) are records offered under the search box before anyone types, such as
    the nearest ones: each a dict with ``id``, ``label`` (for the search box), ``record`` (the
    standard record summary, as a related record's box takes) and an optional ``note`` (such as
    "0.4 mi away"). Each is picked like a radio button, which needs no JavaScript; picking a search
    result instead clears it.
    """

    template_name = "wildline_ui/widgets/record_search.html"

    def __init__(self, attrs=None, *, search_url="", placeholder="Search"):
        self.search_url = search_url
        self.placeholder = placeholder
        self.current_label = None  # set by RecordSearchField
        self.suggestions = []
        self.suggestions_label = "Suggested"
        super().__init__(attrs)

    @property
    def media(self):
        return RECORD_SEARCH_MEDIA

    def get_context(self, name, value, attrs):
        if self.suggestions and attrs and attrs.get("required"):
            # The choice may be a suggestion, not the search box: the server checks it's made.
            attrs = {key: value for key, value in attrs.items() if key != "required"}
        context = super().get_context(name, value, attrs)
        chosen = (
            str(value.pk if hasattr(value, "pk") else value)
            if value not in (None, "")
            else ""
        )
        suggestions = [
            {**suggestion, "checked": str(suggestion["id"]) == chosen}
            for suggestion in self.suggestions
        ]
        # A suggestion that's chosen shows as its checked radio button, not in the search box.
        suggested = any(suggestion["checked"] for suggestion in suggestions)
        label = (
            self.current_label(value)
            if self.current_label and chosen and not suggested
            else ""
        )
        context["widget"].update(
            search_url=self.search_url,
            placeholder=self.placeholder,
            current=label,
            suggestions=suggestions,
            suggestions_label=self.suggestions_label,
        )
        if suggested:
            context["widget"]["value"] = ""
        return context

    def value_from_datadict(self, data, files, name):
        # The hidden ID and the suggestions' radio buttons share the name: the last one set wins,
        # which is a checked suggestion (the script clears the other when either is chosen).
        values = data.getlist(name) if hasattr(data, "getlist") else [data.get(name)]
        chosen = [value for value in values if value not in (None, "")]
        return chosen[-1] if chosen else None


class RecordSearchField(forms.ModelChoiceField):
    """A foreign key picked by searching, rather than from a list of every record.

    ``search_url`` answers the widget's searches (see ``RecordSearchWidget``) from the same
    records as ``queryset``, which checks the choice. ``label_from_instance`` names the record
    in the search box. Set ``suggestions`` (see ``RecordSearchWidget``) on a form's copy of the
    field to offer records before anyone searches, under ``suggestions_label``.
    """

    widget = RecordSearchWidget

    def __init__(self, queryset, *, search_url, placeholder="Search", **kwargs):
        kwargs.setdefault(
            "widget", RecordSearchWidget(search_url=search_url, placeholder=placeholder)
        )
        super().__init__(queryset, **kwargs)
        self.widget.current_label = self._label_for

    @property
    def suggestions(self):
        return self.widget.suggestions

    @suggestions.setter
    def suggestions(self, value):
        self.widget.suggestions = list(value)

    @property
    def suggestions_label(self):
        return self.widget.suggestions_label

    @suggestions_label.setter
    def suggestions_label(self, value):
        self.widget.suggestions_label = value

    def _label_for(self, value):
        if isinstance(value, self.queryset.model):
            return self.label_from_instance(value)
        try:
            found = self.queryset.filter(pk=value).first()
        except (ValueError, TypeError):
            return ""
        return self.label_from_instance(found) if found else ""

    def __deepcopy__(self, memo):
        result = super().__deepcopy__(memo)
        result.widget.current_label = result._label_for
        return result
