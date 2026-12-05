from django import forms
from django.http import QueryDict
from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase

from wildline_ui.cards import Row, inline, parts
from wildline_ui.forms import LocationPickerField, RecordSearchField


class PlaceForm(forms.Form):
    species = forms.CharField(help_text="What kind of animal")
    notes = forms.CharField(widget=forms.Textarea, required=False)


def card(**edit):
    form = PlaceForm(initial={"species": "Gull"})
    return {
        "id": "animal-box",
        "title": "Animal",
        "edit": {
            "action": "/save/",
            "hidden": {"version": 3},
            "label": "Edit animal",
            **edit,
        }
        if edit is not None
        else None,
        "rows": [
            {
                "label": "Species",
                "help": "What kind",
                "text": "Gull",
                "inputs": [form["species"]],
            },
            {"label": "Notes", "text": "", "inputs": [form["notes"]]},
            {"label": "Band", "text": "A12", "hidden": True},
            {"label": "ID", "text": "7"},
            {"label": "Add tag", "edit_only": True, "inputs": [form["notes"]]},
        ],
    }


class PartsTests(SimpleTestCase):
    def test_split_keeps_order(self):
        split = parts(card()["rows"])
        # Empty rows show with the rest; only hidden ones fold under "Show all" (#68).
        self.assertEqual([r.label for r in split.shown], ["Species", "Notes", "ID"])
        self.assertEqual([r.label for r in split.folded], ["Band"])
        # Editing: every row with inputs, and read-only rows with a value.
        self.assertEqual(
            [r.label for r in split.editing],
            ["Species", "Notes", "Band", "ID", "Add tag"],
        )
        # Hidden rows stay under "Show all" while editing too (#64); empty ones show (#68).
        self.assertEqual(
            [r.label for r in split.editing_shown], ["Species", "Notes", "ID", "Add tag"]
        )
        self.assertEqual([r.label for r in split.editing_folded], ["Band"])

    def test_empty_read_only_row_shows_while_editing(self):
        # It shows in view mode, so it stays while editing, unless it's hidden (#68).
        split = parts(
            [
                {"label": "Created by", "text": ""},
                {"label": "Fax", "text": "", "hidden": True},
            ]
        )
        self.assertEqual([r.label for r in split.shown], ["Created by"])
        self.assertEqual([r.label for r in split.editing], ["Created by"])
        self.assertEqual([r.label for r in split.editing_shown], ["Created by"])

    def test_inputs_that_need_filling_in_dont_fold(self):
        # A required input, or one with errors, can't hide under "Show all" (#64).
        form = PlaceForm(data={"species": ""})
        form.is_valid()
        rows = [
            {"label": "Species", "text": "", "hidden": True, "inputs": [form["species"]]},
            {"label": "Notes", "text": "", "inputs": [form["notes"]]},
        ]
        rows[1]["hidden"] = True
        split = parts(rows)
        self.assertEqual([r.label for r in split.editing_shown], ["Species"])
        self.assertEqual([r.label for r in split.editing_folded], ["Notes"])

    def test_empty_row_with_an_edit_template_is_edited(self):
        # Such as media with no files yet: its add tile shows while editing (#64).
        split = parts([{"label": "Files", "text": "", "edit_template": "files.html"}])
        self.assertEqual([r.label for r in split.editing], ["Files"])
        self.assertEqual([r.label for r in split.editing_shown], ["Files"])

    def test_extra_reaches_the_row(self):
        # More for a custom template, such as a map's dots (#58).
        self.assertEqual(Row.coerce({"label": "Pin", "extra": {"points": [1]}}).extra, {"points": [1]})

    def test_rows_from_objects_and_defaults(self):
        class Thing:
            label = "Name"
            text = None

        row = Row.coerce(Thing())
        self.assertEqual(
            (row.label, row.text, row.inputs, row.hidden), ("Name", "", [], False)
        )
        self.assertTrue(row.empty)
        self.assertFalse(row.folded)


class PinForm(forms.Form):
    pin = LocationPickerField()


