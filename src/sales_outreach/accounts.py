"""Load the sample account pack and the product sheet, and render them as the model sees them."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .config import ACCOUNTS_PATH, PRODUCT_PATH


@dataclass
class Source:
    id: str
    type: str
    date: str | None
    text: str

    def render(self) -> str:
        when = self.date or "undated (treat as older than any dated source)"
        return f"[{self.id}] {self.type} | Date: {when}\n{self.text}"


@dataclass
class Account:
    id: str
    name: str
    city: str
    sector: str
    website: str
    contact: dict
    sources: list[Source]
    expected_verdict: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> "Account":
        return cls(
            id=d["id"], name=d["name"], city=d.get("city", ""), sector=d.get("sector", ""),
            website=d.get("website", ""), contact=d.get("contact", {}),
            sources=[Source(**s) for s in d["sources"]],
            expected_verdict=d.get("expected_verdict"),
        )

    @property
    def has_contact(self) -> bool:
        return self.contact.get("name", "NOT_SUPPLIED") != "NOT_SUPPLIED"

    def render_sources(self) -> str:
        header = f"Account: {self.id} {self.name}\nWebsite: {self.website}\n"
        return header + "\n\n".join(s.render() for s in self.sources)

    def source_text(self, source_id: str) -> str | None:
        for s in self.sources:
            if s.id == source_id:
                return s.text
        return None


@dataclass
class ProductSheet:
    product_name: str
    sender: dict
    lines: dict[str, str] = field(default_factory=dict)

    def render(self) -> str:
        return f"Product: {self.product_name}\n" + "\n".join(f"[{k}] {v}" for k, v in self.lines.items())


def load_accounts(path: Path = ACCOUNTS_PATH) -> list[Account]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Account.from_dict(a) for a in data["accounts"]]


def load_product_sheet(path: Path = PRODUCT_PATH) -> ProductSheet:
    data = json.loads(path.read_text(encoding="utf-8"))
    return ProductSheet(
        product_name=data["product_name"],
        sender=data["sender"],
        lines={ln["id"]: ln["text"] for ln in data["lines"]},
    )


def lookup_text(source_id: str, account: Account, product: ProductSheet) -> str | None:
    """Text of an account source or a product-sheet line, by ID."""
    return account.source_text(source_id) or product.lines.get(source_id)
