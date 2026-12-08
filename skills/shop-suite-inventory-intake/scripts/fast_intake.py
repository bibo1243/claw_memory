#!/usr/bin/env python3
"""慈馨進銷存快速建檔工具。"""

import argparse
import concurrent.futures
import datetime as dt
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


def normalize_name(value: str) -> str:
    """正規化商品名稱，供精確去重使用。"""
    value = unicodedata.normalize("NFKC", value or "").casefold()
    return re.sub(r"\s+", " ", value).strip()


def validate_product_id(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("productId must be a string")
    product_id = value.strip()
    if not product_id or product_id in {".", ".."}:
        raise ValueError("invalid productId")
    if len(product_id.encode("utf-8")) > 512:
        raise ValueError("productId is too long")
    if "/" in product_id or "\\" in product_id:
        raise ValueError("productId must be a single document segment")
    if any(ord(char) < 32 or ord(char) == 127 for char in product_id):
        raise ValueError("productId contains control characters")
    return product_id


def make_product_id(name: str, unit: str) -> str:
    """由正規化名稱與單位建立確定性 ID，封鎖跨 session 同時重複新增。"""
    base = normalize_name(name)
    base = re.sub(r"[^\w\u4e00-\u9fff]+", "-", base, flags=re.UNICODE)
    base = re.sub(r"[-_]+", "-", base).strip("-")[:48] or "item"
    identity = f"{normalize_name(name)}\0{normalize_name(unit)}"
    suffix = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:12]
    return f"{base}-{suffix}"


def validate_item(raw: dict) -> dict:
    """在任何遠端副作用前驗證並正規化一項商品草稿。"""
    item = dict(raw)
    name = item.get("name", "")
    unit = item.get("unit", "")
    if not isinstance(name, str) or not isinstance(unit, str):
        raise ValueError("name and unit must be strings")
    name = name.strip()
    unit = unit.strip()
    action = item.get("action", "create")
    stock_mode = item.get("stockMode", "replace")
    if not name:
        raise ValueError("name is required")
    if not unit:
        raise ValueError("unit is required")
    for text_field in ("description", "category", "expiryDate"):
        if text_field in item and not isinstance(item[text_field], str):
            raise ValueError(f"{text_field} must be a string")
    if action not in {"create", "update"}:
        raise ValueError("action must be create or update")
    if stock_mode not in {"replace", "add"}:
        raise ValueError("stockMode must be replace or add")
    if action == "create" and item.get("productId"):
        expected_id = make_product_id(name, unit)
        if str(item["productId"]).strip() != expected_id:
            raise ValueError("create productId must match deterministic name-and-unit identity")

    def finite_number(value, field, *, integer=False):
        if isinstance(value, bool):
            raise ValueError(f"{field} must be a non-negative number")
        try:
            number = Decimal(str(value))
        except (TypeError, ValueError, InvalidOperation) as error:
            raise ValueError(f"{field} must be a non-negative number") from error
        if not number.is_finite() or number < 0:
            raise ValueError(f"{field} must be a non-negative number")
        if integer and number != number.to_integral_value():
            raise ValueError(f"{field} must be an integer")
        if number == number.to_integral_value():
            whole = int(number)
            if whole > 2**63 - 1:
                raise ValueError(f"{field} exceeds Firestore integer range")
            return whole
        return float(number)

    quantity = finite_number(item.get("quantity"), "quantity", integer=True)
    reduced = finite_number(item.get("reducedStock", 0), "reducedStock", integer=True)
    price = finite_number(item.get("price", 0), "price")
    volume = finite_number(item.get("unitVolumeLiters", 0), "unitVolumeLiters")
    tags = item.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        raise ValueError("tags must be a list of strings")
    images_raw = item.get("images", [])
    if not isinstance(images_raw, list):
        raise ValueError("images must be a list")
    images = [str(Path(path).expanduser()) for path in images_raw]
    for path in images:
        if not Path(path).is_file():
            raise ValueError(f"image not found: {path}")
    if reduced > quantity and action != "update":
        raise ValueError("reducedStock cannot exceed quantity")
    allocate_flag = raw.get("allocate")
    if allocate_flag not in (True, False, None):
        raise ValueError("allocate must be a boolean")
    online_qty = raw.get("allocateOnline")
    welfare_qty = raw.get("allocateWelfare")
    online_alloc = finite_number(online_qty, "allocateOnline", integer=True) if online_qty is not None else None
    welfare_alloc = finite_number(welfare_qty, "allocateWelfare", integer=True) if welfare_qty is not None else None
    allocation = None
    if allocate_flag is True or online_alloc is not None or welfare_alloc is not None:
        if allocate_flag is False:
            allocation = None
        else:
            if online_alloc is None and welfare_alloc is None:
                raise ValueError("allocate requires allocateOnline or allocateWelfare")
            allocation = {"online": int(online_alloc or 0), "welfare": int(welfare_alloc or 0)}
    operation_source = item.get("operationId")
    operation_id_provided = operation_source is not None and bool(str(operation_source).strip())
    operation_id = str(operation_source).strip() if operation_id_provided else uuid.uuid4().hex
    if len(operation_id) > 256:
        raise ValueError("operationId is too long")
    if not operation_id:
        raise ValueError("operationId is required")
    item.update({
        "name": name,
        "unit": unit,
        "quantity": quantity,
        "images": images,
        "action": action,
        "stockMode": stock_mode,
        "reducedStock": reduced,
        "stock": max(0, quantity - reduced),
        "price": price,
        "description": item.get("description", "").strip(),
        "category": item.get("category", "").strip(),
        "tags": [tag.strip() for tag in tags if tag.strip()],
        "expiryDate": item.get("expiryDate", "").strip(),
        "unitVolumeLiters": volume,
        "operationId": operation_id,
        "_operationIdProvided": operation_id_provided,
        "_provided": set(raw),
    })
    if allocation is not None:
        item["allocation"] = allocation
    return item


def validate_items(raws: list[object]):
    """批次逐筆驗證；壞資料只隔離自身。"""
    valid, errors = [], []
    for raw in raws:
        try:
            valid.append(validate_item(raw))
        except Exception as error:
            name = str(raw.get("name", "")) if isinstance(raw, dict) else ""
            errors.append({"name": name, "error": str(error)})
    return valid, errors


def choose_target(item: dict, existing: list[dict]) -> dict | None:
    """依正規化名稱與單位選擇唯一目標，禁止靜默重複。"""
    product_id = str(item.get("productId", "")).strip()
    if product_id:
        matches = [record for record in existing if record.get("id") == product_id]
    else:
        key = (normalize_name(item["name"]), normalize_name(item["unit"]))
        matches = [
            record for record in existing
            if (
                normalize_name(record.get("name", "")),
                normalize_name(record.get("unit", "")),
            ) == key
        ]
    if item["action"] == "create":
        if matches:
            raise ValueError(f"product already exists: {matches[0].get('id', '')}")
        return None
    if len(matches) != 1:
        raise ValueError(f"update requires exactly one existing match; found {len(matches)}")
    target = matches[0]
    expected_identity = (
        normalize_name(target.get("name", "")),
        normalize_name(target.get("unit", "")),
    )
    requested_identity = (normalize_name(item["name"]), normalize_name(item["unit"]))
    if requested_identity != expected_identity:
        raise ValueError("update productId name/unit mismatch")
    return target


