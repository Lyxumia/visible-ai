"""Public catalog and activity transitions. No user state is needed."""
import unittest
from app import living


class DailySequences(unittest.TestCase):
    def setUp(self):
        self.catalog = living._public_catalog()

    def after(self, phase, previous, history=None, companion=False):
        current = dict(self.catalog[previous], phase=phase)
        return living._routine_candidates(phase, current, self.catalog, history or [previous], companion)

    def test_kitchen(self):
        self.assertIn("k70_cook_idle", self.after("lunch", "k70_cut_idle"))
        self.assertIn("k70_bowl_eat_01", self.after("lunch", "k70_cook_idle"))
        self.assertIn("k70_dishes_01", self.after("breakfast", "k70_bowl_eat_02"))
        self.assertNotIn("k70_tea_sip_talk", self.after("dinner", "k70_tea_pour_talk", ["k70_tea_sip_talk"]))
        self.assertEqual(living.activity_family("k70_clean_toilet"), "badreinigung")

    def test_work_and_break(self):
        self.assertFalse(self.after("work", "k70_laptop_desk"))
        self.assertTrue(self.after("work", "k70_laptop_desk", ["k70_laptop_desk"] * 2))

    def test_exercise(self):
        self.assertEqual(self.after("sport", "fitness_squats"), ["bad_shower"])
        self.assertEqual(self.after("sport", "fitness_squats", companion=True), ["bad_care"])
        self.assertTrue(self.after("sport", "bad_shower"))

    def test_no_unavailable_or_protected_fallback(self):
        self.catalog["k70_bowl_eat_01"] = {"private": True, "clip": "test"}
        self.catalog.pop("k70_bowl_eat_02")
        self.assertFalse(self.after("lunch", "k70_cook_idle"))
