import json, unittest
from pathlib import Path
from dividend_vote_buy_order import *
ROOT = Path(__file__).resolve().parents[1]; D = ROOT/"data"
class SheetParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stocks=load_stocks(D/"stocks.json"); cls.ledger=load_ledger(D/"ledger.json")
        cls.dk=load_distrokid(D/"distrokid_funding.json"); cls.s=summary(cls.stocks,cls.ledger)
        cls.h={r["ticker"]:r for r in holdings(cls.stocks,cls.ledger)}
    def test_131_unique_ranked(self):
        self.assertEqual(len(self.stocks),131); self.assertEqual(len({s.ticker for s in self.stocks}),131)
        self.assertEqual([s.rank for s in self.stocks],list(range(1,132)))
        self.assertEqual([s.ticker for s in self.stocks[:4]],["GOOGL","MSFT","AAPL","META"])
    def test_totals_match_sheet(self):
        self.assertEqual(self.s["cost_one_share_each"],23076.37)
        self.assertEqual(self.s["top4_openers_subtotal"],1850.93)
        self.assertEqual(self.s["remaining_127_subtotal"],21225.44)
        self.assertEqual(self.s["still_to_spend"],23076.37)
        self.assertAlmostEqual(self.s["est_annual_dividend_all"],452.332,places=3)
    def test_next_buy_and_voting(self):
        self.assertEqual(self.s["next_to_buy"],"GOOGL"); self.assertEqual(self.s["voting_ready_count"],0)
        self.assertEqual(self.h["GOOGL"]["voting_goal_status"],"Scheduled")
        self.assertEqual(self.h["MSFT"]["voting_goal_status"],"Not Started")
    def test_googl_scheduled_ledger(self):
        self.assertEqual(len(self.ledger),1); e=self.ledger[0]
        self.assertEqual((e.ticker,e.status,e.cash_amount,e.shares),("GOOGL","Scheduled",14.0,0.04778))
        self.assertEqual(self.s["scheduled_pending"],14.0); self.assertEqual(self.s["total_invested_complete"],0)
        self.assertAlmostEqual(self.h["GOOGL"]["market_value"],13.9952398,places=7)
        self.assertAlmostEqual(self.h["GOOGL"]["est_annual_dividend"],0.0420464,places=7)
    def test_distrokid_funding(self):
        d=distrokid_summary(self.dk,self.ledger,self.stocks)
        self.assertEqual(d["earnings"],61.43); self.assertEqual(d["available_in_distrokid"],61.43)
        self.assertEqual(d["allocated_to_stocks"],0); self.assertEqual(d["withdrawals"],[])
    def test_csv_json_parity(self):
        self.assertEqual(load_stocks(D/"stocks.csv"),self.stocks)
        self.assertEqual(load_ledger(D/"ledger.csv"),self.ledger)
        self.assertEqual(len(json.loads((D/"holdings.json").read_text())),131)
    def test_voting_ready_when_full_share_complete(self):
        led=[LedgerEntry("d","Buy","Complete","Cash App","Market buy","x","GOOGL",292.91,0,292.91,1.0)]
        h={r["ticker"]:r for r in holdings(self.stocks,led)}
        self.assertEqual(h["GOOGL"]["voting_eligibility"],"1+ Share")
        self.assertEqual(summary(self.stocks,led)["voting_ready_count"],1)
    def test_next_buy_advances_and_distrokid_allocation(self):
        stocks=[Stock(1,True,"A","AAA",10,1),Stock(2,False,"B","BBB",20,2)]
        self.assertEqual(next_to_buy(stocks),"BBB")
        led=[LedgerEntry("d","Buy","Complete","Cash App","Market buy","x","BBB",20,0,20,1,funding_source="DistroKid",withdrawal_id="DK-001")]
        dk={"reporting_period":"p","earnings":61.43,"withdrawals":[{"withdrawal_id":"DK-001","status":"Received","gross_amount":61.43,"tipalti_fees":1.12}]}
        d=distrokid_summary(dk,led,stocks)
        self.assertAlmostEqual(d["net_cash_received"],60.31); self.assertEqual(d["allocated_to_stocks"],20)
        self.assertAlmostEqual(d["withdrawals"][0]["remaining_cash"],40.31)
if __name__=="__main__": unittest.main()