def calculate_stock(item: dict, existing: dict | None = None) -> dict:
    """計算新增、加庫存或取代庫存後的三個庫存欄位。"""
    if item["action"] == "update" and item["stockMode"] == "add":
        existing = existing or {}
        existing_initial = require_integer_quantity(
            existing.get("initialStock", 0), "existing initialStock",
        )
        reduced = require_integer_quantity(
            existing.get("reducedStock", 0), "existing reducedStock",
        )
        initial = existing_initial + item["quantity"]
    else:
        initial = item["quantity"]
        reduced = item["reducedStock"]
    return {
        "initialStock": initial,
        "reducedStock": reduced,
        "stock": max(0, initial - reduced),
    }


def fs_string(value) -> dict:
    return {"stringValue": str(value)}


ALLOCATION_LOCATION_IDS = ("online-store", "cixin-welfare", "warehouse-main")


def inventory_path(product_id: str) -> str:
    return f"artifacts/default-app-id/public/data/shop_suite_inventory/{validate_product_id(product_id)}"


def catalog_path(product_id: str) -> str:
    return f"artifacts/default-app-id/public/data/shop_suite_catalog/{validate_product_id(product_id)}"


def plan_allocation(stock: int, allocation: dict, inventory: dict | None = None) -> dict:
    """仿 shop-suite saveProductAllocation：三位分派且總量守恆。

    inventory 未初始化時，其他倉庫（other）為 0，全部庫存扣除通路後入主倉庫。
    各位置 reserved 不可被分派調低；與管理頁的保留量保護一致。
    """
    online = int(allocation["online"])
    welfare = int(allocation["welfare"])
    if online < 0 or welfare < 0:
        raise ValueError("allocation quantities must be >= 0")
    balances = (inventory or {}).get("balances", {}) or {}
    other = 0
    reserved = {}
    for location_id, balance in balances.items():
        balance = balance or {}
        if location_id not in ALLOCATION_LOCATION_IDS:
            other += max(0, int(balance.get("onHand", 0)))
        else:
            reserved[location_id] = max(0, int(balance.get("reserved", 0)))
    main = stock - online - welfare - other
    if online < reserved.get("online-store", 0):
        raise ValueError(
            f"線上商店已保留 {reserved.get('online-store', 0)} 件，分派不可低於此數量"
        )
    if welfare < reserved.get("cixin-welfare", 0):
        raise ValueError(
            f"慈馨福利社已保留 {reserved.get('cixin-welfare', 0)} 件，分派不可低於此數量"
        )
    if main < 0:
        raise ValueError(
            f"分派總量超過庫存：庫存 {stock}，線上 {online}＋福利社 {welfare}＋其他倉庫 {other}"
        )
    if main < reserved.get("warehouse-main", 0):
        raise ValueError(
            f"主倉庫已保留 {reserved.get('warehouse-main', 0)} 件，分派後主倉庫不可低於此數量"
        )
    return {
        "online": online, "welfare": welfare, "main": main, "other": other,
        "onlineReserved": reserved.get("online-store", 0),
        "welfareReserved": reserved.get("cixin-welfare", 0),
        "mainReserved": reserved.get("warehouse-main", 0),
    }


def public_allocation_plan(plan: dict) -> dict:
    return {
        "online": plan["online"],
        "welfare": plan["welfare"],
        "warehouse": plan["main"],
        "otherWarehouse": plan["other"],
        "reserved": {
            "online": plan["onlineReserved"],
            "welfare": plan["welfareReserved"],
            "warehouse": plan["mainReserved"],
        },
    }


def fs_number(value) -> dict:
    if type(value) is int:
        if not -(2**63) <= value <= 2**63 - 1:
            raise ValueError("integer exceeds Firestore range")
        return {"integerValue": str(value)}
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Firestore number must be finite")
    if number.is_integer() and -(2**63) <= number <= 2**63 - 1:
        return {"integerValue": str(int(number))}
    return {"doubleValue": number}


def fs_array(values: list) -> dict:
    if not values:
        return {"arrayValue": {}}
    return {"arrayValue": {"values": [fs_string(value) for value in values]}}


def decode_value(value: dict):
    if "stringValue" in value:
        return value["stringValue"]
    if "integerValue" in value:
        return int(value["integerValue"])
    if "doubleValue" in value:
        return float(value["doubleValue"])
    if "booleanValue" in value:
        return bool(value["booleanValue"])
    if "timestampValue" in value:
        return value["timestampValue"]
    if "nullValue" in value:
        return None
    if "arrayValue" in value:
        return [decode_value(entry) for entry in value["arrayValue"].get("values", [])]
    if "mapValue" in value:
        return decode_fields(value["mapValue"].get("fields", {}))
    return None


def decode_fields(fields: dict) -> dict:
    return {key: decode_value(value) for key, value in fields.items()}


def build_fields(item: dict, product_id: str, uploaded_paths: list[str], now: str,
                 existing: dict | None) -> dict:
    """依現行 Shop Suite schema 建立完整 Firestore typed fields。"""
    existing = existing or {}
    provided = item.get("_provided", set())

    def selected(key, default):
        if item["action"] == "update" and key not in provided:
            return existing.get(key, default)
        return item.get(key, default)

    stock = calculate_stock(item, existing)
    prior_paths = list(existing.get("imagePaths", [])) if item["action"] == "update" else []
    image_paths = prior_paths + [path for path in uploaded_paths if path not in prior_paths]
    created_at = existing.get("createdAtText", now)
    fields = {
        "id": fs_string(product_id),
        "name": fs_string(item["name"]),
        "category": fs_string(selected("category", "")),
        "tags": fs_array(list(selected("tags", []))),
        "unit": fs_string(item["unit"]),
        "expiryDate": fs_string(selected("expiryDate", "")),
        "price": fs_number(selected("price", 0)),
        "initialStock": fs_number(stock["initialStock"]),
        "reducedStock": fs_number(stock["reducedStock"]),
        "stock": fs_number(stock["stock"]),
        "unitVolumeLiters": fs_number(selected("unitVolumeLiters", 0)),
        "tagline": fs_string(existing.get("tagline", "")),
        "image": fs_string(""),
        "images": fs_array([]),
        "imagePath": fs_string(image_paths[0] if image_paths else ""),
        "imagePaths": fs_array(image_paths),
        "description": fs_string(selected("description", "")),
        "createdAtText": fs_string(created_at),
        "updatedAtText": fs_string(now),
    }
    return fields


class RemoteError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}: {body[:500]}")
        self.status = status
        self.body = body


class UncertainCommitError(RuntimeError):
    """商品 commit 可能已成功，但 operation marker 也暫時無法確認。"""


def iso_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def get_access_token(account: str | None = None) -> str:
    gcloud = shutil.which("gcloud")
    if not gcloud:
        raise RuntimeError("找不到 gcloud，無法取得 Firebase 授權")
    command = [gcloud, "auth", "print-access-token"]
    if account:
        command.append(f"--account={account}")
    env = dict(os.environ)
    preferred_python = "/opt/homebrew/bin/python3.14"
    if Path(preferred_python).exists():
        env["CLOUDSDK_PYTHON"] = preferred_python
    result = subprocess.run(command, capture_output=True, text=True, env=env, check=False)
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError(f"無法取得 gcloud access token：{result.stderr.strip()}")
    return result.stdout.strip()


