"""Remembers which listings were already judged, plus counters for the weekly health email."""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, Set

from . import config
from .models import Listing, Verdict


class LocalStore:
    """JSON file; for local runs and tests."""

    def __init__(self, path: Path = config.ROOT / ".state.json"):
        self.path = path
        self.data = json.loads(path.read_text()) if path.exists() else {"seen": {}, "stats": {}}

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=1))

    def unseen(self, keys: Iterable[str]) -> Set[str]:
        return {k for k in keys if k not in self.data["seen"]}

    def mark(self, listing: Listing, verdict: Verdict) -> None:
        self.data["seen"][listing.key] = {"url": listing.url, "model": verdict.model,
                                          "confidence": verdict.confidence}
        self._save()

    def add_stats(self, stats: Dict[str, int]) -> None:
        for k, v in stats.items():
            self.data["stats"][k] = self.data["stats"].get(k, 0) + v
        self._save()

    def pop_stats(self) -> Dict[str, int]:
        stats, self.data["stats"] = self.data["stats"], {}
        self._save()
        return stats


class FirestoreStore:
    def __init__(self):
        from google.cloud import firestore

        self.fs = firestore
        self.db = firestore.Client()
        self.seen = self.db.collection("listings")
        self.stats = self.db.collection("meta").document("stats")

    def unseen(self, keys: Iterable[str]) -> Set[str]:
        keys = list(keys)
        found = set()
        for i in range(0, len(keys), 300):
            refs = [self.seen.document(k) for k in keys[i:i + 300]]
            found |= {snap.id for snap in self.db.get_all(refs) if snap.exists}
        return set(keys) - found

    def mark(self, listing: Listing, verdict: Verdict) -> None:
        self.seen.document(listing.key).set({
            "source": listing.source, "url": listing.url, "title": listing.title[:300],
            "model": verdict.model, "confidence": verdict.confidence, "reason": verdict.reason[:500],
            "checked_at": datetime.now(timezone.utc),
        })

    def add_stats(self, stats: Dict[str, int]) -> None:
        self.stats.set({k: self.fs.Increment(v) for k, v in stats.items()}, merge=True)

    def pop_stats(self) -> Dict[str, int]:
        snap = self.stats.get()
        self.stats.delete()
        return snap.to_dict() or {}


def open_store():
    return LocalStore() if config.STORE == "local" else FirestoreStore()
