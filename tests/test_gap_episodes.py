from datetime import date
from decimal import Decimal
from pathlib import Path
import unittest

import forge_replay as replay
from forge_ui import render

FIX=Path(__file__).resolve().parents[1]/'forge_data'/'fictional_regime_gap.csv'


class CalendarGapEpisodesTest(unittest.TestCase):
    def test_missing_calendar_span_splits_and_censors_the_known_label_runs(self):
        data=replay.analyze(FIX.read_bytes(),'Authored fictional rates','yield_pct',date(2024,5,1),20,3,.975,2)
        self.assertEqual(data['calibration']['thresholds'],{'volatility':0.0,'ewma_shock':0.0})
        # Independent first change: (1.10 minus 1.00) percent is 10 basis points.
        delta=(Decimal('1.10')-Decimal('1.00'))*100
        self.assertEqual(delta,10)
        for key in ('volatility','ewma_shock'):
            m=data['comparison'][key]
            self.assertEqual(m['complete_labeled_episodes'],0)
            self.assertEqual(m['stress_detected_rows'],3)
            self.assertEqual(len(m['episode_records']),2)
            a,b=m['episode_records']
            self.assertEqual((a['first_label_date'],a['last_label_date'],a['first_hit_date']),
                             ('2024-04-22','2024-04-23','2024-04-22'))
            self.assertEqual(a['end_censored_calendar_gap_days'],4)
            self.assertEqual((b['first_label_date'],b['last_label_date'],b['first_hit_date']),
                             ('2024-04-27','2024-04-30','2024-04-30'))
            self.assertEqual(b['onset_censored_calendar_gap_days'],4)
            self.assertIsNone(b['delay_observations'])
        self.assertIn('end across 4-day calendar gap',render(data))

    def test_preonset_flag_cannot_search_across_a_long_gap_even_with_known_onset(self):
        days=['2024-04-01','2024-04-05','2024-04-06','2024-04-07']
        r=[{'date':d,'above_cutoff':{'x':hit}} for d,hit in zip(days,[True,False,True,False])]
        scored=replay.evaluate_labels(r,[False,False,True,False],'x',2)
        self.assertEqual(scored['ordinary_false_flags'],1)
        self.assertEqual(scored['complete_labeled_episodes'],1)
        self.assertIsNone(scored['episode_records'][0]['nearest_pre_onset_alert_offset'])
