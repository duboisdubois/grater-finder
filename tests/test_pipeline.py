from datetime import datetime, timezone

import pytest

from grater_finder import config, main, notify
from grater_finder.matcher import passes_prefilter
from grater_finder.models import Listing, Verdict
from grater_finder.sources import apify, ebay, etsy
from grater_finder.store import LocalStore

TUESDAY = datetime(2026, 12, 22, tzinfo=timezone.utc)
MONDAY = datetime(2026, 12, 21, tzinfo=timezone.utc)


class FakeMatcher:
    def __init__(self, verdicts):
        self.verdicts, self.calls = verdicts, []

    def evaluate(self, listing):
        self.calls.append(listing.key)
        v = self.verdicts[listing.listing_id]
        if isinstance(v, Exception):
            raise v
        return v


def L(i, title="wooden cheese grater box", source="ebay"):
    return Listing(source, i, title, f"https://example.test/{i}", image_urls=["https://example.test/a.jpg"])


def setup(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "send", lambda subject, html: sent.append((subject, html)))
    return LocalStore(tmp_path / "state.json"), sent


def test_match_is_emailed_once_and_not_repeated(tmp_path, monkeypatch):
    store, sent = setup(tmp_path, monkeypatch)
    m = FakeMatcher({"1": Verdict("GR-0115", "high", "stamp visible"),
                     "2": Verdict("not_a_match", "high", "rotary grater"),
                     "3": Verdict("GR-0105", "medium", "unclear")})
    src = {"ebay": lambda q: [L("1"), L("2"), L("3")]}
    stats = main.run(store, m, src, TUESDAY)
    assert stats["matches_emailed"] == 1 and stats["possibles_emailed"] == 1
    assert len(sent) == 1 and "1 match" in sent[0][0]
    assert "example.test/1" in sent[0][1] and "example.test/2" not in sent[0][1]
    # second run: nothing new, no model calls, no email
    m.calls.clear()
    main.run(store, m, src, TUESDAY)
    assert m.calls == [] and len(sent) == 1


def test_keyword_filter_skips_model(tmp_path, monkeypatch):
    store, sent = setup(tmp_path, monkeypatch)
    m = FakeMatcher({})
    stats = main.run(store, m, {"ebay": lambda q: [L("9", title="Alessi kettle bird whistle")]}, TUESDAY)
    assert m.calls == [] and stats["filtered_by_keywords"] == 1 and sent == []


def test_failed_source_and_failed_judgement_do_not_stop_run(tmp_path, monkeypatch):
    store, sent = setup(tmp_path, monkeypatch)

    def boom(q):
        raise RuntimeError("blocked")

    m = FakeMatcher({"1": RuntimeError("api down"), "2": Verdict("GR-0105", "high", "ok")})
    src = {"mercari": boom, "etsy": lambda q: None, "ebay": lambda q: [L("1"), L("2")]}
    monkeypatch.setattr(etsy, "fetch_images", lambda l: None)
    stats = main.run(store, m, src, TUESDAY)
    assert stats["mercari_errors"] == 1 and stats["judge_errors"] == 1 and stats["matches_emailed"] == 1
    assert store.unseen(["ebay:1", "ebay:2"]) == {"ebay:1"}  # the failed one is retried next run


def test_failed_email_leaves_match_unseen(tmp_path, monkeypatch):
    store, _ = setup(tmp_path, monkeypatch)

    def fail(subject, html):
        raise OSError("smtp down")

    monkeypatch.setattr(notify, "send", fail)
    m = FakeMatcher({"1": Verdict("GR-0115", "high", "x")})
    try:
        main.run(store, m, {"ebay": lambda q: [L("1")]}, TUESDAY)
    except OSError:
        pass
    assert store.unseen(["ebay:1"]) == {"ebay:1"}


def test_weekly_heartbeat_on_monday(tmp_path, monkeypatch):
    store, sent = setup(tmp_path, monkeypatch)
    main.run(store, FakeMatcher({}), {"ebay": lambda q: []}, TUESDAY)
    assert sent == []
    main.run(store, FakeMatcher({}), {"ebay": lambda q: []}, MONDAY)
    assert len(sent) == 1 and "runs: 2" in sent[0][1] and "ebay_empty_runs: 2" in sent[0][1]


def test_prefilter():
    assert passes_prefilter(L("1", "Vintage Italian wood box w/ drawer GRATER"))
    assert passes_prefilter(L("1", "Twergi pear wood box"))
    assert passes_prefilter(L("1", "Grattugia in legno con cassetto"))
    assert not passes_prefilter(L("1", "Alessi 9093 kettle"))


def test_email_escapes_seller_text():
    html = notify.matches_html([(L("1", "<script>x</script> grater"), Verdict("GR-0115", "high", "r"))], [])
    assert "<script>" not in html


def test_ebay_parse():
    l = ebay.parse_item({"itemId": "v1|1|0", "title": "t", "itemWebUrl": "u",
                         "price": {"value": "40.00", "currency": "USD"},
                         "image": {"imageUrl": "https://i/1.jpg"},
                         "additionalImages": [{"imageUrl": "https://i/2.jpg"}]})
    assert l.price == "40.00 USD" and l.image_urls == ["https://i/1.jpg", "https://i/2.jpg"]


def test_etsy_parse():
    l = etsy.parse_item({"listing_id": 5, "title": "t", "url": "u", "description": "d",
                         "price": {"amount": 4500, "divisor": 100, "currency_code": "USD"}})
    assert l.price == "45.00 USD" and l.listing_id == "5" and l.image_urls == []


def test_apify_normalize_handles_varied_shapes():
    fb = apify.normalize("facebook", {
        "id": "123", "marketplace_listing_title": "cheese grater", "listingUrl": "https://fb/123",
        "listing_price": {"formatted_amount": "$25"},
        "primary_listing_photo": {"image": {"uri": "https://fb/p.jpg"}},
        "location": {"reverse_geocode": {"city": "Los Angeles"}}})
    assert (fb.title, fb.price, fb.image_urls, fb.location) == (
        "cheese grater", "$25", ["https://fb/p.jpg"], "Los Angeles")
    posh = apify.normalize("poshmark", {"id": "a", "title": "grater", "url": "https://p/a",
                                        "price": 30, "images": ["https://p/1.jpg", "https://p/1.jpg"]})
    assert posh.price == "30" and posh.image_urls == ["https://p/1.jpg"]
    assert apify.normalize("mercari", {"foo": "bar"}) is None


def test_reference_photos_named_by_model():
    if not list(config.REFERENCE_DIR.glob("GR-*")):
        pytest.skip("reference photos are not committed; see reference/README.md")
    names = sorted(p.name.split("_")[0] for p in config.REFERENCE_DIR.glob("GR-*"))
    assert set(names) == {"GR-0105", "GR-0115"}
