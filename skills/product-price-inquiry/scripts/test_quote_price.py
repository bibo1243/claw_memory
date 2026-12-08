import importlib.util
import inspect
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("quote_price.py")


def load_module():
    spec = importlib.util.spec_from_file_location("quote_price", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class QuotePriceTests(unittest.TestCase):
    def test_quote_engine_script_exists(self):
        self.assertTrue(SCRIPT.is_file(), "quote_price.py must exist")

    def test_normalizes_pack_shipping_and_uses_median_reference_price(self):
        quote_price = load_module()
        self.assertTrue(hasattr(quote_price, "build_quote"), "build_quote must exist")
        offers = [
            {
                "source": "官方商店", "url": "https://brand.example/item",
                "price": 100, "shipping": 10, "packQuantity": 2,
                "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00",
            },
            {
                "source": "通路甲", "url": "https://shop-a.example/item",
                "price": 70, "shipping": 0, "packQuantity": 1,
                "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00",
            },
            {
                "source": "通路乙", "url": "https://shop-b.example/item",
                "price": 60, "shipping": 0, "packQuantity": 1,
                "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00",
            },
        ]
        result = quote_price.build_quote(offers)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["verifiedSourceCount"], 3)
        self.assertEqual(result["lowUnitPriceTWD"], 55)
        self.assertEqual(result["medianUnitPriceTWD"], 60)
        self.assertEqual(result["highUnitPriceTWD"], 70)
        self.assertEqual(result["referencePriceTWD"], 60)

    def test_filters_unverified_or_noncomparable_offers_and_isolates_bad_rows(self):
        quote_price = load_module()
        offers = [
            {"source": "官方", "url": "https://brand.example/p", "price": 100,
             "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00"},
            {"source": "通路", "url": "https://shop.example/p", "price": 120,
             "currency": "TWD", "evidence": "manual", "observedAt": "2026-08-24T09:00:00+08:00"},
            {"source": "搜尋摘要", "url": "https://snippet.example/p", "price": 50,
             "currency": "TWD", "evidence": "search-snippet", "observedAt": "2026-08-24T09:00:00+08:00"},
            {"source": "二手賣場", "url": "https://used.example/p", "price": 20,
             "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00", "condition": "used"},
            {"source": "錯規格", "url": "https://wrong.example/p", "price": 30,
             "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00", "exactMatch": False},
            {"source": "外幣", "url": "https://usd.example/p", "price": 10,
             "currency": "USD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00"},
        ]
        try:
            result = quote_price.build_quote(offers)
        except Exception as error:
            self.fail(f"bad offer must be isolated, not abort the batch: {error}")
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["verifiedSourceCount"], 2)
        self.assertEqual(result["medianUnitPriceTWD"], 110)
        self.assertEqual(result["referencePriceTWD"], 110)
        self.assertEqual(len(result["offers"]), 2)
        self.assertEqual(len(result["referenceOffers"]), 1)
        self.assertEqual(len(result["excluded"]), 2)
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("exchangeRateToTWD", result["errors"][0]["error"])

    def test_cli_reads_manifest_and_returns_verified_quote(self):
        payload = {
            "product": {"name": "測試商品", "variant": "500ml"},
            "offers": [
                {"source": "官方", "url": "https://brand.example/p", "price": 100,
                 "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00"},
                {"source": "通路", "url": "https://shop.example/p", "price": 120,
                 "currency": "TWD", "evidence": "direct", "observedAt": "2026-08-24T09:00:00+08:00"},
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
            handle.flush()
            completed = subprocess.run(
                ["/opt/homebrew/bin/python3.14", str(SCRIPT), "--input", handle.name],
                check=False, capture_output=True, text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(completed.stdout.strip(), "CLI must output JSON")
        result = json.loads(completed.stdout)
        self.assertEqual(result["product"]["variant"], "500ml")
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["referencePriceTWD"], 110)

    def test_cli_honors_category_comparison_mode(self):
        observed = "2026-08-24T09:00:00+08:00"
        payload = {
            "product": {"name": "純棉毛巾"},
            "maxMatchLevel": "category",
            "offers": [
                {"source": "一般毛巾甲", "url": "https://a.example/towel", "price": 80,
                 "shipping": 0, "currency": "TWD", "evidence": "direct",
                 "observedAt": observed, "matchLevel": "category"},
                {"source": "一般毛巾乙", "url": "https://b.example/towel", "price": 120,
                 "shipping": 0, "currency": "TWD", "evidence": "direct",
                 "observedAt": observed, "matchLevel": "category"},
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
            handle.flush()
            completed = subprocess.run(
                ["/opt/homebrew/bin/python3.14", str(SCRIPT), "--input", handle.name],
                check=False, capture_output=True, text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stdout)
        result = json.loads(completed.stdout)
        self.assertTrue(result["approximate"])
        self.assertEqual(result["comparisonLevelUsed"], "category")
        self.assertEqual(result["referencePriceTWD"], 100)

    def test_missing_observation_time_is_not_a_verified_price(self):
        quote_price = load_module()
        result = quote_price.build_quote([
            {"source": "官方", "url": "https://brand.example/p", "price": 100,
             "currency": "TWD", "evidence": "direct"},
        ])
        self.assertEqual(result["status"], "insufficient")
        self.assertEqual(result["verifiedSourceCount"], 0)
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("observedAt", result["errors"][0]["error"])

    def test_large_verified_price_spread_requires_manual_review(self):
        quote_price = load_module()
        observed = "2026-08-24T09:00:00+08:00"
        result = quote_price.build_quote([
            {"source": "甲", "url": "https://a.example/p", "price": 100,
             "currency": "TWD", "evidence": "direct", "observedAt": observed},
            {"source": "乙", "url": "https://b.example/p", "price": 105,
             "currency": "TWD", "evidence": "direct", "observedAt": observed},
            {"source": "丙", "url": "https://c.example/p", "price": 400,
             "currency": "TWD", "evidence": "direct", "observedAt": observed},
        ])
        self.assertIn("needsReview", result)
        self.assertTrue(result["needsReview"])
        self.assertEqual(result["reviewReason"], "verified price spread is at least 50%")
        self.assertEqual(result["medianUnitPriceTWD"], 105)

    def test_subdomains_of_same_taiwan_retailer_count_as_one_source(self):
        quote_price = load_module()
        observed = "2026-08-24T09:00:00+08:00"
        result = quote_price.build_quote([
            {"source": "通路站一", "url": "https://store.example.com.tw/p", "price": 100,
             "shipping": 0, "currency": "TWD", "evidence": "direct", "observedAt": observed},
            {"source": "通路站二", "url": "https://shop.example.com.tw/p", "price": 110,
             "shipping": 0, "currency": "TWD", "evidence": "direct", "observedAt": observed},
        ])
        self.assertEqual(result["verifiedSourceCount"], 1)
        self.assertEqual(result["status"], "provisional")
        self.assertEqual(result["offers"][0]["sourceKey"], "example.com.tw")
        self.assertEqual(result["offers"][1]["sourceKey"], "example.com.tw")

    def test_category_comparables_are_allowed_and_labeled_approximate(self):
        quote_price = load_module()
        self.assertIn("max_match_level", inspect.signature(quote_price.build_quote).parameters)
        observed = "2026-08-24T09:00:00+08:00"
        offers = [
            {"source": "一般通路甲", "url": "https://towel-a.example/p", "price": 80,
             "shipping": 0, "currency": "TWD", "evidence": "direct",
             "observedAt": observed, "matchLevel": "category"},
            {"source": "一般通路乙", "url": "https://towel-b.example/p", "price": 120,
             "shipping": 0, "currency": "TWD", "evidence": "direct",
             "observedAt": observed, "matchLevel": "category"},
        ]
        broad = quote_price.build_quote(offers, max_match_level="category")
        self.assertEqual(broad["status"], "verified")
        self.assertTrue(broad["approximate"])
        self.assertEqual(broad["comparisonLevelUsed"], "category")
        self.assertEqual(broad["referencePriceTWD"], 100)
        self.assertFalse(broad["needsReview"])
        exact = quote_price.build_quote(offers)
        self.assertEqual(exact["status"], "insufficient")
        self.assertEqual(len(exact["excluded"]), 2)


if __name__ == "__main__":
    unittest.main()
