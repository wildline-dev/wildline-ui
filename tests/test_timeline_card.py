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

    def test_cards_style_folds_finished_items(self):
        """#73: each item is its own card, folded to its title once it's done or skipped."""
        html = self.render(
            card(
                {
                    "title": "Take the report",
                    "status": "done",
                    "lines": ["Done by Sam"],
                },
                {
                    "title": "Call",
                    "status": "todo",
                    "template": "wildline_ui/icons/plus.html",
                },
                {"title": "Pick up", "status": "future", "lines": ["Waiting on: Call"]},
                {"title": "Old", "status": "skipped"},
                cards=True,
            )
        )
        self.assertIn('class="wl-timeline wl-timeline-cards"', html)
        done, todo, future = html.split(
            '<details class="wl-timeline-details wl-timeline-task"'
        )[1:]
        self.assertTrue(done.startswith(">"))  # folded
        self.assertIn("Done by Sam", done)
        self.assertTrue(todo.startswith(" open>") and "wl-timeline-task-panel" in todo)
        self.assertTrue(future.startswith(" open>"))
        # Nothing under its title: a plain card, nothing to open.
        self.assertIn('<div class="wl-timeline-task wl-timeline-row">', html)

    def test_cards_style_open_overrides(self):
        item = TimelineItem(status="done", title="Call", lines=["x"], open=True)
        self.assertTrue(item.expanded)
        self.assertFalse(TimelineItem(status="todo", open=False).expanded)

    def test_assets(self):
        html = Template("{% load wildline_ui %}{% timeline_card_assets %}").render(
            Context()
        )
        self.assertIn("timeline.css", html)