class InlineEditorTests(SimpleTestCase):
    """An empty row's inputs in view mode, with a Save of their own (#51)."""

    def rows(self, text=""):
        form = PinForm(auto_id="inline_%s")
        return [
            {
                "label": "Pin",
                "text": text,
                "inputs": [PinForm()["pin"]],
                "inline": inline(
                    "/save/",
                    [form["pin"]],
                    hidden={"field": "pin"},
                    attrs={"hx-post": "/save/"},
                    buttons=[
                        {"text": "Clear pin", "attrs": {"data-wl-location-clear": ""}}
                    ],
                ),
            }
        ]

    def test_empty_row_with_an_editor_shows(self):
        split = parts(self.rows())
        self.assertEqual([r.label for r in split.shown], ["Pin"])
        self.assertEqual(split.folded, [])

    def test_hidden_row_still_folds(self):
        rows = self.rows()
        rows[0]["hidden"] = True
        self.assertEqual([r.label for r in parts(rows).folded], ["Pin"])

    def test_renders_its_own_form(self):
        html = render_to_string(
            "wildline_ui/cards/object.html", {"card": {"id": "c", "rows": self.rows()}}
        )
        self.assertIn('class="wl-inline-editor" method="post" action="/save/"', html)
        self.assertIn('hx-post="/save/"', html)
        self.assertIn('<input type="hidden" name="field" value="pin">', html)
        self.assertIn("data-wl-location-picker", html)
        self.assertIn('id="inline_pin_accuracy_slider"', html)
        self.assertIn(">Save</button>", html)
        self.assertIn(
            '<button type="button" class="btn btn-outline-secondary btn-sm" data-wl-location-clear="">Clear pin</button>',
            html,
        )
        self.assertNotIn("Not answered", html)

    def test_set_row_shows_its_value(self):
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {"card": {"id": "c", "rows": self.rows("1, 2")}},
        )
        self.assertNotIn("wl-inline-editor", html)
        self.assertIn("1, 2", html)


