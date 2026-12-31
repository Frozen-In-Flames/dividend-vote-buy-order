import json, unittest
from pathlib import Path
from dividend_vote_buy_order import *
ROOT = Path(__file__).resolve().parents[1]; D = ROOT/"data"
class SheetParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stocks=load_stocks(D/"stocks.json"); cls.ledger=load_ledger(D/"ledger.json")
        cls.fund=load_music_distribution(D/"music_distribution_funding.json"); cls.s=summary(cls.stocks,cls.ledger)
        cls.h={r["ticker"]:r for r in holdings(cls.stocks,cls.ledger)}
    def test_universe_unique_ranked_original_first(self):
        self.assertEqual(len(self.stocks),1752); self.assertEqual(len({s.ticker for s in self.stocks}),1752)
        self.assertEqual([s.rank for s in self.stocks],list(range(1,1753)))
        self.assertEqual([s.ticker for s in self.stocks[:4]],["GOOGL","MSFT","AAPL","META"])
        appended=self.stocks[131:]
        self.assertTrue(all(s.source and s.as_of and s.price_source and s.price_as_of and s.dividend_source and s.dividend_as_of for s in self.stocks))
        yields=[s.yield_ for s in appended]
        self.assertEqual(yields,sorted(yields,reverse=True))
    def test_totals_match_sheet(self):
        self.assertEqual(self.s["original_131_subtotal"],round(sum(s.price for s in self.stocks[:131]),2))
        self.assertEqual(self.s["top4_openers_subtotal"],round(sum(s.price for s in self.stocks[:4]),2))
        self.assertEqual(self.s["cost_one_share_each"],round(self.s["original_131_subtotal"]+self.s["appended_subtotal"],2))
    def test_next_buy_and_voting(self):
        self.assertEqual(self.s["next_to_buy"],"GOOGL"); self.assertEqual(self.s["voting_ready_count"],0)
        self.assertEqual(self.h["GOOGL"]["voting_goal_status"],"Building")
        self.assertEqual(self.h["MSFT"]["voting_goal_status"],"Not Started")
    def test_googl_scheduled_ledger(self):
        self.assertEqual(len(self.ledger),1); e=self.ledger[0]
        self.assertEqual((e.ticker,e.status,e.cash_amount,e.shares),("GOOGL","Complete",14.0,0.04778))
        self.assertEqual(self.s["scheduled_pending"],0); self.assertEqual(self.s["total_invested_complete"],14.0); self.assertEqual(round(self.s["current_portfolio_value"],2),round(0.04778*self.stocks[0].price,2)); self.assertEqual(round(self.s["unrealized_gain_loss"],2),round(0.04778*self.stocks[0].price-14.0,2))
        self.assertAlmostEqual(self.h["GOOGL"]["market_value"],0.04778*self.stocks[0].price,places=7)
        self.assertAlmostEqual(self.h["GOOGL"]["est_annual_dividend"],0.04778*self.stocks[0].yearly_dividend,places=7)
    def test_music_distribution_funding(self):
        d=music_distribution_summary(self.fund,self.ledger,self.stocks)
        self.assertEqual(d["earnings"],75.43); self.assertEqual(d["available"],0); self.assertEqual(d["by_royalty_type"]["streaming"]["earnings"],61.43)
        self.assertIsNone(d["by_royalty_type"]["ebook_publishing"]["earnings"])
        self.assertEqual(set(d["by_royalty_type"]),set(ROYALTY_TYPES))
        self.assertIn("production_consultations",ROYALTY_TYPES)
        self.assertEqual(d["by_royalty_type"]["production_consultations"]["name"],"Production Consultations")
        self.assertEqual(d["by_royalty_type"]["production_consultations"]["earnings"],14.0)
        self.assertEqual(d["by_royalty_type"]["production_consultations"]["allocated_to_stocks"],14.0)
        self.assertIsNone(d["by_royalty_type"]["ghostwriting_production"]["earnings"])
        self.assertEqual(d["source_trace_total"],14.0)
        self.assertIn("producing for someone else",d["source_trace"][0]["source"])
        self.assertEqual(d["source_trace"][0]["route"],"Personal / Cash App")
        self.assertEqual(d["source_trace"][0]["ticker"],"GOOGL")
        self.assertEqual(self.ledger[0].funding_source,"music_distribution:production_consultations")
        self.assertEqual(d["allocated_to_stocks"],14.0); self.assertEqual(len(d["withdrawals"]),2); md=[w for w in d["withdrawals"] if w["withdrawal_id"]=="MD-001"][0]; self.assertEqual(md["status"],"Pending"); self.assertEqual(md["net_received"],0); self.assertAlmostEqual(md["expected_net"],60.31); self.assertEqual(md["remaining_cash"],0); self.assertEqual(d["net_cash_received"],14.0)
    def test_csv_json_parity(self):
        self.assertEqual(load_stocks(D/"stocks.csv"),self.stocks)
        self.assertEqual(load_ledger(D/"ledger.csv"),self.ledger)
        self.assertEqual(len(json.loads((D/"holdings.json").read_text())),1752)
    def test_voting_ready_when_full_share_complete(self):
        led=[LedgerEntry("d","Buy","Complete","Cash App","Market buy","x","GOOGL",292.91,0,292.91,1.0)]
        h={r["ticker"]:r for r in holdings(self.stocks,led)}
        self.assertEqual(h["GOOGL"]["voting_eligibility"],"1+ Share")
        self.assertEqual(summary(self.stocks,led)["voting_ready_count"],1)
    def test_next_buy_advances_and_music_distribution_allocation(self):
        stocks=[Stock(1,True,"A","AAA",10,1),Stock(2,False,"B","BBB",20,2)]
        self.assertEqual(next_to_buy(stocks),"BBB")
        led=[LedgerEntry("d","Buy","Complete","Cash App","Market buy","x","BBB",20,0,20,1,funding_source="music_distribution:streaming",withdrawal_id="MD-001")]
        dk={"reporting_period":"p","royalty_types":[{"slug":"streaming","name":"Streaming","earnings":61.43,"status":"known","withdrawals":[{"withdrawal_id":"MD-001","status":"Received","gross_amount":61.43,"payout_fees":1.12}]}]}
        d=music_distribution_summary(dk,led,stocks)
        self.assertAlmostEqual(d["net_cash_received"],60.31); self.assertEqual(d["allocated_to_stocks"],20)
        self.assertAlmostEqual(d["withdrawals"][0]["remaining_cash"],40.31)
    def test_recommended_full_share_voting(self):
        recs=recommended_purchases(self.stocks,self.ledger,budget=60.31,limit=25)
        self.assertEqual(len(recs),25)
        scores=[r["score"] for r in recs]; self.assertEqual(scores,sorted(scores,reverse=True))
        self.assertTrue(all(r["cost_to_full_share"]>0 and r["yield"]>0 for r in recs))
        self.assertTrue(all(abs(r["score"]-r["yield"]/r["cost_to_full_share"])<1e-12 for r in recs))
        # current portfolio: only GOOGL fractional scheduled, cash spent, pending net budget
        cur=current_holdings(self.stocks,self.ledger)
        self.assertEqual([r["ticker"] for r in cur],["GOOGL"])
        self.assertEqual(cur[0]["shares_owned_complete"],0.04778); self.assertEqual(cur[0]["scheduled_shares"],0); self.assertAlmostEqual(cur[0]["market_value"],0.04778*self.stocks[0].price,places=7)
        googl=[r for r in recommended_purchases(self.stocks,self.ledger,limit=0) if r["ticker"]=="GOOGL"][0]
        self.assertAlmostEqual(googl["shares_to_full"],1-0.04778)
        self.assertAlmostEqual(googl["cost_to_full_share"],round((1-0.04778)*self.stocks[0].price,4))
        self.assertFalse(googl["affordable"] if "affordable" in googl else False)
        # voting-ready excluded, never-sell: a complete full share leaves recommendations
        led=[LedgerEntry("d","Buy","Complete","broker","Market buy","x",recs[0]["ticker"],recs[0]["price"],0,recs[0]["price"],1.0)]
        self.assertNotIn(recs[0]["ticker"],[r["ticker"] for r in recommended_purchases(self.stocks,led,limit=0)])
    def test_demo_generated_no_brand_funding(self):
        import subprocess,sys
        subprocess.run([sys.executable,"scripts/build_demo.py"],cwd=ROOT,check=True,capture_output=True)
        html=(ROOT/"docs/index.html").read_text(); data=json.loads((ROOT/"docs/data.json").read_text())
        self.assertIn("Current holdings",html); self.assertIn("Next recommended",html); self.assertIn("Where the money came from",html)
        self.assertEqual(data["ledger"][0]["cash_amount"],14.0); self.assertEqual(data["ledger"][0]["funding_source"],"music_distribution:production_consultations")
        self.assertIn("production_consultations",data["music_distribution"]["by_royalty_type"])
        self.assertEqual(data["current_holdings"][0]["ticker"],"GOOGL")
        self.assertEqual(data["portfolio"]["cash_on_hand"],0.05)
        self.assertEqual(data["portfolio"]["pending_expected_net"],60.31)
        for brand in ("Distro"+"Kid","Ama"+"zon","Kind"+"le","You"+"Tube"):
            self.assertNotIn(brand,html); self.assertNotIn(brand,json.dumps(data["music_distribution"]))
