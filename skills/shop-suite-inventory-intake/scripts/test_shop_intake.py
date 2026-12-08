#!/usr/bin/env python3
"""Unit tests for out/shop_intake.py (mocks subprocess.run; no network, no sips needed)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

OUT_DIR = Path(__file__).resolve().parent
if str(OUT_DIR) not in sys.path:
    sys.path.insert(0, str(OUT_DIR))

import shop_intake  # noqa: E402


def make_jpeg(tag: bytes = b'sample-jpeg') -> bytes:
    return b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00' + tag + b'\xff\xd9'


def make_png(size: int = 128) -> bytes:
    return b'\x89PNG\r\n\x1a\n' + b'0' * max(0, size - 8)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ShopIntakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(prefix='test-shop-intake-')
        self.tmp = Path(self._tmpdir.name)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _run_main(self, argv: list[str], fake_run) -> tuple[int, dict | list, list[tuple[list[str], dict]]]:
        calls: list[tuple[list[str], dict]] = []

        def wrapper(cmd, *args, **kwargs):
            # Enforce security invariants on every single subprocess call
            self.assertIsInstance(cmd, list, f'subprocess.run must use list argv, got {type(cmd)}')
            self.assertFalse(kwargs.get('shell', False), 'shell=True is forbidden')
            self.assertEqual(kwargs.get('timeout'), 90, 'timeout must be 90s')
            if cmd[0] in ('ssh', 'scp'):
                self.assertIn('-o', cmd)
                self.assertIn('BatchMode=yes', cmd)
                self.assertIn('ConnectTimeout=10', cmd)
            calls.append((cmd, kwargs))
            return fake_run(cmd, *args, **kwargs)

        buf = io.StringIO()
        with mock.patch('subprocess.run', side_effect=wrapper):
            with redirect_stdout(buf):
                rc = shop_intake.main(argv)

        raw = buf.getvalue().strip()
        lines = raw.splitlines()
        self.assertEqual(len(lines), 1, f'Expected single JSON line, got: {raw!r}')
        return rc, json.loads(lines[0]), calls

    def test_flat_schema_conversion_and_validation(self) -> None:
        img = make_jpeg(b'flat-photo')
        img_hash = sha256_hex(img)
        flat = {
            'operationId': f'telegram:-1004376556402:8950452821:image:{img_hash}',
            'status': 'pending',
            'name': '義美豆奶（250ml）',
            'quantity': 12,
            'unit': '瓶',
            'price': 20,
            'expiryDate': '2027-01-15',
            'description': '無糖豆奶',
            'tags': ['冷藏A1'],
            'allocateOnline': 12,
            'images': [str(self.tmp / 'soy.jpg')],
            'imageSha256': img_hash,
        }
        norm = shop_intake.normalize_manifest(flat)
        shop_intake.validate_manifest(norm)
        self.assertEqual(norm['source']['chatId'], '-1004376556402')
        self.assertEqual(norm['source']['userId'], '8950452821')
        self.assertEqual(norm['source']['userName'], 'Lin Ber')
        self.assertEqual(norm['product']['publishNow'], True)
        self.assertEqual(norm['product']['allocateWelfare'], 0)
        self.assertEqual(norm['product']['category'], '')
        self.assertEqual(norm['originalImage']['path'], str(self.tmp / 'soy.jpg'))
        self.assertEqual(norm['originalImage']['sha256'], img_hash)

        # allocateOnline == 0 -> publishNow False
        flat_unpub = dict(flat, allocateOnline=0)
        norm2 = shop_intake.normalize_manifest(flat_unpub)
        shop_intake.validate_manifest(norm2)
        self.assertEqual(norm2['product']['publishNow'], False)

    def test_hash_mismatch_rejected_and_manifest_marked_failed(self) -> None:
        img_path = self.tmp / 'photo.jpg'
        img_path.write_bytes(make_jpeg(b'actual-bytes'))
        wrong_hash = 'a' * 64
        manifest_path = self.tmp / 'manifest.json'
        original_doc = {
            'operationId': f'telegram:-1004376556402:8950452821:image:{wrong_hash}',
            'status': 'pending',
            'source': {'chatId': '-1004376556402', 'userId': '8950452821', 'userName': 'Lin Ber'},
            'product': {
                'name': '餅乾（100g）',
                'unit': '包',
                'quantity': 5,
                'price': 30,
                'expiryDate': '2027-05-01',
                'category': '',
                'tags': [],
                'description': '',
                'allocateOnline': 5,
                'allocateWelfare': 0,
                'publishNow': True,
            },
            'originalImage': {'path': str(img_path), 'sha256': wrong_hash},
            'customField': 'keep-me',
        }
        manifest_path.write_text(json.dumps(original_doc, ensure_ascii=False), encoding='utf-8')

        def should_not_run(cmd, *a, **kw):
            raise AssertionError(f'Unexpected subprocess call: {cmd}')

        rc, out, calls = self._run_main(['create', str(manifest_path)], should_not_run)
        self.assertEqual(rc, 1)
        self.assertEqual(calls, [])
        self.assertFalse(out['ok'])
        self.assertIn('sha256', out['message'])

        saved = json.loads(manifest_path.read_text(encoding='utf-8'))
        self.assertEqual(saved['status'], 'failed')
        self.assertIn('sha256', saved['blocker'])
        self.assertEqual(saved['customField'], 'keep-me')
        baks = list(self.tmp.glob('manifest.json.bak-*'))
        self.assertEqual(len(baks), 1)

    def test_find_and_readback_quoting_with_spaces_cjk_quotes(self) -> None:
        keyword = '''常春藤 "1.8mm" '長麵' $(whoami); rm -rf /'''

        def fake_run(cmd, *a, **kw):
            self.assertEqual(cmd[0], 'ssh')
            remote_cmd = cmd[-1]
            self.assertIn('find ' + shlex.quote(keyword), remote_cmd)
            self.assertIn('node --disable-warning=ExperimentalWarning', remote_cmd)
            return subprocess.CompletedProcess(
                cmd, 0,
                stdout=json.dumps([{'id': 'p1', 'name': '常春藤1.8mm義大利長麵（500g）'}], ensure_ascii=False) + '\n',
                stderr='',
            )

        rc, out, calls = self._run_main(['find', keyword], fake_run)
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(out[0]['id'], 'p1')

        # readback with CJK productId
        pid = '常春藤1-8mm義大利長麵-500g-f9f3fda4c523'

        def fake_rb(cmd, *a, **kw):
            self.assertEqual(cmd[0], 'ssh')
            self.assertIn('readback ' + shlex.quote(pid), cmd[-1])
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({'foundInNameQuery': True, 'stock': 25}) + '\n', stderr='')

        rc2, out2, calls2 = self._run_main(['readback', pid], fake_rb)
        self.assertEqual(rc2, 0)
        self.assertEqual(len(calls2), 1)
        self.assertTrue(out2['foundInNameQuery'])

    def test_create_dry_run_skips_backup_and_leaves_manifest_untouched(self) -> None:
        img_bytes = make_jpeg(b'dry-run-jpg')
        img_hash = sha256_hex(img_bytes)
        img_path = self.tmp / 'dry.jpg'
        img_path.write_bytes(img_bytes)
        manifest_path = self.tmp / 'dry-manifest.json'
        manifest_doc = {
            'operationId': f'telegram:-1004376556402:8950452821:image:{img_hash}',
            'status': 'pending',
            'source': {'chatId': '-1004376556402', 'userId': '8950452821', 'userName': 'Lin Ber'},
            'product': {
                'name': '常春藤1.8mm義大利長麵（500g）',
                'unit': '包',
                'quantity': 25,
                'price': 35,
                'expiryDate': '2028-06-28',
                'category': '食品／乾貨',
                'tags': ['兒家C9.1-2 f 1-1'],
                'description': '測試',
                'allocateOnline': 25,
                'allocateWelfare': 0,
                'publishNow': True,
            },
            'originalImage': {'path': str(img_path), 'sha256': img_hash},
        }
        original_text = json.dumps(manifest_doc, ensure_ascii=False, indent=2)
        manifest_path.write_text(original_text, encoding='utf-8')

        def fake_run(cmd, *a, **kw):
            if cmd[0] == 'ssh' and 'telegram-machine-intake.mjs intake ' in cmd[-1]:
                self.assertIn('--dry-run', cmd[-1])
                self.assertNotIn('--confirm-production', cmd[-1])
                return subprocess.CompletedProcess(
                    cmd, 0,
                    stdout=json.dumps({
                        'ok': True,
                        'dryRun': True,
                        'wouldCreate': True,
                        'productId': '常春藤1-8mm義大利長麵-500g-f9f3fda4c523',
                        'duplicateOf': None,
                        'markerExists': False,
                        'imageSha': img_hash,
                        'identity': {'ok': True, 'status': 'ok'},
                    }) + '\n',
                    stderr='',
                )
            return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

        rc, out, calls = self._run_main(['create', str(manifest_path), '--dry-run'], fake_run)
        self.assertEqual(rc, 0)
        self.assertTrue(out['ok'])
        self.assertEqual(out['action'], 'dry-run')
        self.assertIsNone(out['backupPath'])
        self.assertEqual(out['searchKeyword'], '常春藤1.8mm義大利長麵')
        self.assertTrue(out['imageVerified'])
        # Ensure NO sqlite3 backup command was executed
        for cmd, _ in calls:
            if cmd[0] == 'ssh':
                self.assertNotIn('.backup', cmd[-1])
        # Local manifest untouched and no .bak created
        self.assertEqual(manifest_path.read_text(encoding='utf-8'), original_text)
        self.assertEqual(list(self.tmp.glob('dry-manifest.json.bak-*')), [])

    def test_create_happy_path_with_sips_transcode_and_atomic_manifest_update(self) -> None:
        # Use a PNG image to force sips transcoding loop
        png_bytes = make_png(2048)
        png_hash = sha256_hex(png_bytes)
        png_path = self.tmp / 'orig.png'
        png_path.write_bytes(png_bytes)

        # Flat schema manifest to test end-to-end flat conversion + sips + backup + intake + manifest update
        manifest_path = self.tmp / 'flat.json'
        flat_doc = {
            'operationId': f'telegram:-1004376556402:8950452821:image:{png_hash}',
            'status': 'pending',
            'name': '常春藤1.8mm義大利長麵（500g）',
            'quantity': 25,
            'unit': '包',
            'price': 35,
            'expiryDate': '2028-06-28',
            'description': '義大利長麵',
            'tags': ['兒家C9.1-2 f 1-1'],
            'allocateOnline': 25,
            'images': [str(png_path)],
            'imageSha256': png_hash,
        }
        manifest_path.write_text(json.dumps(flat_doc, ensure_ascii=False), encoding='utf-8')

        transcoded_jpg = make_jpeg(b'sips-compressed-small')
        transcoded_hash = sha256_hex(transcoded_jpg)
        sips_attempt = {'n': 0}
        uploaded_manifest_copy = {}

        def fake_run(cmd, *a, **kw):
            if cmd[0] == 'sips':
                sips_attempt['n'] += 1
                out_idx = cmd.index('--out') + 1
                out_file = Path(cmd[out_idx])
                if sips_attempt['n'] == 1:
                    # First attempt still >300 KiB -> wrapper must loop to lower quality/size
                    out_file.write_bytes(make_jpeg(b'x' * (310 * 1024)))
                else:
                    out_file.write_bytes(transcoded_jpg)
                return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')
            if cmd[0] == 'scp':
                local_file = Path(cmd[-2])
                if cmd[-1].endswith('/manifest.json'):
                    uploaded_manifest_copy.update(json.loads(local_file.read_text(encoding='utf-8')))
                return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')
            if cmd[0] == 'ssh':
                remote_cmd = cmd[-1]
                if '.backup ' in remote_cmd:
                    self.assertIn('sqlite3', remote_cmd)
                    self.assertIn('tail -n +41', remote_cmd)
                    return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')
                if 'telegram-machine-intake.mjs intake ' in remote_cmd:
                    self.assertIn('--confirm-production', remote_cmd)
                    return subprocess.CompletedProcess(
                        cmd, 0,
                        stdout=json.dumps({
                            'ok': True,
                            'productId': '常春藤1-8mm義大利長麵-500g-f9f3fda4c523',
                            'imageObject': 'shop_suite/products/p1/abc.jpg',
                            'imageSha': transcoded_hash,
                            'replayed': False,
                            'readback': {
                                'foundInNameQuery': True,
                                'name': '常春藤1.8mm義大利長麵（500g）',
                                'unit': '包',
                                'stock': 25,
                                'price': 35,
                                'expiryDate': '2028-06-28',
                                'online': 25,
                                'published': True,
                                'image': {
                                    'bytes': len(transcoded_jpg),
                                    'sha256': transcoded_hash,
                                    'contentType': 'image/jpeg',
                                    'jpeg': True,
                                },
                            },
                        }, ensure_ascii=False) + '\n',
                        stderr='',
                    )
            return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

        rc, out, calls = self._run_main(['create', str(manifest_path)], fake_run)
        self.assertEqual(rc, 0)
        self.assertEqual(sips_attempt['n'], 2)
        self.assertEqual(uploaded_manifest_copy['uploadImage']['sha256'], transcoded_hash)
        self.assertEqual(uploaded_manifest_copy['uploadImage']['bytes'], len(transcoded_jpg))
        self.assertEqual(uploaded_manifest_copy['originalImage']['sha256'], png_hash)

        self.assertTrue(out['ok'])
        self.assertEqual(out['action'], 'create')
        self.assertEqual(out['productId'], '常春藤1-8mm義大利長麵-500g-f9f3fda4c523')
        self.assertEqual(out['quantity'], 25)
        self.assertEqual(out['online'], 25)
        self.assertTrue(out['published'])
        self.assertTrue(out['imageVerified'])
        self.assertEqual(out['adminUrl'], shop_intake.ADMIN_URL)
        self.assertEqual(out['storeUrl'], shop_intake.STORE_URL)
        self.assertEqual(out['searchKeyword'], '常春藤1.8mm義大利長麵')
        self.assertIn('/private/maintenance-backups/machine-intake/', out['backupPath'])

        # Check updated manifest and single .bak file
        updated = json.loads(manifest_path.read_text(encoding='utf-8'))
        self.assertEqual(updated['status'], 'completed')
        self.assertEqual(updated['productId'], '常春藤1-8mm義大利長麵-500g-f9f3fda4c523')
        self.assertTrue(updated['completedAt'].endswith('+08:00'))
        self.assertEqual(updated['backupPath'], out['backupPath'])
        self.assertIsNone(updated['blocker'])
        self.assertEqual(updated['readback']['stock'], 25)
        self.assertEqual(len(list(self.tmp.glob('flat.json.bak-*'))), 1)

        # Running again does not create a second .bak file
        rc2, _, _ = self._run_main(['create', str(manifest_path)], fake_run)
        self.assertEqual(rc2, 0)
        self.assertEqual(len(list(self.tmp.glob('flat.json.bak-*'))), 1)

    def test_create_remote_failure_updates_manifest_failed_preserving_fields(self) -> None:
        img_bytes = make_jpeg(b'fail-case')
        img_hash = sha256_hex(img_bytes)
        img_path = self.tmp / 'fail.jpg'
        img_path.write_bytes(img_bytes)
        manifest_path = self.tmp / 'fail.json'
        doc = {
            'operationId': f'telegram:-1004376556402:8950452821:image:{img_hash}',
            'status': 'pending',
            'source': {'chatId': '-1004376556402', 'userId': '8950452821', 'userName': 'Lin Ber'},
            'product': {
                'name': '衛生紙（100抽）',
                'unit': '串',
                'quantity': 10,
                'price': 100,
                'expiryDate': '',
                'category': '',
                'tags': [],
                'description': '抽取式',
                'allocateOnline': 10,
                'allocateWelfare': 0,
                'publishNow': True,
            },
            'originalImage': {'path': str(img_path), 'sha256': img_hash},
            'keepNote': 'untouched',
        }
        manifest_path.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')

        def fake_run(cmd, *a, **kw):
            if cmd[0] == 'ssh' and 'telegram-machine-intake.mjs intake ' in cmd[-1]:
                return subprocess.CompletedProcess(
                    cmd, 1,
                    stdout=json.dumps({
                        'ok': False,
                        'code': 'already-exists',
                        'message': '已有同名同單位商品，沒有新增：existing-id',
                    }, ensure_ascii=False) + '\n',
                    stderr='',
                )
            return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

        rc, out, _ = self._run_main(['create', str(manifest_path)], fake_run)
        self.assertEqual(rc, 1)
        self.assertFalse(out['ok'])
        self.assertEqual(out['code'], 'already-exists')
        self.assertIn('已有同名同單位商品', out['message'])

        saved = json.loads(manifest_path.read_text(encoding='utf-8'))
        self.assertEqual(saved['status'], 'failed')
        self.assertEqual(saved['blocker'], '已有同名同單位商品，沒有新增：existing-id')
        self.assertEqual(saved['keepNote'], 'untouched')
        self.assertEqual(saved['product']['name'], '衛生紙（100抽）')

    def test_zero_price_publish_or_online_rejected_for_create_and_dry_run(self) -> None:
        expected_msg = '售價為 0 不能上架；請先確認售價，或改成只入庫不上架（allocateOnline=0, publishNow=false）。'
        img_bytes = make_jpeg(b'zero-price-case')
        img_hash = sha256_hex(img_bytes)
        img_path = self.tmp / 'zero.jpg'
        img_path.write_bytes(img_bytes)

        def make_doc(allocate_online: int, publish_now: bool) -> dict:
            return {
                'operationId': f'telegram:-1004376556402:8950452821:image:{img_hash}',
                'status': 'pending',
                'source': {'chatId': '-1004376556402', 'userId': '8950452821', 'userName': 'Lin Ber'},
                'product': {
                    'name': '試吃包（50g）',
                    'unit': '包',
                    'quantity': 10,
                    'price': 0,
                    'expiryDate': '',
                    'category': '',
                    'tags': [],
                    'description': '',
                    'allocateOnline': allocate_online,
                    'allocateWelfare': 0,
                    'publishNow': publish_now,
                },
                'originalImage': {'path': str(img_path), 'sha256': img_hash},
            }

        def should_not_run(cmd, *a, **kw):
            raise AssertionError(f'Unexpected subprocess call: {cmd}')

        # Cases that must be rejected: (publishNow=True, allocateOnline=0), (publishNow=False, allocateOnline>0), (both)
        for idx, (alloc_online, pub_now) in enumerate(((0, True), (5, False), (5, True))):
            manifest_path = self.tmp / f'zero-reject-{idx}.json'
            original_text = json.dumps(make_doc(alloc_online, pub_now), ensure_ascii=False, indent=2)
            manifest_path.write_text(original_text, encoding='utf-8')

            # --dry-run rejects without touching manifest or calling subprocess
            rc_dry, out_dry, calls_dry = self._run_main(['create', str(manifest_path), '--dry-run'], should_not_run)
            self.assertEqual(rc_dry, 1)
            self.assertEqual(calls_dry, [])
            self.assertFalse(out_dry['ok'])
            self.assertEqual(out_dry['action'], 'dry-run')
            self.assertEqual(out_dry['code'], 'invalid-argument')
            self.assertEqual(out_dry['message'], expected_msg)
            self.assertEqual(manifest_path.read_text(encoding='utf-8'), original_text)

            # create rejects, marks manifest failed, and makes no subprocess calls
            rc, out, calls = self._run_main(['create', str(manifest_path)], should_not_run)
            self.assertEqual(rc, 1)
            self.assertEqual(calls, [])
            self.assertFalse(out['ok'])
            self.assertEqual(out['action'], 'create')
            self.assertEqual(out['code'], 'invalid-argument')
            self.assertEqual(out['message'], expected_msg)
            saved = json.loads(manifest_path.read_text(encoding='utf-8'))
            self.assertEqual(saved['status'], 'failed')
            self.assertEqual(saved['blocker'], expected_msg)

        # price == 0 with allocateOnline == 0 and publishNow == False is allowed
        shop_intake.validate_manifest(shop_intake.normalize_manifest(make_doc(0, False)))


if __name__ == '__main__':
    unittest.main()