class FirebaseClient:
    def __init__(self, project: str, bucket: str, token: str):
        self.project = project
        self.bucket = bucket
        self.headers = {"Authorization": f"Bearer {token}"}
        self.firestore_base = (
            f"https://firestore.googleapis.com/v1/projects/{project}/databases/(default)/documents"
        )

    def request_json(self, url: str, method="GET", body=None, content_type="application/json",
                     retries=3):
        if body is None:
            data = None
        elif isinstance(body, bytes):
            data = body
        else:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = dict(self.headers)
        if data is not None:
            headers["Content-Type"] = content_type
        for attempt in range(retries):
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    payload = response.read()
                    return json.loads(payload) if payload else {}
            except urllib.error.HTTPError as error:
                payload = error.read().decode("utf-8", "replace")
                if error.code not in {429, 500, 502, 503, 504} or attempt + 1 == retries:
                    raise RemoteError(error.code, payload) from error
            except urllib.error.URLError as error:
                if attempt + 1 == retries:
                    raise RuntimeError(f"網路請求失敗：{error}") from error
            time.sleep(0.5 * (2 ** attempt))
        raise RuntimeError("網路請求失敗")

    def product_path(self, product_id: str) -> str:
        product_id = validate_product_id(product_id)
        return f"artifacts/default-app-id/public/data/shop_suite_products/{product_id}"

    def firestore_url(self, product_id: str) -> str:
        return f"{self.firestore_base}/{urllib.parse.quote(self.product_path(product_id), safe='/')}"

    def document_name(self, path: str) -> str:
        return f"projects/{self.project}/databases/(default)/documents/{path}"

    def operation_key(self, operation_id: str) -> str:
        return hashlib.sha256(operation_id.encode("utf-8")).hexdigest()

    def operation_path(self, product_id: str, operation_id: str) -> str:
        return f"{self.product_path(product_id)}/operations/{self.operation_key(operation_id)}"

    def global_operation_path(self, operation_id: str) -> str:
        return (
            "artifacts/default-app-id/public/data/shop_suite_intake_operations/"
            + self.operation_key(operation_id)
        )

    def get_operation_marker(self, product_id: str, operation_id: str) -> dict | None:
        return self.get_document(self.operation_path(product_id, operation_id))

    def operation_exists(self, product_id: str, operation_id: str) -> bool:
        return self.get_operation_marker(product_id, operation_id) is not None

    def operation_matches(self, product_id: str, operation_id: str,
                          request_fingerprint: str) -> bool:
        global_marker = self.get_document(self.global_operation_path(operation_id))
        if global_marker is not None:
            if global_marker.get("productId") != product_id:
                raise RuntimeError("operationId 已套用於其他商品，拒絕重複建檔")
            if global_marker.get("requestFingerprint") != request_fingerprint:
                raise RuntimeError("operation marker request fingerprint 不符，拒絕重用")
            return True
        marker = self.get_operation_marker(product_id, operation_id)
        if marker is None:
            return False
        marker_fingerprint = str(marker.get("requestFingerprint", ""))
        if not marker_fingerprint:
            raise RuntimeError("已存在 operation marker 缺少 request fingerprint，拒絕重用")
        if marker_fingerprint != request_fingerprint:
            raise RuntimeError("operation marker request fingerprint 不符，拒絕重用")
        return True

    def list_products(self) -> list[dict]:
        path = "artifacts/default-app-id/public/data/shop_suite_products"
        base = f"{self.firestore_base}/{path}"
        products = []
        page_token = None
        seen_page_tokens = set()
        while True:
            query = {"pageSize": 300}
            if page_token:
                query["pageToken"] = page_token
            payload = self.request_json(base + "?" + urllib.parse.urlencode(query))
            for document in payload.get("documents", []):
                record = decode_fields(document.get("fields", {}))
                record["id"] = document.get("name", "").rsplit("/", 1)[-1]
                record["_updateTime"] = document.get("updateTime", "")
                products.append(record)
            next_page_token = payload.get("nextPageToken")
            if not next_page_token:
                return products
            if next_page_token in seen_page_tokens:
                raise RuntimeError("Firestore returned a repeated page token")
            seen_page_tokens.add(next_page_token)
            page_token = next_page_token

    def get_product(self, product_id: str) -> dict:
        payload = self.request_json(self.firestore_url(product_id))
        record = decode_fields(payload.get("fields", {}))
        record["id"] = payload.get("name", "").rsplit("/", 1)[-1]
        record["_updateTime"] = payload.get("updateTime", "")
        return record

    def get_document(self, path: str) -> dict | None:
        url = f"{self.firestore_base}/{urllib.parse.quote(path, safe='/')}"
        try:
            payload = self.request_json(url)
        except RemoteError as error:
            if error.status == 404:
                return None
            raise
        record = decode_fields(payload.get("fields", {}))
        record["_updateTime"] = payload.get("updateTime", "")
        return record

    def write_product(self, product_id: str, fields: dict, action: str,
                      expected_update_time: str | None = None,
                      operation_id: str | None = None,
                      request_fingerprint: str | None = None,
                      inventory_write: dict | None = None,
                      catalog_write: dict | None = None):
        """商品、operation marker 與分派投影（inventory/catalog）原子提交。

        inventory_write: {"fields": {...}, "exists": bool, "expectedVersion": int}
        catalog_write:   {"fields": {...}}（set 語意，等同管理頁 tx.set 投影）
        """
        if not operation_id:
            raise ValueError("write requires operationId")
        if not request_fingerprint:
            raise ValueError("write requires request fingerprint")
        try:
            already_applied = self.operation_matches(
                product_id, operation_id, request_fingerprint,
            )
        except Exception as marker_error:
            raise UncertainCommitError(
                f"operation marker 結果不明，禁止清理可能已被引用的圖片：{marker_error}"
            ) from marker_error
        if already_applied:
            return {"committed": True, "alreadyApplied": True, "recoveredFromMarker": True}

        product_write = {
            "update": {
                "name": self.document_name(self.product_path(product_id)),
                "fields": fields,
            },
        }
        if action == "create":
            product_write["currentDocument"] = {"exists": False}
        else:
            if not expected_update_time:
                raise ValueError("update requires Firestore updateTime precondition")
            product_write["updateMask"] = {"fieldPaths": list(fields)}
            product_write["currentDocument"] = {"updateTime": expected_update_time}

        extra_writes = []
        if inventory_write is not None:
            inventory_update = {
                "update": {
                    "name": self.document_name(inventory_path(product_id)),
                    "fields": inventory_write["fields"],
                },
            }
            if inventory_write.get("exists"):
                # 與管理頁相同：以 updateTime 前置條件擋並行修改（樂觀鎖）。
                inventory_update["updateMask"] = {"fieldPaths": list(inventory_write["fields"])}
                inventory_update["currentDocument"] = {
                    "updateTime": inventory_write["expectedUpdateTime"],
                }
            else:
                inventory_update["currentDocument"] = {"exists": False}
            extra_writes.append(inventory_update)
        if catalog_write is not None:
            catalog_update = {
                "update": {
                    "name": self.document_name(catalog_path(product_id)),
                    "fields": catalog_write["fields"],
                },
            }
            if catalog_write.get("fieldPaths"):
                catalog_update["updateMask"] = {"fieldPaths": catalog_write["fieldPaths"]}
            if catalog_write.get("expectedUpdateTime"):
                catalog_update["currentDocument"] = {
                    "updateTime": catalog_write["expectedUpdateTime"],
                }
            elif catalog_write.get("fieldPaths"):
                raise ValueError("既有 catalog 更新需要 updateTime 前置條件")
            else:
                catalog_update["currentDocument"] = {"exists": False}
            extra_writes.append(catalog_update)

        marker_fields = {
            "operationKey": fs_string(self.operation_key(operation_id)),
            "productId": fs_string(product_id),
            "action": fs_string(action),
            "requestFingerprint": fs_string(request_fingerprint),
            "createdAt": {"timestampValue": iso_now()},
        }
        for source_field, marker_field in (
            ("initialStock", "resultInitialStock"),
            ("reducedStock", "resultReducedStock"),
            ("stock", "resultStock"),
        ):
            if source_field in fields:
                marker_fields[marker_field] = fields[source_field]
        operation_write = {
            "update": {
                "name": self.document_name(self.operation_path(product_id, operation_id)),
                "fields": marker_fields,
            },
            "currentDocument": {"exists": False},
        }
        global_operation_write = {
            "update": {
                "name": self.document_name(self.global_operation_path(operation_id)),
                "fields": marker_fields,
            },
            "currentDocument": {"exists": False},
        }
        body = {"writes": [product_write, *extra_writes, operation_write, global_operation_write]}
        url = f"{self.firestore_base}:commit"
        try:
            self.request_json(url, method="POST", body=body, retries=1)
            return {"committed": True, "alreadyApplied": False, "recoveredFromMarker": False}
        except Exception as commit_error:
            try:
                if self.operation_matches(product_id, operation_id, request_fingerprint):
                    return {"committed": True, "alreadyApplied": False, "recoveredFromMarker": True}
            except Exception as marker_error:
                raise UncertainCommitError(
                    f"commit 結果不明，operation marker 查詢也失敗：{marker_error}"
                ) from commit_error
            raise

    def object_url(self, object_path: str) -> str:
        return (
            "https://storage.googleapis.com/storage/v1/b/"
            + urllib.parse.quote(self.bucket, safe="")
            + "/o/"
            + urllib.parse.quote(object_path, safe="")
        )

    def upload_image(self, local_path: str, object_path: str, product_id: str) -> dict:
        content_type = mimetypes.guess_type(local_path)[0] or "application/octet-stream"
        url = (
            "https://storage.googleapis.com/upload/storage/v1/b/"
            + urllib.parse.quote(self.bucket, safe="")
            + "/o?uploadType=media&ifGenerationMatch=0&name="
            + urllib.parse.quote(object_path, safe="")
        )
        data = Path(local_path).read_bytes()
        try:
            uploaded = self.request_json(
                url, method="POST", body=data, content_type=content_type, retries=1
            )
        except Exception as upload_error:
            try:
                uploaded = self.object_metadata(object_path)
                if int(uploaded.get("size", 0)) <= 0:
                    raise RuntimeError("上傳回應遺失且物件大小異常")
            except RemoteError as metadata_error:
                if metadata_error.status == 404:
                    raise upload_error
                raise RuntimeError("上傳結果不明且 metadata 查詢失敗") from upload_error
            except Exception as metadata_error:
                raise RuntimeError(
                    f"上傳結果不明且 metadata 查詢失敗：{metadata_error}"
                ) from upload_error
        try:
            self.request_json(
                self.object_url(object_path), method="PATCH",
                body={
                    "cacheControl": "private,max-age=31536000",
                    "metadata": {"productId": product_id, "originalName": Path(local_path).name},
                },
                content_type="application/json",
            )
        except Exception as metadata_error:
            # This deterministic operation-scoped path can be shared by a concurrent retry;
            # generation matching cannot protect a still-referenced object. Retain it.
            raise RuntimeError(
                f"metadata failed: {metadata_error}; deterministic shared object retained"
            ) from metadata_error
        return uploaded

    def object_metadata(self, object_path: str) -> dict:
        return self.request_json(self.object_url(object_path))

    def delete_object(self, object_path: str, generation: str | None = None):
        if not generation:
            raise RuntimeError("refusing Storage DELETE without generation precondition")
        url = self.object_url(object_path)
        url += "?" + urllib.parse.urlencode({"ifGenerationMatch": generation})
        try:
            self.request_json(url, method="DELETE")
        except RemoteError as error:
            if error.status != 404:
                raise