class TemplateTests(SimpleTestCase):
    def render(self, data):
        return render_to_string("wildline_ui/cards/object.html", {"card": data})

    def test_view_and_show_all(self):
        html = self.render(card())
        self.assertIn('<h3 class="h5 wl-card-title">Animal</h3>', html)
        self.assertIn('<dt title="What kind">Species</dt>', html)
        self.assertIn("Show all (1 more)", html)
        # The footer's label comes after the folded rows, so it stays at the bottom (#47).
        self.assertLess(
            html.index('class="wl-object-more'), html.index('class="wl-object-footer"')
        )
        self.assertIn('class="wl-more-toggle', html)
        self.assertIn("Not answered", html)
        self.assertNotIn("<script", html)

    def test_empty_rows_show_before_show_all(self):
        # Notes is empty, not hidden: "Not answered" in the main rows, not under "Show all" (#68).
        html = self.render(card())
        view = html[html.index('class="wl-object-view"'):html.index('class="wl-object-form"')]
        self.assertLess(view.index("Not answered"), view.index('class="wl-object-more'))

    def test_empty_read_only_row_while_editing(self):
        data = card()
        data["rows"] = [{"label": "Created by", "text": ""}]
        html = self.render(data)
        form = html[html.index('class="wl-object-form"'):]
        self.assertIn("Created by", form)
        self.assertIn("Not answered", form)

    def test_rows_under_show_all_carry_on_the_stripes(self):
        # Striped rows (#67): the folded rows after an odd number of shown ones are marked, so
        # every other row stays shaded across "Show all".
        data = card()
        data["edit"] = None
        data["rows"] = [
            {"label": "Species", "text": "Gull"},
            {"label": "Notes", "text": ""},  # empty rows count: they show (#68)
            {"label": "Band", "text": "A12", "hidden": True},
        ]
        self.assertNotIn("wl-rows-after-odd", self.render(data))
        data["rows"] = [
            {"label": "Species", "text": "Gull"},
            {"label": "Band", "text": "A12", "hidden": True},
        ]
        self.assertIn('class="wl-object-more wl-rows-after-odd"', self.render(data))

    def test_edit_form(self):
        html = self.render(card())
        self.assertIn('action="/save/"', html)
        self.assertIn('<input type="hidden" name="version" value="3">', html)
        self.assertIn('aria-label="Edit animal"', html)
        self.assertIn('placeholder="Species"', html)
        self.assertIn('title="What kind of animal"', html)
        self.assertIn('rows="2"', html)  # a textarea is short in its row
        self.assertNotIn(" checked", html)
        self.assertIn(" checked", self.render(card(open=True)))

    def test_fixed_edit(self):
        # A card that stays in edit mode (#89), such as a task's body: no pencil or Cancel, its
        # own Save label, and more buttons in the same row, such as one sending another form.
        data = card(open=True)
        data["edit"] = {
            **data["edit"],
            "fixed": True,
            "save_text": "Save and Complete",
            "buttons": [
                {"text": "Clear", "attrs": {"data-clear": ""}},
                {"text": "Skip", "type": "submit", "attrs": {"form": "skip"}, "end": True},
            ],
        }
        html = self.render(data)
        self.assertNotIn("wl-edit-button", html)
        self.assertNotIn(">Cancel<", html)
        row = html[html.index('class="wl-object-buttons"'):]
        row = row[: row.index("</div>")]
        self.assertIn(">Save and Complete</button>", row)
        self.assertIn('<button type="button" class="btn btn-outline-secondary btn-sm" data-clear>', row.replace('data-clear=""', "data-clear"))
        self.assertIn('<button type="submit" class="btn btn-outline-secondary btn-sm wl-button-end" form="skip">Skip</button>', row)
        # Without it, the pencil, Save and Cancel as before.
        html = self.render(card())
        self.assertIn("wl-edit-button", html)
        self.assertIn(">Save</button>", html)
        self.assertIn(">Cancel<", html)

    def test_edit_form_folds_like_the_view(self):
        # Editing doesn't open what's folded (#64): its own "Show all" comes after them.
        html = self.render(card())
        form = html[html.index('class="wl-object-form"'):]
        self.assertIn('id="animal-box-more-editing"', form)
        self.assertIn("Show all (1 more)", form)
        self.assertLess(form.index('placeholder="Species"'), form.index('class="wl-object-more'))
        self.assertLess(form.index('class="wl-object-more'), form.index("A12"))

    def test_rows_without_inputs_keep_their_display(self):
        # A row the form can't change shows as in view mode, such as a map (#64), or its
        # edit_template, such as media with Remove buttons.
        data = card()
        data["rows"] = [
            {"label": "Where", "text": "1, 2", "template": "wl_test/where.html", "value": "W"},
            {"label": "Files", "text": "2 files", "template": "wl_test/where.html",
             "edit_template": "wl_test/files_edit.html", "value": "F"},
        ]
        from django.template import engines
        from unittest import mock
        templates = {
            "wl_test/where.html": "<i>map {{ value }}</i>",
            "wl_test/files_edit.html": "<b>remove {{ value }}</b>",
        }
        loader = engines["django"].engine
        original = loader.get_template

        def get_template(name, *args, **kwargs):
            if name in templates:
                return loader.from_string(templates[name])
            return original(name, *args, **kwargs)

        with mock.patch.object(loader, "get_template", get_template):
            html = self.render(data)
        form = html[html.index('class="wl-object-form"'):]
        self.assertIn("<i>map W</i>", form)
        self.assertIn("<b>remove F</b>", form)
        self.assertNotIn("2 files", form)

    def test_no_edit(self):
        data = card()
        data["edit"] = None
        html = self.render(data)
        self.assertNotIn("<form", html)
        self.assertNotIn("wl-edit-toggle", html)

    def test_errors_and_custom_template(self):
        form = PlaceForm(data={"species": ""})
        form.is_valid()
        html = self.render(
            {
                "id": "x",
                "title": "X",
                "edit": {"action": "/", "open": True, "errors": ["Give a name."]},
                "rows": [
                    {"label": "Species", "text": "", "inputs": [form["species"]]},
                    {
                        "label": "Where",
                        "text": "here",
                        "template": "wildline_ui/map.html",
                    },
                ],
            }
        )
        self.assertIn("is-invalid", html)
        self.assertIn("This field is required.", html)
        self.assertIn("Give a name.", html)

    def test_collapsed(self):
        html = self.render({**card(), "collapsed": True})
        self.assertIn("wl-collapsed-card", html)
        # Folded by a checkbox before the header, unchecked; its title is the label for it.
        self.assertIn(
            '<input type="checkbox" class="wl-fold-toggle wl-visually-hidden" '
            'id="animal-box-open" aria-label="Show Animal">',
            html,
        )
        self.assertLess(html.index("wl-fold-toggle"), html.index("wl-card-header"))
        self.assertIn(
            '<label for="animal-box-open" class="wl-fold-title"><span class="h5 wl-card-title" '
            'role="heading" aria-level="3">Animal</span>',
            html,
        )
        self.assertNotIn('id="animal-box-open" aria-label="Show Animal" checked', html)
        # Its rows and pencil are still there, for when it's opened.
        self.assertIn("Show all (1 more)", html)
        self.assertIn('aria-label="Edit animal"', html)
        self.assertNotIn("wl-fold-toggle", self.render(card()))

    def test_empty_card(self):
        html = self.render({"id": "e", "title": "E", "rows": []})
        self.assertIn("Nothing recorded yet.", html)

    def test_assets(self):
        html = Template("{% load wildline_ui %}{% object_card_assets %}").render(
            Context()
        )
        self.assertIn("wildline_ui/css/object-card.css", html)


