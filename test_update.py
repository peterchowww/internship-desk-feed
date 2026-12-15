import unittest
from unittest.mock import patch
import update as u


class FeedTests(unittest.TestCase):
    def setUp(self):
        self.job = u.record("point72", 123, "Point72", "Investment Services Intern",
                            "Hong Kong / Singapore / Shanghai", "https://boards.greenhouse.io/point72/jobs/123")
        self.new = dict(self.job, id="point72:456", url=self.job["url"].replace("123", "456"))

    def test_regions(self):
        self.assertEqual(self.job["cities"], ["香港", "上海"])
        self.assertFalse(u.places("Singapore, Taipei"))
        self.assertFalse(u.places("Macau"))

    def test_eligibility(self):
        self.assertTrue(u.classify("2027 Actuarial Intern", "aia"))
        self.assertTrue(u.classify("Smart Contract Intern", "bybit"))
        for text in ["Internal Finance Analyst", "Insurance Sales Intern", "Quant Research Intern",
                     "Investment Marketing Intern", "Financial Analyst", "Trading Quantitative Intern"]:
            self.assertFalse(u.classify(text, "point72"), text)

    def test_outage_preserves_dates_and_ids(self):
        old = dict(self.job, checkedAt="2025-01-01")
        item = u.merge([old], [self.new], set(), "test")["jobs"][0]
        self.assertEqual(item["status"], "uncertain")
        self.assertEqual(item["checkedAt"], old["checkedAt"])
        with self.assertRaises(ValueError):
            u.merge([old], [], set(), "test")

    def test_missing_twice_and_reopening(self):
        old = dict(self.job, missingSince="2025-01-01", status="uncertain")
        result = u.merge([old], [self.new], {"point72"}, "test")["jobs"]
        self.assertEqual(result[0]["status"], "closed")
        self.assertEqual(u.merge(result, [self.job, self.job], set(), "test")["jobs"][0], self.job)

    def test_allowlisted_links(self):
        with patch.object(u, "request", return_value={"jobs": [{"absolute_url":"https://example.org/point72/jobs/1"}]}):
            self.assertEqual(list(u.greenhouse("point72")), [])

    def test_deadline(self):
        expired = dict(self.job, deadline="2025-06-20")
        self.assertEqual(u.merge([expired], [self.new], set(), "test")["jobs"][0]["status"], "closed")
