"""Download the public mirror files (sha256-pinned) and write the extracts the pipeline reads."""
import hashlib, os, urllib.request, yaml, duckdb

RAW = "data/raw/"


def fetch(cfg):
    os.makedirs(RAW, exist_ok=True)
    for f, s in cfg["sources"].items():
        p = RAW + f
        if not os.path.exists(p):
            urllib.request.urlretrieve(s["url"], p)
        h = hashlib.sha256(open(p, "rb").read()).hexdigest()
        print(f, h[:12], "OK" if h == s["sha256"] else "MISMATCH (mirror updated; results may differ)")


def extract(cfg):
    """US operating companies (profile has a sector and industry) plus the index ETFs: daily open, close, volume, dividends."""
    c = duckdb.connect(); s = cfg["start"]; etfs = ",".join(f"'{e}'" for e in cfg["etfs"])
    c.sql(f"""create table u as select symbol, sector from '{RAW}stock_profile.parquet'
              where country = 'United States' and sector is not null and industry is not null
              and symbol not like '%-%' and symbol not like '%.%'""")
    c.sql("copy (select * from u) to 'data/universe.parquet'")
    c.sql(f"""copy (select p.symbol, cast(p.report_date as date) d, cast(p.open as double) open, cast(p.close as double) close, p.volume
              from '{RAW}stock_prices.parquet' p where (p.symbol in (select symbol from u) or p.symbol in ({etfs}))
              and p.report_date >= '{s}' and p.close > 0 and p.open > 0) to 'data/daily.parquet'""")
    c.sql(f"copy (select symbol, cast(report_date as date) d, cast(amount as double) amount from '{RAW}stock_dividend_events.parquet') to 'data/divs.parquet'")
    c.sql(f"copy (select cast(report_date as date) d, cast(bc_3month as double) bc_3month from '{RAW}daily_treasury_yield.parquet') to 'data/tsy.parquet'")


if __name__ == "__main__":
    cfg = yaml.safe_load(open("configs/default.yaml")); fetch(cfg); extract(cfg)