class RelatedRowTests(SimpleTestCase):
    def test_inset_box_with_a_button(self):
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {
                "card": {
                    "id": "r",
                    "title": "Report",
                    "rows": [
                        {
                            "label": "Reporting party",
                            "text": "Sam",
                            "related": {"url": "/contacts/4/", "label": "Open contact"},
                        }
                    ],
                }
            },
        )
        self.assertIn('class="wl-related"', html)
        self.assertIn('href="/contacts/4/"', html)
        self.assertIn(
            'aria-label="Open contact"', html
        )  # an arrow, named for screen readers
        self.assertIn("<svg", html)

    def test_related_record_summary(self):
        """With a title, a related record uses the standard record summary (#29)."""
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {
                "card": {
                    "id": "r",
                    "title": "Report",
                    "rows": [
                        {
                            "label": "Reporting party",
                            "text": "Sam · (201) 555-0123",
                            "template": "never/used.html",
                            "related": {
                                "url": "/contacts/4/",
                                "label": "Open contact",
                                "title": "Sam",
                                "lines": [
                                    {
                                        "text": "(201) 555-0123",
                                        "href": "tel:+12015550123",
                                    },
                                    "Phone",
                                ],
                                "fields": [{"label": "Pronouns", "text": "they/them"}],
                            },
                        }
                    ],
                }
            },
        )
        self.assertIn('<div class="wl-backlink-title">Sam</div>', html)
        self.assertIn(
            '<a href="tel:+12015550123" hx-boost="false">(201) 555-0123</a>', html
        )
        self.assertIn('<div class="wl-backlink-line">Phone</div>', html)
        self.assertIn(
            '<dl class="wl-object-rows">', html
        )  # the Object card's rows (#53)
        self.assertIn("<dt>Pronouns</dt>", html)
        self.assertIn("they/them", html)
        self.assertIn('href="/contacts/4/"', html)

    def test_related_record_fields_only(self):
        """A related record with fields but no title or lines, such as one nested in a Backlinks
        item, still uses the record summary: just its rows (#63)."""
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {
                "card": {
                    "id": "r",
                    "title": "Call",
                    "rows": [
                        {
                            "label": "Contact",
                            "text": "(201) 555-0123",
                            "related": {
                                "url": "/contacts/4/",
                                "label": "Open contact",
                                "fields": [{"label": "Name", "text": "Sam Rivera"}],
                            },
                        }
                    ],
                }
            },
        )
        self.assertNotIn("wl-backlink-title", html)
        self.assertIn("<dt>Name</dt>", html)
        self.assertIn("Sam Rivera", html)
        self.assertNotIn("(201) 555-0123", html)  # the row's text gives way to the summary
        self.assertIn('href="/contacts/4/"', html)

    def test_related_record_summary_is_one_box_with_the_label_in_its_header(self):
        """A related record with its own summary is one box (#126): the row's label is its
        header, beside the arrow, not a label over a box. The <dt> stays for screen readers."""
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {
                "card": {
                    "id": "r",
                    "title": "Report created",
                    "rows": [
                        {
                            "label": "Voicemail",
                            "help": "What the report was created from.",
                            "text": "Voicemail from (201) 555-0123",
                            "related": {
                                "url": "/calls/9/",
                                "label": "Open call",
                                "fields": [{"label": "Recording", "text": "vm.mp3"}],
                            },
                        }
                    ],
                }
            },
        )
        self.assertIn(
            '<dt class="wl-related-dt wl-visually-hidden">Voicemail</dt>', html
        )
        self.assertIn('class="wl-related wl-related-boxed"', html)
        head = html.split('<div class="wl-related-head">', 1)[1].split("</div>", 1)[0]
        self.assertIn(
            '<span class="wl-related-label" title="What the report was created from." '
            'aria-hidden="true">Voicemail</span>',
            head,
        )
        self.assertIn('href="/calls/9/"', head)  # the arrow is in the header
        self.assertIn("<dt>Recording</dt>", html)  # the summary, under it

    def test_related_record_without_a_summary_keeps_its_label_above(self):
        """A related record with only its value keeps the label over a one-line box."""
        html = render_to_string(
            "wildline_ui/cards/object.html",
            {
                "card": {
                    "id": "r",
                    "title": "Report",
                    "rows": [
                        {
                            "label": "Reporting party",
                            "text": "Sam",
                            "related": {"url": "/contacts/4/", "label": "Open contact"},
                        }
                    ],
                }
            },
        )
        self.assertIn("<dt>Reporting party</dt>", html)
        self.assertNotIn("wl-related-boxed", html)

    def test_backlink_item_with_nested_related_record(self):
        """A Backlinks item of fields alone, one of them a related record's box (#63)."""
        html = render_to_string(
            "wildline_ui/cards/backlinks.html",
            {
                "card": {
                    "id": "calls",
                    "title": "Calls",
                    "items": [
                        {
                            "url": "/calls/9/",
                            "label": "Open the call",
                            "fields": [
                                {"label": "Direction", "text": "Incoming"},
                                {
                                    "label": "Contact",
                                    "text": "(201) 555-0123",
                                    "related": {
                                        "url": "/contacts/4/",
                                        "label": "Open contact",
                                        "title": "Sam Rivera",
                                        "lines": [{"text": "(201) 555-0123", "href": "tel:+12015550123"}],
                                    },
                                },
                            ],
                        }
                    ],
                }
            },
        )
        self.assertEqual(html.count('class="wl-backlink-title"'), 1)  # only the contact's
        self.assertIn('<div class="wl-backlink-title">Sam Rivera</div>', html)
        self.assertIn("<dt>Direction</dt>", html)
        self.assertIn('href="/calls/9/"', html)
        self.assertIn('href="/contacts/4/"', html)


