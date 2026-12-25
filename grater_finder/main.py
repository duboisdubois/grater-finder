"""One run: search every source, judge unseen listings, email matches. Run with `python -m grater_finder.main`."""
import logging
import sys
from collections import Counter
from datetime import datetime, timezone

from . import config, notify, sources
from .matcher import Matcher, passes_prefilter
from .models import Verdict
from .sources import etsy
from .store import open_store

log = logging.getLogger("grater_finder")


def run(store=None, matcher=None, source_fns=None, now=None) -> Counter:
    store = store or open_store()
    source_fns = source_fns or sources.ALL
    now = now or datetime.now(timezone.utc)
    stats: Counter = Counter(runs=1)

    listings = {}
    for name, fn in source_fns.items():
        try:
            found = fn(config.SEARCH_QUERIES)
        except Exception as e:  # one broken site must not stop the others
            log.exception("source %s failed", name)
            stats[f"{name}_errors"] += 1
            continue
        if found is None:
            log.info("source %s skipped (no credentials configured)", name)
            continue
        stats[f"{name}_listings_seen"] += len(found)
        if not found:
            stats[f"{name}_empty_runs"] += 1
        listings.update({l.key: l for l in found})

    new_keys = sorted(store.unseen(listings))
    log.info("%d listings found, %d new", len(listings), len(new_keys))
    if len(new_keys) > config.MAX_NEW_LISTINGS_PER_RUN:
        log.warning("capping at %d new listings; the rest wait for the next run", config.MAX_NEW_LISTINGS_PER_RUN)
        new_keys = new_keys[: config.MAX_NEW_LISTINGS_PER_RUN]

    matches, possibles = [], []
    for key in new_keys:
        listing = listings[key]
        if not passes_prefilter(listing):
            store.mark(listing, Verdict("not_a_match", "high", "filtered out by keywords"))
            stats["filtered_by_keywords"] += 1
            continue
        try:
            if listing.source == "etsy":
                etsy.fetch_images(listing)
            matcher = matcher or Matcher()
            verdict = matcher.evaluate(listing)
        except Exception:
            log.exception("could not judge %s; will retry next run", key)
            stats["judge_errors"] += 1
            continue
        stats["judged_by_model"] += 1
        log.info("%s -> %s/%s: %s", key, verdict.model, verdict.confidence, verdict.reason)
        if verdict.is_match:
            matches.append((listing, verdict))
        elif verdict.is_possible:
            possibles.append((listing, verdict))
        else:
            store.mark(listing, verdict)

    if matches or possibles:
        subject = (f"Grater Finder: {len(matches)} match(es)" if matches
                   else f"Grater Finder: {len(possibles)} possible match(es)")
        notify.send(subject, notify.matches_html(matches, possibles))
        # Marked only after the email went out, so a failed send is retried next run.
        for listing, verdict in matches + possibles:
            store.mark(listing, verdict)
        stats["matches_emailed"] += len(matches)
        stats["possibles_emailed"] += len(possibles)

    store.add_stats(dict(stats))
    if now.weekday() == config.HEARTBEAT_WEEKDAY:
        notify.send("Grater Finder weekly check-in", notify.heartbeat_html(store.pop_stats()))
    return stats


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    result = run()
    # Fail the job (visible in Cloud Run) only when every configured source errored.
    errored = [k for k in result if k.endswith("_errors") and k != "judge_errors"]
    sys.exit(1 if errored and not any(k.endswith("_listings_seen") for k in result) else 0)
