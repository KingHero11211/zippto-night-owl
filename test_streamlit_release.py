"""Exercise the listed-platform app without access to the source ZIP or private DB."""
from pathlib import Path
import unittest
import bonus
from aggregate_data import Aggregates
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parent
class StreamlitAcceptance(unittest.TestCase):
    def test_platform_workflow(self):
        app=AppTest.from_file(str(ROOT/'streamlit_app.py'),default_timeout=25).run()
        self.assertFalse(list(app.exception))
        for k,v in [('city','Bengaluru'),('band','night')]:
            app.selectbox(key='Dashboard'+k).set_value(v)
        app.run()
        self.assertEqual([m.value for m in app.metric],['10,070','4,806,626.25','477.32','-1.77','85.95','80.26'])
        store=next(x for x in app.selectbox if x.label=='Drill down to store')
        store.set_value('SBEN02').run()
        self.assertEqual(sum(app.dataframe[-1].value['Delivered orders']),2494)
        app.selectbox(key='Dashboardweek').set_value('8')
        app.selectbox(key='Dashboardgrp').set_value('control').run()
        self.assertEqual(app.metric[-1].value,'78.71')
        app.radio[0].set_value('Forecast').run()
        self.assertEqual(app.metric[0].value,'14,280')
        app.selectbox(key='Forecastcity').set_value('Bengaluru').run()
        self.assertEqual(app.metric[0].value,'4,844')
        app.radio[0].set_value('Ask the data').run()
        for q in ['night margin per order in Bengaluru','What about Mumbai?','Q12']:
            app.chat_input[0].set_value(q).run()
        self.assertAlmostEqual(app.dataframe[1].value.iloc[0,0],-9.40840194,places=4)
        self.assertEqual(len(app.dataframe[-1].value),2)
        for page in ['Report and CFO memo','AI judgment']:
            app.radio[0].set_value(page).run()
            self.assertFalse(list(app.exception))
            self.assertIn('My independent check',app.markdown[-1].value)
    def test_archive_free_official_queries(self):
        public=Aggregates(ROOT/'public_metrics.json')
        for n in range(1,13):
            result=bonus.ask(None,f'Q{n}',aggregates=public)
            self.assertTrue(result['rows'])
            self.assertTrue(result['sql'])
if __name__=='__main__':unittest.main()