class RecordSearchTests(TestCase):
    def setUp(self):
        from django.contrib.contenttypes.models import ContentType

        self.model = ContentType
        self.record = ContentType.objects.get_for_model(ContentType)

    def form(self, *args, **kwargs):
        class PickForm(forms.Form):
            record = RecordSearchField(
                self.model.objects.all(), search_url="/search/", placeholder="Find one"
            )

        return PickForm(*args, **kwargs)

    def test_renders_the_current_record_and_search_url(self):
        html = str(self.form(initial={"record": self.record.pk})["record"])
        self.assertIn(f'type="hidden" name="record" value="{self.record.pk}"', html)
        self.assertIn(f'value="{self.record}"', html)  # its label in the search box
        self.assertIn('data-wl-search-url="/search/"', html)
        self.assertIn('placeholder="Find one"', html)
        self.assertIn("wildline_ui/js/record-search.js", str(self.form().media))

    def test_checks_the_choice(self):
        self.assertTrue(self.form(data={"record": self.record.pk}).is_valid())
        self.assertFalse(self.form(data={"record": 99999}).is_valid())
        self.assertFalse(self.form(data={"record": "nope"}).is_valid())

    def test_in_a_card_row(self):
        html = str(
            self.form(initial={"record": self.record.pk})["record"].field.widget.render(
                "record", self.record.pk, {"id": "id_record"}
            )
        )
        self.assertIn('aria-controls="id_record_results"', html)

    def test_form_rows_on_their_own(self):
        form = self.form()
        html = render_to_string(
            "wildline_ui/cards/_object_form_rows.html",
            {"rows": [{"label": "Record", "inputs": [form["record"]]}, {"label": "Note", "text": "Kept"}]},
        )
        self.assertIn('<dl class="wl-object-rows">', html)
        self.assertIn("<dt>Record</dt>", html)
        self.assertIn("data-wl-record-search", html)
        self.assertIn("Kept", html)

    def suggested(self, **kwargs):
        form = self.form(**kwargs)
        form.fields["record"].suggestions = [
            {
                "id": self.record.pk,
                "label": "Nearby one",
                "note": "0.4 mi away",
                "record": {"title": "Nearby one", "fields": [{"label": "Species", "text": "Gull"}]},
            }
        ]
        form.fields["record"].suggestions_label = "Nearest"
        return form

    def test_suggestions_show_as_record_summaries(self):
        html = str(self.suggested()["record"])
        self.assertIn('role="radiogroup"', html)
        self.assertIn(">Nearest<", html)
        self.assertIn(f'type="radio" name="record" value="{self.record.pk}"', html)
        self.assertIn("Nearby one", html)
        self.assertIn("Gull", html)  # the record's summary fields
        self.assertIn("0.4 mi away", html)
        self.assertNotIn("checked", html)
        # The choice may be a suggestion, so the search box itself isn't required.
        self.assertNotIn("required", html)

    def test_a_suggestions_image_and_point(self):
        form = self.suggested()
        form.fields["record"].suggestions[0].update(image="/thumb/3", point="stranding-3")
        html = str(form["record"])
        self.assertIn(
            '<label class="wl-related wl-record-suggestion" data-wl-point="stranding-3" '
            "data-wl-point-select>",
            html,
        )
        self.assertIn('<img class="wl-record-suggestion-image" src="/thumb/3"', html)
        # Without them, neither shows.
        plain = str(self.suggested()["record"])
        self.assertNotIn("data-wl-point", plain)
        self.assertNotIn("wl-record-suggestion-image", plain)

    def test_a_chosen_suggestion_is_checked_not_searched(self):
        html = str(self.suggested(initial={"record": self.record.pk})["record"])
        self.assertIn(" checked", html)
        self.assertIn('type="hidden" name="record" value=""', html)
        self.assertNotIn(f'value="{self.record}"', html)

    def test_picking_a_suggestion(self):
        data = QueryDict(f"record=&record={self.record.pk}")
        form = self.suggested(data=data)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["record"], self.record)

    def test_suggestions_without_any_chosen(self):
        self.assertFalse(self.suggested(data=QueryDict("record=")).is_valid())

    def test_suggestions_stay_with_their_form(self):
        self.suggested()
        self.assertEqual(self.form().fields["record"].suggestions, [])

    def test_in_a_page_form(self):
        # Joining a page-wide form (#52): the hidden ID goes with the search box.
        html = str(
            self.form(initial={"record": self.record.pk})["record"].field.widget.render(
                "record", self.record.pk, {"id": "id_record", "form": "page-edit"}
            )
        )
        self.assertEqual(html.count('form="page-edit"'), 2)


