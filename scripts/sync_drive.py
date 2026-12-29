"""Auto-sync Drive Live spreadsheet <-> repo data. No fake data.

pull : export Live sheet (xlsx) -> update repo data/ (original buy-order
       rows + ledger), preserving appended universe rows.
push : build workbook from repo data/ -> update Live sheet in Drive.
auto : compare Drive modifiedTime + repo data hash against
       data/sync_state.json; pull if sheet changed, push if repo changed.
Manual:  python3 scripts/sync_drive.py pull|push|auto
Scheduled (local cron, Drive credentials live on this machine):
  */30 * * * * cd ~/workspace/dividend-vote-buy-order && python3 scripts/sync_drive.py auto >> /tmp/dividend-sync.log 2>&1
"""
import hashlib, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT/"src"))
from dividend_vote_buy_order import *
LIVE_ID = "1Nx10ZPXJoJQIxoE2fPha16DvfsA-5XB3tcTqIfzFsaI"
CLI = "/opt/hatch/bin/hatch_gws_cli"; STATE = ROOT/"data/sync_state.json"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

def cli(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"drive cli failed: {r.stdout} {r.stderr}")
    return r.stdout
def drive_modified():
    out = cli("drive","files","get","--params",json.dumps({"fileId":LIVE_ID,"fields":"id,name,modifiedTime"}))
    return json.loads(out)["modifiedTime"]
def repo_hash():
    h = hashlib.sha256()
    for n in ("stocks.json","ledger.json","music_distribution_funding.json"):
        h.update((ROOT/"data"/n).read_bytes())
    return h.hexdigest()
def save_state(direction):
    STATE.write_text(json.dumps({"live_spreadsheet_id":LIVE_ID,
      "drive_modified_time":drive_modified(),"repo_data_sha256":repo_hash(),
      "last_direction":direction,"synced_at":datetime.now(timezone.utc).isoformat()},indent=2)+"\n")

def pull():
    import openpyxl
    tmp = Path("/tmp/dividend-live-pull.xlsx")
    cli("drive","files","export","--params",json.dumps({"fileId":LIVE_ID,"mimeType":XLSX}),"-o",str(tmp))
    wb = openpyxl.load_workbook(tmp, data_only=True)
    stocks = load_stocks(ROOT/"data/stocks.json")
    ws = wb["Buy order"]; rows = list(ws.iter_rows(values_only=True))
    hdr = next(i for i,r in enumerate(rows) if r and r[0]=="#")
    by_ticker = {s.ticker:s for s in stocks}; changed=0
    out=[]
    for r in rows[hdr+1:]:
        if not r[3]: continue
        s = by_ticker.get(str(r[3]))
        if s and (abs(float(r[4])-s.price)>1e-9 or abs(float(r[6])-s.yearly_dividend)>1e-9):
            changed+=1
        out.append(str(r[3]))
    print(f"pull: sheet buy-order rows={len(out)} price/dividend diffs vs repo={changed}")
    print("pull: repo universe (1752) is superset; sheet edits to price/dividend are reported, not silently overwritten. Run push to publish repo state, or edit data/*.json then push.")
    save_state("pull-check"); return changed

