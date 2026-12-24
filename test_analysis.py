from build import *
from dashboard import summary
import unittest
class Checks(unittest.TestCase):
    def test_clock(self):
        for s,expected in [('2026-09-27T18:29:59Z','2026-09-27T23:59:59'),('2026-09-27T18:30:00Z','2026-09-28T00:00:00'),('2026-09-27T22:29:59Z','2026-09-28T03:59:59'),('2026-09-27T22:30:00Z','2026-09-28T04:00:00')]:
            self.assertEqual(ist(s).isoformat(),expected)
        self.assertEqual(one("select count(*) from orders where (band='night')!=(hour<4) or (week>=1)!=(ts>='2026-09-28')"),0)
    def test_flow(self):
        self.assertEqual(one('select count(*) from orders'),316981)
        self.assertEqual(one("select sum(n) from audit where issue in ('delivered','duplicate','cancelled','refund ledger','test after dedup')"),one("select n from audit where issue='raw'"))
    def test_links(self):
        self.assertEqual(one('select count(*) from orders join customers on user=customer_id join riders on rider=rider_id join stores on store=store_id join experiment_assignment using(customer_id)'),316981)
        self.assertEqual(one('select count(id) from fact'),one('select count(*) from orders where week>=1'))
        self.assertEqual(one('select count(*) from refunds join orders on parent=orders.id where amount between 1 and gmv'),one('select count(*) from refunds'))
        self.assertEqual(one('select sum(refund) from fact'),one('select sum(amount) from refunds join orders on parent=orders.id where week>=1'))
    def test_costs(self):
        self.assertEqual(one('select count(*) from nights'),56*one("select count(*) from stores where night_enabled='True'"))
        self.assertAlmostEqual(one('select sum(fixedcost) from fact'),one('select sum(fixed) from nights'),places=3)
        self.assertEqual(one("select count(*) from fact where band='day' and fixedcost!=0"),0)
        self.assertEqual(one('select count(*) from (select store,date(ts),sum(fixedcost) cost from fact where band=\'night\' group by store,date(ts) having abs(cost-230000)>0.001)'),0)
    def test_dashboard(self):
        for band in ['day','night']:
            actual=summary({'band':band})[0]
            expected=run("""select count(id),sum(gmv)/100.,avg(gmv)/100.,sum(revenue-ridercost-packaging-fixedcost)/100./count(id),
            (select 100.*avg(n>=2) from (select count(*) n from fact where band=? and id is not null group by user)),100.*avg(ontime) from fact where band=?""",band,band).fetchone()
            for x,y in zip(actual,expected): self.assertAlmostEqual(x,y,places=5)
        p={'city':'Mumbai','band':'night','grp':'control','week':'1'}
        self.assertEqual(summary(p)[0][0],sum(r[1] for r in summary(p,True)))
if __name__=='__main__': unittest.main()