class BacklinksTests(SimpleTestCase):
    def render(self, card):
        return render_to_string("wildline_ui/cards/backlinks.html", {"card": card})

    def test_items_with_arrows(self):
        html = self.render(
            {
                "id": "reports",
                "title": "Reports",
                "items": [
                    {
                        "title": "26-00001",
                        "badge": "Closed",
                        "lines": ["Nov 27", "via phone"],
                        "fields": [{"label": "Status", "text": "New"}],
                        "url": "/reports/26-00001/",
                        "label": "Open report 26-00001",
                    },
                    {"title": "26-00002"},  # no page: no arrow
                ],
            }
        )
        self.assertIn('<h3 class="h5 wl-card-title">Reports</h3>', html)
        self.assertIn('<span class="wl-backlinks-count">2</span>', html)
        self.assertEqual(html.count('class="wl-related"'), 2)
        self.assertEqual(html.count('class="wl-related-open"'), 1)
        self.assertIn('aria-label="Open report 26-00001"', html)
        self.assertIn("Closed</span>", html)
        self.assertIn("via phone", html)
        self.assertIn(
            "<dt>Status</dt>", html
        )  # label above value, as the Object card (#53)
        self.assertNotIn("wl-backlink-label", html)

    def test_linked_title(self):
        html = self.render(
            {
                "id": "d",
                "title": "Details",
                "items": [
                    {"title": "sam@example.org", "href": "mailto:sam@example.org"}
                ],
            }
        )
        self.assertIn(
            '<a href="mailto:sam@example.org" hx-boost="false">sam@example.org</a>',
            html,
        )

    def test_empty(self):
        html = self.render(
            {"id": "r", "title": "Reports", "empty_text": "No reports.", "items": []}
        )
        self.assertIn("No reports.", html)
        self.assertNotIn("wl-backlinks-count", html)