def cleanup_objects(client: FirebaseClient, object_refs: list) -> list[str]:
    """只刪除明確標示 exclusive 的物件；operation 路徑可被並行重試引用，預設保留。"""
    errors = []
    for ref in object_refs:
        if isinstance(ref, dict):
            if ref.get("shared", False) or not ref.get("exclusive", False):
                continue
            path = str(ref.get("path", ""))
            generation = ref.get("generation")
        else:
            continue
        try:
            client.delete_object(path, generation=generation)
        except Exception as error:
            errors.append(f"{path}: {error}")
    return errors


def compress_image(source: str, destination: str) -> str:
    """使用 macOS sips 將上傳圖壓到長邊 1600px、JPEG 76%，降低等待時間。"""
    sips = shutil.which("sips")
    if not sips:
        shutil.copy2(source, destination)
        return destination
    result = subprocess.run(
        [sips, "-Z", "1600", "-s", "format", "jpeg", "-s", "formatOptions", "76",
         source, "--out", destination],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0 or not Path(destination).is_file():
        raise RuntimeError(f"圖片壓縮失敗：{Path(source).name}：{result.stderr.strip()}")
    return destination


def upload_images(client: FirebaseClient, item: dict, product_id: str,
                  compress: bool) -> list[dict]:
    if not item["images"]:
        return []
    with tempfile.TemporaryDirectory(prefix="shop-suite-intake-") as temp_dir:
        prepared = []
        for index, source in enumerate(item["images"], 1):
            if compress:
                local = compress_image(source, str(Path(temp_dir) / f"{index}.jpg"))
            else:
                local = source
            operation_key = hashlib.sha256(item["operationId"].encode("utf-8")).hexdigest()[:12]
            source_digest = hashlib.sha256(Path(source).read_bytes()).hexdigest()[:12]
            object_path = (
                f"shop_suite/products/{product_id}/{operation_key}-"
                f"{index}-{source_digest}"
            )
            prepared.append((index, local, object_path))

        successful = []
        errors = []
        workers = min(4, len(prepared))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(client.upload_image, local, object_path, product_id): (index, object_path)
                for index, local, object_path in prepared
            }
            for future in concurrent.futures.as_completed(futures):
                index, object_path = futures[future]
                try:
                    uploaded = future.result()
                    generation = uploaded.get("generation") if isinstance(uploaded, dict) else None
                    if not generation:
                        raise RuntimeError(f"upload response missing generation: {object_path}")
                    successful.append((index, {
                        "path": object_path,
                        "generation": str(generation),
                        "shared": True,
                    }))
                except Exception as error:
                    errors.append(error)
        if errors:
            cleanup_errors = cleanup_objects(
                client, [object_ref for _, object_ref in successful]
            )
            detail = f"；清理失敗：{cleanup_errors}" if cleanup_errors else ""
            raise RuntimeError(f"圖片上傳失敗：{errors[0]}{detail}") from errors[0]
        return [object_ref for _, object_ref in sorted(successful)]


def plan_items(items: list[dict], existing_products: list[dict],
               recovered_create_ids: set[tuple[str, str]] | None = None):
    plans, errors = [], []
    recovered_create_ids = recovered_create_ids or set()
    recovered_create_used = set()
    reserved_ids = {record["id"] for record in existing_products}
    reserved_keys = {
        (
            normalize_name(record.get("name", "")),
            normalize_name(record.get("unit", "")),
        )
        for record in existing_products
    }
    used_targets = set()
    used_operations = set()
    for item in items:
        try:
            operation_id = item["operationId"]
            if operation_id in used_operations:
                raise ValueError("batch reuses operationId for more than one item")
            used_operations.add(operation_id)
            if item["action"] == "create":
                product_id = str(
                    item.get("productId") or make_product_id(item["name"], item["unit"])
                )
                key = (
                    normalize_name(item["name"]), normalize_name(item["unit"])
                )
                replay_key = (product_id, operation_id)
                if replay_key in recovered_create_ids:
                    matches = [
                        record for record in existing_products
                        if record.get("id") == product_id
                        and (
                            normalize_name(record.get("name", "")),
                            normalize_name(record.get("unit", "")),
                        ) == key
                    ]
                    if len(matches) != 1 or replay_key in recovered_create_used:
                        raise ValueError("batch contains a duplicate or ambiguous create replay")
                    target = matches[0]
                    recovered_create_used.add(replay_key)
                else:
                    target = choose_target(item, existing_products)
                    if product_id in reserved_ids or key in reserved_keys:
                        raise ValueError("batch contains a duplicate product")
                    reserved_ids.add(product_id)
                    reserved_keys.add(key)
            else:
                target = choose_target(item, existing_products)
                product_id = target["id"]
                if product_id in used_targets:
                    raise ValueError("batch updates the same product more than once")
                used_targets.add(product_id)
            plan = {"item": item, "target": target, "productId": product_id}
            if item["action"] == "create" and replay_key in recovered_create_ids:
                plan["replayOnly"] = True
            plans.append(plan)
        except Exception as error:
            errors.append({"name": item.get("name", ""), "error": str(error)})
    return plans, errors