if __name__=="__main__": unittest.main()

class LiveRefresh(unittest.TestCase):
    def test_merge_refresh_provenance_no_fake(self):
        import sys; sys.path.insert(0,str(ROOT/"scripts"))
        from refresh_live import merge_refresh
        stocks=[Stock(1,False,"A","AAA",10,1,source="dated",as_of="2026-01-01")]
        rows,stats=merge_refresh(stocks,{"AAA":{"price":12,"yearly_dividend":1.2}},"2026-12-28T15:00:00Z","live-src")
        self.assertEqual((rows[0]["price"],rows[0]["price_source"],rows[0]["dividend_as_of"]),(12,"live-src","2026-12-28T15:00:00Z"))
        rows2,stats2=merge_refresh(stocks,{},"2026-12-28T15:00:00Z","live-src")
        self.assertEqual((rows2[0]["price"],rows2[0]["price_as_of"]),(10,"2026-01-01"))
        rows3,_=merge_refresh(stocks,{"AAA":{"price":12,"yearly_dividend":999}},"t","live-src")
        self.assertEqual(rows3[0]["yearly_dividend"],1)  # anomalous dividend rejected
    def test_demo_live_refresh_on_load_and_workflow(self):
        html=(ROOT/"docs/index.html").read_text()
        for needle in ("live-status","refreshStooq","refreshRepoData","Holdings value","dated fallback","Stooq live quote on load"):
            self.assertIn(needle,html)
        wf=(ROOT/".github/workflows/refresh-live-data.yml").read_text()
        for needle in ("schedule:","workflow_dispatch","contents: write","scripts/refresh_live.py","git push"):
            self.assertIn(needle,wf)


