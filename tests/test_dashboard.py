"""The family's web page - including that it never executes what they type."""
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

import pytest

from carecompanion.web.dashboard import serve


@pytest.fixture
def server(store, settings):
    store.add_reminder("morning tablet", "08:00", "medication", note="blue box")
    store.materialise_day(date.today())
    store.add_person("Sarah", "daughter")
    httpd = serve("127.0.0.1", 0, settings, store, serve_forever=False)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.15)
    yield f"http://127.0.0.1:{port}", store
    httpd.shutdown()
    httpd.server_close()


def get(url):
    return urllib.request.urlopen(url, timeout=5).read().decode()


def test_page_shows_the_day(server):
    base, _ = server
    page = get(base + "/")
    assert "Mary" in page and "morning tablet" in page and "blue box" in page
    assert "Sarah" in page


def test_health_and_api(server):
    base, _ = server
    assert json.loads(get(base + "/health"))["ok"] is True
    data = json.loads(get(base + "/api/today"))
    assert data["counts"]["pending"] == 1


def test_adding_a_reminder_from_the_form(server):
    base, store = server
    body = urllib.parse.urlencode({"title": "afternoon tea", "at": "3pm",
                                   "kind": "drink", "note": "with a biscuit"}).encode()
    urllib.request.urlopen(base + "/add", data=body, timeout=5)
    rows = {r.title: r for r in store.list_reminders()}
    assert "afternoon tea" in rows
    assert rows["afternoon tea"].at_time == "15:00"


def test_user_text_is_escaped_not_executed(server):
    """A carer might paste anything into a note. It must never become script."""
    base, store = server
    store.add_person("<script>alert('x')</script>", "test")
    page = get(base + "/")
    assert "<script>alert(" not in page
    assert "&lt;script&gt;" in page


def test_removing_a_reminder(server):
    base, store = server
    rid = store.list_reminders()[0].id
    urllib.request.urlopen(base + "/remove", data=f"id={rid}".encode(), timeout=5)
    assert all(r.id != rid for r in store.list_reminders(active_only=False))


def test_bad_input_does_not_crash_the_page(server):
    base, _ = server
    urllib.request.urlopen(base + "/remove", data=b"id=not-a-number", timeout=5)
    urllib.request.urlopen(base + "/?date=not-a-date", timeout=5)
    assert "Mary" in get(base + "/")


def test_unknown_path_is_404(server):
    base, _ = server
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(base + "/nope", timeout=5)
    assert exc.value.code == 404


def test_merely_opening_a_link_never_deletes(server):
    base, store = server
    rid = store.list_reminders()[0].id
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(f"{base}/remove?id={rid}", timeout=5)
    assert any(r.id == rid for r in store.list_reminders())


@pytest.mark.parametrize("headers", [{"Origin": "https://evil.example"},
                                     {"Origin": "null"},
                                     {"Host": "evil.example"}])
def test_other_websites_cannot_change_reminders(server, headers):
    base, store = server
    rid = store.list_reminders()[0].id
    req = urllib.request.Request(base + "/remove", data=f"id={rid}".encode(),
                                 headers=headers)
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 403
    assert any(r.id == rid for r in store.list_reminders())


def test_the_pages_own_form_is_accepted(server):
    base, store = server
    rid = store.list_reminders()[0].id
    req = urllib.request.Request(base + "/remove", data=f"id={rid}".encode(),
                                 headers={"Origin": base})
    urllib.request.urlopen(req, timeout=5)
    assert not store.list_reminders()