def is_precondition_conflict(error: Exception) -> bool:
    """辨識 Firestore 樂觀鎖競態，只允許安全地重新讀取後重試一次。"""
    if not isinstance(error, RemoteError) or error.status not in {400, 409, 412}:
        return False
    body = error.body.upper()
    return "FAILED_PRECONDITION" in body or "ABORTED" in body


def build_inventory_fields(version: int, balances: dict) -> dict:
    return {
        "version": fs_number(version),
        "balances": {"mapValue": {"fields": {
            location_id: {"mapValue": {"fields": {
                "onHand": fs_number(balance["onHand"]),
                "reserved": fs_number(balance["reserved"]),
            }}}
            for location_id, balance in balances.items()
        }}},
    }


def build_catalog_fields(price, unit: str, available: int, now: str) -> dict:
    return {
        "published": {"booleanValue": True},
        "price": fs_number(price),
        "unit": fs_string(unit),
        "available": fs_number(available),
        "imageUrl": fs_string(""),
        "updatedAt": {"timestampValue": now},
    }


def prepare_catalog_write(fields: dict, unit: str, allocation_plan: dict | None,
                          current_catalog: dict | None) -> dict | None:
    """維持既有上架狀態；既有投影即使線上量降為零也要更新。"""
    price = decode_value(fields["price"])
    now = iso_now()
    if current_catalog is not None:
        update_time = current_catalog.get("_updateTime")
        if not update_time:
            raise RuntimeError("既有 catalog 缺少 updateTime，停止更新")
        updated_fields = {
            "price": fs_number(price),
            "updatedAt": {"timestampValue": now},
        }
        if allocation_plan is not None:
            updated_fields["available"] = fs_number(max(
                0, allocation_plan["online"] - allocation_plan["onlineReserved"],
            ))
        return {
            "fields": updated_fields,
            "fieldPaths": list(updated_fields),
            "expectedUpdateTime": update_time,
        }
    if allocation_plan is not None and allocation_plan["online"] > 0:
        return {"fields": build_catalog_fields(
            price, unit,
            max(0, allocation_plan["online"] - allocation_plan["onlineReserved"]), now,
        )}
    return None


def require_integer_quantity(value, label: str) -> int:
    """庫存欄位必須是非負整數；拒絕 bool、浮點及會被 int() 截斷的值。"""
    if type(value) is not int:
        raise ValueError(f"{label} 必須是整數")
    if value < 0:
        raise ValueError(f"{label} 不可為負數")
    return value


def normalize_balances(balances: dict) -> dict:
    normalized = {}
    for location_id, balance in (balances or {}).items():
        balance = balance or {}
        try:
            on_hand = require_integer_quantity(balance.get("onHand", 0), f"{location_id}.onHand")
            reserved = require_integer_quantity(balance.get("reserved", 0), f"{location_id}.reserved")
        except ValueError as error:
            raise RuntimeError(f"分派庫存值無效：{location_id}: {error}") from error
        if reserved > on_hand:
            raise RuntimeError(f"分派庫存值無效：{location_id} reserved 超過 onHand")
        normalized[location_id] = {"onHand": on_hand, "reserved": reserved}
    return normalized


def verify_product_stock_readback(product: dict, expected: dict | None = None) -> dict:
    """核對總量三欄互相一致；有預期快照時也逐欄精確比對。"""
    values = {}
    for field in ("initialStock", "reducedStock", "stock"):
        try:
            values[field] = require_integer_quantity(product[field], f"商品 {field}")
        except (KeyError, TypeError, ValueError) as error:
            raise RuntimeError(f"商品 {field} 回讀缺漏或非整數") from error
    expected_remaining = max(0, values["initialStock"] - values["reducedStock"])
    if values["stock"] != expected_remaining:
        raise RuntimeError("商品庫存三欄彼此不一致")
    if expected is not None:
        for field in ("initialStock", "reducedStock", "stock"):
            try:
                expected_value = require_integer_quantity(expected[field], f"預期 {field}")
            except (KeyError, TypeError, ValueError) as error:
                raise RuntimeError(f"預期商品 {field} 缺漏或非整數") from error
            if values[field] != expected_value:
                raise RuntimeError(f"商品 {field} 回讀不符")
    return values


def verify_allocation_inventory(product_stock: int, inventory_verified: dict,
                                inventory_write: dict) -> dict:
    """逐欄核對 inventory 位置、保留量與總量守恆。"""
    expected = decode_fields(inventory_write["fields"])
    if int(inventory_verified.get("version", 0)) != int(expected["version"]):
        raise RuntimeError("分派庫存版本回讀不符")
    actual_balances = normalize_balances(inventory_verified.get("balances", {}))
    expected_balances = normalize_balances(expected.get("balances", {}))
    if actual_balances != expected_balances:
        raise RuntimeError("分派回讀 balances 或 reserved 不符")
    total_on_hand = sum(balance["onHand"] for balance in actual_balances.values())
    if total_on_hand != int(product_stock):
        raise RuntimeError("分派回讀總量與商品庫存不符")
    other_on_hand = sum(
        balance["onHand"] for location_id, balance in actual_balances.items()
        if location_id not in ALLOCATION_LOCATION_IDS
    )
    return {
        "online": actual_balances.get("online-store", {}).get("onHand", 0),
        "welfare": actual_balances.get("cixin-welfare", {}).get("onHand", 0),
        "warehouse": actual_balances.get("warehouse-main", {}).get("onHand", 0) + other_on_hand,
        "otherWarehouse": other_on_hand,
        "reserved": {
            "online": actual_balances.get("online-store", {}).get("reserved", 0),
            "welfare": actual_balances.get("cixin-welfare", {}).get("reserved", 0),
            "warehouse": actual_balances.get("warehouse-main", {}).get("reserved", 0),
        },
        "version": int(expected["version"]),
    }


def verify_catalog_readback(catalog_verified: dict | None, catalog_write: dict):
    """核對線上商店投影，避免只看 published 而漏掉可售量或售價。"""
    if not catalog_verified:
        raise RuntimeError("線上商店 catalog 回讀不到")
    expected = decode_fields(catalog_write["fields"])
    for field in ("published", "available", "price", "unit"):
        if field not in expected:
            continue
        if catalog_verified.get(field) != expected.get(field):
            raise RuntimeError(f"線上商店 catalog 回讀不符：{field}")


