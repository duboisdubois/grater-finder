"""eBay Browse API (official, free). Needs a production app keyset from developer.ebay.com."""
from typing import List, Optional

import httpx

from .. import config
from ..models import Listing

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"


def _token(client: httpx.Client, client_id: str, secret: str) -> str:
    r = client.post(
        TOKEN_URL,
        auth=(client_id, secret),
        data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"},
    )
    r.raise_for_status()
    return r.json()["access_token"]


def parse_item(item: dict) -> Listing:
    images = [item.get("image", {}).get("imageUrl")]
    images += [i.get("imageUrl") for i in item.get("additionalImages", [])]
    price = item.get("price") or {}
    return Listing(
        source="ebay",
        listing_id=item["itemId"],
        title=item.get("title", ""),
        url=item.get("itemWebUrl", ""),
        description=item.get("shortDescription", ""),
        price=f"{price.get('value')} {price.get('currency')}" if price else None,
        image_urls=[u for u in images if u],
        location=(item.get("itemLocation") or {}).get("country"),
    )


def search(queries: List[str]) -> Optional[List[Listing]]:
    client_id, secret = config.env("EBAY_CLIENT_ID"), config.env("EBAY_CLIENT_SECRET")
    if not (client_id and secret):
        return None
    out = {}
    with httpx.Client(timeout=30) as client:
        headers = {
            "Authorization": f"Bearer {_token(client, client_id, secret)}",
            "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        }
        if config.ZIP_CODE:
            headers["X-EBAY-C-ENDUSERCTX"] = f"contextualLocation=country=US,zip={config.ZIP_CODE}"
        for q in queries:
            r = client.get(
                SEARCH_URL,
                headers=headers,
                params={
                    "q": q,
                    "limit": 100,
                    "sort": "newlyListed",
                    "fieldgroups": "EXTENDED",
                    "filter": "deliveryCountry:US",  # only items that ship to the US
                },
            )
            r.raise_for_status()
            for item in r.json().get("itemSummaries", []):
                listing = parse_item(item)
                out[listing.listing_id] = listing
    return list(out.values())
