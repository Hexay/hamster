"""Tests for removing and reusing activities in the database storage.

These tests use a temporary database file and do not need GTK.
"""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "../src")))

from hamster.lib import datetime as dt
from hamster.lib.fact import Fact
from hamster.storage.db import Storage


class RemovedActivityTestCase(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="hamster-activities-")
        self.addCleanup(shutil.rmtree, self.tmpdir, True)
        self.storage = Storage(unsorted_localized="Unsorted",
                               database_dir=self.tmpdir)
        self.addCleanup(lambda: self.storage.con and self.storage.con.close())

        self.old_id = self.storage.add_fact(self.fact(15, "Client A"))
        self.storage.add_fact(self.fact(16, "Client B"))
        self.client_a = self.storage.get_category_id("Client A")
        self.client_b = self.storage.get_category_id("Client B")
        self.removed_id = self.activities(self.client_a)[0]["id"]
        self.storage.remove_activity(self.removed_id)

    def fact(self, day, category, description=""):
        return Fact(activity="Meeting", category=category,
                    description=description,
                    start_time=dt.datetime(2024, 1, day, 10, 0),
                    end_time=dt.datetime(2024, 1, day, 11, 0))

    def activities(self, category_id):
        return self.storage.get_category_activities(category_id)

    def categories_by_day(self):
        facts = self.storage.get_facts(dt.datetime(2024, 1, 1, 0, 0),
                                       dt.datetime(2024, 1, 31, 0, 0))
        return {fact.start_time.day: fact.category for fact in facts}

    def test_tracking_again_keeps_category(self):
        self.assertEqual(self.activities(self.client_a), [])

        self.storage.add_fact(self.fact(17, "Client A"))

        self.assertEqual(self.categories_by_day(),
                         {15: "Client A", 16: "Client B", 17: "Client A"})
        # The activity is offered again, in its category.
        self.assertEqual([activity["id"] for activity in self.activities(self.client_a)],
                         [self.removed_id])
        self.assertEqual(self.activities(-1), [])

    def test_editing_old_fact_keeps_category(self):
        self.storage.update_fact(self.old_id,
                                 self.fact(15, "Client A", "with notes"))

        self.assertEqual(self.categories_by_day(),
                         {15: "Client A", 16: "Client B"})

    def test_moving_activity_onto_removed_one(self):
        moved_id = self.activities(self.client_b)[0]["id"]

        self.storage.change_category(moved_id, self.client_a)

        self.assertEqual(self.categories_by_day(),
                         {15: "Client A", 16: "Client A"})

    def test_missing_category_becomes_unsorted(self):
        # Not possible through the storage, which moves the activities first.
        self.storage.execute("DELETE FROM categories WHERE id = ?",
                             (self.client_a,))

        self.storage.get_activity_by_name("Meeting", self.client_a)

        self.assertEqual([activity["id"] for activity in self.activities(-1)],
                         [self.removed_id])


if __name__ == "__main__":
    unittest.main()