class PendingAndTopUp(unittest.TestCase):
    def test_pending_derived_not_hardcoded_and_still_to_spend_credits_fractional(self):
        stocks=load_stocks(D/"stocks.json"); ledger=load_ledger(D/"ledger.json")
        fund=load_music_distribution(D/"music_distribution_funding.json")
        pend=pending_withdrawal_summary(fund)
        self.assertEqual((pend["pending_withdrawal_gross"],pend["pending_payout_fees"],pend["pending_expected_net"]),(61.43,1.12,60.31))
        received=json.loads(json.dumps(fund))
        for ty in received["royalty_types"]:
            for w in ty.get("withdrawals",[]):
                if w["status"]=="Pending": w["status"]="Received"
        self.assertEqual(pending_withdrawal_summary(received)["pending_expected_net"],0)
        s=summary(stocks,ledger)
        # GOOGL 0.04778 scheduled shares credited: still to spend is one-share
        # cost of everything minus the scheduled fraction's current value.
        self.assertAlmostEqual(s["still_to_spend"],round(sum(x.price for x in stocks)-0.04778*stocks[0].price,2),places=2)
        data=json.loads((ROOT/"docs/data.json").read_text())
        self.assertTrue(data["recommended"][0]["affordable"])  # budget = pending expected net
        md=[w for w in data["music_distribution"]["withdrawals"] if w["withdrawal_id"]=="MD-001"][0]
        self.assertEqual((md["status"],md["net_received"]),( "Pending",0))
