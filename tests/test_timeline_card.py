from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import SimpleTestCase

from wildline_ui.cards import TimelineItem, timeline_items


def card(*items, **extra):
    return {"id": "report-tasks", "title": "Tasks", "items": list(items), **extra}


class TimelineItemTests(SimpleTestCase):
    def test_status_word_filled_in(self):
        items = timeline_items(
            [{"title": "Call", "status": "future"}, {"title": "Text"}]
        )
        self.assertEqual([i.status_label for i in items], ["Waiting", "To do"])

    def test_own_status_word_kept(self):
        item = TimelineItem.coerce(
            {"title": "Call", "status": "done", "status_label": "Called"}
        )
        self.assertEqual(item.status_label, "Called")

    def test_unknown_status_refused(self):
        with self.assertRaises(ValueError):
            TimelineItem(status="later")

    def test_objects_coerced_like_dicts(self):
        class Task:
            title = "Send the form"
            status = "skipped"
            lines = ("Skipped by Sam",)

        item = TimelineItem.coerce(Task())
        self.assertEqual(
            (item.title, item.status_label, item.lines),
            ("Send the form", "Skipped", ["Skipped by Sam"]),
        )


class TimelineCardTests(SimpleTestCase):
    def render(self, card_):
        return render_to_string("wildline_ui/cards/timeline.html", {"card": card_})

    def test_items_in_order_with_status_classes(self):
        html = self.render(
            card(
                {
                    "title": "Take the report",
                    "status": "done",
                    "lines": ["Done by Sam"],
                },
                {"title": "Call the reporting party", "status": "todo"},
                {
                    "title": "Pick up",
                    "status": "future",
                    "lines": ["Waiting on: Call the reporting party"],
                },
            )
        )
        self.assertLess(
            html.index("Take the report"), html.index("Call the reporting party")
        )
        self.assertIn("wl-timeline-done", html)
        self.assertIn("wl-timeline-future", html)
        self.assertIn("Waiting on: Call the reporting party", html)
        self.assertNotIn("<details", html)

    def test_header_by_default(self):
        html = self.render(card({"title": "Call", "status": "todo"}))
        self.assertIn("wl-card-header", html)
        self.assertIn(">Tasks</h3>", html)

    def test_no_title_no_header(self):
        html = self.render(card({"title": "Call", "status": "todo"}, title=""))
        self.assertNotIn("wl-card-header", html)
        self.assertNotIn("<h3", html)
        self.assertIn("wl-timeline-todo", html)

    def test_intro_above_the_timeline(self):
        html = self.render(
            card({"title": "Call", "status": "todo"}, intro="We'll be in touch.\nThanks!")
        )
        self.assertIn("We&#x27;ll be in touch.<br>Thanks!", html)
        self.assertLess(html.index("wl-timeline-intro"), html.index("wl-timeline-todo"))
        self.assertNotIn("wl-timeline-intro", self.render(card({"title": "Call"})))

    def test_item_with_template_opens_in_place(self):
        html = self.render(
            card(
                {
                    "title": "Confirm",
                    "status": "todo",
                    "template": "wildline_ui/icons/plus.html",
                    "open": True,
                }
            )
        )
        self.assertIn('<details class="wl-timeline-details" open>', html)
        self.assertIn("wl-timeline-panel", html)

    def test_item_with_url_links_out(self):
        html = self.render(
            card(
                {
                    "title": "Send photos",
                    "url": "/ABC123/2",
                    "label": "Open Send photos",
                }
            )
        )
        self.assertIn('href="/ABC123/2"', html)
        self.assertIn('aria-label="Open Send photos"', html)

    def test_empty_and_note(self):
        html = self.render(card(empty_text="No tasks.", note="0 of 0 done"))
        self.assertIn("No tasks.", html)
        self.assertIn("0 of 0 done", html)

    def test_cards_style_nested_cards(self):
        """#73, #75: each item is a card of its own, with no list, folded once it's done or
        skipped with the folded cards' chevron."""
        html = self.render(
            card(
                {
                    "id": "task-1",
                    "title": "Take the report",
                    "status": "done",
                    "footer": "Completed by Sam on December 1, 2026 at 7:34am",
                },
                {
                    "title": "Call",
                    "status": "todo",
                    "badge": "Public",
                    "template": "wildline_ui/icons/plus.html",
                },
                {"title": "Pick up", "status": "future", "lines": ["Waiting on: Call"]},
                {"title": "Old", "status": "skipped"},
                cards=True,
            )
        )
        # On the line, each beside its dot (#79).
        self.assertIn('class="wl-timeline wl-timeline-cards wl-ruled-cards"', html)
        self.assertEqual(html.count('class="wl-timeline-dot"'), 4)
        self.assertEqual(html.count('class="card wl-task-card'), 4)
        done, todo, future = html.split('class="wl-fold-toggle wl-visually-hidden"')[1:]
        # Folded once it's done; its footer under a line.
        self.assertIn('id="task-1-open"', done)
        self.assertNotIn("checked", done.split(">")[0])
        self.assertIn(
            '<div class="wl-card-footer">Completed by Sam on December 1, 2026 at 7:34am</div>',
            done,
        )
        self.assertIn("wl-fold-chevron", done)
        # Open while to do or waiting; an item without an id gets one from the card's.
        self.assertIn('id="report-tasks-item-2-open"', todo)
        self.assertIn("checked", todo.split(">")[0])
        self.assertIn('<span class="wl-card-badge">Public</span>', todo)
        self.assertIn('aria-level="4"', todo)
        self.assertIn("checked", future.split(">")[0])
        # Nothing under its title: just the header, nothing to open.
        self.assertIn(
            '<span class="h5 wl-card-title" role="heading" aria-level="4">Old</span>', html
        )

    def test_cards_style_tone(self):
        """#79: a tone colours the item's dot, border and header."""
        html = self.render(
            card({"title": "Send photos", "tone": "success", "footer": "x"}, cards=True)
        )
        self.assertIn('class="wl-timeline-item wl-timeline-todo wl-tone-success"', html)
        with self.assertRaises(ValueError):
            TimelineItem(tone="green")

    def test_cards_style_when(self):
        """#79: when it happened, beside its dot, and in a tooltip from tapping the dot."""
        html = self.render(
            card(
                {
                    "id": "task-1",
                    "title": "Call",
                    "status": "done",
                    "when": "Dec 1\n7:34am",
                    "when_label": "Completed December 1, 2026 at 7:34am",
                },
                {"title": "Later", "status": "future"},
                cards=True,
            )
        )
        self.assertIn('<label for="task-1-when" class="wl-timeline-dot"', html)
        self.assertIn('<span class="wl-timeline-when" aria-hidden="true">Dec 1<br>7:34am</span>', html)
        self.assertIn(
            '<span class="wl-timeline-tip" aria-hidden="true">Completed December 1, 2026 at 7:34am</span>',
            html,
        )
        # Nothing has happened to a waiting one yet: a plain dot.
        self.assertEqual(html.count('<span class="wl-timeline-dot" aria-hidden="true">'), 1)

    def test_cards_style_tail(self):
        """#79: a last step on the line, with a dot of its own, filled by the tail block."""
        template = Template(
            '{% extends "wildline_ui/cards/timeline.html" %}{% block tail %}<b>Add</b>{% endblock %}'
        )
        html = template.render(Context({"card": card({"title": "Call"}, cards=True, tail=True)}))
        self.assertIn(
            '<li class="wl-timeline-item wl-timeline-tail"><span class="wl-timeline-dot" aria-hidden="true"></span><b>Add</b></li>',
            html,
        )
        # With no items yet: the tail on its own, without the empty text (#83).
        html = template.render(Context({"card": card(cards=True, tail=True, empty_text="None.")}))
        self.assertNotIn("None.", html)
        self.assertIn("<b>Add</b>", html)
        # Without card.tail, no last step.
        self.assertNotIn("wl-timeline-tail", self.render(card({"title": "Call"}, cards=True)))

    def test_cards_style_status_only_for_screen_readers(self):
        """#85: in the cards style the dot shows an item's status, so its header has no status
        word, only one for screen readers (the dot is aria-hidden)."""
        html = self.render(
            card(
                {"title": "Call", "status": "todo", "lines": ["x"]},
                {"title": "Old", "status": "done", "status_label": "Logged"},
                cards=True,
            )
        )
        self.assertNotIn("wl-fold-note", html)
        self.assertIn('<span class="wl-visually-hidden">To do</span>', html)
        self.assertIn('<span class="wl-visually-hidden">Logged</span>', html)

    def test_footer_alone_makes_a_panel(self):
        self.assertTrue(TimelineItem(status="done", footer="Done").has_panel)
        self.assertFalse(TimelineItem(status="done").has_panel)

    def test_cards_style_open_overrides(self):
        item = TimelineItem(status="done", title="Call", lines=["x"], open=True)
        self.assertTrue(item.expanded)
        self.assertFalse(TimelineItem(status="todo", open=False).expanded)

    def test_assets(self):
        html = Template("{% load wildline_ui %}{% timeline_card_assets %}").render(
            Context()
        )
        self.assertIn("timeline.css", html)
        # The cards style's own file (#87).
        self.assertIn("timeline-cards.css", html)

    def test_large_style(self):
        items = (
            {"title": "Report taken", "status": "done"},
            {"title": "Send photos", "url": "/ABC123/2", "label": "Open Send photos"},
        )
        html = self.render(card(*items, large=True))
        self.assertIn('<ol class="wl-timeline wl-timeline-large">', html)
        # Its url is still the one link, whose stretched area covers the box (#87).
        self.assertEqual(html.count('href="/ABC123/2"'), 1)
        self.assertIn('aria-label="Open Send photos"', html)
        self.assertNotIn("wl-timeline-large", self.render(card(*items)))

    def test_inlined_css_is_compact(self):
        # Inlined CSS loses its comments and spare spaces (#109), for pages kept small.
        html = Template("{% load wildline_ui %}{% inline_static 'wildline_ui/css/timeline.css' %}").render(Context())
        self.assertNotIn("/*", html)
        self.assertNotIn("\n", html)
        self.assertIn(".wl-timeline-large .wl-timeline-foot{", html)

    def test_large_style_header_and_footer(self):
        # A header and footer on each box (#109): none on a pending item with no footer.
        items = (
            {"title": "About seals", "status": "done", "body": "Seals rest.", "footer": "Sent at Dec 2"},
            {"title": "Triage", "status": "future", "lines": ["We review your report."]},
        )
        html = self.render(card(*items, large=True))
        self.assertEqual(html.count('<span class="wl-timeline-header">'), 2)
        self.assertEqual(html.count('<span class="wl-timeline-foot">Sent at Dec 2</span>'), 1)
        self.assertLess(html.index("Seals rest."), html.index("Sent at Dec 2"))

    def test_attached_item_shares_the_dot_above(self):
        # An attached item (#99) hangs under the one before it: no dot or time of its own.
        items = (
            {"title": "Update the reporting party", "status": "done", "when": "9:36pm"},
            {
                "title": "Triage",
                "status": "done",
                "when": "9:36pm",
                "badge": "Public",
                "attached": True,
                "lines": ["We have reviewed your report."],
            },
        )
        html = self.render(card(*items, cards=True))
        self.assertEqual(html.count("wl-timeline-dot"), 1)
        self.assertEqual(html.count('class="wl-timeline-when"'), 1)
        self.assertEqual(html.count("wl-timeline-attached"), 1)
        self.assertIn("We have reviewed your report.", html)
        self.assertFalse(TimelineItem().attached)

    def test_large_style_tones_and_filled_dot(self):
        # Coloured by state on the public site (#105): a tone, and a solid dot for information.
        items = (
            {"title": "About seals", "status": "done", "tone": "secondary", "dot": "filled"},
            {"title": "Share photos", "status": "done", "tone": "success"},
            {"title": "Triage", "status": "future"},
        )
        html = self.render(card(*items, large=True))
        self.assertIn("wl-timeline-done wl-tone-secondary wl-dot-filled", html)
        self.assertIn("wl-timeline-done wl-tone-success\"", html)
        self.assertIn('class="wl-timeline-item wl-timeline-future"', html)
        self.assertEqual(TimelineItem().dot, "")


    def test_large_style_inline_answer_items_and_caps(self):
        # A form as a timeline (#120): a question's content in its box, with no <details>, its dot
        # checked once answered, and the line meeting boxes above and below it.
        items = (
            {"title": "About seals", "status": "done", "tone": "secondary", "dot": "filled", "body": "Seals rest."},
            {
                "title": "What kind of animal?",
                "tone": "success",
                "inline": True,
                "answer": True,
                "template": "wildline_ui/cards/_timeline_title.html",
            },
        )
        html = self.render(card(*items, large=True, capped=True))
        self.assertIn('<ol class="wl-timeline wl-timeline-large wl-timeline-capped">', html)
        self.assertIn('<div class="wl-timeline-row wl-timeline-inline"><span class="wl-timeline-title">What kind of animal?</span>', html)
        self.assertIn("wl-tone-success wl-timeline-answer", html)
        self.assertNotIn("<details", html)
        self.assertEqual(html.count("wl-timeline-answer"), 1)
        self.assertFalse(TimelineItem().inline)
        self.assertFalse(TimelineItem().answer)

    def test_capped_above_only(self):
        # A page's title above the timeline (#124), with no box at its end.
        items = ({"title": "Report taken", "status": "done"},)
        html = self.render(card(*items, large=True, capped="top"))
        self.assertIn('<ol class="wl-timeline wl-timeline-large wl-timeline-capped wl-timeline-capped-top">', html)
        self.assertNotIn("capped-top", self.render(card(*items, large=True, capped=True)))

    def test_answers_script(self):
        # Optional (#120): linked, or inlined for the public site.
        linked = Template("{% load wildline_ui %}{% timeline_answers_assets %}").render(Context())
        self.assertIn("timeline-answers.js", linked)
        inlined = Template("{% load wildline_ui %}{% timeline_answers_assets inline=True %}").render(Context())
        self.assertIn("wl-answered", inlined)
        self.assertTrue(inlined.startswith("<script>"))


