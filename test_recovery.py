import unittest,sqlite3
from unittest.mock import patch
import build
class Recovery(unittest.TestCase):
    def test_failed_rebuild_keeps_previous_tables(self):
        with sqlite3.connect(':memory:') as scratch:
            scratch.execute('create table existing(value)')
            scratch.execute('insert into existing values (42)')
            scratch.commit()
            with patch.object(build,'db',scratch),patch.object(build,'rows',side_effect=ValueError('fixture failure')):
                with self.assertRaisesRegex(ValueError,'fixture failure'):
                    build.build()
            self.assertEqual(scratch.execute('select value from existing').fetchone(),(42,))
