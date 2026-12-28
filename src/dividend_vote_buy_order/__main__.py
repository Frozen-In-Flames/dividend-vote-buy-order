import argparse, json
from pathlib import Path
from .engine import *
def main():
    ap = argparse.ArgumentParser(prog="dividend-vote-buy-order")
    ap.add_argument("--data", default="data"); ap.add_argument("--export-holdings", action="store_true")
    a = ap.parse_args(); d = Path(a.data)
    stocks = load_stocks(d/"stocks.json"); ledger = load_ledger(d/"ledger.json"); dk = load_distrokid(d/"distrokid_funding.json")
    if a.export_holdings: export_holdings(stocks, ledger, d/"holdings.csv", d/"holdings.json")
    print(json.dumps({"summary": summary(stocks, ledger), "distrokid": distrokid_summary(dk, ledger, stocks)}, indent=2))
if __name__ == "__main__": main()
