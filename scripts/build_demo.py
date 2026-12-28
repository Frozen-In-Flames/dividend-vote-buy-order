"""Generate GitHub Pages demo (docs/) from engine data. No fake data."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from dividend_vote_buy_order import (load_stocks, load_ledger, load_music_distribution,
    summary, current_holdings, recommended_purchases, music_distribution_summary)

stocks = load_stocks(ROOT/"data/stocks.json"); ledger = load_ledger(ROOT/"data/ledger.json")
fund = load_music_distribution(ROOT/"data/music_distribution_funding.json")
data = {
  "summary": summary(stocks, ledger),
  "current_holdings": current_holdings(stocks, ledger),
  "ledger": [vars(e) for e in ledger],
  "recommended": recommended_purchases(stocks, ledger, limit=100),
  "music_distribution": music_distribution_summary(fund, ledger, stocks),
  "portfolio": {"cash_on_hand": fund.get("cash_on_hand", 0.0),
    "pending_withdrawal_gross": 61.43, "pending_payout_fees": 1.12,
    "pending_expected_net": 60.31, "pending_status": "Pending, not cash in hand"},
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
.big{font-size:1.6rem;font-weight:700}.ok{color:#3fb950}.muted{color:#8b949e}input{padding:.4rem;font-size:1rem}</style></head>
<body><h1>Dividend Vote Buy Order</h1>
<p id="goal"></p><p class="muted" id="formula"></p><div id="cards"></div>
<h2>Current holdings</h2><div id="holdings"></div>
<h2>Where the money came from</h2><div id="funding-source"></div>
<h2>Next recommended full-share purchases</h2>
<p>Cash on hand: $0 (spent). Pending music distribution withdrawal: $61.43 gross minus $1.12 fee = $60.31 expected net, not yet received. Recommendations below are sized to that pending net.</p><label>Budget $ (pending expected net) <input id="budget" type="number" min="0" step="0.01" value="60.31"></label>
<p id="afford"></p><div id="recs"></div>
<h2>Music distribution funding by royalty type</h2><div id="royalties"></div>
<p class="muted">Dated input prices, not live quotes. Unknown royalty earnings stay unknown, never invented and never shown as zero earned. Fractional shares earn proportional dividends; voting-ready at one full share. Hold for life, never sell.</p>
<script>
const fmt$=v=>v==null?"unknown":"$"+Number(v).toFixed(2);
const pct=v=>(100*v).toFixed(2)+"%";
fetch("data.json").then(r=>r.json()).then(d=>{
 document.getElementById("goal").textContent=d.goal;
 document.getElementById("formula").textContent=d.score_formula;
 const s=d.summary;
 document.getElementById("cards").innerHTML=
  [["Stocks tracked",s.total_stocks],["Voting-ready",s.voting_ready_count],
   ["Scheduled pending",fmt$(s.scheduled_pending)],["Portfolio value",fmt$(s.current_portfolio_value)],
   ["Est. annual dividends",fmt$(s.est_annual_dividend_income)],
   ["Known royalty earnings",fmt$(d.music_distribution.earnings_known)]]
  .map(([k,v])=>`<span class="card"><div class="muted">${k}</div><div class="big">${v}</div></span>`).join("");
 document.getElementById("holdings").innerHTML="<table><tr><th>Ticker</th><th>Company</th><th>Complete shares</th><th>Scheduled shares</th><th>Invested</th><th>Market value</th><th>Est. annual dividend</th><th>Voting</th></tr>"+
  d.current_holdings.map(h=>`<tr><td>${h.ticker}</td><td>${h.company}</td><td>${h.shares_owned_complete}</td><td>${h.scheduled_shares}</td><td>${fmt$(h.total_invested)}</td><td>${fmt$(h.market_value)}</td><td>${fmt$(h.est_annual_dividend)}</td><td>${h.voting_eligibility} (${h.voting_goal_status})</td></tr>`).join("")+"</table>";
 const render=()=>{
  const budget=parseFloat(document.getElementById("budget").value)||0;
  let left=budget,votes=0,spent=0;
  for(const r of d.recommended){ if(r.cost_to_full_share<=left){left-=r.cost_to_full_share;spent+=r.cost_to_full_share;votes++;} }
  document.getElementById("afford").innerHTML=`At this budget, in recommendation order: <b class="ok">${votes} full-share votes</b> for ${fmt$(spent)}, ${fmt$(left)} left over.`;
  document.getElementById("recs").innerHTML="<table><tr><th>#</th><th>Ticker</th><th>Company</th><th>Cost to 1 full share</th><th>Yield</th><th>Yearly dividend</th><th>Score</th><th>Affordable</th></tr>"+
   d.recommended.slice(0,25).map(r=>`<tr><td>${r.recommendation_rank}</td><td>${r.ticker}</td><td>${r.company}</td><td>${fmt$(r.cost_to_full_share)}</td><td>${pct(r.yield)}</td><td>${fmt$(r.yearly_dividend)}</td><td>${r.score.toFixed(4)}</td><td>${r.cost_to_full_share<=budget?'<span class="ok">yes</span>':"no"}</td></tr>`).join("")+"</table>";
 };
 document.getElementById("budget").addEventListener("input",render); render();
 document.getElementById("funding-source").innerHTML="<table><tr><th>Amount</th><th>Funding source</th><th>Ticker</th><th>Status</th><th>Transaction</th><th>Trace</th></tr>"+
  d.ledger.map(e=>`<tr><td>${fmt$(e.cash_amount)}</td><td>${e.funding_source}</td><td>${e.ticker}</td><td>${e.status}</td><td>${e.transaction}</td><td>${e.notes}</td></tr>`).join("")+"</table>"+
  `<p>Source to purchase: ${fmt$(d.music_distribution.source_trace_total)} came from producing for someone else (Production Consultations / ghostwriting production), spent through Personal / Cash App on GOOGL; cash on hand $0. Counted once under Production Consultations below.</p>`;
 const by=d.music_distribution.by_royalty_type;
 document.getElementById("royalties").innerHTML="<table><tr><th>Royalty type</th><th>Status</th><th>Earnings</th><th>Available</th><th>Allocated to stocks</th></tr>"+
  Object.values(by).map(t=>`<tr><td>${t.name}</td><td>${t.status}</td><td>${fmt$(t.earnings)}</td><td>${fmt$(t.available)}</td><td>${fmt$(t.allocated_to_stocks)}</td></tr>`).join("")+"</table>";
});
</script></body></html>
"""
(docs/"index.html").write_text(html)
print("docs/index.html docs/data.json", len(data["recommended"]), data["recommended"][0]["ticker"])