class TimelineGapTests(SimpleTestCase):
    """#114: runs of hidden items in the cards style are one "N more" gap on the line."""

    def render(self, card_):
        return render_to_string("wildline_ui/cards/timeline.html", {"card": card_})

    def test_runs_of_hidden_items_are_gaps(self):
        from wildline_ui.cards import TimelineGap, timeline_runs

        runs = timeline_runs(
            [
                {"id": "a", "title": "A", "status": "done"},
                {"id": "b", "title": "B", "status": "done", "hidden": True},
                {"id": "b1", "title": "B1", "status": "done", "attached": True},
                {"id": "c", "title": "C", "status": "done", "hidden": True},
                {"id": "d", "title": "D", "status": "todo"},
                {"id": "e", "title": "E", "status": "done", "hidden": True},
            ]
        )
        self.assertEqual(
            [run.id for run in runs], ["a", "b-gap", "d", "e-gap"]
        )
        gap = runs[1]
        self.assertIsInstance(gap, TimelineGap)
        # Its attached card goes with it, but isn't counted.
        self.assertEqual([item.id for item in gap.items], ["b", "b1", "c"])
        self.assertEqual(gap.count, 2)
        self.assertFalse(gap.attached)

    def test_attached_items_hide_under_a_shown_item(self):
        from wildline_ui.cards import TimelineGap, timeline_runs

        runs = timeline_runs(
            [
                {"id": "a", "title": "A", "status": "done"},
                {"id": "a1", "title": "A1", "status": "done", "attached": True, "hidden": True},
                {"id": "a2", "title": "A2", "status": "done", "attached": True, "hidden": True},
                {"id": "a3", "title": "A3", "status": "done", "attached": True},
                {"id": "b", "title": "B", "status": "done", "hidden": True},
            ]
        )
        self.assertEqual([run.id for run in runs], ["a", "a1-gap", "a3", "b-gap"])
        self.assertIsInstance(runs[1], TimelineGap)
        self.assertTrue(runs[1].attached)
        self.assertEqual(runs[1].count, 2)
        self.assertFalse(runs[3].attached)

    def test_gap_renders_with_its_items_folded_away(self):
        html = self.render(
            card(
                {"id": "task-1", "title": "First", "status": "done"},
                {"id": "task-2", "title": "Second", "status": "done", "hidden": True},
                {"id": "task-3", "title": "Third", "status": "done", "hidden": True},
                {"id": "task-4", "title": "Last", "status": "todo"},
                cards=True,
            )
        )
        self.assertIn('<details class="wl-gap" id="task-2-gap" data-timeline-gap>', html)
        self.assertIn(">2 more</summary>", html)
        # Its cards are in the gap, in order, between the shown ones.
        self.assertLess(html.index("First"), html.index("2 more"))
        self.assertLess(html.index("2 more"), html.index('id="task-2"'))
        self.assertLess(html.index('id="task-3"'), html.index("Last"))
        self.assertEqual(html.count('class="wl-timeline-item wl-timeline-gap"'), 1)

    def test_attached_gap_is_marked_attached(self):
        html = self.render(
            card(
                {"id": "task-1", "title": "First", "status": "done"},
                {"id": "task-2", "title": "Sent", "status": "done", "attached": True, "hidden": True},
                cards=True,
            )
        )
        self.assertIn('class="wl-timeline-item wl-timeline-gap wl-timeline-attached"', html)
        self.assertIn(">1 more</summary>", html)

    def test_no_gap_without_hidden_items(self):
        html = self.render(
            card({"id": "task-1", "title": "First", "status": "done"}, cards=True)
        )
        self.assertNotIn("wl-gap", html)
