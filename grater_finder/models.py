from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Listing:
    source: str
    listing_id: str
    title: str
    url: str
    description: str = ""
    price: Optional[str] = None
    image_urls: List[str] = field(default_factory=list)
    location: Optional[str] = None

    @property
    def key(self) -> str:
        return f"{self.source}:{self.listing_id}".replace("/", "_")


@dataclass
class Verdict:
    model: str          # "GR-0115" | "GR-0105" | "unsure_which_model" | "not_a_match"
    confidence: str     # "high" | "medium" | "low"
    reason: str

    @property
    def is_match(self) -> bool:
        return self.model != "not_a_match" and self.confidence == "high"

    @property
    def is_possible(self) -> bool:
        return self.model != "not_a_match" and self.confidence == "medium"
