from uuid import uuid4
from ..models import Target

UPSERT = """
insert into public.historical_prices as hp
    (asset_id,price_date,price,currency,source,source_symbol)
values (%s,%s,%s,%s,%s,%s)
on conflict (asset_id,price_date) do update set
    price=excluded.price, currency=excluded.currency,
    source=excluded.source, source_symbol=excluded.source_symbol, updated_at=now()
where (hp.price,hp.currency,hp.source,hp.source_symbol) is distinct from
      (excluded.price,excluded.currency,excluded.source,excluded.source_symbol)
"""

class Repository:
    def __init__(self, connect):
        self.connect = connect

    def targets(self, asset_id=None):
        with self.connect() as conn:
            rows = conn.execute("""
                select a.asset_id,a.currency,s.provider,s.ticker
                from public.assets a left join public.asset_price_sources s
                  on s.asset_id=a.asset_id and s.active
                where a.active and a.price_mode='market'
                  and (%s::text is null or a.asset_id=%s)
                order by a.asset_id
            """, (asset_id,asset_id)).fetchall()
        return [Target(*r) for r in rows]

    def latest(self, asset_id, end):
        with self.connect() as conn:
            return conn.execute(
                "select max(price_date) from public.historical_prices where asset_id=%s and price_date<%s",
                (asset_id,end)).fetchone()[0]

    def begin(self, batch, target, end):
        run = uuid4()
        with self.connect() as conn:
            conn.execute("""
                insert into public.price_sync_runs
                  (run_id,batch_id,asset_id,provider,ticker,range_end_exclusive)
                values (%s,%s,%s,%s,%s,%s)
            """, (run,batch,target.asset_id,target.provider,target.ticker,end))
        return run

    def success(self, run, target, start, quotes):
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.executemany(UPSERT, [(target.asset_id,q.day,q.price,target.currency,
                                         target.provider,target.ticker) for q in quotes])
                changed = cur.rowcount
            result = conn.execute("""
                update public.price_sync_runs set status='success',finished_at=now(),
                    range_start=%s,rows_received=%s,rows_changed=%s,latest_observation=%s
                where run_id=%s and status='running'
            """, (start,len(quotes),changed,max(q.day for q in quotes),run))
            if result.rowcount != 1:
                raise RuntimeError("Run status was not running")
        return changed

    def failure(self,run,start,code,message):
        with self.connect() as conn:
            result = conn.execute("""
                update public.price_sync_runs set status='failed',finished_at=now(),
                    range_start=%s,error_code=%s,error_message=%s
                where run_id=%s and status='running'
            """, (start,code[:100],message[:500],run))
            if result.rowcount != 1:
                raise RuntimeError("Run status was not running")

    def status(self):
        with self.connect() as conn:
            return conn.execute("""
                select a.asset_id,count(h.price_date),min(h.price_date),max(h.price_date),
                  (select r.status from public.price_sync_runs r where r.asset_id=a.asset_id
                   order by r.started_at desc,r.run_id desc limit 1)
                from public.assets a left join public.historical_prices h using(asset_id)
                group by a.asset_id order by a.asset_id
            """).fetchall()
