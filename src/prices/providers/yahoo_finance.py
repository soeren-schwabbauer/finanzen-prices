from ..models import Quote, normalize_price

class ProviderError(Exception):
    def __init__(self, code, message, retryable=False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable

def normalize_history(frame, start, end):
    if frame is None or frame.empty or "Close" not in frame.columns:
        raise ProviderError("empty_response", "No close prices returned", True)
    rows = {}
    for stamp, value in frame["Close"].items():
        day = stamp.date()
        if day >= end or (start is not None and day < start):
            continue
        try:
            quote = Quote(day, normalize_price(value))
        except ValueError:
            continue
        if day in rows and rows[day] != quote:
            raise ProviderError("duplicate_conflict", "Conflicting daily prices")
        rows[day] = quote
    if not rows:
        raise ProviderError("no_valid_quotes", "No completed daily prices", True)
    return [rows[day] for day in sorted(rows)]

def fetch(target, start, end):
    import yfinance as yf
    if target.provider != "yahoo_finance" or not target.ticker:
        raise ProviderError("unsupported_source", "Missing or unsupported source")
    try:
        ticker = yf.Ticker(target.ticker)
        kwargs = dict(interval="1d", auto_adjust=False, actions=False,
                      timeout=30, raise_errors=True)
        if start is None:
            frame = ticker.history(period="max", **kwargs)
        else:
            frame = ticker.history(start=start.isoformat(), end=end.isoformat(), **kwargs)
        currency = ticker.get_history_metadata().get("currency")
    except Exception as exc:
        raise ProviderError("provider_request_failed",
                            "Provider request failed (" + type(exc).__name__ + ")", True) from None
    if currency != target.currency:
        raise ProviderError("currency_mismatch", "Provider currency differs from asset currency")
    return normalize_history(frame, start, end)
