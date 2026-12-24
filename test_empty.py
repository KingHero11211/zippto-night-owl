import sqlite3,unittest
from build import db,Path
class EmptyNight(unittest.TestCase):
    def test_idle_store_still_costs_2300(self):
        sim=sqlite3.connect(':memory:')
        db.backup(sim)
        sim.executescript("""drop table fact; drop table nights; drop index store_time; drop index refund_parent;
        delete from orders where store='SBEN00' and date(ts)='2026-09-28' and band='night';""")
        sql=Path('economics.sql').read_text().replace('$fixed','230000').replace('$margin','0.22').replace('$pack','700')
        sim.executescript(sql)
        n,cost=sim.execute("""select count(id),sum(fixedcost) from fact where store='SBEN00' and date(ts)='2026-09-28' and band='night'""").fetchone()
        self.assertEqual(n,0)
        self.assertAlmostEqual(cost,230000)
        sim.close()