def verify_recovered_allocation_inventory(product_stock: int, allocation: dict,
                                          inventory_verified: dict | None) -> dict:
    """以來源分派意圖核對 marker 恢復時已儲存的 inventory 投影。"""
    if not inventory_verified:
        raise RuntimeError("operation marker 存在但分派庫存文件缺漏")
    try:
        version = require_integer_quantity(inventory_verified["version"], "inventory.version")
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError("operation marker 分派庫存版本缺漏或非整數") from error
    balances = normalize_balances(inventory_verified.get("balances", {}) or {})
    expected_plan = plan_allocation(product_stock, allocation, {"balances": balances})
    actual_plan = {
        "online": balances.get("online-store", {}).get("onHand", 0),
        "welfare": balances.get("cixin-welfare", {}).get("onHand", 0),
        "main": balances.get("warehouse-main", {}).get("onHand", 0),
        "other": sum(
            balance["onHand"] for location_id, balance in balances.items()
            if location_id not in ALLOCATION_LOCATION_IDS
        ),
        "onlineReserved": balances.get("online-store", {}).get("reserved", 0),
        "welfareReserved": balances.get("cixin-welfare", {}).get("reserved", 0),
        "mainReserved": balances.get("warehouse-main", {}).get("reserved", 0),
    }
    if actual_plan != expected_plan:
        raise RuntimeError("operation marker 分派庫存投影回讀不符")
    if sum(balance["onHand"] for balance in balances.values()) != product_stock:
        raise RuntimeError("operation marker 分派總量與商品庫存不符")
    return {
        "online": actual_plan["online"], "welfare": actual_plan["welfare"],
        "warehouse": actual_plan["main"] + actual_plan["other"],
        "otherWarehouse": actual_plan["other"],
        "reserved": {
            "online": actual_plan["onlineReserved"],
            "welfare": actual_plan["welfareReserved"],
            "warehouse": actual_plan["mainReserved"],
        },
        "version": version,
    }


def prepare_allocation(item: dict, product_id: str, target: dict | None,
                       client: "FirebaseClient"):
    """讀取現況並建立分派寫入計畫；回傳 (inventory_write, catalog_write, plan, next_version)。"""
    inventory = client.get_document(inventory_path(product_id))
    expected_stock = calculate_stock(item, target)["stock"]
    if inventory:
        balances = normalize_balances(inventory.get("balances", {}) or {})
        current_total = sum(balance["onHand"] for balance in balances.values())
        if target is not None and current_total != require_integer_quantity(target.get("stock"), "商品 stock"):
            raise RuntimeError(
                f"既有分派總量 {current_total} 與商品庫存 {target.get('stock')} 不一致，停止寫入"
            )
        inventory = {**inventory, "balances": balances}
    if not item.get("allocation"):
        if target is not None and expected_stock != require_integer_quantity(target.get("stock"), "商品 stock"):
            raise RuntimeError(
                "更新商品總庫存時必須明確提供分派，避免並行操作造成位置庫存與商品總量脫節"
            )
        return None, None, None
    plan = plan_allocation(expected_stock, item["allocation"], inventory or None)
    if inventory:
        next_version = require_integer_quantity(inventory.get("version"), "inventory.version") + 1
        balances = dict(inventory.get("balances", {}) or {})
    else:
        next_version = 1
        balances = {}
    balances["online-store"] = {
        "onHand": plan["online"],
        "reserved": (balances.get("online-store") or {}).get("reserved", 0),
    }
    balances["cixin-welfare"] = {
        "onHand": plan["welfare"],
        "reserved": (balances.get("cixin-welfare") or {}).get("reserved", 0),
    }
    balances["warehouse-main"] = {
        "onHand": plan["main"],
        "reserved": (balances.get("warehouse-main") or {}).get("reserved", 0),
    }
    inventory_write = {
        "fields": build_inventory_fields(next_version, balances),
        "exists": bool(inventory),
        "expectedUpdateTime": inventory.get("_updateTime") if inventory else None,
    }
    return inventory_write, plan, next_version


def operation_request_fingerprint(item: dict, product_id: str) -> str:
    """將來源事件的完整寫入意圖雜湊，避免同一 operationId 被錯用。"""
    payload = {
        key: value for key, value in item.items()
        if not key.startswith("_") and key not in {"operationId", "images"}
    }
    if item.get("action") == "update":
        provided = item.get("_provided", set())
        intent_fields = sorted(
            field for field in provided
            if isinstance(field, str) and field in {
                "category", "tags", "expiryDate", "price",
                "unitVolumeLiters", "description",
            }
        )
        # Keep the legacy fingerprint for updates that omit all presence-sensitive fields.
        if intent_fields:
            payload["providedUpdateFields"] = intent_fields
    payload["productId"] = product_id
    payload["imageDigests"] = [
        hashlib.sha256(Path(path).read_bytes()).hexdigest()
        for path in item.get("images", [])
    ]
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def operation_marker_matches(client, product_id: str, operation_id: str,
                             request_fingerprint: str) -> bool:
    """讀取 marker 並核對來源事件內容；legacy marker 一律拒絕重用。"""
    matcher = getattr(client, "operation_matches", None)
    if callable(matcher):
        return matcher(product_id, operation_id, request_fingerprint)
    if not client.operation_exists(product_id, operation_id):
        return False
    marker_getter = getattr(client, "get_operation_marker", None)
    if not callable(marker_getter):
        raise RuntimeError("已存在 operation marker 無法核對 request fingerprint，拒絕重用")
    marker = marker_getter(product_id, operation_id) or {}
    marker_fingerprint = str(marker.get("requestFingerprint", ""))
    if not marker_fingerprint:
        raise RuntimeError("已存在 operation marker 缺少 request fingerprint，拒絕重用")
    if marker_fingerprint != request_fingerprint:
        raise RuntimeError("operation marker request fingerprint 不符，拒絕重用")
    return True


def prepare_create_replays(client, items: list[dict], existing_products: list[dict]):
    """Authorize only deterministic product replays with matching operation markers."""
    recovered_product_ids = set()
    blocked_indices = set()
    errors = []
    for index, item in enumerate(items):
        if item.get("action") != "create":
            continue
        product_id = str(item.get("productId") or make_product_id(item["name"], item["unit"]))
        identity = (normalize_name(item["name"]), normalize_name(item["unit"]))
        identity_matches = [
            record for record in existing_products
            if (
                normalize_name(record.get("name", "")),
                normalize_name(record.get("unit", "")),
            ) == identity
        ]
        if len(identity_matches) != 1 or identity_matches[0].get("id") != product_id:
            continue
        try:
            fingerprint = operation_request_fingerprint(item, product_id)
            if operation_marker_matches(
                client, product_id, item["operationId"], fingerprint,
            ):
                recovered_product_ids.add((product_id, item["operationId"]))
        except Exception as error:
            blocked_indices.add(index)
            errors.append({
                "name": item["name"], "productId": product_id,
                "error": f"create replay marker check failed: {error}",
            })
    return recovered_product_ids, blocked_indices, errors


