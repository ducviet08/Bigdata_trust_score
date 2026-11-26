import unittest
from scoring import DIMENSIONS, composite, evaluate


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.policy = {d: {"weight": 1 / 9, "checks": [{"code": d + ".check", "weight": 1}]} for d in DIMENSIONS}
        self.good = {d: {d + ".check": {"status": "VALID", "score": 1}} for d in DIMENSIONS}

    def test_missing_and_failed_are_distinct(self):
        self.good.pop("DQ")
        result = evaluate(self.policy, self.good)
        self.assertAlmostEqual(result["score"], 800 / 9)
        self.assertAlmostEqual(result["coverage"], 800 / 9)
        self.good["DQ"] = {"DQ.check": {"status": "VALID", "score": 0}}
        self.assertEqual(evaluate(self.policy, self.good)["coverage"], 100)

    def test_partial_and_na(self):
        rules = [{"weight": 1, "status": "VALID", "score": 1}, {"weight": 1, "status": "MISSING"}]
        self.assertEqual(composite(rules), {"status": "PARTIAL", "score": .5, "coverage": .5})
        rules[1] = {"weight": 1, "status": "NOT_APPLICABLE", "allow_not_applicable": True, "reason": "not relevant"}
        self.assertEqual(composite(rules)["score"], 1)

    def test_loss_and_severe(self):
        self.good["DQ"] = {"DQ.check": {"status": "PARTIAL", "score": .5, "coverage": .5}}
        result = evaluate(self.policy, self.good, severe=True)
        self.assertAlmostEqual(sum(d["lost_points"] for d in result["dimensions"]), 100 - result["score"])
        self.assertEqual(result["recommendation"], "NOT_RECOMMENDED")

    def test_all_missing_severe(self):
        result = evaluate(self.policy, {}, severe=True)
        self.assertEqual(result["recommendation"], "INSUFFICIENT_EVIDENCE")
        self.assertTrue(result["severe_alert"])


if __name__ == "__main__":
    unittest.main()
