#!/usr/bin/env python3
import contextlib
import importlib.util
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock
import urllib.parse

SCRIPT = pathlib.Path(__file__).with_name("fast_intake.py")
spec = importlib.util.spec_from_file_location("fast_intake", SCRIPT)
fast_intake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fast_intake)


class FastIntakeTests(unittest.TestCase):
    def test_operation_fingerprint_distinguishes_omitted_and_explicit_empty_update_fields(self):
        omitted = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 1, "unit": "包", "images": [],
            "action": "update", "operationId": "same-event",
        })
        explicit_empty = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 1, "unit": "包", "images": [],
            "action": "update", "operationId": "same-event", "description": "",
        })
        self.assertNotEqual(
            fast_intake.operation_request_fingerprint(omitted, "衛生紙-id"),
            fast_intake.operation_request_fingerprint(explicit_empty, "衛生紙-id"),
        )

    def test_calculate_stock_rejects_malformed_existing_stock(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 1, "unit": "包", "images": [],
            "action": "update", "stockMode": "add",
        })
        for field, value in (
            ("initialStock", 10.5), ("initialStock", True),
            ("reducedStock", 1.5), ("reducedStock", False),
        ):
            with self.subTest(field=field, value=value):
                existing = {"initialStock": 10, "reducedStock": 0}
                existing[field] = value
                with self.assertRaisesRegex(ValueError, "整數"):
                    fast_intake.calculate_stock(item, existing)

    def test_marker_recovery_verifies_allocation_and_catalog_projections(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 5, "unit": "個", "images": [],
            "price": 30, "operationId": "allocation-recovery", "allocateOnline": 2,
        })
        product_id = "口罩-recovery"
        fingerprint = fast_intake.operation_request_fingerprint(item, product_id)
        good_inventory = {
            "version": 1,
            "balances": {
                "online-store": {"onHand": 2, "reserved": 0},
                "cixin-welfare": {"onHand": 0, "reserved": 0},
                "warehouse-main": {"onHand": 3, "reserved": 0},
            },
        }
        good_catalog = {"published": True, "available": 2, "price": 30, "unit": "個"}
        cases = [
            ("valid", good_inventory, good_catalog, True),
            ("missing inventory", None, good_catalog, False),
            ("mismatched allocation", {
                **good_inventory,
                "balances": {
                    **good_inventory["balances"],
                    "online-store": {"onHand": 1, "reserved": 0},
                    "warehouse-main": {"onHand": 4, "reserved": 0},
                },
            }, good_catalog, False),
            ("missing catalog", good_inventory, None, False),
            ("mismatched catalog", good_inventory, {**good_catalog, "available": 1}, False),
        ]

        for label, inventory, catalog, should_succeed in cases:
            with self.subTest(case=label):
                class RecoveryClient:
                    def operation_exists(self, product_id, operation_id):
                        return True

                    def get_operation_marker(self, product_id, operation_id):
                        return {
                            "requestFingerprint": fingerprint,
                            "resultInitialStock": 5,
                            "resultReducedStock": 0,
                            "resultStock": 5,
                        }

                    def get_product(self, requested_id):
                        return {
                            "id": requested_id, "name": "口罩", "unit": "個",
                            "price": 30, "initialStock": 5, "reducedStock": 0,
                            "stock": 5, "imagePaths": [],
                        }

                    def get_document(self, path):
                        if path == fast_intake.inventory_path(product_id):
                            return inventory
                        if path == fast_intake.catalog_path(product_id):
                            return catalog
                        raise AssertionError(f"unexpected document path: {path}")

                completed, errors = fast_intake.execute_plans(RecoveryClient(), [{
                    "item": item, "target": None, "productId": product_id,
                }])
                if should_succeed:
                    self.assertEqual(errors, [])
                    self.assertEqual(completed[0]["operation"], "already-applied")
                else:
                    self.assertEqual(completed, [])
                    self.assertEqual(len(errors), 1)

    def test_verify_product_requires_positive_size_and_image_mime(self):
        class VerifyClient:
            def __init__(self, metadata):
                self.metadata = metadata

            def get_product(self, product_id):
                return {
                    "name": "口罩", "unit": "個", "initialStock": 1,
                    "reducedStock": 0, "stock": 1, "imagePaths": ["photo.jpg"],
                }

            def object_metadata(self, path):
                return self.metadata

            def get_document(self, path):
                return None

        for metadata in (
            {"contentType": "image/jpeg"},
            {"size": "0", "contentType": "image/jpeg"},
            {"size": "12", "contentType": "application/octet-stream"},
            {"size": "12"},
        ):
            with self.subTest(metadata=metadata):
                with self.assertRaises(RuntimeError):
                    fast_intake.verify_product(VerifyClient(metadata), "口罩-id")
        verified = fast_intake.verify_product(
            VerifyClient({"size": "12", "contentType": "image/jpeg"}), "口罩-id",
        )
        self.assertEqual(verified["imagesVerified"][0]["size"], 12)

    def test_normalize_name_collapses_width_case_and_spaces(self):
        self.assertEqual(fast_intake.normalize_name("  ＡirPods　PRO  "), "airpods pro")

    def test_validate_item_fills_safe_defaults_after_checking_required_fields(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            item = fast_intake.validate_item({
                "name": "復古電風扇",
                "quantity": 3,
                "unit": "台",
                "images": [image.name],
            })
        self.assertEqual(item["action"], "create")
        self.assertEqual(item["reducedStock"], 0)
        self.assertEqual(item["stock"], 3)
        self.assertEqual(item["price"], 0)

    def test_validate_item_rejects_invalid_quantity_before_upload(self):
        with self.assertRaisesRegex(ValueError, "quantity"):
            fast_intake.validate_item({"name": "物品", "quantity": -1, "unit": "個", "images": []})

    def test_create_rejects_exact_normalized_duplicate(self):
        item = fast_intake.validate_item({"name": " ＡirPods PRO ", "quantity": 2, "unit": "box", "images": []})
        existing = [{"id": "airpods-1", "name": "AirPods Pro", "unit": "BOX"}]
        with self.assertRaisesRegex(ValueError, "already exists"):
            fast_intake.choose_target(item, existing)

    def test_create_rejects_custom_product_id_that_bypasses_deterministic_identity(self):
        with self.assertRaisesRegex(ValueError, "deterministic"):
            fast_intake.validate_item({
                "name": "衛生紙", "quantity": 2, "unit": "包", "images": [],
                "action": "create", "productId": "custom-random-id",
            })

    def test_update_rejects_product_id_whose_name_or_unit_does_not_match(self):
        existing = [{
            "id": "衛生紙-id", "name": "衛生紙", "unit": "包",
            "initialStock": 10, "reducedStock": 0, "stock": 10,
        }]
        item = fast_intake.validate_item({
            "name": "面紙", "quantity": 1, "unit": "包",
            "productId": "衛生紙-id", "action": "update", "stockMode": "add",
        })
        with self.assertRaisesRegex(ValueError, "name/unit mismatch"):
            fast_intake.choose_target(item, existing)

    def test_update_add_increases_initial_and_remaining_stock(self):
        item = fast_intake.validate_item({
            "name": "衛生紙布包", "quantity": 5, "unit": "個", "images": [],
            "action": "update", "stockMode": "add",
        })
        existing = {"initialStock": 23, "reducedStock": 3, "stock": 20}
        self.assertEqual(
            fast_intake.calculate_stock(item, existing),
            {"initialStock": 28, "reducedStock": 3, "stock": 25},
        )

    def test_build_fields_uses_live_schema_and_protected_image_paths(self):
        item = fast_intake.validate_item({
            "name": "復古電風扇", "quantity": 3, "unit": "台", "images": [],
            "description": "復古桌上型電風扇。", "tags": ["電器"],
        })
        fields = fast_intake.build_fields(
            item, "復古電風扇-abcd1234", ["shop_suite/products/x/1.jpg"],
            "2026-08-24T00:00:00Z", None,
        )
        self.assertEqual(fields["stock"], {"integerValue": "3"})
        self.assertEqual(fields["unit"], {"stringValue": "台"})
        self.assertEqual(fields["image"], {"stringValue": ""})
        self.assertEqual(fields["imagePaths"]["arrayValue"]["values"][0]["stringValue"], "shop_suite/products/x/1.jpg")

    def test_make_product_id_is_deterministic_for_name_and_unit(self):
        first = fast_intake.make_product_id("收納／紙巾 包", "包")
        second = fast_intake.make_product_id(" 收納/紙巾　包 ", "包")
        other_unit = fast_intake.make_product_id("收納／紙巾 包", "盒")
        latin_first = fast_intake.make_product_id("ＡirPods PRO", "盒")
        latin_second = fast_intake.make_product_id("airpods   pro", "盒")
        self.assertEqual(first, second)
        self.assertEqual(latin_first, latin_second)
        self.assertNotEqual(first, other_unit)
        self.assertNotIn("/", first)
        self.assertRegex(first, r"^收納-紙巾-包-[0-9a-f]{12}$")

    def test_validate_product_id_rejects_nested_or_control_paths(self):
        self.assertEqual(fast_intake.validate_product_id("商品-123"), "商品-123")
        for invalid in ["a/b", "a\\b", ".", "..", "bad\nvalue", ""]:
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    fast_intake.validate_product_id(invalid)

    def test_list_products_rejects_repeated_page_token(self):
        class RepeatedTokenClient(fast_intake.FirebaseClient):
            def __init__(self):
                self.firestore_base = "https://example.invalid/documents"
                self.calls = 0

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                self.calls += 1
                if self.calls > 2:
                    raise AssertionError("pagination did not stop")
                return {"documents": [], "nextPageToken": "same-token"}

        client = RepeatedTokenClient()
        with self.assertRaisesRegex(RuntimeError, "page token"):
            client.list_products()
        self.assertEqual(client.calls, 2)

    def test_cli_dry_run_outputs_json_plan_without_network(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            result = subprocess.run([
                "/opt/homebrew/bin/python3.14", str(SCRIPT), "--dry-run",
                "--name", "復古電風扇", "--quantity", "3", "--unit", "台",
                "--operation-id", "telegram-group-user-media-123",
                "--image", image.name,
            ], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["items"][0]["name"], "復古電風扇")
        self.assertEqual(plan["items"][0]["quantity"], 3)
        self.assertEqual(plan["items"][0]["operationId"], "telegram-group-user-media-123")
        self.assertFalse(plan["networkUsed"])

    def test_formal_write_rejects_missing_operation_id_before_network(self):
        stdout = io.StringIO()
        with mock.patch.object(
            fast_intake, "get_access_token",
            side_effect=AssertionError("network must not be reached"),
        ):
            with contextlib.redirect_stdout(stdout):
                code = fast_intake.main([
                    "--name", "不能寫入", "--quantity", "1", "--unit", "個",
                ])
        self.assertEqual(code, 2)
        output = json.loads(stdout.getvalue())
        self.assertFalse(output["networkUsed"])
        self.assertIn("operationId", output["errors"][0]["error"])

    def test_cli_dry_run_isolates_invalid_manifest_member(self):
        manifest = [
            {"name": "甲的壞資料", "quantity": -1, "unit": "個"},
            {"name": "乙的好資料", "quantity": 2, "unit": "盒"},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False)
            handle.flush()
            result = subprocess.run([
                "/opt/homebrew/bin/python3.14", str(SCRIPT), "--dry-run",
                "--manifest", handle.name,
            ], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual([item["name"] for item in output["items"]], ["乙的好資料"])
        self.assertEqual(output["errors"][0]["name"], "甲的壞資料")
        self.assertFalse(output["networkUsed"])

    def test_cli_dry_run_isolates_malformed_manifest_members(self):
        manifest = [
            "not-an-object",
            {"name": "壞圖片", "quantity": 1, "unit": "個", "images": [123]},
            {"name": "正常商品", "quantity": 2, "unit": "個", "images": []},
        ]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False)
            handle.flush()
            result = subprocess.run([
                "/opt/homebrew/bin/python3.14", str(SCRIPT), "--dry-run",
                "--manifest", handle.name,
            ], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual([item["name"] for item in output["items"]], ["正常商品"])
        self.assertEqual(len(output["errors"]), 2)
        self.assertFalse(output["networkUsed"])

    def test_unreadable_image_fingerprint_is_isolated_per_batch_item(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as handle:
            missing_image = pathlib.Path(handle.name)
            handle.write(b"image")
        try:
            first = fast_intake.validate_item({
                "name": "圖片讀取失敗", "quantity": 1, "unit": "個",
                "operationId": "test:missing-image", "images": [str(missing_image)],
            })
            second = fast_intake.validate_item({
                "name": "下一筆仍處理", "quantity": 1, "unit": "個",
                "operationId": "test:next-item", "images": [],
            })
            missing_image.unlink()
            plans = [
                {"item": first, "target": None, "productId": "first"},
                {"item": second, "target": None, "productId": "second"},
            ]
            client = mock.Mock()
            client.operation_matches.side_effect = RuntimeError("second reached")
            completed, errors = fast_intake.execute_plans(client, plans)
            self.assertEqual(completed, [])
            self.assertEqual([error["name"] for error in errors], [
                "圖片讀取失敗", "下一筆仍處理",
            ])
            self.assertIn("second reached", errors[1]["error"])
        finally:
            missing_image.unlink(missing_ok=True)

    def test_manifest_null_text_fields_are_rejected_not_stringified(self):
        base = {"name": "正常", "quantity": 1, "unit": "個"}
        for field in ("name", "unit", "description", "category", "expiryDate"):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, field if field not in {"name", "unit"} else "name and unit"):
                    fast_intake.validate_item({**base, field: None})

    def test_large_integer_stock_is_exact_and_out_of_range_is_rejected(self):
        exact = 9007199254740993
        item = fast_intake.validate_item({"name": "精度", "unit": "個", "quantity": exact})
        self.assertEqual(item["quantity"], exact)
        self.assertEqual(fast_intake.fs_number(exact), {"integerValue": str(exact)})
        with self.assertRaisesRegex(ValueError, "range"):
            fast_intake.validate_item({"name": "過大", "unit": "個", "quantity": 2**63})

    def test_cli_update_explicit_zero_price_is_preserved(self):
        args = fast_intake.parse_cli([
            "--name", "商品", "--unit", "個", "--quantity", "0",
            "--action", "update", "--price", "0",
        ])
        raw = fast_intake.load_raw_items(args)[0]
        self.assertIn("price", raw)
        self.assertEqual(raw["price"], 0)

    def test_same_operation_id_cannot_create_two_products(self):
        items = [fast_intake.validate_item({
            "name": name, "unit": "個", "quantity": 1, "operationId": "same-source-event",
        }) for name in ("甲商品", "乙商品")]
        plans, errors = fast_intake.plan_items(items, [])
        self.assertEqual(len(plans), 1)
        self.assertEqual(len(errors), 1)
        self.assertIn("operationId", errors[0]["error"])

    def test_create_replay_is_bound_to_operation_id_not_first_matching_product(self):
        first = fast_intake.validate_item({
            "name": "同商品", "unit": "個", "quantity": 1, "operationId": "new-op",
        })
        replay = fast_intake.validate_item({
            "name": "同商品", "unit": "個", "quantity": 1, "operationId": "old-op",
        })
        product_id = fast_intake.make_product_id("同商品", "個")
        existing = [{"id": product_id, "name": "同商品", "unit": "個"}]
        plans, errors = fast_intake.plan_items(
            [first, replay], existing, {(product_id, "old-op")},
        )
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["name"], "同商品")
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]["item"]["operationId"], "old-op")
        self.assertTrue(plans[0]["replayOnly"])

    def test_global_operation_marker_rejects_changed_product_identity(self):
        client = fast_intake.FirebaseClient("project", "bucket", "token")
        with mock.patch.object(client, "get_document", return_value={
            "productId": "原商品-id", "requestFingerprint": "original-fp",
        }):
            with self.assertRaisesRegex(RuntimeError, "其他商品"):
                client.operation_matches("新商品-id", "same-op", "new-fp")

    def test_existing_catalog_updates_zero_available_and_price_without_republishing(self):
        fields = {"price": fast_intake.fs_number(60)}
        current = {"published": False, "available": 5, "price": 50,
                   "_updateTime": "catalog-before"}
        allocation = {"online": 0, "onlineReserved": 0}
        write = fast_intake.prepare_catalog_write(fields, "袋", allocation, current)
        self.assertEqual(write["expectedUpdateTime"], "catalog-before")
        self.assertEqual(fast_intake.decode_fields(write["fields"])["available"], 0)
        self.assertEqual(fast_intake.decode_fields(write["fields"])["price"], 60)
        self.assertNotIn("published", write["fieldPaths"])
        price_only = fast_intake.prepare_catalog_write(fields, "袋", None, current)
        self.assertEqual(price_only["fieldPaths"], ["price", "updatedAt"])

    def test_allocation_rejects_fractional_existing_stock_and_version(self):
        item = fast_intake.validate_item({
            "name": "商品", "unit": "個", "quantity": 1,
            "action": "update", "allocateOnline": 1,
        })
        product_id = "商品-id"
        inventory = {"version": 1, "balances": {
            "online-store": {"onHand": 1, "reserved": 0},
        }}
        client = mock.Mock()
        client.get_document.return_value = inventory
        with self.assertRaisesRegex(ValueError, "stock"):
            fast_intake.prepare_allocation(item, product_id, {"stock": 1.5}, client)
        with self.assertRaisesRegex(ValueError, "stock"):
            fast_intake.prepare_allocation(item, product_id, {"stock": True}, client)
        inventory["version"] = 1.5
        with self.assertRaisesRegex(ValueError, "inventory.version"):
            fast_intake.prepare_allocation(item, product_id, {"stock": 1}, client)

    def test_create_replay_image_failure_does_not_block_other_items(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as handle:
            missing_image = pathlib.Path(handle.name)
            handle.write(b"image")
        try:
            first = fast_intake.validate_item({
                "name": "重試圖片失敗", "quantity": 1, "unit": "個",
                "operationId": "test:replay-image", "images": [str(missing_image)],
            })
            second = fast_intake.validate_item({
                "name": "下一筆重試", "quantity": 1, "unit": "個",
                "operationId": "test:replay-next", "images": [],
            })
            existing = [
                {"id": fast_intake.make_product_id(item["name"], item["unit"]),
                 "name": item["name"], "unit": item["unit"]}
                for item in (first, second)
            ]
            missing_image.unlink()
            client = mock.Mock()
            client.operation_matches.return_value = False
            recovered, blocked, errors = fast_intake.prepare_create_replays(
                client, [first, second], existing,
            )
            self.assertEqual(recovered, set())
            self.assertEqual(blocked, {0})
            self.assertEqual([error["name"] for error in errors], ["重試圖片失敗"])
            client.operation_matches.assert_called_once()
        finally:
            missing_image.unlink(missing_ok=True)

    def test_decode_firestore_fields_supports_numbers_arrays_and_strings(self):
        decoded = fast_intake.decode_fields({
            "name": {"stringValue": "電風扇"},
            "stock": {"integerValue": "3"},
            "price": {"doubleValue": 99.5},
            "imagePaths": {"arrayValue": {"values": [{"stringValue": "a.jpg"}]}},
        })
        self.assertEqual(decoded, {
            "name": "電風扇", "stock": 3, "price": 99.5, "imagePaths": ["a.jpg"],
        })

    def test_validate_item_rejects_bad_numeric_and_tag_types_before_upload(self):
        with self.assertRaisesRegex(ValueError, "price"):
            fast_intake.validate_item({"name": "物品", "quantity": 1, "unit": "個", "price": "免費"})
        with self.assertRaisesRegex(ValueError, "tags"):
            fast_intake.validate_item({"name": "物品", "quantity": 1, "unit": "個", "tags": "日用品"})

    def test_validate_items_isolates_invalid_batch_member(self):
        valid, errors = fast_intake.validate_items([
            {"name": "壞資料", "quantity": -1, "unit": "個"},
            {"name": "好資料", "quantity": 2, "unit": "盒"},
        ])
        self.assertEqual([item["name"] for item in valid], ["好資料"])
        self.assertEqual(errors[0]["name"], "壞資料")

    def test_metadata_failure_retains_deterministic_object(self):
        class FakeClient(fast_intake.FirebaseClient):
            def __init__(self):
                self.calls = []
                self.bucket = "bucket"
                self.headers = {}

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                self.calls.append((method, url))
                if method == "POST":
                    return {"generation": "9"}
                if method == "PATCH":
                    raise RuntimeError("metadata failed")
                return {}

        client = FakeClient()
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"jpeg")
            image.flush()
            with self.assertRaisesRegex(RuntimeError, "deterministic shared object retained") as captured:
                client.upload_image(image.name, "products/test.jpg", "p1")
        delete_urls = [url for method, url in client.calls if method == "DELETE"]
        self.assertEqual(delete_urls, [])
        self.assertIn("metadata failed", str(captured.exception))

    def test_delete_object_refuses_missing_generation(self):
        class NoDeleteClient(fast_intake.FirebaseClient):
            def __init__(self):
                super().__init__("project", "bucket", "token")
                self.calls = []

            def request_json(self, *args, **kwargs):
                self.calls.append((args, kwargs))
                return {}

        client = NoDeleteClient()
        with self.assertRaisesRegex(RuntimeError, "generation"):
            client.delete_object("products/unsafe", generation=None)
        self.assertEqual(client.calls, [])

    def test_upload_uses_create_only_generation_precondition(self):
        class CreateOnlyClient(fast_intake.FirebaseClient):
            def __init__(self):
                super().__init__("project", "bucket", "token")
                self.upload_url = ""

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                if method == "POST":
                    self.upload_url = url
                    return {"name": "object", "generation": "1"}
                if method == "PATCH":
                    return {"name": "object", "generation": "1"}
                raise AssertionError(f"unexpected {method}")

        client = CreateOnlyClient()
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"jpeg")
            image.flush()
            client.upload_image(image.name, "products/test", "p1")
        query = urllib.parse.parse_qs(urllib.parse.urlparse(client.upload_url).query)
        self.assertEqual(query.get("ifGenerationMatch"), ["0"])

    def test_upload_recovers_when_post_response_is_lost_but_object_exists(self):
        class LostUploadResponseClient(fast_intake.FirebaseClient):
            def __init__(self):
                self.bucket = "bucket"
                self.headers = {}
                self.deleted = []

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                if method == "POST":
                    raise RuntimeError("upload response lost")
                if method == "GET":
                    return {"size": "4", "generation": "7", "contentType": "image/jpeg"}
                if method == "PATCH":
                    return {"generation": "7"}
                raise AssertionError(f"unexpected {method}")

            def delete_object(self, object_path, generation=None):
                self.deleted.append((object_path, generation))

        client = LostUploadResponseClient()
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"jpeg")
            image.flush()
            uploaded = client.upload_image(image.name, "products/test.jpg", "p1")
        self.assertEqual(uploaded["generation"], "7")
        self.assertEqual(client.deleted, [])

    def test_upload_and_metadata_unknown_does_not_delete_without_generation(self):
        class UnknownUploadClient(fast_intake.FirebaseClient):
            def __init__(self):
                super().__init__("project", "bucket", "token")
                self.deleted = []

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                if method == "POST":
                    raise RuntimeError("upload response lost")
                if method == "GET":
                    raise RuntimeError("metadata unavailable")
                raise AssertionError(f"unexpected {method}")

            def delete_object(self, object_path, generation=None):
                self.deleted.append((object_path, generation))

        client = UnknownUploadClient()
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"jpeg")
            image.flush()
            with self.assertRaisesRegex(RuntimeError, "結果不明"):
                client.upload_image(image.name, "products/unknown", "p1")
        self.assertEqual(client.deleted, [])

    def test_same_operation_reuses_deterministic_image_object_paths(self):
        class UploadClient:
            def upload_image(self, local_path, object_path, product_id):
                return {"name": object_path, "generation": "1"}

        with tempfile.TemporaryDirectory() as directory:
            first_file = pathlib.Path(directory) / "first-name.jpg"
            second_file = pathlib.Path(directory) / "renamed-cache-file.jpg"
            first_file.write_bytes(b"same-image")
            second_file.write_bytes(b"same-image")
            first_item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [str(first_file)], "operationId": "stable-photo-message",
            })
            second_item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [str(second_file)], "operationId": "stable-photo-message",
            })
            first = fast_intake.upload_images(UploadClient(), first_item, "衛生紙-id", compress=False)
            second = fast_intake.upload_images(UploadClient(), second_item, "衛生紙-id", compress=False)
        self.assertEqual(first, second)

    def test_no_compress_path_ignores_source_extension_for_same_content(self):
        class UploadClient:
            def upload_image(self, local_path, object_path, product_id):
                return {"name": object_path, "generation": "1"}

        with tempfile.TemporaryDirectory() as directory:
            jpg = pathlib.Path(directory) / "cache.jpg"
            jpeg = pathlib.Path(directory) / "cache.jpeg"
            jpg.write_bytes(b"same-image")
            jpeg.write_bytes(b"same-image")
            first_item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [str(jpg)], "operationId": "stable-photo-message",
            })
            second_item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [str(jpeg)], "operationId": "stable-photo-message",
            })
            first = fast_intake.upload_images(UploadClient(), first_item, "衛生紙-id", compress=False)
            second = fast_intake.upload_images(UploadClient(), second_item, "衛生紙-id", compress=False)
        self.assertEqual(first, second)

    def test_different_operations_use_different_image_object_paths(self):
        class UploadClient:
            def upload_image(self, local_path, object_path, product_id):
                return {"name": object_path, "generation": "1"}

        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"same-image")
            image.flush()
            first_item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [image.name], "operationId": "event-one",
            })
            second_item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [image.name], "operationId": "event-two",
            })
            first = fast_intake.upload_images(UploadClient(), first_item, "衛生紙-id", compress=False)
            second = fast_intake.upload_images(UploadClient(), second_item, "衛生紙-id", compress=False)
        self.assertNotEqual(first, second)

    def test_cleanup_objects_continues_after_individual_delete_failure(self):
        class DeleteClient:
            def __init__(self):
                self.calls = []

            def delete_object(self, object_path, generation=None):
                self.calls.append((object_path, generation))
                if object_path == "first.jpg":
                    raise RuntimeError("delete failed")

        client = DeleteClient()
        errors = fast_intake.cleanup_objects(client, [
            {"path": "first.jpg", "generation": "11", "exclusive": True},
            {"path": "second.jpg", "generation": "22", "exclusive": True},
        ])
        self.assertEqual(client.calls, [("first.jpg", "11"), ("second.jpg", "22")])
        self.assertEqual(len(errors), 1)

    def test_cleanup_objects_preserves_shared_operation_paths(self):
        class DeleteClient:
            def __init__(self):
                self.calls = []

            def delete_object(self, object_path, generation=None):
                self.calls.append((object_path, generation))

        client = DeleteClient()
        errors = fast_intake.cleanup_objects(client, [
            {"path": "operation-path.jpg", "generation": "22", "shared": True},
        ])
        self.assertEqual(client.calls, [])
        self.assertEqual(errors, [])

    def test_update_write_uses_update_time_precondition(self):
        client = fast_intake.FirebaseClient("project", "bucket", "token")
        captured = {}

        def fake_request(url, method="GET", body=None, content_type="application/json", retries=3):
            if "/operations/" in url or "/shop_suite_intake_operations/" in url:
                raise fast_intake.RemoteError(404, "not found")
            captured["url"] = url
            captured["body"] = body
            captured["retries"] = retries
            return {}

        client.request_json = fake_request
        client.write_product(
            "p1", {"name": {"stringValue": "物品"}}, "update",
            expected_update_time="2026-08-24T01:02:03Z", operation_id="op-precondition",
            request_fingerprint="fp-precondition",
        )
        self.assertTrue(captured["url"].endswith("/documents:commit"))
        self.assertEqual(
            captured["body"]["writes"][0]["currentDocument"]["updateTime"],
            "2026-08-24T01:02:03Z",
        )
        self.assertEqual(captured["retries"], 1)

    def test_atomic_commit_recovers_lost_response_from_operation_marker(self):
        class LostResponseClient(fast_intake.FirebaseClient):
            def __init__(self):
                super().__init__("project", "bucket", "token")
                self.marker_exists = False
                self.commit_bodies = []

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                if url.endswith("/documents:commit"):
                    self.commit_bodies.append(body)
                    self.marker_exists = True
                    raise RuntimeError("commit response lost")
                if "/shop_suite_intake_operations/" in url:
                    raise fast_intake.RemoteError(404, "not found")
                if "/operations/" in url:
                    if self.marker_exists:
                        return {"name": "operation-marker", "fields": {
                            "requestFingerprint": {"stringValue": "fp-lost"},
                        }}
                    raise fast_intake.RemoteError(404, "not found")
                raise AssertionError(f"unexpected request: {method} {url}")

        client = LostResponseClient()
        result = client.write_product(
            "p1", {"stock": {"integerValue": "15"}}, "update",
            expected_update_time="old-time", operation_id="op-1",
            request_fingerprint="fp-lost",
        )
        self.assertEqual(len(client.commit_bodies), 1)
        self.assertEqual(len(client.commit_bodies[0]["writes"]), 3)
        self.assertTrue(result["committed"])
        self.assertTrue(result["recoveredFromMarker"])

    def test_uncertain_commit_does_not_delete_uploaded_images(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "action": "update", "stockMode": "add", "operationId": "op-uncertain",
        })
        target = {
            "id": "衛生紙-id", "name": "衛生紙", "unit": "包",
            "initialStock": 10, "reducedStock": 0, "stock": 10,
            "imagePaths": [], "_updateTime": "old-time",
        }

        class UncertainClient:
            def __init__(self):
                self.deleted = []

            def operation_exists(self, product_id, operation_id):
                return False

            def write_product(self, product_id, fields, action, expected_update_time=None,
                              operation_id=None, request_fingerprint=None):
                raise fast_intake.UncertainCommitError("commit outcome uncertain")

            def delete_object(self, object_path):
                self.deleted.append(object_path)

        client = UncertainClient()
        original_upload = fast_intake.upload_images
        fast_intake.upload_images = lambda *args, **kwargs: ["new-image.jpg"]
        try:
            _, errors = fast_intake.execute_plans(client, [{
                "item": item, "target": target, "productId": "衛生紙-id",
            }])
        finally:
            fast_intake.upload_images = original_upload
        self.assertEqual(len(errors), 1)
        self.assertEqual(client.deleted, [])

    def test_marker_query_unknown_after_upload_does_not_delete_image(self):
        class MarkerRaceClient(fast_intake.FirebaseClient):
            def __init__(self):
                super().__init__("project", "bucket", "token")
                self.marker_checks = 0
                self.deleted = []

            def operation_matches(self, product_id, operation_id, request_fingerprint):
                self.marker_checks += 1
                if self.marker_checks == 1:
                    return False
                raise RuntimeError("marker query unavailable")

            def upload_image(self, local_path, object_path, product_id):
                return {"name": object_path, "generation": "1"}

            def delete_object(self, object_path, generation=None):
                self.deleted.append(object_path)

        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"same-image")
            image.flush()
            item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [image.name], "operationId": "op-race",
            })
            client = MarkerRaceClient()
            _, errors = fast_intake.execute_plans(client, [{
                "item": item, "target": None, "productId": "衛生紙-id",
            }], compress=False)
        self.assertEqual(len(errors), 1)
        self.assertIn("結果不明", errors[0]["error"])
        self.assertEqual(client.deleted, [])

    def test_definite_write_failure_retains_shared_uploaded_object(self):
        class FailedWriteClient:
            def __init__(self):
                self.deleted = []

            def operation_exists(self, product_id, operation_id):
                return False

            def upload_image(self, local_path, object_path, product_id):
                return {"name": object_path, "generation": "77", "shared": True}

            def write_product(self, *args, **kwargs):
                raise RuntimeError("definite write failure")

            def delete_object(self, object_path, generation=None):
                self.deleted.append((object_path, generation))

        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            image.write(b"same-image")
            image.flush()
            item = fast_intake.validate_item({
                "name": "衛生紙", "quantity": 1, "unit": "包",
                "images": [image.name], "operationId": "op-cleanup-generation",
            })
            client = FailedWriteClient()
            _, errors = fast_intake.execute_plans(client, [{
                "item": item, "target": None, "productId": "衛生紙-id",
            }], compress=False)
        self.assertEqual(len(errors), 1)
        self.assertEqual(client.deleted, [])

    def test_existing_operation_skips_upload_and_second_stock_add(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "action": "update", "stockMode": "add", "operationId": "stable-message-id",
        })
        stale = {
            "id": "衛生紙-id", "name": "衛生紙", "unit": "包",
            "initialStock": 10, "reducedStock": 0, "stock": 10,
            "imagePaths": [], "_updateTime": "old-time",
        }

        class AlreadyAppliedClient:
            def __init__(self):
                self.write_calls = 0

            def operation_exists(self, product_id, operation_id):
                return True

            def get_operation_marker(self, product_id, operation_id):
                return {"requestFingerprint": fast_intake.operation_request_fingerprint(
                    item, product_id,
                )}

            def get_product(self, product_id):
                return {
                    **stale, "initialStock": 15, "stock": 15,
                    "_updateTime": "committed-time",
                }

            def write_product(self, *args, **kwargs):
                self.write_calls += 1
                raise AssertionError("already-applied operation must not be written")

        client = AlreadyAppliedClient()
        original_upload = fast_intake.upload_images
        fast_intake.upload_images = lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("already-applied operation must not upload")
        )
        try:
            completed, errors = fast_intake.execute_plans(client, [{
                "item": item, "target": stale, "productId": "衛生紙-id",
            }])
        finally:
            fast_intake.upload_images = original_upload
        self.assertEqual(errors, [])
        self.assertEqual(completed[0]["stock"], 15)
        self.assertEqual(completed[0]["operation"], "already-applied")
        self.assertEqual(client.write_calls, 0)

    def test_existing_operation_with_different_request_fingerprint_refuses_success(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "operationId": "stable-message-id",
        })

        class MismatchedMarkerClient:
            def __init__(self):
                self.write_calls = 0

            def operation_exists(self, product_id, operation_id):
                return True

            def get_operation_marker(self, product_id, operation_id):
                return {"requestFingerprint": "a-different-request"}

            def get_product(self, product_id):
                return {
                    "id": product_id, "name": "衛生紙", "unit": "包", "stock": 5,
                    "imagePaths": [],
                }

            def write_product(self, *args, **kwargs):
                self.write_calls += 1
                raise AssertionError("mismatched operation must not write")

        client = MismatchedMarkerClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "衛生紙-id",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("fingerprint", errors[0]["error"])
        self.assertEqual(client.write_calls, 0)

    def test_existing_operation_verifies_stock_snapshot_from_marker(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "action": "update", "stockMode": "add", "operationId": "stock-snapshot-op",
        })
        product_id = "衛生紙-snapshot"
        fingerprint = fast_intake.operation_request_fingerprint(item, product_id)

        class SnapshotMarkerClient:
            def operation_exists(self, product_id, operation_id):
                return True

            def get_operation_marker(self, product_id, operation_id):
                return {
                    "requestFingerprint": fingerprint,
                    "resultInitialStock": 15,
                    "resultReducedStock": 0,
                    "resultStock": 15,
                }

            def get_product(self, product_id):
                return {
                    "id": product_id, "name": "衛生紙", "unit": "包",
                    "initialStock": 14, "reducedStock": 0, "stock": 14,
                    "imagePaths": [],
                }

            def write_product(self, *args, **kwargs):
                raise AssertionError("already-applied operation must not write")

        completed, errors = fast_intake.execute_plans(SnapshotMarkerClient(), [{
            "item": item,
            "target": {"id": product_id, "name": "衛生紙", "unit": "包"},
            "productId": product_id,
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("initialStock", errors[0]["error"])

    def test_concurrent_stock_add_refreshes_and_retries_once(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "action": "update", "stockMode": "add", "allocateOnline": 5,
        })
        stale = {
            "id": "衛生紙-id", "name": "衛生紙", "unit": "包",
            "initialStock": 10, "reducedStock": 2, "stock": 8,
            "imagePaths": [], "_updateTime": "old-time",
        }

        class ConflictOnceClient:
            def __init__(self):
                self.write_calls = []
                self.saved = None
                self.saved_inventory = None
                self.saved_catalog = None

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                if "shop_suite_inventory" in path:
                    return self.saved_inventory
                if "shop_suite_catalog" in path:
                    return self.saved_catalog
                return None

            def write_product(self, product_id, fields, action, expected_update_time=None, operation_id=None,
                              request_fingerprint=None, inventory_write=None, catalog_write=None):
                self.write_calls.append((fields, expected_update_time))
                if len(self.write_calls) == 1:
                    raise fast_intake.RemoteError(400, "FAILED_PRECONDITION")
                self.saved = fast_intake.decode_fields(fields)
                self.saved_inventory = fast_intake.decode_fields(inventory_write["fields"])
                self.saved_catalog = fast_intake.decode_fields(catalog_write["fields"])

            def get_product(self, product_id):
                if self.saved is not None:
                    return {**self.saved, "id": product_id, "_updateTime": "after-time"}
                return {
                    **stale, "initialStock": 20, "reducedStock": 2, "stock": 18,
                    "_updateTime": "new-time",
                }

            def delete_object(self, object_path):
                raise AssertionError("no image should be deleted")

        client = ConflictOnceClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": stale, "productId": "衛生紙-id",
        }])
        self.assertEqual(errors, [])
        self.assertEqual(len(completed), 1)
        self.assertEqual(len(client.write_calls), 2)
        retried_fields, retried_precondition = client.write_calls[1]
        self.assertEqual(fast_intake.decode_value(retried_fields["initialStock"]), 25)
        self.assertEqual(fast_intake.decode_value(retried_fields["stock"]), 23)
        self.assertEqual(retried_precondition, "new-time")

    def test_concurrent_stock_change_revalidates_allocation_on_every_retry(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "action": "update", "stockMode": "replace",
            "operationId": "metadata-stock-race",
        })
        stale = {
            "id": "衛生紙-race", "name": "衛生紙", "unit": "包",
            "initialStock": 5, "reducedStock": 0, "stock": 5,
            "imagePaths": [], "_updateTime": "old-time",
        }

        class ConcurrentLedgerClient:
            def __init__(self):
                self.write_calls = 0
                self.inventory_reads = 0

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                if path == fast_intake.catalog_path("衛生紙-race"):
                    return None
                self.inventory_reads += 1
                if self.inventory_reads == 1:
                    return None
                return {
                    "version": 1,
                    "balances": {"warehouse-main": {"onHand": 10, "reserved": 0}},
                }

            def write_product(self, *args, **kwargs):
                self.write_calls += 1
                if self.write_calls == 1:
                    raise fast_intake.RemoteError(400, "FAILED_PRECONDITION")
                raise AssertionError("retry must reject the stale unallocated stock")

            def get_product(self, product_id):
                return {
                    **stale, "initialStock": 10, "stock": 10,
                    "_updateTime": "new-time",
                }

        client = ConcurrentLedgerClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": stale, "productId": "衛生紙-race",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("必須明確提供分派", errors[0]["error"])
        self.assertEqual(client.write_calls, 1)
        self.assertEqual(client.inventory_reads, 2)

    def test_concurrent_update_stops_when_refreshed_identity_changed(self):
        item = fast_intake.validate_item({
            "name": "衛生紙", "quantity": 5, "unit": "包", "images": [],
            "action": "update", "stockMode": "add", "allocateOnline": 0,
            "operationId": "identity-race",
        })
        stale = {
            "id": "衛生紙-id", "name": "衛生紙", "unit": "包",
            "initialStock": 10, "reducedStock": 0, "stock": 10,
            "imagePaths": [], "_updateTime": "old-time",
        }

        class IdentityChangedClient:
            def __init__(self):
                self.write_calls = 0

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                return None

            def write_product(self, *args, **kwargs):
                self.write_calls += 1
                if self.write_calls == 1:
                    raise fast_intake.RemoteError(400, "FAILED_PRECONDITION")
                raise AssertionError("identity changed item must not retry write")

            def get_product(self, product_id):
                return {
                    **stale, "name": "箱裝衛生紙", "unit": "箱",
                    "_updateTime": "new-time",
                }

        client = IdentityChangedClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": stale, "productId": "衛生紙-id",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("名稱或單位", errors[0]["error"])
        self.assertEqual(client.write_calls, 1)

    def test_validate_item_parses_allocation_fields(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            item = fast_intake.validate_item({
                "name": "口罩", "quantity": 100, "unit": "個",
                "images": [image.name], "allocateOnline": 30,
            })
        self.assertEqual(item["allocation"], {"online": 30, "welfare": 0})
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 100, "unit": "個", "images": [],
            "allocateWelfare": 12,
        })
        self.assertEqual(item["allocation"], {"online": 0, "welfare": 12})
        with self.assertRaisesRegex(ValueError, "allocate"):
            fast_intake.validate_item({
                "name": "口罩", "quantity": 100, "unit": "個", "images": [],
                "allocate": True,
            })
        with self.assertRaisesRegex(ValueError, "allocateOnline"):
            fast_intake.validate_item({
                "name": "口罩", "quantity": 100, "unit": "個", "images": [],
                "allocateOnline": -3,
            })

    def test_plan_allocation_splits_remaining_into_main_warehouse(self):
        plan = fast_intake.plan_allocation(100, {"online": 30, "welfare": 0}, None)
        self.assertEqual(
            plan,
            {"online": 30, "welfare": 0, "main": 70, "other": 0,
             "onlineReserved": 0, "welfareReserved": 0, "mainReserved": 0},
        )

    def test_plan_allocation_rejects_more_than_stock(self):
        with self.assertRaisesRegex(ValueError, "分派總量超過庫存"):
            fast_intake.plan_allocation(100, {"online": 80, "welfare": 30}, None)

    def test_plan_allocation_keeps_other_warehouse_and_reserved(self):
        inventory = {
            "version": 4,
            "balances": {
                "online-store": {"onHand": 10, "reserved": 4},
                "warehouse-main": {"onHand": 85, "reserved": 3},
                "clinic-B2": {"onHand": 5, "reserved": 0},
            },
        }
        plan = fast_intake.plan_allocation(100, {"online": 10, "welfare": 0}, inventory)
        self.assertEqual(plan["other"], 5)
        self.assertEqual(plan["main"], 85)
        self.assertEqual(plan["onlineReserved"], 4)
        with self.assertRaisesRegex(ValueError, "已保留 4"):
            fast_intake.plan_allocation(100, {"online": 3, "welfare": 0}, inventory)
        # main = 100 - 93 - 0 - 5 = 2 < 主倉庫保留 3。
        with self.assertRaisesRegex(ValueError, "已保留 3"):
            fast_intake.plan_allocation(100, {"online": 93, "welfare": 0}, inventory)
        # main 恰好等於保留量時允許。
        boundary = fast_intake.plan_allocation(100, {"online": 92, "welfare": 0}, inventory)
        self.assertEqual(boundary["main"], 3)

    def test_write_product_commit_includes_inventory_catalog_and_marker(self):
        class CommitCaptureClient(fast_intake.FirebaseClient):
            def __init__(self):
                self.firestore_base = "https://example.invalid/documents"
                self.project = "demo"
                self.bodies = []

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                if body is None:
                    raise fast_intake.RemoteError(404, "NOT_FOUND")
                self.bodies.append(body)
                return {"writeResults": [{}] * len(body["writes"])}

        client = CommitCaptureClient()
        inventory_write = {
            "fields": fast_intake.build_inventory_fields(1, {
                "online-store": {"onHand": 30, "reserved": 0},
                "cixin-welfare": {"onHand": 0, "reserved": 0},
                "warehouse-main": {"onHand": 70, "reserved": 0},
            }),
            "exists": False,
        }
        catalog_write = {"fields": fast_intake.build_catalog_fields(1, "個", 30, "2026-09-11T00:00:00Z")}
        result = client.write_product(
            "口罩-id", {
                "name": fast_intake.fs_string("口罩"),
                "initialStock": fast_intake.fs_number(100),
                "reducedStock": fast_intake.fs_number(0),
                "stock": fast_intake.fs_number(100),
            }, "create",
            operation_id="op-commit", request_fingerprint="fp-commit",
            inventory_write=inventory_write,
            catalog_write=catalog_write,
        )
        self.assertFalse(result["alreadyApplied"])
        self.assertEqual(len(client.bodies), 1)
        writes = client.bodies[0]["writes"]
        self.assertEqual(len(writes), 5)
        self.assertIn("/shop_suite_products/", writes[0]["update"]["name"])
        self.assertEqual(writes[0]["currentDocument"], {"exists": False})
        self.assertIn("/shop_suite_inventory/", writes[1]["update"]["name"])
        self.assertEqual(writes[1]["currentDocument"], {"exists": False})
        self.assertIn("/shop_suite_catalog/", writes[2]["update"]["name"])
        self.assertEqual(writes[2]["currentDocument"], {"exists": False})
        self.assertIn("/operations/", writes[3]["update"]["name"])
        self.assertEqual(writes[3]["currentDocument"], {"exists": False})
        marker_fields = fast_intake.decode_fields(writes[3]["update"]["fields"])
        self.assertEqual(marker_fields["resultInitialStock"], 100)
        self.assertEqual(marker_fields["resultReducedStock"], 0)
        self.assertEqual(marker_fields["resultStock"], 100)
        self.assertIn("shop_suite_intake_operations", writes[4]["update"]["name"])
        self.assertEqual(writes[4]["currentDocument"], {"exists": False})

    def test_write_product_inventory_update_uses_update_time_precondition(self):
        class CommitCaptureClient(fast_intake.FirebaseClient):
            def __init__(self):
                self.firestore_base = "https://example.invalid/documents"
                self.project = "demo"
                self.bodies = []

            def request_json(self, url, method="GET", body=None, content_type="application/json", retries=3):
                if body is None:
                    raise fast_intake.RemoteError(404, "NOT_FOUND")
                self.bodies.append(body)
                return {"writeResults": [{}] * len(body["writes"])}

        client = CommitCaptureClient()
        inventory_write = {
            "fields": fast_intake.build_inventory_fields(5, {
                "online-store": {"onHand": 1, "reserved": 0},
            }),
            "exists": True,
            "expectedUpdateTime": "inventory-time-1",
        }
        client.write_product(
            "口罩-id", {"name": fast_intake.fs_string("口罩")}, "update",
            expected_update_time="product-time-1",
            operation_id="op-update", request_fingerprint="fp-update",
            inventory_write=inventory_write,
        )
        writes = client.bodies[0]["writes"]
        self.assertEqual(writes[0]["currentDocument"], {"updateTime": "product-time-1"})
        self.assertEqual(writes[1]["currentDocument"], {"updateTime": "inventory-time-1"})
        self.assertEqual(writes[1]["updateMask"], {"fieldPaths": list(inventory_write["fields"])})

    def test_execute_plans_allocation_writes_and_verifies(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 100, "unit": "個", "images": [],
            "price": 1, "operationId": "alloc-op-1", "allocateOnline": 30,
        })

        class AllocClient:
            def __init__(self):
                self.commits = []
                self.docs = {}

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                fields = self.docs.get(path)
                if fields is None:
                    return None
                record = fast_intake.decode_fields(fields)
                record["_updateTime"] = "t1"
                return record

            def write_product(self, product_id, fields, action, expected_update_time=None,
                              operation_id=None, request_fingerprint=None, inventory_write=None, catalog_write=None):
                self.commits.append((fields, inventory_write, catalog_write))
                if inventory_write is not None:
                    self.docs[fast_intake.inventory_path(product_id)] = inventory_write["fields"]
                if catalog_write is not None:
                    self.docs[fast_intake.catalog_path(product_id)] = catalog_write["fields"]

            def get_product(self, product_id):
                record = fast_intake.decode_fields(self.commits[-1][0])
                record["id"] = product_id
                record["_updateTime"] = "t2"
                return record

        client = AllocClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "口罩-alloc1",
        }])
        self.assertEqual(errors, [])
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0]["allocation"], {
            "online": 30, "welfare": 0, "warehouse": 70, "otherWarehouse": 0,
            "reserved": {"online": 0, "welfare": 0, "warehouse": 0}, "version": 1,
        })
        fields, inventory_write, catalog_write = client.commits[0]
        self.assertIsNotNone(inventory_write)
        self.assertFalse(inventory_write["exists"])
        inventory = fast_intake.decode_fields(inventory_write["fields"])
        self.assertEqual(inventory["version"], 1)
        self.assertEqual(inventory["balances"]["online-store"]["onHand"], 30)
        self.assertEqual(inventory["balances"]["cixin-welfare"]["onHand"], 0)
        self.assertEqual(inventory["balances"]["warehouse-main"]["onHand"], 70)
        self.assertIsNotNone(catalog_write)
        catalog = fast_intake.decode_fields(catalog_write["fields"])
        self.assertTrue(catalog["published"])
        self.assertEqual(catalog["price"], 1)
        self.assertEqual(catalog["available"], 30)

    def test_execute_plans_allocation_rejected_before_any_write(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 100, "unit": "個", "images": [],
            "operationId": "alloc-op-2", "allocateOnline": 80, "allocateWelfare": 30,
        })

        class NoWriteClient:
            def __init__(self):
                self.commits = []

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                return None

            def write_product(self, *args, **kwargs):
                raise AssertionError("must not commit when allocation exceeds stock")

            def get_product(self, product_id):
                raise AssertionError("must not verify when allocation exceeds stock")

        client = NoWriteClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "口罩-alloc2",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("分派總量超過庫存", errors[0]["error"])
        self.assertEqual(client.commits, [])

    def test_execute_plans_rejects_invalid_existing_balance_before_write(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 5, "unit": "個", "images": [],
            "action": "update", "stockMode": "replace", "productId": "口罩-id",
            "operationId": "invalid-existing-balance", "allocateOnline": 3,
        })
        target = {
            "id": "口罩-id", "name": "口罩", "unit": "個",
            "initialStock": 5, "reducedStock": 0, "stock": 5,
            "imagePaths": [], "_updateTime": "product-time",
        }

        class InvalidBalanceClient:
            def __init__(self):
                self.write_calls = 0

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                if path != fast_intake.inventory_path("口罩-id"):
                    return None
                return {
                    "version": 1,
                    "balances": {
                        "online-store": {"onHand": 2, "reserved": 0},
                        "warehouse-main": {"onHand": 4, "reserved": 0},
                        "clinic-RF": {"onHand": -1, "reserved": 0},
                    },
                    "_updateTime": "inventory-time",
                }

            def write_product(self, *args, **kwargs):
                self.write_calls += 1

            def get_product(self, product_id):
                raise AssertionError("invalid balances must be rejected before commit")

        client = InvalidBalanceClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": target, "productId": "口罩-id",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("分派庫存值無效", errors[0]["error"])
        self.assertEqual(client.write_calls, 0)

    def test_update_stock_change_requires_explicit_allocation_when_inventory_exists(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 2, "unit": "個", "images": [],
            "action": "update", "stockMode": "add", "productId": "口罩-id",
            "operationId": "stock-change-needs-allocation",
        })
        target = {
            "id": "口罩-id", "name": "口罩", "unit": "個",
            "initialStock": 5, "reducedStock": 0, "stock": 5,
            "imagePaths": [], "_updateTime": "product-time",
        }

        class ExistingAllocationClient:
            def __init__(self):
                self.write_calls = 0

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                if path == fast_intake.inventory_path("口罩-id"):
                    return {
                        "version": 1,
                        "balances": {
                            "online-store": {"onHand": 3, "reserved": 0},
                            "cixin-welfare": {"onHand": 0, "reserved": 0},
                            "warehouse-main": {"onHand": 2, "reserved": 0},
                        },
                        "_updateTime": "inventory-time",
                    }
                return None

            def write_product(self, *args, **kwargs):
                self.write_calls += 1

        client = ExistingAllocationClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": target, "productId": "口罩-id",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("必須明確提供分派", errors[0]["error"])
        self.assertEqual(client.write_calls, 0)

    def test_stock_changing_update_without_inventory_also_requires_explicit_allocation(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 2, "unit": "個", "images": [],
            "action": "update", "stockMode": "add", "productId": "口罩-no-ledger",
            "operationId": "stock-change-needs-allocation-no-ledger",
        })
        target = {
            "id": "口罩-no-ledger", "name": "口罩", "unit": "個",
            "initialStock": 5, "reducedStock": 0, "stock": 5,
            "imagePaths": [], "_updateTime": "product-time",
        }

        class NoLedgerClient:
            def __init__(self):
                self.write_calls = 0

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                return None

            def write_product(self, *args, **kwargs):
                self.write_calls += 1

        client = NoLedgerClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": target, "productId": "口罩-no-ledger",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("必須明確提供分派", errors[0]["error"])
        self.assertEqual(client.write_calls, 0)

    def test_stock_balances_and_readbacks_reject_fractional_and_boolean_values(self):
        for value in (5.9, True, "5"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, "分派庫存值無效"):
                    fast_intake.normalize_balances({
                        "warehouse-main": {"onHand": value, "reserved": 0},
                    })
                with self.assertRaisesRegex(RuntimeError, "非整數"):
                    fast_intake.verify_product_stock_readback({
                        "initialStock": 5, "reducedStock": 0, "stock": value,
                    })
        with self.assertRaisesRegex(RuntimeError, "預期商品 stock 缺漏或非整數"):
            fast_intake.verify_product_stock_readback(
                {"initialStock": 5, "reducedStock": 0, "stock": 5},
                {"initialStock": 5, "reducedStock": 0, "stock": 5.9},
            )

    def test_execute_plans_checks_all_stock_fields_after_write(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 5, "unit": "個", "images": [],
            "operationId": "stock-triple-readback",
        })

        class WrongInitialStockClient:
            def __init__(self):
                self.fields = None

            def operation_exists(self, product_id, operation_id):
                return False

            def write_product(self, product_id, fields, *args, **kwargs):
                self.fields = fields

            def get_product(self, product_id):
                record = fast_intake.decode_fields(self.fields)
                record["initialStock"] = 6
                record["reducedStock"] = 1
                return {**record, "id": product_id, "_updateTime": "after"}

        client = WrongInitialStockClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "口罩-readback",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("initialStock", errors[0]["error"])

    def test_execute_plans_skips_catalog_when_online_is_zero(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 100, "unit": "個", "images": [],
            "operationId": "alloc-op-3", "allocateWelfare": 100,
        })

        class WelfareOnlyClient:
            def __init__(self):
                self.commits = []
                self.docs = {}

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                fields = self.docs.get(path)
                if fields is None:
                    return None
                record = fast_intake.decode_fields(fields)
                record["_updateTime"] = "t1"
                return record

            def write_product(self, product_id, fields, action, expected_update_time=None,
                              operation_id=None, request_fingerprint=None, inventory_write=None, catalog_write=None):
                self.commits.append((fields, inventory_write, catalog_write))
                if inventory_write is not None:
                    self.docs[fast_intake.inventory_path(product_id)] = inventory_write["fields"]

            def get_product(self, product_id):
                record = fast_intake.decode_fields(self.commits[-1][0])
                record["id"] = product_id
                record["_updateTime"] = "t2"
                return record

        client = WelfareOnlyClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "口罩-alloc3",
        }])
        self.assertEqual(errors, [])
        self.assertEqual(completed[0]["allocation"]["welfare"], 100)
        self.assertIsNone(client.commits[0][2])

    def test_cli_dry_run_includes_allocation_plan(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg") as image:
            result = subprocess.run([
                "/opt/homebrew/bin/python3.14", str(SCRIPT), "--dry-run",
                "--name", "口罩", "--quantity", "100", "--unit", "個",
                "--image", image.name,
                "--allocate-online", "30", "--allocate-welfare", "20",
            ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["networkUsed"])
        self.assertEqual(payload["items"][0]["allocation"], {"online": 30, "welfare": 20})
    def test_execute_plans_rejects_catalog_readback_with_wrong_available_quantity(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 5, "unit": "個", "images": [],
            "price": 30, "operationId": "alloc-readback-catalog", "allocateOnline": 5,
        })

        class CatalogChangedClient:
            def __init__(self):
                self.fields = None
                self.inventory_fields = None

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                if path == fast_intake.inventory_path("口罩-catalog"):
                    if self.inventory_fields is None:
                        return None
                    return fast_intake.decode_fields(self.inventory_fields)
                if path == fast_intake.catalog_path("口罩-catalog"):
                    return {"published": True, "available": 4, "price": 30, "unit": "個"}
                return None

            def write_product(self, product_id, fields, *args, **kwargs):
                self.fields = fields
                self.inventory_fields = kwargs["inventory_write"]["fields"]

            def get_product(self, product_id):
                record = fast_intake.decode_fields(self.fields)
                return {**record, "id": product_id, "_updateTime": "after"}

        client = CatalogChangedClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "口罩-catalog",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("catalog", errors[0]["error"])

    def test_execute_plans_rejects_allocation_readback_that_changes_reservations(self):
        item = fast_intake.validate_item({
            "name": "口罩", "quantity": 5, "unit": "個", "images": [],
            "operationId": "alloc-readback-reserved", "allocateOnline": 5,
        })

        class ReservationChangedClient:
            def __init__(self):
                self.fields = None
                self.written = False

            def operation_exists(self, product_id, operation_id):
                return False

            def get_document(self, path):
                if path == fast_intake.inventory_path("口罩-reserved"):
                    if not self.written:
                        return None
                    return {
                        "version": 1,
                        "balances": {
                            "online-store": {"onHand": 5, "reserved": 1},
                            "cixin-welfare": {"onHand": 0, "reserved": 0},
                            "warehouse-main": {"onHand": 0, "reserved": 0},
                        },
                    }
                if path == fast_intake.catalog_path("口罩-reserved"):
                    return {"published": True, "available": 4, "price": 0, "unit": "個"}
                return None

            def write_product(self, product_id, fields, *args, **kwargs):
                self.fields = fields
                self.written = True

            def get_product(self, product_id):
                record = fast_intake.decode_fields(self.fields)
                return {**record, "id": product_id, "_updateTime": "after"}

        client = ReservationChangedClient()
        completed, errors = fast_intake.execute_plans(client, [{
            "item": item, "target": None, "productId": "口罩-reserved",
        }])
        self.assertEqual(completed, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("reserved", errors[0]["error"])

    def test_create_replay_uses_matching_marker_before_duplicate_planning(self):
        item = fast_intake.validate_item({
            "name": "重試新增商品", "quantity": 2, "unit": "個", "images": [],
            "operationId": "create-replay-op",
        })
        product_id = fast_intake.make_product_id(item["name"], item["unit"])
        fingerprint = fast_intake.operation_request_fingerprint(item, product_id)

        class ReplayClient:
            def __init__(self):
                self.marker_checks = 0
                self.write_calls = 0

            def list_products(self):
                return [{"id": product_id, "name": item["name"], "unit": item["unit"]}]

            def operation_matches(self, requested_id, operation_id, requested_fingerprint):
                self.marker_checks += 1
                self.assertEqual(requested_id, product_id)
                self.assertEqual(operation_id, "create-replay-op")
                self.assertEqual(requested_fingerprint, fingerprint)
                return True

            def get_operation_marker(self, requested_id, operation_id):
                return {
                    "requestFingerprint": fingerprint,
                    "resultInitialStock": 2,
                    "resultReducedStock": 0,
                    "resultStock": 2,
                }

            def get_product(self, requested_id):
                return {
                    "id": requested_id, "name": item["name"], "unit": item["unit"],
                    "initialStock": 2, "reducedStock": 0, "stock": 2, "imagePaths": [],
                }

            def write_product(self, *args, **kwargs):
                self.write_calls += 1
                raise AssertionError("an already-applied create must not be written")

            def assertEqual(self, *args):
                return unittest.TestCase().assertEqual(*args)

        client = ReplayClient()
        stdout = io.StringIO()
        with mock.patch.object(fast_intake, "get_access_token", return_value="token"), \
             mock.patch.object(fast_intake, "FirebaseClient", return_value=client), \
             contextlib.redirect_stdout(stdout):
            code = fast_intake.main([
                "--name", item["name"], "--quantity", "2", "--unit", "個",
                "--operation-id", "create-replay-op",
            ])
        payload = json.loads(stdout.getvalue())
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["completed"][0]["operation"], "already-applied")
        self.assertEqual(payload["completed"][0]["productId"], product_id)
        self.assertGreaterEqual(client.marker_checks, 1)
        self.assertEqual(client.write_calls, 0)

    def test_normal_write_validates_retained_and_new_image_paths(self):
        image_file = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        image_path = pathlib.Path(image_file.name)
        image_file.close()
        self.addCleanup(image_path.unlink, missing_ok=True)
        image_path.write_bytes(b"source-image")
        item = fast_intake.validate_item({
            "name": "保留圖片商品", "quantity": 5, "unit": "個", "images": [str(image_path)],
            "action": "update", "stockMode": "replace", "operationId": "images-normal-op",
        })
        product_id = "保留圖片商品-id"
        target = {
            "id": product_id, "name": item["name"], "unit": item["unit"],
            "initialStock": 5, "reducedStock": 0, "stock": 5,
            "imagePaths": ["retained.jpg"], "_updateTime": "before",
        }

        class ImageReadbackClient:
            def __init__(self):
                self.saved = None
                self.metadata_paths = []

            def operation_exists(self, requested_id, operation_id):
                return False

            def get_document(self, path):
                return None

            def write_product(self, requested_id, fields, *args, **kwargs):
                self.saved = fast_intake.decode_fields(fields)

            def get_product(self, requested_id):
                return {**self.saved, "id": requested_id}

            def object_metadata(self, path):
                self.metadata_paths.append(path)
                return {"size": "8", "contentType": "image/jpeg"}

        client = ImageReadbackClient()
        uploaded = [{"path": "new.jpg", "generation": "1", "shared": True}]
        with mock.patch.object(fast_intake, "upload_images", return_value=uploaded):
            completed, errors = fast_intake.execute_plans(client, [{
                "item": item, "target": target, "productId": product_id,
            }])
        self.assertEqual(errors, [])
        self.assertEqual(len(completed), 1)
        self.assertCountEqual(client.metadata_paths, ["retained.jpg", "new.jpg"])

    def test_image_readback_accepts_reasonable_image_mime_subtypes(self):
        verified = fast_intake.verify_image_metadata(
            "vector.svg", {"size": "17", "contentType": "image/svg+xml; charset=utf-8"},
        )
        self.assertEqual(verified["contentType"], "image/svg+xml")

    def test_create_duplicate_and_uncertain_replay_checks_fail_closed(self):
        outcomes = {
            "no marker": None,
            "mismatched fingerprint": RuntimeError("operation marker request fingerprint 不符"),
            "uncertain marker lookup": RuntimeError("marker query unavailable"),
        }
        for label, outcome in outcomes.items():
            with self.subTest(outcome=label):
                product_id = fast_intake.make_product_id("重試新增商品", "個")

                class DuplicateClient:
                    def __init__(self):
                        self.marker_checks = 0
                        self.write_calls = 0

                    def list_products(self):
                        return [{"id": product_id, "name": "重試新增商品", "unit": "個"}]

                    def operation_matches(self, requested_id, operation_id, fingerprint):
                        self.marker_checks += 1
                        if isinstance(outcome, Exception):
                            raise outcome
                        return outcome is True

                    def write_product(self, *args, **kwargs):
                        self.write_calls += 1
                        raise AssertionError("duplicate create must not write")

                client = DuplicateClient()
                stdout = io.StringIO()
                with mock.patch.object(fast_intake, "get_access_token", return_value="token"), \
                     mock.patch.object(fast_intake, "FirebaseClient", return_value=client), \
                     mock.patch.object(fast_intake, "upload_images") as upload_spy, \
                     contextlib.redirect_stdout(stdout):
                    code = fast_intake.main([
                        "--name", "重試新增商品", "--quantity", "2", "--unit", "個",
                        "--operation-id", "create-replay-op",
                    ])
                payload = json.loads(stdout.getvalue())
                self.assertEqual(code, 2, payload)
                self.assertTrue(payload["errors"])
                self.assertEqual(client.marker_checks, 1)
                self.assertEqual(client.write_calls, 0)
                upload_spy.assert_not_called()

    def test_preflight_reads_allocation_inventory_and_reports_projection(self):
        class PreflightClient:
            def __init__(self):
                self.inventory_reads = []

            def list_products(self):
                return []

            def get_document(self, path):
                self.inventory_reads.append(path)
                return None

        client = PreflightClient()
        stdout = io.StringIO()
        with mock.patch.object(fast_intake, "get_access_token", return_value="token"), \
             mock.patch.object(fast_intake, "FirebaseClient", return_value=client), \
             contextlib.redirect_stdout(stdout):
            code = fast_intake.main([
                "--preflight", "--name", "口罩", "--quantity", "5", "--unit", "個",
                "--allocate-online", "5",
            ])
        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(client.inventory_reads, [
            fast_intake.inventory_path(fast_intake.make_product_id("口罩", "個"))
        ])
        self.assertEqual(payload["plans"][0]["allocation"], {
            "online": 5, "welfare": 0, "warehouse": 0, "otherWarehouse": 0,
            "reserved": {"online": 0, "welfare": 0, "warehouse": 0},
        })


if __name__ == "__main__":
    unittest.main()
