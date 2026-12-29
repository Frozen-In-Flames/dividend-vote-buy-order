"""Generate GitHub Pages demo (docs/) from engine data. No fake data."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from dividend_vote_buy_order import (load_stocks, load_ledger, load_music_distribution,
    summary, current_holdings, recommended_purchases, music_distribution_summary,
    pending_withdrawal_summary)

stocks = load_stocks(ROOT/"data/stocks.json"); ledger = load_ledger(ROOT/"data/ledger.json")
fund = load_music_distribution(ROOT/"data/music_distribution_funding.json")
pending = pending_withdrawal_summary(fund)
live_meta = {}
try: live_meta = json.loads((ROOT/"data/live_refresh.json").read_text())
except Exception: pass
data = {
  "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
  "live_refresh": live_meta,
  "summary": summary(stocks, ledger),
  "current_holdings": current_holdings(stocks, ledger),
  "ledger": [vars(e) for e in ledger],
  "recommended": recommended_purchases(stocks, ledger, budget=pending["pending_expected_net"], limit=100),
  "music_distribution": music_distribution_summary(fund, ledger, stocks),
  "portfolio": {"cash_on_hand": fund.get("cash_on_hand", 0.0), **pending},
  "goal": "Buy full shares as fast as possible: lower cost to one full share, highest dividend yield, gain voting power. Never sell; hold for life.",
  "score_formula": "score = dividend yield / cost to one full share (fractional shares already held or scheduled credited as top-up)",
}
docs = ROOT/"docs"; docs.mkdir(exist_ok=True)
(docs/"data.json").write_text(json.dumps(data, indent=2)+"\n")
(docs/".nojekyll").write_text("")
html = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dividend Vote Buy Order — Live Demo</title>
<style>body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:1100px;padding:0 1rem;background:#0b0f14;color:#e6edf3}
a{color:#58a6ff}table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #30363d;padding:.45rem;text-align:left}
th{background:#161b22}.card{display:inline-block;border:1px solid #30363d;border-radius:10px;padding:1rem;margin:.3rem;background:#161b22}
.big{font-size:1.6rem;font-weight:700}.ok{color:#3fb950}.muted{color:#8b949e}input{padding:.4rem;font-size:1rem}#holdings,#recs,#funding-source,#royalties{overflow-x:auto}table{min-width:640px}@media(max-width:600px){body{margin:1rem auto}th,td{padding:.3rem;font-size:.85rem}.card{display:block;margin:.3rem 0}}</style></head>
<body><h1>Dividend Vote Buy Order</h1>
<p id="goal"></p><p class="muted" id="formula"></p><p id="live-status" class="ok">Loading dated fallback data, then live-refreshing on load...</p><div id="cards"></div>
<h2>Current holdings</h2><div id="holdings"></div>
<h2>Where the money came from</h2><div id="funding-source"></div>
<h2>Next recommended full-share purchases</h2>
<p id="pending-note"></p><label>Budget $ (pending expected net) <input id="budget" type="number" min="0" step="0.01" value="0"></label>
<p id="afford"></p><div id="recs"></div>
<h2>Music distribution funding by royalty type</h2><div id="royalties"></div>
<p class="muted">Live refresh on load: newest committed repo data, then public no-key Stooq quotes via a public CORS proxy for holdings and recommended tickers. If live sources fail, dated fallback data is shown and labeled. Dividends carry per-row source/date in repo data. Unknown royalty earnings stay unknown, never invented and never shown as zero earned. Fractional shares earn proportional dividends; voting-ready at one full share. Hold for life, never sell.</p>
<script>
const fmt$=v=>v==null?"unknown":"$"+Number(v).toFixed(2);
const pct=v=>(100*v).toFixed(2)+"%";
const RAW="https://raw.githubusercontent.com/Frozen-In-Flames/dividend-vote-buy-order/main/";
let D=null;
function recompute(){
 for(const h of D.current_holdings){
  const shares=h.shares_owned_complete+h.scheduled_shares;
  h.market_value=shares*h.current_price;
  h.unrealized_gain_loss=h.market_value-h.total_invested;
 }
 D.summary.current_portfolio_value=D.current_holdings.reduce((a,h)=>a+h.market_value,0);
 for(const r of D.recommended){
  r.yield=r.price?r.yearly_dividend/r.price:0;
  r.cost_to_full_share=Math.round(r.shares_to_full*r.price*10000)/10000;
  r.score=r.cost_to_full_share?r.yield/r.cost_to_full_share:0;
 }
 D.recommended.sort((a,b)=>b.score-a.score||a.cost_to_full_share-b.cost_to_full_share||b.yield-a.yield||a.rank-b.rank);
 D.recommended.forEach((r,i)=>r.recommendation_rank=i+1);
}
function render(status){
 recompute();
 const s=D.summary;
 document.getElementById("live-status").textContent=status;
 document.getElementById("cards").innerHTML=
  [["Stocks tracked",s.total_stocks],["Voting-ready",s.voting_ready_count],
   ["Cash balance",fmt$(D.portfolio.cash_on_hand)],["Unrealized gain",fmt$(s.unrealized_gain_loss)],["Holdings value",fmt$(s.current_portfolio_value)],
   ["Est. annual dividends",fmt$(s.est_annual_dividend_income)],
   ["Known royalty earnings",fmt$(D.music_distribution.earnings_known)]]
  .map(([k,v])=>`<span class="card"><div class="muted">${k}</div><div class="big">${v}</div></span>`).join("");
 document.getElementById("holdings").innerHTML="<table><tr><th>Ticker</th><th>Company</th><th>Complete shares</th><th>Scheduled shares</th><th>Invested</th><th>Price</th><th>Value</th><th>Gain</th><th>Price source / as of</th><th>Est. annual dividend</th><th>Voting</th></tr>"+
  D.current_holdings.map(h=>`<tr><td>${h.ticker}</td><td>${h.company}</td><td>${h.shares_owned_complete}</td><td>${h.scheduled_shares}</td><td>${fmt$(h.total_invested)}</td><td>${fmt$(h.current_price)}</td><td>${fmt$(h.market_value)}</td><td>${fmt$(h.unrealized_gain_loss)} (${pct(h.unrealized_gain_loss_pct)})</td><td>${h.price_source||""} ${h.price_as_of||""}</td><td>${fmt$(h.est_annual_dividend)}</td><td>${h.voting_eligibility} (${h.voting_goal_status})</td></tr>`).join("")+"</table>";
 const budget=parseFloat(document.getElementById("budget").value)||0;
 let left=budget,votes=0,spent=0;
 for(const r of D.recommended){ if(r.cost_to_full_share<=left){left-=r.cost_to_full_share;spent+=r.cost_to_full_share;votes++;} }
 document.getElementById("afford").innerHTML=`At this budget, in recommendation order: <b class="ok">${votes} full-share votes</b> for ${fmt$(spent)}, ${fmt$(left)} left over.`;
 document.getElementById("recs").innerHTML="<table><tr><th>#</th><th>Ticker</th><th>Company</th><th>Price</th><th>Cost to 1 full share</th><th>Yield</th><th>Yearly dividend</th><th>Score</th><th>Price source / as of</th><th>Affordable</th></tr>"+
  D.recommended.slice(0,25).map(r=>`<tr><td>${r.recommendation_rank}</td><td>${r.ticker}</td><td>${r.company}</td><td>${fmt$(r.price)}</td><td>${fmt$(r.cost_to_full_share)}</td><td>${pct(r.yield)}</td><td>${fmt$(r.yearly_dividend)}</td><td>${r.score.toFixed(4)}</td><td>${r.price_source||r.source||""} ${r.price_as_of||r.as_of||""}</td><td>${r.cost_to_full_share<=budget?'<span class="ok">yes</span>':"no"}</td></tr>`).join("")+"</table>";
}
function renderStatic(){
 document.getElementById("goal").textContent=D.goal;
 document.getElementById("formula").textContent=D.score_formula;
 document.getElementById("funding-source").innerHTML="<table><tr><th>Amount</th><th>Funding source</th><th>Ticker</th><th>Status</th><th>Transaction</th><th>Trace</th></tr>"+
  D.ledger.map(e=>`<tr><td>${fmt$(e.cash_amount)}</td><td>${e.funding_source}</td><td>${e.ticker}</td><td>${e.status}</td><td>${e.transaction}</td><td>${e.notes}</td></tr>`).join("")+"</table>"+
  `<p>Source to purchase: ${fmt$(D.music_distribution.source_trace_total)} came from producing for someone else (Production Consultations / ghostwriting production), spent through Personal / Cash App on GOOGL; cash balance ${fmt$(D.portfolio.cash_on_hand)}. Counted once under Production Consultations below.</p>`;
 const by=D.music_distribution.by_royalty_type;
 document.getElementById("royalties").innerHTML="<table><tr><th>Royalty type</th><th>Status</th><th>Earnings</th><th>Available</th><th>Allocated to stocks</th></tr>"+
  Object.values(by).map(t=>`<tr><td>${t.name}</td><td>${t.status}</td><td>${fmt$(t.earnings)}</td><td>${fmt$(t.available)}</td><td>${fmt$(t.allocated_to_stocks)}</td></tr>`).join("")+"</table>";
}
async function refreshRepoData(){
 const bust="?t="+Date.now();
 const [stocks,meta]=await Promise.all([
  fetch(RAW+"data/stocks.json"+bust,{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json();}),
  fetch(RAW+"data/live_refresh.json"+bust,{cache:"no-store"}).then(r=>r.ok?r.json():{}).catch(()=>({}))
 ]);
 const by={}; for(const s of stocks) by[s.ticker]=s;
 let n=0;
 for(const h of D.current_holdings){const s=by[h.ticker]; if(s&&s.price>0){h.current_price=s.price;h.price_source=s.price_source||s.source;h.price_as_of=s.price_as_of||s.as_of;n++;}}
 for(const r of D.recommended){const s=by[r.ticker]; if(s&&s.price>0){r.price=s.price;r.yearly_dividend=s.yearly_dividend;r.price_source=s.price_source||s.source;r.price_as_of=s.price_as_of||s.as_of;r.dividend_source=s.dividend_source||s.source;r.dividend_as_of=s.dividend_as_of||s.as_of;n++;}}
 return {n,meta};
}
async function refreshStooq(){
 const tickers=[...new Set([...D.current_holdings.map(h=>h.ticker),...D.recommended.map(r=>r.ticker)])];
 let updated=0,quoteAt="";
 for(let i=0;i<tickers.length;i+=100){
  const batch=tickers.slice(i,i+100);
  const syms=batch.map(t=>t.toLowerCase()+".us").join(",");
  const target="https://stooq.com/q/l/?s="+encodeURIComponent(syms)+"&f=sd2t2ohlcv&h&e=csv";
  const url="https://api.allorigins.win/raw?url="+encodeURIComponent(target);
  const text=await fetch(url,{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error(r.status);return r.text();});
  const lines=text.trim().split(String.fromCharCode(10)); if(lines.length<2||!lines[0].startsWith("Symbol")) throw new Error("bad quote csv");
  for(const line of lines.slice(1)){
   const c=line.split(","); const ticker=(c[0]||"").replace(/\.US$/i,"").toUpperCase();
   const close=parseFloat(c[6]); if(!(close>0)||c[1]==="N/D") continue;
   quoteAt=c[1]+" "+c[2];
   for(const h of D.current_holdings) if(h.ticker===ticker){h.current_price=close;h.price_source="Stooq live quote on load (public, no key)";h.price_as_of=quoteAt;updated++;}
   for(const r of D.recommended) if(r.ticker===ticker){r.price=close;r.price_source="Stooq live quote on load (public, no key)";r.price_as_of=quoteAt;updated++;}
  }
 }
 if(!updated) throw new Error("no live quotes");
 return {updated,quoteAt};
}
fetch("data.json",{cache:"no-store"}).then(r=>r.json()).then(async d=>{
 D=d; renderStatic();
 document.getElementById("budget").value=D.portfolio.pending_expected_net;
 document.getElementById("pending-note").textContent=`Cash balance: ${fmt$(D.portfolio.cash_on_hand)}. Pending music distribution withdrawal: ${fmt$(D.portfolio.pending_withdrawal_gross)} gross minus ${fmt$(D.portfolio.pending_payout_fees)} fee = ${fmt$(D.portfolio.pending_expected_net)} expected net, not yet received. Recommendations below are sized to that pending net.`;
 document.getElementById("budget").addEventListener("input",()=>render(document.getElementById("live-status").textContent));
 const dated=(D.live_refresh&&D.live_refresh.refreshed_at)?("repo live data refreshed "+D.live_refresh.refreshed_at):"dated fallback data generated "+D.generated_at;
 render("Dated fallback shown first ("+dated+"). Live-refreshing on load...");
 let status=null;
 try{
  const repo=await refreshRepoData();
  status="Live sync on load: newest committed repo data ("+(repo.meta.refreshed_at?("refreshed "+repo.meta.refreshed_at+" via "+repo.meta.source):"dated rows, awaiting first scheduled refresh")+", "+repo.n+" holding/recommendation rows).";
  render(status);
 }catch(e){ status="Repo live sync failed; showing dated fallback ("+dated+"). "; }
 try{
  const live=await refreshStooq();
  render("Live refresh on load: Stooq public no-key quotes fetched "+new Date().toISOString()+", quote time "+live.quoteAt+", "+live.updated+" holding/recommendation prices updated. Holdings value and next purchases recomputed. Dividends keep per-row source/date.");
 }catch(e){
  render((status||"")+"Live quote refresh unavailable ("+e.message+"); showing labeled repo/dated fallback, no fake data.");
 }
});
</script></body></html>
"""
(docs/"index.html").write_text(html)
print("docs/index.html docs/data.json", len(data["recommended"]), data["recommended"][0]["ticker"])
