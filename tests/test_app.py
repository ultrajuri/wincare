from html.parser import HTMLParser
from pathlib import Path

WEB_ROOT = Path(__file__).parents[1] / "src" / "wincare" / "web"


class ElementIds(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.pages = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.append(values["id"])
        if tag == "section" and values.get("id", "").startswith("view-"):
            self.pages.add(values["id"].removeprefix("view-"))


def test_web_ui_has_unique_ids_and_navigation_targets():
    parser = ElementIds()
    parser.feed((WEB_ROOT / "index.html").read_text(encoding="utf-8"))

    assert len(parser.ids) == len(set(parser.ids))
    assert {
        "dashboard", "apps", "updates", "unmanaged", "cleanup", "history", "settings",
    } <= parser.pages


def test_scanning_does_not_redirect_from_dashboard_to_apps():
    script = (WEB_ROOT / "app.js").read_text(encoding="utf-8")
    scan_handler = script.split('async function startTask', 1)[1].split(
        "\nfunction renderApps", 1,
    )[0]

    assert 'api(path' in script
    assert '"/api/scan"' in script
    assert "showPage(" not in scan_handler


def test_sensitive_actions_require_confirmation_in_frontend():
    script = (WEB_ROOT / "app.js").read_text(encoding="utf-8")

    assert 'dialog.showModal()' in script
    assert 'perform("upgrade", ids)' in script
    assert 'perform("uninstall", ids)' in script
