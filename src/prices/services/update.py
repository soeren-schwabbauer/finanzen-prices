import logging
from time import sleep
from uuid import uuid4
from ..models import start_date, normalize_price
from ..providers.yahoo_finance import ProviderError, fetch

LOG = logging.getLogger(__name__)

def validate(quotes,start,end):
    seen = set()
    if not quotes:
        raise ProviderError("empty_response","No quotes",True)
    for q in quotes:
        if q.day in seen or q.day >= end or (start is not None and q.day < start):
            raise ProviderError("invalid_date","Duplicate or out-of-range date")
        if normalize_price(q.price) != q.price:
            raise ProviderError("invalid_price","Invalid precision")
        seen.add(q.day)

def update(repo, targets, end, lookback=14, attempts=3, full=False,
           provider=fetch, sleeper=sleep):
    if not 1 <= attempts <= 5:
        raise ValueError("Attempts must be between 1 and 5")
    start_date(None,lookback)
    batch = uuid4()
    failures = []
    for target in targets:
        run = None
        start = None
        try:
            run = repo.begin(batch,target,end)
            start = start_date(None if full else repo.latest(target.asset_id,end),lookback)
            for attempt in range(1,attempts+1):
                try:
                    quotes = provider(target,start,end)
                    validate(quotes,start,end)
                    break
                except ProviderError as exc:
                    if not exc.retryable or attempt == attempts:
                        raise
                    sleeper(2**attempt)
            changed = repo.success(run,target,start,quotes)
            LOG.info("%s: %d received; %d inserted/updated",target.asset_id,len(quotes),changed)
        except Exception as exc:
            code = exc.code if isinstance(exc,ProviderError) else "unexpected_error"
            message = str(exc) if isinstance(exc,ProviderError) else type(exc).__name__
            LOG.error("%s: %s (%s)",target.asset_id,code,message)
            failures.append(target.asset_id)
            if run is not None:
                try:
                    repo.failure(run,start,code,message)
                except Exception:
                    LOG.error("%s: could not record failure",target.asset_id)
    return failures