class BacklinksEditingTests(SimpleTestCase):
    def render(self, card):
        return render_to_string("wildline_ui/cards/backlinks.html", {"card": card})

    def form(self, data=None):
        class DetailForm(forms.Form):
            detail = forms.CharField(label="Phone", help_text="Clear it to remove it.")

        return DetailForm(data)

    def test_item_edit_and_remove(self):
        form = self.form({"detail": ""})
        html = self.render(
            {
                "id": "details",
                "title": "Contact details",
                "edit": {"label": "Edit contact details", "open": True},
                "items": [
                    {
                        "title": "(555) 010-0000",
                        "edit": {
                            "action": "/details/1/",
                            "label": "Edit phone",
                            "inputs": [form["detail"]],
                            "open": form.is_bound,
                            "remove": {"text": "Remove"},
                        },
                    },
                    {"title": "a@example.com"},
                ],
            }
        )
        self.assertIn(
            'id="details-editing" aria-label="Edit contact details" checked', html
        )
        self.assertIn('id="details-item-1-editing"', html)
        self.assertIn('aria-label="Edit phone" checked', html)
        self.assertIn('<label for="details-item-1-editing"', html)
        self.assertEqual(html.count("wl-backlink-editable"), 1)
        self.assertIn('action="/details/1/"', html)
        self.assertIn('name="remove" value="1"', html)
        self.assertIn("is-invalid", html)
        self.assertIn("This field is required.", html)
        self.assertNotIn("details-item-2-editing", html)
        self.assertNotIn("wl-add-toggle", html)

    def test_add_record(self):
        html = self.render(
            {
                "id": "details",
                "title": "Contact details",
                "empty_text": "None yet.",
                "items": [],
                "edit": {"label": "Edit contact details"},
                "add": {
                    "action": "/details/new/",
                    "label": "Add record",
                    "inputs": [self.form()["detail"]],
                },
            }
        )
        self.assertIn('<label for="details-editing"', html)
        self.assertIn('id="details-adding"', html)
        self.assertIn("w-100 wl-add-button", html)
        self.assertIn("Add record</label>", html)
        self.assertIn('action="/details/new/"', html)
        self.assertIn("None yet.", html)
        self.assertNotIn("wl-backlink-remove", html)

    def test_no_edit_no_pencils(self):
        """Without the card's edit, items' edits and the add are left out."""
        html = self.render(
            {
                "id": "d",
                "title": "D",
                "items": [{"title": "x", "edit": {"action": "/x/", "inputs": []}}],
                "add": {"action": "/new/", "inputs": []},
            }
        )
        self.assertNotIn("wl-item-toggle", html)
        self.assertNotIn("wl-add-toggle", html)
        self.assertNotIn("<form", html)
