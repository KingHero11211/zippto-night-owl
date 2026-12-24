"""Bonus regression tests against the independently cleaned order and assignment tables."""
import unittest
from statistics import mean
import bonus
import dashboard as app
class BonusChecks(unittest.TestCase):
    def test_history_and_forecast(self):
        groups=['','free_delivery','control']
        cities=['','Bengaluru','Gurugram','Hyderabad','Mumbai']
        for city in cities:
            for grp in groups:
                rows=app.db.execute("""select week,count(*) from orders join experiment_assignment on user=customer_id
                where week>=1 and hour between 0 and 3 and (?='' or city=?) and (?='' or experiment_group=?)
                group by week order by week""",(city,city,grp,grp)).fetchall()
                actual,level,mae,bias=bonus.forecast(app.db,city,grp)
                counts=[r[1] for r in rows]
                self.assertEqual(actual,counts)
                self.assertEqual(level,sum(counts[-4:])/4)
                self.assertEqual(bias,sum(counts[4:])-sum(counts[:4]))
                self.assertEqual(mae,mean(abs(counts[t]-sum(counts[t-4:t])/4) for t in range(4,8)))
        self.assertEqual(bonus.date_range(9),'23 Nov – 29 Nov 2026')
        self.assertEqual(bonus.date_range(12),'14 Dec – 20 Dec 2026')
    def test_chat_metrics_scope_and_context(self):
        p={'band':'night','city':'Bengaluru','week':'8','grp':'control'}
        metrics=app.summary(p)[0]
        for i,label in enumerate(('orders','gross GMV','AOV','margin per order','repeat rate','on-time rate')):
            answer=bonus.ask(app.db,label+' in Bengaluru at night for control in week 8')
            self.assertAlmostEqual(answer['rows'][0][0],metrics[i])
            other=bonus.ask(app.db,'What about Mumbai?',answer['context'])
            self.assertAlmostEqual(other['rows'][0][0],app.summary(dict(p,city='Mumbai'))[0][i])
        self.assertEqual(bonus.ask(app.db,'orders')['rows'][0][0],173726)
    def test_official_answers_and_unsupported_questions(self):
        for n,block in enumerate((bonus.ROOT/'answers.sql').read_text().strip().split('-- ')[1:],1):
            sql=block.split('\n',1)[1]
            self.assertEqual(bonus.ask(app.db,f'Q{n}')['rows'],app.db.execute(sql).fetchall())
        for question in ['why did demand drop?','orders in Delhi','orders for week 9','orders in Mumbai and Hyderabad','select * from customers','what about Mumbai?','orders before launch']:
            with self.assertRaises(ValueError): bonus.ask(app.db,question)
        self.assertEqual(bonus.ask(app.db,'net GMV by city')['rows'],bonus.ask(app.db,'Q2')['rows'])
