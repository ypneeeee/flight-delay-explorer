import unittest
import pandas as pd
from flight_explorer.flight_codes import summarize_flight_codes, attach_codes, NUMBER_COLUMN


class FlightCodeTests(unittest.TestCase):
    def test_codes_are_deduplicated_numeric_and_option_specific(self):
        frame = pd.DataFrame({'Origin':['LAX']*8, 'Dest':['JFK']*7+['SFO'],
                              'Reporting_Airline':['AA']*8, 'DepTimeBlk':['0600-0659']*8,
                              NUMBER_COLUMN:[1,1.0,'002',None,-1,1.5,'bad',9]})
        summary = summarize_flight_codes(frame)
        self.assertEqual(summary.loc[summary.Dest.eq('JFK'),'flight_codes'].iloc[0], ['AA1','AA2'])
        self.assertEqual(summary.loc[summary.Dest.eq('SFO'),'flight_codes'].iloc[0], ['AA9'])
        lookup = pd.DataFrame({'Origin':['LAX'],'Dest':['ORD'],'Reporting_Airline':['AA'],'DepTimeBlk':['0600-0659']})
        self.assertEqual(attach_codes(lookup,summary).flight_codes.iloc[0], [])

    def test_missing_column_does_not_invent_codes(self):
        self.assertTrue(summarize_flight_codes(pd.DataFrame()).empty)
