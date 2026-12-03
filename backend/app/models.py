"""Request models. JSON stays camelCase for the React client."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Unit = Literal["kg", "g", "litre", "ml", "pc", "packet", "dozen", "bag"]
PaymentMode = Literal["cash", "udhar"]

# Runtime mirrors of the literals above, for request and model-output validation.
UNITS = {"kg", "g", "litre", "ml", "pc", "packet", "dozen", "bag"}
TAX_RATES = {0, 5, 12, 18, 28}


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")


class UnderstandIn(ApiModel):
    transcript: str


class NumbersIn(ApiModel):
    transcript: str


class SpeakIn(ApiModel):
    text: str


class ItemIn(ApiModel):
    name_te: str
    name_en: str = ""
    aliases: list[str] = Field(default_factory=list)
    unit: Unit
    price_paise: int
    tax_rate: float = 0
    stock_qty: float | None = Field(default=None, ge=0, le=1_000_000)
    reorder_level: float | None = Field(default=None, ge=0, le=1_000_000)
    target_stock: float | None = Field(default=None, ge=0, le=1_000_000)


class ItemPatch(ApiModel):
    name_te: str | None = None
    name_en: str | None = None
    aliases: list[str] | None = None
    unit: Unit | None = None
    price_paise: int | None = None
    tax_rate: float | None = None
    stock_qty: float | None = Field(default=None, ge=0, le=1_000_000)
    reorder_level: float | None = Field(default=None, ge=0, le=1_000_000)
    target_stock: float | None = Field(default=None, ge=0, le=1_000_000)


class CustomerIn(ApiModel):
    name: str
    phone: str = ""
    opening_balance_paise: int = 0


class CustomerPatch(ApiModel):
    name: str | None = None
    phone: str | None = None
    opening_balance_paise: int | None = None


class InvoiceLineIn(ApiModel):
    item_id: str
    qty: float


class InvoiceIn(ApiModel):
    customer_id: str | None = None
    payment_mode: PaymentMode = "cash"
    lines: list[InvoiceLineIn]
    source_transcript: str | None = None
    # Presentation choice only: line prices, tax rates and tax stay saved on the bill.
    # None means use the shop's Show GST setting.
    show_gst: bool | None = None


class PaymentIn(ApiModel):
    customer_id: str
    amount_paise: int
    mode: Literal["cash", "upi", "other"] = "cash"
    note: str | None = None


class PurchaseIn(ApiModel):
    amount_paise: int
    note: str | None = None


class AdjustmentIn(ApiModel):
    """Money the shop gave to a customer; a positive delta raises what they owe."""

    customer_id: str
    delta_paise: int
    reason: str | None = None


class StockPurchaseIn(ApiModel):
    """A received delivery for one catalog item; it raises that item's stock."""

    item_id: str
    qty: float = Field(gt=0, le=1_000_000)
    amount_paise: int = Field(default=0, ge=0)
    supplier: str | None = None
    note: str | None = None


class ShopIn(ApiModel):
    name: str | None = None
    gstin: str | None = None
    phone: str | None = None
    address: str | None = None
    show_gst: bool | None = None
