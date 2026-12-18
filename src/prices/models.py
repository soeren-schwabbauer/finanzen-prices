from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

@dataclass(frozen=True)
class Target:
    asset_id: str
    currency: str
    provider: str | None
    ticker: str | None

@dataclass(frozen=True)
class Quote:
    day: date
    price: Decimal

def normalize_price(value):
    try:
        price = Decimal(str(value))
        if not price.is_finite() or not 0 < price < Decimal("1e14"):
            raise ValueError("Invalid price")
        price = price.quantize(Decimal("0.0000000001"))
        if not 0 < price < Decimal("1e14"):
            raise ValueError("Price outside database precision")
        return price
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid price") from exc

def start_date(latest, lookback):
    if not 1 <= lookback <= 36500:
        raise ValueError("Invalid lookback")
    return None if latest is None else date.fromordinal(max(1, latest.toordinal()-lookback))
