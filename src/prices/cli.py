import argparse
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
import psycopg
from .repositories.postgres import Repository
from .services.update import update

def main():
    parser = argparse.ArgumentParser(description="Finance price backend")
    sub = parser.add_subparsers(dest="command",required=True)
    job = sub.add_parser("update")
    job.add_argument("--asset")
    job.add_argument("--full",action="store_true")
    sub.add_parser("status")
    sub.add_parser("assets")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    load_dotenv()
    url = os.environ.get("SUPABASE_DB_URL")
    if not url:
        logging.error("Missing SUPABASE_DB_URL")
        return 2
    try:
        repo = Repository(lambda: psycopg.connect(url,connect_timeout=15,sslmode="require"))
        if args.command == "status":
            for row in repo.status():
                print(*row,sep=" | ")
            return 0
        if args.command == "assets":
            for target in repo.targets():
                print(target.asset_id,target.currency,target.provider,target.ticker,sep=" | ")
            return 0
        targets = repo.targets(args.asset)
        if not targets:
            logging.error("No active market assets found")
            return 2
        # Exclude incomplete current-day candles, including Bitcoin.
        end = datetime.now(ZoneInfo("Europe/Vienna")).date()
        failures = update(repo,targets,end,int(os.getenv("PRICE_LOOKBACK_DAYS","14")),
                          int(os.getenv("PRICE_MAX_ATTEMPTS","3")),args.full)
        return 1 if failures else 0
    except Exception as exc:
        # Never log connection strings or unfiltered database errors.
        logging.error("Command failed (%s)",type(exc).__name__)
        return 1
