from . import apify, ebay, etsy

# name -> callable(queries) -> list[Listing]. A source with no credentials returns None (skipped).
ALL = {
    "ebay": ebay.search,
    "etsy": etsy.search,
    "facebook": apify.search_facebook,
    "mercari": apify.search_mercari,
    "poshmark": apify.search_poshmark,
}