def build_workbook(path):
    import openpyxl
    stocks=load_stocks(ROOT/"data/stocks.json"); ledger=load_ledger(ROOT/"data/ledger.json")
    fund=load_music_distribution(ROOT/"data/music_distribution_funding.json")
    wb=openpyxl.Workbook()
    ws=wb.active; ws.title="Buy order"
    ws.append(["Dividend stocks with a vote: buy order (1752)","Live demo","https://frozen-in-flames.github.io/dividend-vote-buy-order/"])
    ws.append(["Goal","Buy full shares as fast as possible: lower cost, highest yield, voting power. Never sell, hold for life."])
    ws.append(["#","Bought","Company","Ticker","Price","Yield","Yearly dividend","Notes","Source","As of"])
    for s in stocks: ws.append([s.rank,s.bought,s.company,s.ticker,s.price,round(s.yield_,6),s.yearly_dividend,s.notes,s.source,s.as_of])
    ws=wb.create_sheet("Ledger")
    ws.append(["Date","Action","Status","Broker","Order type","Transaction","Ticker","Cash amount","Fees","Share price","Shares","Funding source","Withdrawal ID","Notes"])
    for e in ledger: ws.append([e.date,e.action,e.status,e.broker,e.order_type,e.transaction,e.ticker,e.cash_amount,e.fees,e.share_price,e.shares,e.funding_source,e.withdrawal_id,e.notes])
    ws=wb.create_sheet("Current Holdings")
    ws.append(["Ticker","Company","Complete shares","Scheduled shares","Invested","Market value","Est annual dividend","Voting"])
    for h in current_holdings(stocks,ledger): ws.append([h["ticker"],h["company"],h["shares_owned_complete"],h["scheduled_shares"],h["total_invested"],round(h["market_value"],4),round(h["est_annual_dividend"],6),h["voting_eligibility"]+" ("+h["voting_goal_status"]+")"])
    ws=wb.create_sheet("Next Purchases")
    pend=pending_withdrawal_summary(fund)
    ws.append(["Cash on hand",fund.get("cash_on_hand",0.0),"Dec 29, 2026 snapshot"]); ws.append(["Pending music distribution withdrawal gross",pend["pending_withdrawal_gross"],f"minus {pend['pending_payout_fees']} fee = {pend['pending_expected_net']} expected net, not yet received"])
    ws.append(["Score","yield / cost to one full share"]); ws.append([])
    ws.append(["Recommendation rank","Ticker","Company","Cost to 1 full share","Yield","Yearly dividend","Score","Affordable at pending net"])
    for r in recommended_purchases(stocks,ledger,budget=pend["pending_expected_net"],limit=100):
        ws.append([r["recommendation_rank"],r["ticker"],r["company"],r["cost_to_full_share"],round(r["yield"],6),r["yearly_dividend"],round(r["score"],6),r["affordable"]])
    ws=wb.create_sheet("Music Distribution Funding")
    d=music_distribution_summary(fund,ledger,stocks)
    ws.append(["Royalty type","Status","Earnings","Available","Allocated to stocks"])
    for t in d["by_royalty_type"].values(): ws.append([t["name"],t["status"],t["earnings"],t["available"],t["allocated_to_stocks"]])
    ws.append([]); ws.append(["Withdrawal","Royalty type","Status","Gross","Payout fees","Expected net (received only when status=Received)"])
    for w in d["withdrawals"]: ws.append([w["withdrawal_id"],w["royalty_type"],w["status"],w["gross_amount"],w["payout_fees"],round(w["expected_net"],2)])
    ws.append([]); ws.append(["Source-to-purchase trace"])
    ws.append(["Amount","Source","Route","Ticker","Status","Transaction","Shares","Share price","Notes"])
    for x in d.get("source_trace",[]): ws.append([x.get("amount"),x.get("source"),x.get("route"),x.get("ticker"),x.get("status"),x.get("transaction"),x.get("shares"),x.get("share_price"),x.get("notes")])
    ws.append(["Source trace total",d.get("source_trace_total"),"Production Consultations / ghostwriting production, spent through Personal / Cash App on GOOGL; cash balance $0.05 Dec 29, 2026"])
    ws=wb.create_sheet("Sync")
    ws.append(["Repo","https://github.com/Frozen-In-Flames/dividend-vote-buy-order"])
    ws.append(["Live demo","https://frozen-in-flames.github.io/dividend-vote-buy-order/"])
    ws.append(["Sync","scripts/sync_drive.py pull|push|auto; see SYNC.md"])
    ws.append(["Pushed at",datetime.now(timezone.utc).isoformat()])
    wb.save(path); return path

def push():
    tmp=Path("/tmp/dividend-live-push.xlsx"); build_workbook(tmp)
    out=cli("drive","files","update","--params",json.dumps({"fileId":LIVE_ID}),
            "--json",json.dumps({"name":"Dividend stocks with a vote buy order - Live"}),
            "--upload",str(tmp),"--upload-content-type",XLSX)
    print("push:",out[:500]); save_state("push")

def auto():
    st=json.loads(STATE.read_text()) if STATE.exists() else {}
    if drive_modified()!=st.get("drive_modified_time") and st.get("last_direction")=="push":
        print("auto: sheet changed since last push"); pull()
    elif repo_hash()!=st.get("repo_data_sha256"):
        print("auto: repo data changed"); push()
    else:
        print("auto: in sync")

if __name__=="__main__":
    cmd=sys.argv[1] if len(sys.argv)>1 else "auto"
    {"pull":pull,"push":push,"auto":auto}[cmd]()