def execute_plans(client: FirebaseClient, plans: list[dict], compress=True):
    completed, errors = [], []
    for plan in plans:
        item, target, product_id = plan["item"], plan["target"], plan["productId"]
        uploaded_objects = []
        uploaded_paths = []
        try:
            request_fingerprint = operation_request_fingerprint(item, product_id)
            marker_matches = operation_marker_matches(
                client, product_id, item["operationId"], request_fingerprint,
            )
            if marker_matches:
                verified = client.get_product(product_id)
                if verified.get("name") != item["name"] or verified.get("unit") != item["unit"]:
                    raise RuntimeError("已套用 operation 的商品名稱或單位不符")
                marker_getter = getattr(client, "get_operation_marker", None)
                marker = marker_getter(product_id, item["operationId"]) if callable(marker_getter) else None
                marker_stock_fields = {
                    "initialStock": "resultInitialStock",
                    "reducedStock": "resultReducedStock",
                    "stock": "resultStock",
                }
                present_snapshot_fields = [
                    field for field in marker_stock_fields.values()
                    if marker and field in marker
                ]
                if present_snapshot_fields and len(present_snapshot_fields) != len(marker_stock_fields):
                    raise RuntimeError("operation marker 商品庫存快照欄位不完整")
                expected_snapshot = (
                    {field: marker[marker_field] for field, marker_field in marker_stock_fields.items()}
                    if len(present_snapshot_fields) == len(marker_stock_fields) else None
                )
                verified_stock = verify_product_stock_readback(verified, expected_snapshot)
                image_checks = []
                for path in verified.get("imagePaths", []):
                    metadata = client.object_metadata(path)
                    image_checks.append(verify_image_metadata(path, metadata))
                allocation_result = None
                if item.get("allocation"):
                    inventory_verified = client.get_document(inventory_path(product_id))
                    allocation_result = verify_recovered_allocation_inventory(
                        verified_stock["stock"], item["allocation"], inventory_verified,
                    )
                if item.get("allocation") or "price" in item.get("_provided", set()):
                    catalog_verified = client.get_document(catalog_path(product_id))
                    if catalog_verified is not None:
                        expected_catalog = {"fields": {"price": fs_number(verified["price"])}}
                        if allocation_result is not None:
                            expected_catalog["fields"]["available"] = fs_number(
                                allocation_result["online"] - allocation_result["reserved"]["online"]
                            )
                        verify_catalog_readback(catalog_verified, expected_catalog)
                    elif allocation_result is not None and allocation_result["online"] > 0:
                        raise RuntimeError("operation marker 存在但線上 catalog 缺漏")
                completed.append({
                    "operation": "already-applied", "productId": product_id,
                    "operationId": item["operationId"],
                    "name": verified["name"], "unit": verified["unit"],
                    "initialStock": verified.get("initialStock"),
                    "reducedStock": verified.get("reducedStock"),
                    "stock": verified.get("stock"), "allocation": allocation_result,
                    "imagesVerified": image_checks,
                })
                continue
            if plan.get("replayOnly"):
                raise RuntimeError("create replay marker no longer matches; refusing a new write")
        except Exception as error:
            errors.append({
                "name": item["name"], "productId": product_id,
                "operationId": item["operationId"],
                "error": f"operation 前置回讀失敗：{error}",
            })
            continue
        try:
            inventory_write = None
            allocation_plan = None
            next_version = None
            if item.get("allocation") or item["action"] == "update":
                inventory_write, allocation_plan, next_version = prepare_allocation(
                    item, product_id, target, client,
                )
            uploaded_objects = upload_images(client, item, product_id, compress)
            uploaded_paths = [
                str(ref.get("path", "")) if isinstance(ref, dict) else str(ref)
                for ref in uploaded_objects
            ]
            fields = build_fields(item, product_id, uploaded_paths, iso_now(), target)
            current_catalog = client.get_document(catalog_path(product_id)) if target is not None else None
            catalog_write = prepare_catalog_write(fields, item["unit"], allocation_plan, current_catalog)
            expected_update_time = target.get("_updateTime") if target else None
            try:
                client.write_product(
                    product_id, fields, item["action"],
                    expected_update_time=expected_update_time,
                    operation_id=item["operationId"],
                    request_fingerprint=request_fingerprint,
                    inventory_write=inventory_write,
                    catalog_write=catalog_write,
                )
            except Exception as write_error:
                if item["action"] != "update" or not is_precondition_conflict(write_error):
                    raise
                target = client.get_product(product_id)
                if (
                    normalize_name(target.get("name", "")) != normalize_name(item["name"])
                    or normalize_name(target.get("unit", "")) != normalize_name(item["unit"])
                ):
                    raise RuntimeError("競態回讀的商品名稱或單位不符，停止更新")
                fields = build_fields(item, product_id, uploaded_paths, iso_now(), target)
                inventory_write, allocation_plan, next_version = prepare_allocation(
                    item, product_id, target, client,
                )
                current_catalog = client.get_document(catalog_path(product_id))
                catalog_write = prepare_catalog_write(fields, item["unit"], allocation_plan, current_catalog)
                client.write_product(
                    product_id, fields, item["action"],
                    expected_update_time=target.get("_updateTime"),
                    operation_id=item["operationId"],
                    request_fingerprint=request_fingerprint,
                    inventory_write=inventory_write,
                    catalog_write=catalog_write,
                )
        except Exception as error:
            cleanup_errors = []
            if not isinstance(error, UncertainCommitError):
                cleanup_errors = cleanup_objects(client, uploaded_objects)
            detail = f"；清理失敗：{cleanup_errors}" if cleanup_errors else ""
            errors.append({
                "name": item["name"], "productId": product_id,
                "operationId": item["operationId"], "error": f"{error}{detail}",
            })
            continue

        try:
            verified = client.get_product(product_id)
            if verified.get("name") != item["name"] or verified.get("unit") != item["unit"]:
                raise RuntimeError("Firestore 回讀的商品名稱或單位不符")
            expected_stock_fields = {
                field: decode_value(fields[field])
                for field in ("initialStock", "reducedStock", "stock")
            }
            verified_stock = verify_product_stock_readback(verified, expected_stock_fields)
            expected_stock = verified_stock["stock"]
            image_checks = []
            for path in verified.get("imagePaths", []):
                metadata = client.object_metadata(path)
                image_checks.append(verify_image_metadata(path, metadata))
            allocation_result = None
            if allocation_plan is not None:
                inventory_verified = client.get_document(inventory_path(product_id))
                if not inventory_verified:
                    raise RuntimeError("Firestore 回讀不到分派庫存文件")
                allocation_result = verify_allocation_inventory(
                    expected_stock, inventory_verified, inventory_write,
                )
            if catalog_write is not None:
                catalog_verified = client.get_document(catalog_path(product_id))
                verify_catalog_readback(catalog_verified, catalog_write)
            completed.append({
                "operation": "created" if item["action"] == "create" else "updated",
                "productId": product_id, "operationId": item["operationId"],
                "name": verified["name"], "unit": verified["unit"],
                "initialStock": verified.get("initialStock"),
                "reducedStock": verified.get("reducedStock"), "stock": verified.get("stock"),
                "allocation": allocation_result,
                "imagesVerified": image_checks,
            })
        except Exception as error:
            errors.append({
                "name": item["name"], "productId": product_id,
                "operationId": item["operationId"],
                "error": f"寫入可能已完成，但回讀驗證失敗：{error}",
            })
    return completed, errors


def parse_cli(argv=None):
    parser = argparse.ArgumentParser(description="慈馨進銷存快速建檔／更新")
    parser.add_argument("--manifest", help="JSON 檔，可為單一物件或物件陣列")
    parser.add_argument("--dry-run", action="store_true", help="只做本機驗證，不使用網路")
    parser.add_argument("--preflight", action="store_true", help="只做授權與去重檢查，不寫入")
    parser.add_argument("--verify-product-id", help="只回讀並驗證既有商品與圖片")
    parser.add_argument("--name")
    parser.add_argument("--quantity", type=int)
    parser.add_argument("--unit")
    parser.add_argument("--description", default="")
    parser.add_argument("--category", default="")
    parser.add_argument("--tag", action="append", default=[])
    parser.add_argument("--price", type=float, default=None)
    parser.add_argument("--expiry-date", default="")
    parser.add_argument("--reduced-stock", type=int, default=0)
    parser.add_argument("--unit-volume-liters", type=float, default=0)
    parser.add_argument("--image", action="append", default=[])
    parser.add_argument("--action", choices=["create", "update"], default="create")
    parser.add_argument("--stock-mode", choices=["replace", "add"], default="replace")
    parser.add_argument("--product-id")
    parser.add_argument("--operation-id", help="穩定的來源事件 ID；重試同一事件時必須沿用")
    parser.add_argument("--allocate-online", type=int, default=None,
                        help="分派到線上商店的數量；會同步上架投影")
    parser.add_argument("--allocate-welfare", type=int, default=None,
                        help="分派到慈馨福利社的數量")
    parser.add_argument("--project", default="repair-website-20251213-v2")
    parser.add_argument("--bucket", default="repair-website-20251213-v2.firebasestorage.app")
    parser.add_argument("--account")
    parser.add_argument("--no-compress", action="store_true")
    return parser.parse_args(argv)


