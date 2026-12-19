from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
import pytest
from prices.models import Target,Quote,normalize_price,start_date
from prices.providers.yahoo_finance import ProviderError,normalize_history
from prices.services.update import update,validate

@pytest.mark.parametrize("value",["NaN","Infinity","0","-1","1e14","1e-20",None])
def test_bad_prices(value):
    with pytest.raises(ValueError):
        normalize_price(value)

def test_precision():
    assert normalize_price("1.234567890123")==Decimal("1.2345678901")

def test_window():
    assert start_date(None,14) is None
    assert start_date(date(2026,12,18),14)==date(2026,12,4)

def test_completed_days():
    frame=SimpleNamespace(empty=False,columns=["Close"])
    class Frame:
        empty=False
        columns=["Close"]
        def __getitem__(self,key):
            return {datetime(2026,12,17):100,datetime(2026,12,18):101}
    assert normalize_history(Frame(),None,date(2026,12,18))==[Quote(date(2026,12,17),Decimal("100"))]

def test_duplicate():
    q=Quote(date(2026,12,17),Decimal("100"))
    with pytest.raises(ProviderError):
        validate([q,q],None,date(2026,12,18))

class Repo:
    def __init__(self):
        self.events=[]
    def begin(self,batch,target,end):
        return "run"
    def latest(self,asset,end):
        return date(2026,12,16)
    def success(self,run,target,start,quotes):
        self.events.append(("success",start,len(quotes)))
        return len(quotes)
    def failure(self,run,start,code,message):
        self.events.append(("failure",code))

def test_retry_and_continue():
    repo=Repo()
    calls=[]
    def provider(target,start,end):
        calls.append(target.asset_id)
        if target.asset_id=="bad":
            raise ProviderError("no_source","Unavailable",True)
        return [Quote(date(2026,12,17),Decimal("100"))]
    targets=[Target("bad","EUR","yahoo_finance","BAD"),Target("good","EUR","yahoo_finance","GOOD")]
    assert update(repo,targets,date(2026,12,18),attempts=2,provider=provider,sleeper=lambda _:None)==["bad"]
    assert calls==["bad","bad","good"]
    assert repo.events==[("failure","no_source"),("success",date(2026,12,2),1)]
