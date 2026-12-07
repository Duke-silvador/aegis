import unittest
from aegis.substitution import plan_with_substitution
from aegis.simdata import EDGES


class SubstitutionTests(unittest.TestCase):
    def test_substitutes_when_primary_unavailable(self):
        # Block DEPOT_B so primary 014567890 cannot fulfill qty 7 (DEPOT_C has only 6)
        blocked = {"DEPOT_B"}
        opts, used_niin, substituted = plan_with_substitution("014567890", 7, blocked)
        self.assertTrue(substituted)
        self.assertEqual(used_niin, "015550001")
        self.assertTrue(opts)
        for o in opts:
            self.assertTrue(o["label"].startswith("SUBSTITUTE-"))
            self.assertEqual(o["niin"], "015550001")
            self.assertEqual(o["substituted_for"], "014567890")

    def test_no_substitution_when_primary_feasible(self):
        opts, used_niin, substituted = plan_with_substitution("014567890", 5, {"PORT_X"})
        self.assertFalse(substituted)
        self.assertEqual(used_niin, "014567890")
        self.assertTrue(opts)
        for o in opts:
            self.assertNotIn("SUBSTITUTE", o["label"])

    def test_substitution_respects_hard_constraints(self):
        restricted = {(a, b) for a, b, _, _, _, _, rs in EDGES if rs}
        blocked = {"DEPOT_B", "PORT_X"}  # forces substitution, also blocks PORT_X
        opts, used_niin, substituted = plan_with_substitution("014567890", 7, blocked)
        self.assertTrue(substituted)
        for o in opts:
            self.assertNotIn("PORT_X", o["path"])
            for a, b in zip(o["path"], o["path"][1:]):
                self.assertNotIn((a, b), restricted)
