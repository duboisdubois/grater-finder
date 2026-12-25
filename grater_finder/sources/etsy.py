"""Etsy Open API v3 (official, free). ETSY_API_KEY is sent as the x-api-key header as-is;
Etsy's docs say what format they currently expect (keystring, or keystring:shared_secret)."""
from typing import List, Optional

import httpx

from .. import config
from ..models import Listing

BASE = "https://openapi.etsy.com/v3/application"


def parse_item(item: dict) -> Listing:
    price = item.get("price") or {}
    amount = None
    if price.get("amount") is not None and price.get("divisor"):
        amount = f"{price['amount'] / price['divisor']:.2f} {price.get('currency_code', '')}".strip()
    images = [i.get("url_570xN") or i.get("url_fullxfull") for i in item.get("images") or []]
    return Listing(
        source="etsy",
        listing_id=str(item["listing_id"]),
        title=item.get("title", ""),
        url=item.get("url", ""),
        description=item.get("description", ""),
        price=amount,
        image_urls=[u for u in images if u],
    )


def fetch_images(listing: Listing) -> None:
    """Search results may not include images; fetched lazily, only for unseen listings."""
    key = config.env("ETSY_API_KEY")
    if listing.image_urls or not key:
        return
    r = httpx.get(f"{BASE}/listings/{listing.listing_id}/images", headers={"x-api-key": key}, timeout=30)
    r.raise_for_status()
    listing.image_urls = [
        i.get("url_570xN") or i.get("url_fullxfull") for i in r.json().get("results", [])
    ]


def search(queries: List[str]) -> Optional[List[Listing]]:
    key = config.env("ETSY_API_KEY")
    if not key:
        return None
    out = {}
    with httpx.Client(timeout=30, headers={"x-api-key": key}) as client:
        for q in queries:
            r = client.get(
                f"{BASE}/listings/active",
                params={"keywords": q, "limit": 100, "sort_on": "created", "sort_order": "desc"},
            )
            r.raise_for_status()
            for item in r.json().get("results", []):
                listing = parse_item(item)
                out[listing.listing_id] = listing
    return list(out.values())