def load_raw_items(args) -> list[object]:
    if args.manifest:
        manifest_path = Path(args.manifest).expanduser().resolve()
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        source_items = data if isinstance(data, list) else [data]
        raws = []
        for raw in source_items:
            if not isinstance(raw, dict):
                raws.append(raw)
                continue
            resolved = dict(raw)
            images = raw.get("images", [])
            if isinstance(images, list):
                resolved_images = []
                for path in images:
                    if isinstance(path, (str, os.PathLike)):
                        image_path = Path(path).expanduser()
                        if not image_path.is_absolute():
                            image_path = (manifest_path.parent / image_path).resolve()
                        resolved_images.append(str(image_path))
                    else:
                        resolved_images.append(path)
                resolved["images"] = resolved_images
            raws.append(resolved)
    else:
        raw = {
            "name": args.name, "quantity": args.quantity, "unit": args.unit,
            "images": args.image, "action": args.action, "stockMode": args.stock_mode,
        }
        optional = {
            "description": args.description,
            "category": args.category,
            "tags": args.tag,
            "price": args.price,
            "expiryDate": args.expiry_date,
            "reducedStock": args.reduced_stock,
            "unitVolumeLiters": args.unit_volume_liters,
            "productId": args.product_id,
            "operationId": args.operation_id,
        }
        for key, value in optional.items():
            if value not in (None, "", []):
                raw[key] = value
        if args.allocate_online is not None:
            raw["allocateOnline"] = args.allocate_online
        if args.allocate_welfare is not None:
            raw["allocateWelfare"] = args.allocate_welfare
        raws = [raw]
    return raws


def load_items(args) -> list[dict]:
    valid, errors = validate_items(load_raw_items(args))
    if errors:
        raise ValueError(errors[0]["error"])
    return valid


def public_item(item: dict) -> dict:
    return {key: value for key, value in item.items() if not key.startswith("_")}


def verify_image_metadata(path: str, metadata: dict) -> dict:
    """Require a non-empty object and a recognized raster-image content type."""
    raw_size = metadata.get("size") if isinstance(metadata, dict) else None
    if isinstance(raw_size, bool) or not (
        type(raw_size) is int or (isinstance(raw_size, str) and re.fullmatch(r"[0-9]+", raw_size))
    ) or int(raw_size) <= 0:
        raise RuntimeError(f"圖片物件大小缺漏或異常：{path}")
    content_type = str(metadata.get("contentType", "")).split(";", 1)[0].strip().lower()
    if not re.fullmatch(r"image/[a-z0-9][a-z0-9!#$&^_.+-]*", content_type):
        raise RuntimeError(f"圖片 contentType 缺漏或非支援圖片格式：{path}")
    return {"path": path, "size": int(raw_size), "contentType": content_type}


def verify_product(client: FirebaseClient, product_id: str) -> dict:
    product = client.get_product(product_id)
    stock_values = verify_product_stock_readback(product)
    images = []
    for path in product.get("imagePaths", []):
        metadata = client.object_metadata(path)
        images.append(verify_image_metadata(path, metadata))
    inventory = client.get_document(inventory_path(product_id))
    allocation = None
    if inventory:
        balances = normalize_balances(inventory.get("balances", {}) or {})
        total_on_hand = sum(balance["onHand"] for balance in balances.values())
        if total_on_hand != stock_values["stock"]:
            raise RuntimeError("分派回讀總量與商品庫存不符")
        allocation = {
            "version": require_integer_quantity(inventory.get("version", 0), "inventory.version"),
            "online": balances.get("online-store", {}).get("onHand", 0),
            "welfare": balances.get("cixin-welfare", {}).get("onHand", 0),
            "warehouse": balances.get("warehouse-main", {}).get("onHand", 0),
        }
    catalog = client.get_document(catalog_path(product_id))
    return {
        "productId": product_id,
        "name": product.get("name", ""),
        "unit": product.get("unit", ""),
        "initialStock": stock_values["initialStock"],
        "reducedStock": stock_values["reducedStock"],
        "stock": stock_values["stock"],
        "allocation": allocation,
        "published": bool(catalog and catalog.get("published") is True),
        "imagesVerified": images,
    }


def main(argv=None) -> int:
    args = parse_cli(argv)

    if args.verify_product_id:
        token = get_access_token(args.account)
        client = FirebaseClient(args.project, args.bucket, token)
        print(json.dumps({"verified": verify_product(client, args.verify_product_id)}, ensure_ascii=False))
        return 0

    items, validation_errors = validate_items(load_raw_items(args))
    if args.dry_run:
        print(json.dumps({
            "networkUsed": False,
            "items": [public_item(item) for item in items],
            "errors": validation_errors,
        }, ensure_ascii=False))
        return 0 if not validation_errors else 2

    if not args.preflight:
        stable_items = []
        for item in items:
            if not item.get("_operationIdProvided"):
                validation_errors.append({
                    "name": item.get("name", ""),
                    "error": "operationId is required for formal writes before any network access",
                })
            else:
                stable_items.append(item)
        items = stable_items

    if not items:
        print(json.dumps({
            "networkUsed": False, "completed": [], "errors": validation_errors,
        }, ensure_ascii=False))
        return 2

    token = get_access_token(args.account)
    client = FirebaseClient(args.project, args.bucket, token)
    existing = client.list_products()
    recovery_errors = []
    recovered_create_ids = set()
    planning_items = items
    if not args.preflight:
        recovered_create_ids, blocked_indices, recovery_errors = prepare_create_replays(
            client, items, existing,
        )
        planning_items = [item for index, item in enumerate(items) if index not in blocked_indices]
    plans, item_planning_errors = plan_items(
        planning_items, existing, recovered_create_ids=recovered_create_ids,
    )
    planning_errors = validation_errors + recovery_errors + item_planning_errors
    if args.preflight:
        preflight_plans = []
        for plan in plans:
            item = plan["item"]
            try:
                summary = {
                    "name": item["name"], "unit": item["unit"],
                    "quantity": item["quantity"], "action": item["action"],
                    "productId": plan["productId"], "operationId": item["operationId"],
                }
                if item.get("allocation") or item["action"] == "update":
                    _, allocation_plan, _ = prepare_allocation(
                        item, plan["productId"], plan["target"], client,
                    )
                    if allocation_plan is not None:
                        summary["allocation"] = public_allocation_plan(allocation_plan)
                preflight_plans.append(summary)
            except Exception as error:
                planning_errors.append({
                    "name": item["name"], "productId": plan["productId"],
                    "error": f"分派預檢失敗：{error}",
                })
        output = {
            "networkUsed": True,
            "existingProductsScanned": len(existing),
            "plans": preflight_plans,
            "errors": planning_errors,
        }
        print(json.dumps(output, ensure_ascii=False))
        return 0 if not planning_errors else 2

    completed, execution_errors = execute_plans(client, plans, compress=not args.no_compress)
    errors = planning_errors + execution_errors
    print(json.dumps({
        "networkUsed": True,
        "existingProductsScanned": len(existing),
        "completed": completed,
        "errors": errors,
    }, ensure_ascii=False))
    return 0 if not errors else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=os.sys.stderr)
        raise SystemExit(1)
