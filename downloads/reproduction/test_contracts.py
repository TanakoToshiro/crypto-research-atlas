import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd
import make_example
import reference
import run
from event_rules import recovery_membership, crossing_quote_bps


class ReconstructionContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record,cls.meta=run.load_record('R-f0bb584849a0')
        cls.example=make_example.example()

    def load(self,data):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'input.csv';data.to_csv(path,index=False)
            return run.load_csv(path,self.record)

    def test_record_recipe_coverage_and_source_hashes(self):
        root=Path(__file__).parent
        recipes=json.loads((root/'algorithms.json').read_text(encoding='utf-8'))
        mapping=json.loads((root/'record-map.json').read_text(encoding='utf-8'))
        records=[json.loads(s) for s in (root.parent/'catalog/records.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual(len(recipes),117)
        self.assertEqual(set(mapping),{r['id'] for r in records})
        self.assertEqual(sum(m['csv_adapter'] for m in mapping.values()),2995)
        recipe_ids={r['id'] for r in recipes}
        self.assertTrue(all(m['recipe_id'] in recipe_ids for m in mapping.values()))
        for recipe in recipes:
            self.assertTrue(recipe['functions'])
            for f in recipe['functions']:
                self.assertEqual(hashlib.sha256(f['code'].encode()).hexdigest(),f['sha256'])
                compile(f['code'],'<public recipe>','exec')

    def test_example_produces_targets_after_warmup(self):
        target=run.signal_targets(self.record,self.meta,self.load(self.example))
        self.assertTrue(target.iloc[:2015].eq(0).all().all())
        self.assertTrue(target.BNBUSDT.iloc[2015:].abs().gt(0).any())
        self.assertTrue(target[['XRPUSDT','DOGEUSDT']].eq(0).all().all())
        self.assertLessEqual(target.abs().sum(axis=1).max(),1.)

    def test_hold_refresh_switch_and_expiry(self):
        event=pd.Series([1.,0.,1.,0.,-1.,0.,0.,0.])
        self.assertEqual(reference.states__hold_signal(event,3).tolist(),[1.,1.,1.,1.,-1.,-1.,-1.,0.])

    def test_future_changes_do_not_change_prior_targets(self):
        original=self.load(self.example)
        changed={s:f.copy() for s,f in original.items()}
        for frame in changed.values():
            frame.loc[frame.index[2200]:,'average_trade_quote']*=1000
            frame.loc[frame.index[2200]:,'taker_buy_quote_volume']=0.
        a=run.signal_targets(self.record,self.meta,original)
        b=run.signal_targets(self.record,self.meta,changed)
        pd.testing.assert_frame_equal(a.iloc[:2200],b.iloc[:2200],check_exact=True)

    def test_missing_duplicate_unordered_and_unaligned_bars_fail(self):
        bad=[]
        bad.append(self.example.drop(index=[100]))
        bad.append(pd.concat([self.example,self.example.iloc[[0]]]))
        bad.append(self.example.iloc[::-1])
        offset=self.example.copy();offset['timestamp']=offset.timestamp+pd.Timedelta(seconds=1);bad.append(offset)
        for frame in bad:
            with self.subTest(rows=len(frame)),self.assertRaises(ValueError):self.load(frame)

    def test_missing_symbol_invalid_price_and_naive_time_fail(self):
        missing=self.example.loc[self.example.symbol.ne('XRPUSDT')]
        price=self.example.copy();price.loc[0,'close']=np.nan
        naive=self.example.copy();naive['timestamp']=naive.timestamp.dt.tz_localize(None)
        for frame in (missing,price,naive):
            with self.assertRaises(ValueError):self.load(frame)

    def test_book_rules_are_not_equity_metrics(self):
        events=pd.DataFrame(dict(depth_loss=[.4,.4,.1],initial_push=[2.,2.,2.],
             recovery=[.8,.2,.9],extension=[.2,1.,.1],follow_ratio=[0.,.5,0.],followthrough=[False,True,False]))
        self.assertEqual(recovery_membership(events,'recovery_reversal').tolist(),[True,False,False])
        self.assertEqual(recovery_membership(events,'weak_depth_continuation').tolist(),[False,True,False])
        self.assertAlmostEqual(crossing_quote_bps(100,100,100,100,1),-10.)


if __name__=='__main__':unittest.main()
