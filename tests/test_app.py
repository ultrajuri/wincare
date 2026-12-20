from html.parser import HTMLParser
from pathlib import Path

WEB_ROOT = Path(__file__).parents[1] / "src" / "wincare" / "web"


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.filters = []
        self.inline = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if "data-filter" in values:
            self.filters.append(values["data-filter"])
        if "style" in values or any(name.startswith("on") for name in values):
            self.inline.append(tag)
        if tag == "script" and "src" not in values:
            self.inline.append(tag)


def test_single_screen_with_filters_and_no_inline_code():
    markup = Markup()
    markup.feed((WEB_ROOT / "index.html").read_text(encoding="utf-8"))
    script = (WEB_ROOT / "app.js").read_text(encoding="utf-8")

    assert len(markup.ids) == len(set(markup.ids))
    assert markup.filters == ["all", "updates", "conflicts", "unmanaged"]
    assert markup.inline == []
    referenced = {name for name in markup.ids if f'$("{name}")' in script}
    assert {"search", "scan-button", "list", "detail", "confirm-dialog"} <= referenced


def test_actions_go_through_confirmation_and_single_app_endpoint():
    script = (WEB_ROOT / "app.js").read_text(encoding="utf-8")

    assert "confirmAction(actionButton.dataset.action, app)" in script
    assert 'dialog.returnValue === "confirm"' in script
    assert 'startTask("/api/action", {action, uid: app.uid})' in script
