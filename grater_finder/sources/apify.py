"""Facebook Marketplace, Mercari and Poshmark via Apify actors (third-party scrapers).

These sites have no public search API. The actors below are community/Apify-maintained and can
change or break; each site is isolated so one failing does not stop the run. Actor output field
names are not guaranteed, so normalize() accepts several common spellings.
"""
from typing import Any, List, Optional
from urllib.parse import quote

import httpx

from .. import config
from ..models import Listing

RUN_URL = "https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"

FACEBOOK_ACTOR = "apify~facebook-marketplace-scraper"
MERCARI_ACTOR = "getascraper~mercari-us-scraper"
POSHMARK_ACTOR = "piotrv1001~poshmark-listings-scraper"

# Scraped sites cost money per result, so they get the most specific queries only.
SCRAPE_QUERIES = ["twergi", "alessi grater", "cheese grater wood box drawer", "pear wood grater"]


def _first(d: dict, *names: str) -> Any:
    for n in names:
        cur: Any = d
        for part in n.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur not in (None, "", [], {}):
            return cur
    return None


def _image_urls(item: dict) -> List[str]:
    urls: List[str] = []
    for name in ("images", "photos", "pictures", "listing_photos", "imageUrls", "image", "thumbnail",
                 "primary_listing_photo", "cover_shot", "picture_url", "photo"):
        val = item.get(name)
        for v in val if isinstance(val, list) else [val]:
            if isinstance(v, str):
                urls.append(v)
            elif isinstance(v, dict):
                u = _first(v, "url", "uri", "image.uri", "photo_image_url", "url_large", "url_small", "src")
                if isinstance(u, str):
                    urls.append(u)
    seen = set()
    return [u for u in urls if u.startswith("http") and not (u in seen or seen.add(u))]


def normalize(source: str, item: dict) -> Optional[Listing]:
    url = _first(item, "url", "listingUrl", "itemUrl", "link", "facebookUrl", "productUrl")
    lid = _first(item, "id", "listingId", "itemId", "listing_id", "item_id") or url
    title = _first(item, "title", "name", "marketplace_listing_title", "listingTitle", "custom_title")
    if not lid or not (title or url):
        return None
    price = _first(item, "price.formatted_amount", "listing_price.formatted_amount", "price.amount",
                   "price.val", "priceFormatted", "price", "listing_price.amount")
    desc = _first(item, "description", "redacted_description.text", "desc", "details")
    loc = _first(item, "location.reverse_geocode.city", "location.city", "locationText", "location")
    return Listing(
        source=source,
        listing_id=str(lid),
        title=str(title or ""),
        url=str(url or ""),
        description=str(desc or ""),
        price=str(price) if price is not None and not isinstance(price, dict) else None,
        image_urls=_image_urls(item),
        location=loc if isinstance(loc, str) else None,
    )


def _run(actor: str, payload: dict) -> List[dict]:
    token = config.env("APIFY_TOKEN")
    r = httpx.post(
        RUN_URL.format(actor=actor),
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=300,
    )
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else []


def _collect(source: str, items: List[dict]) -> List[Listing]:
    out = {}
    for item in items:
        listing = normalize(source, item) if isinstance(item, dict) else None
        if listing:
            out[listing.listing_id] = listing
    return list(out.values())


def search_facebook(queries: List[str]) -> Optional[List[Listing]]:
    if not (config.env("APIFY_TOKEN") and config.FB_LOCATION_SLUG):
        return None
    urls = [
        {"url": f"https://www.facebook.com/marketplace/{config.FB_LOCATION_SLUG}/search/?query={quote(q)}"}
        for q in SCRAPE_QUERIES
    ]
    items = _run(FACEBOOK_ACTOR, {"startUrls": urls, "resultsLimit": 30, "includeListingDetails": True})
    return _collect("facebook", items)


def search_mercari(queries: List[str]) -> Optional[List[Listing]]:
    if not config.env("APIFY_TOKEN"):
        return None
    urls = [{"url": f"https://www.mercari.com/search/?keyword={quote(q)}"} for q in SCRAPE_QUERIES]
    items = _run(MERCARI_ACTOR, {
        "startUrls": urls,
        "sort": "listed_time",
        "status": ["on_sale"],
        "computeSoldStats": False,
        "includeExtendedFields": True,
        "limit": 100,
        "proxyConfiguration": {"useApifyProxy": True, "apifyProxyGroups": ["RESIDENTIAL"],
                               "apifyProxyCountry": "US"},
    })
    return _collect("mercari", items)


def search_poshmark(queries: List[str]) -> Optional[List[Listing]]:
    if not config.env("APIFY_TOKEN"):
        return None
    items = _run(POSHMARK_ACTOR, {"searchQueries": SCRAPE_QUERIES, "maxItemsPerUrl": 30, "maxItems": 120})
    return _collect("poshmark", items)
