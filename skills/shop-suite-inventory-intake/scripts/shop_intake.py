#!/usr/bin/env python3
"""Local macOS wrapper for Shop Suite Telegram product intake.

Stdlib-only (Python >= 3.11). Invokes the remote server CLI over ssh/scp
using argument lists only (never shell=True, never prints key material).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HOST = 'ubuntu@106.55.18.124'
KEY = os.path.expanduser('~/.ssh/tencent_lighthouse_claude.pem')
ROOT = '/home/ubuntu/shop-suite-migration-20261008'
TOOL = ROOT + '/telegram-machine-intake.mjs'
ADMIN_URL = 'https://106.55.18.124/shop-suite/admin'
STORE_URL = 'https://106.55.18.124/shop-suite/'

ALLOWED_CHATS = ('-1004376556402',)
DEFAULT_SOURCE = {
    'platform': 'telegram',
    'chatId': '-1004376556402',
    'chatName': '庶務倉管01',
    'userId': '8950452821',
    'userName': 'Lin Ber',
}
MAX_IMAGE_BYTES = 300 * 1024
SUBPROCESS_TIMEOUT = 90
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))

SIPS_STEPS: tuple[tuple[int, int], ...] = (
    (1600, 82),
    (1600, 72),
    (1280, 72),
    (1280, 62),
    (1024, 62),
    (1024, 52),
    (800, 52),
    (800, 42),
    (640, 42),
    (640, 32),
)


class IntakeError(Exception):
    def __init__(self, message: str, code: str = 'failed-precondition') -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def is_jpeg(data: bytes) -> bool:
    return len(data) >= 3 and data[0] == 0xFF and data[1] == 0xD8 and data[2] == 0xFF


def is_exact_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_valid_calendar_date(value: str) -> bool:
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return False
    year, month, day = (int(part) for part in value.split('-'))
    try:
        datetime.date(year, month, day)
        return True
    except ValueError:
        return False


def derive_search_keyword(name: str) -> str:
    cleaned = re.sub(r'[（(][^）)]*[）)]', '', name).strip()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    return cleaned or name.strip()


def ssh_options() -> list[str]:
    return ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10']


def run_cmd(argv: list[str], *, timeout: int = SUBPROCESS_TIMEOUT) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise IntakeError(f'外部指令逾時（{timeout}s）：{argv[0]}', 'deadline-exceeded') from exc
    except OSError as exc:
        raise IntakeError(f'無法執行外部指令 {argv[0]}：{exc}', 'internal') from exc


def run_ssh(remote_cmd: str) -> subprocess.CompletedProcess[str]:
    return run_cmd(['ssh', *ssh_options(), HOST, remote_cmd])


def run_scp(local_path: str, remote_dest: str) -> subprocess.CompletedProcess[str]:
    return run_cmd(['scp', *ssh_options(), local_path, f'{HOST}:{remote_dest}'])


def parse_remote_json(proc: subprocess.CompletedProcess[str], context: str) -> Any:
    stdout = (proc.stdout or '').strip()
    stderr = (proc.stderr or '').strip()
    parsed: Any = None
    if stdout:
        lines = [line.strip() for line in stdout.splitlines() if line.strip()]
        if lines:
            try:
                parsed = json.loads(lines[-1])
            except json.JSONDecodeError:
                parsed = None
    if proc.returncode != 0:
        if isinstance(parsed, dict) and parsed.get('ok') is False:
            raise IntakeError(
                str(parsed.get('message') or f'{context}失敗。'),
                str(parsed.get('code') or 'failed-precondition'),
            )
        detail = stderr or stdout or f'exit code {proc.returncode}'
        raise IntakeError(f'{context}失敗：{detail}', 'internal')
    if parsed is None:
        raise IntakeError(f'{context}回傳格式不是合法 JSON。', 'internal')
    if isinstance(parsed, dict) and parsed.get('ok') is False:
        raise IntakeError(
            str(parsed.get('message') or f'{context}失敗。'),
            str(parsed.get('code') or 'failed-precondition'),
        )
    return parsed


def normalize_manifest(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise IntakeError('manifest 必須是 JSON 物件。', 'invalid-argument')

    if 'product' in raw:
        source_in = raw.get('source')
        product_in = raw.get('product')
        orig_in = raw.get('originalImage')
        normalized: dict[str, Any] = {
            'operationId': raw.get('operationId'),
            'source': dict(source_in) if isinstance(source_in, dict) else source_in,
            'product': dict(product_in) if isinstance(product_in, dict) else product_in,
            'originalImage': dict(orig_in) if isinstance(orig_in, dict) else orig_in,
        }
        if 'uploadImage' in raw and raw['uploadImage'] is not None:
            normalized['uploadImage'] = dict(raw['uploadImage']) if isinstance(raw['uploadImage'], dict) else raw['uploadImage']
        return normalized

    # Flat schema conversion
    source = dict(DEFAULT_SOURCE)
    if isinstance(raw.get('source'), dict):
        for k, v in raw['source'].items():
            if v is not None:
                source[k] = v

    allocate_online = raw.get('allocateOnline')
    allocate_welfare = raw.get('allocateWelfare', 0)
    if 'publishNow' in raw and raw['publishNow'] is not None:
        publish_now = raw['publishNow']
    else:
        publish_now = bool(is_exact_int(allocate_online) and allocate_online > 0)

    images_list = raw.get('images')
    image_path = ''
    if isinstance(images_list, list) and len(images_list) > 0 and isinstance(images_list[0], str):
        image_path = images_list[0]

    return {
        'operationId': raw.get('operationId'),
        'source': source,
        'product': {
            'name': raw.get('name'),
            'unit': raw.get('unit'),
            'quantity': raw.get('quantity'),
            'price': raw.get('price'),
            'expiryDate': '' if raw.get('expiryDate') is None else raw.get('expiryDate'),
            'category': '' if raw.get('category') is None else raw.get('category'),
            'tags': [] if raw.get('tags') is None else raw.get('tags'),
            'description': '' if raw.get('description') is None else raw.get('description'),
            'allocateOnline': allocate_online,
            'allocateWelfare': allocate_welfare,
            'publishNow': publish_now,
        },
        'originalImage': {
            'path': image_path,
            'sha256': raw.get('imageSha256', ''),
        },
    }


def validate_manifest(manifest: dict[str, Any]) -> None:
    op_id = manifest.get('operationId')
    if not isinstance(op_id, str) or len(op_id) < 8 or len(op_id) > 300:
        raise IntakeError('operationId 不正確。', 'invalid-argument')

    source = manifest.get('source')
    if not isinstance(source, dict):
        raise IntakeError('缺少來源資訊。', 'invalid-argument')
    chat_id_raw = source.get('chatId')
    chat_id = str(chat_id_raw) if isinstance(chat_id_raw, (str, int)) and not isinstance(chat_id_raw, bool) else ''
    if chat_id not in ALLOWED_CHATS:
        raise IntakeError('來源群組不在已授權建檔名單。', 'permission-denied')
    source['chatId'] = chat_id

    user_id = source.get('userId')
    if not isinstance(user_id, str) or not re.fullmatch(r'\d{1,64}', user_id):
        raise IntakeError('來源發件者 userId 必須為非空數字字串。', 'invalid-argument')
    user_name = source.get('userName')
    if user_name is not None and not isinstance(user_name, str):
        raise IntakeError('來源發件者 userName 格式不正確。', 'invalid-argument')

    product = manifest.get('product')
    if not isinstance(product, dict):
        raise IntakeError('缺少商品資料。', 'invalid-argument')

    name = product.get('name')
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        raise IntakeError('name 必須為 1 至 120 字的字串。', 'invalid-argument')
    unit = product.get('unit')
    if not isinstance(unit, str) or not unit.strip() or len(unit.strip()) > 20:
        raise IntakeError('unit 必須為 1 至 20 字的字串。', 'invalid-argument')

    for key in ('quantity', 'price', 'allocateOnline', 'allocateWelfare'):
        val = product.get(key)
        if not is_exact_int(val) or val < 0 or val > 1_000_000:
            raise IntakeError(f'{key} 必須為 0 至 1,000,000 的整數。', 'invalid-argument')

    if product['allocateOnline'] + product['allocateWelfare'] > product['quantity']:
        raise IntakeError('分派數量超過本次數量。', 'invalid-argument')

    expiry_date = product.get('expiryDate', '')
    if expiry_date is None:
        expiry_date = ''
        product['expiryDate'] = ''
    if not isinstance(expiry_date, str) or (expiry_date != '' and not is_valid_calendar_date(expiry_date)):
        raise IntakeError('expiryDate 必須為空字串或有效的 YYYY-MM-DD 日期。', 'invalid-argument')

    tags = product.get('tags', [])
    if tags is None:
        tags = []
        product['tags'] = []
    if not isinstance(tags, list) or len(tags) > 10:
        raise IntakeError('tags 必須為最多 10 個項目的陣列。', 'invalid-argument')
    for tag in tags:
        if not isinstance(tag, str) or not tag.strip() or len(tag.strip()) > 60:
            raise IntakeError('每個 tag 必須為 1 至 60 字的字串。', 'invalid-argument')

    description = product.get('description', '')
    if description is None:
        description = ''
        product['description'] = ''
    if not isinstance(description, str) or len(description.strip()) > 1000:
        raise IntakeError('description 必須為最多 1000 字的字串。', 'invalid-argument')

    category = product.get('category', '')
    if category is None:
        category = ''
        product['category'] = ''
    if not isinstance(category, str) or len(category.strip()) > 500:
        raise IntakeError('category 必須為最多 500 字的字串。', 'invalid-argument')

    publish_now = product.get('publishNow', False)
    if not isinstance(publish_now, bool):
        raise IntakeError('publishNow 必須為布林值。', 'invalid-argument')
    product['publishNow'] = publish_now

    if (publish_now or product['allocateOnline'] > 0) and product['price'] == 0:
        raise IntakeError(
            '售價為 0 不能上架；請先確認售價，或改成只入庫不上架（allocateOnline=0, publishNow=false）。',
            'invalid-argument',
        )

    orig = manifest.get('originalImage')
    if not isinstance(orig, dict):
        raise IntakeError('缺少原圖資訊。', 'invalid-argument')
    orig_path = orig.get('path')
    if not isinstance(orig_path, str) or not orig_path.strip():
        raise IntakeError('缺少原圖檔案路徑。', 'invalid-argument')
    orig_sha = orig.get('sha256')
    if not isinstance(orig_sha, str) or not re.fullmatch(r'[a-f0-9]{64}', orig_sha):
        raise IntakeError('原圖雜湊不正確。', 'invalid-argument')


def prepare_upload_image(manifest: dict[str, Any], tmpdir: str) -> tuple[str, str, bool]:
    """Verify original image sha256; transcode via sips if not JPEG or >300 KiB.

    Returns (upload_file_path, upload_sha256, transcoded).
    """
    orig = manifest['originalImage']
    src_path = os.path.expanduser(orig['path'])
    if not os.path.isfile(src_path):
        raise IntakeError(f'找不到商品圖片檔案：{src_path}', 'not-found')
    raw_bytes = Path(src_path).read_bytes()
    actual_sha = sha256_bytes(raw_bytes)
    if actual_sha != orig['sha256']:
        raise IntakeError('原圖內容與 manifest 紀錄的 sha256 不符。', 'invalid-argument')

    if is_jpeg(raw_bytes) and len(raw_bytes) <= MAX_IMAGE_BYTES:
        manifest['uploadImage'] = {'sha256': actual_sha, 'bytes': len(raw_bytes)}
        return src_path, actual_sha, False

    out_path = os.path.join(tmpdir, 'image.jpg')
    for max_px, quality in SIPS_STEPS:
        proc = run_cmd([
            'sips',
            '-s', 'format', 'jpeg',
            '-s', 'formatOptions', str(quality),
            '-Z', str(max_px),
            src_path,
            '--out', out_path,
        ])
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or f'exit code {proc.returncode}').strip()
            raise IntakeError(f'sips 轉檔失敗：{detail}', 'internal')
        if not os.path.isfile(out_path):
            raise IntakeError('sips 未產出轉檔圖片。', 'internal')
        out_bytes = Path(out_path).read_bytes()
        if is_jpeg(out_bytes) and len(out_bytes) <= MAX_IMAGE_BYTES:
            upload_sha = sha256_bytes(out_bytes)
            manifest['uploadImage'] = {'sha256': upload_sha, 'bytes': len(out_bytes)}
            return out_path, upload_sha, True

    raise IntakeError('無法將商品照壓縮至 300 KiB 以內的 JPEG。', 'failed-precondition')


def backup_manifest_once(manifest_path: Path) -> None:
    parent = manifest_path.parent
    prefix = manifest_path.name + '.bak-'
    for entry in parent.iterdir():
        if entry.name.startswith(prefix):
            return
    ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    shutil.copy2(manifest_path, parent / f'{prefix}{ts}')


def atomic_write_json(manifest_path: Path, data: dict[str, Any]) -> None:
    backup_manifest_once(manifest_path)
    fd, tmp_name = tempfile.mkstemp(prefix='.tmp-manifest-', dir=str(manifest_path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, manifest_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def cmd_find(keyword: str) -> int:
    if not keyword or not keyword.strip():
        print(json.dumps({'ok': False, 'code': 'invalid-argument', 'message': 'find 需要非空關鍵字。'}, ensure_ascii=False))
        return 1
    remote_cmd = f'node --disable-warning=ExperimentalWarning {shlex.quote(TOOL)} find {shlex.quote(keyword)}'
    try:
        proc = run_ssh(remote_cmd)
        result = parse_remote_json(proc, '遠端查詢')
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except IntakeError as err:
        print(json.dumps({'ok': False, 'code': err.code, 'message': err.message}, ensure_ascii=False))
        return 1


def cmd_readback(product_id: str) -> int:
    if not product_id or not product_id.strip():
        print(json.dumps({'ok': False, 'code': 'invalid-argument', 'message': 'readback 需要 productId。'}, ensure_ascii=False))
        return 1
    remote_cmd = f'node --disable-warning=ExperimentalWarning {shlex.quote(TOOL)} readback {shlex.quote(product_id)}'
    try:
        proc = run_ssh(remote_cmd)
        result = parse_remote_json(proc, '遠端回讀')
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except IntakeError as err:
        print(json.dumps({'ok': False, 'code': err.code, 'message': err.message}, ensure_ascii=False))
        return 1


def cmd_create(manifest_arg: str, dry_run: bool) -> int:
    manifest_path = Path(os.path.expanduser(manifest_arg)).resolve()
    raw_manifest: dict[str, Any] | None = None
    backup_path: str | None = None

    try:
        try:
            loaded = json.loads(manifest_path.read_text(encoding='utf-8'))
        except OSError as exc:
            raise IntakeError(f'無法讀取 manifest 檔案：{exc}', 'not-found') from exc
        except json.JSONDecodeError as exc:
            raise IntakeError(f'manifest JSON 格式錯誤：{exc}', 'invalid-argument') from exc

        if not isinstance(loaded, dict):
            raise IntakeError('manifest 必須是 JSON 物件。', 'invalid-argument')
        raw_manifest = loaded

        normalized = normalize_manifest(raw_manifest)
        validate_manifest(normalized)

        with tempfile.TemporaryDirectory(prefix='shop-intake-') as tmpdir:
            upload_img_path, upload_sha, _ = prepare_upload_image(normalized, tmpdir)
            norm_manifest_path = os.path.join(tmpdir, 'manifest.json')
            Path(norm_manifest_path).write_text(
                json.dumps(normalized, ensure_ascii=False, indent=2) + '\n',
                encoding='utf-8',
            )

            op16 = sha256_text(normalized['operationId'])[:16]
            remote_inbox = f'{ROOT}/private/machine-intake-inbox/{op16}'
            remote_manifest = f'{remote_inbox}/manifest.json'
            remote_image = f'{remote_inbox}/image.jpg'

            mkdir_cmd = f'mkdir -p {shlex.quote(remote_inbox)} && chmod 700 {shlex.quote(remote_inbox)}'
            proc = run_ssh(mkdir_cmd)
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or f'exit code {proc.returncode}').strip()
                raise IntakeError(f'建立遠端收件目錄失敗：{detail}', 'internal')

            for local_f, remote_f, label in (
                (norm_manifest_path, remote_manifest, '上傳 manifest'),
                (upload_img_path, remote_image, '上傳商品照'),
            ):
                scp_proc = run_scp(local_f, remote_f)
                if scp_proc.returncode != 0:
                    detail = (scp_proc.stderr or scp_proc.stdout or f'exit code {scp_proc.returncode}').strip()
                    raise IntakeError(f'{label}失敗：{detail}', 'internal')

            if not dry_run:
                utc_ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
                backup_dir = f'{ROOT}/private/maintenance-backups/machine-intake'
                backup_path = f'{backup_dir}/{utc_ts}-{op16}.sqlite'
                db_path = f'{ROOT}/private/candidate.sqlite'
                backup_cmd = (
                    f'mkdir -p {shlex.quote(backup_dir)} && '
                    f'sqlite3 {shlex.quote(db_path)} {shlex.quote(".backup " + backup_path)} && '
                    f'cd {shlex.quote(backup_dir)} && '
                    f'ls -1t -- *.sqlite 2>/dev/null | tail -n +41 | xargs -r rm -f --'
                )
                bak_proc = run_ssh(backup_cmd)
                if bak_proc.returncode != 0:
                    detail = (bak_proc.stderr or bak_proc.stdout or f'exit code {bak_proc.returncode}').strip()
                    raise IntakeError(f'遠端資料庫備份失敗：{detail}', 'internal')

                intake_cmd = (
                    f'node --disable-warning=ExperimentalWarning {shlex.quote(TOOL)} '
                    f'intake {shlex.quote(remote_manifest)} --image {shlex.quote(remote_image)} --confirm-production'
                )
            else:
                intake_cmd = (
                    f'node --disable-warning=ExperimentalWarning {shlex.quote(TOOL)} '
                    f'intake {shlex.quote(remote_manifest)} --image {shlex.quote(remote_image)} --dry-run'
                )

            intake_proc = run_ssh(intake_cmd)
            remote_result = parse_remote_json(intake_proc, '遠端建檔')

        product = normalized['product']
        name = product['name'].strip()
        unit = product['unit'].strip()
        readback = remote_result.get('readback') if isinstance(remote_result, dict) else None

        if not dry_run:
            completed_at = datetime.datetime.now(TAIPEI_TZ).isoformat(timespec='seconds')
            updated = dict(raw_manifest)
            updated['status'] = 'completed'
            updated['productId'] = remote_result.get('productId')
            updated['completedAt'] = completed_at
            updated['readback'] = readback
            updated['backupPath'] = backup_path
            updated['blocker'] = None
            if 'uploadImage' in normalized:
                updated['uploadImage'] = normalized['uploadImage']
            atomic_write_json(manifest_path, updated)

            rb_img = (readback or {}).get('image') if isinstance(readback, dict) else None
            image_verified = bool(
                isinstance(rb_img, dict)
                and rb_img.get('jpeg') is True
                and rb_img.get('sha256') == upload_sha
            )
            action = 'replay' if remote_result.get('replayed') is True else 'create'
            summary: dict[str, Any] = {
                'ok': True,
                'action': action,
                'productId': remote_result.get('productId'),
                'name': (readback or {}).get('name', name),
                'quantity': (readback or {}).get('stock', product['quantity']),
                'unit': (readback or {}).get('unit', unit),
                'price': (readback or {}).get('price', product['price']),
                'expiryDate': (readback or {}).get('expiryDate', product['expiryDate']),
                'online': (readback or {}).get('online', product['allocateOnline']),
                'published': bool((readback or {}).get('published', False)),
                'imageVerified': image_verified,
                'adminUrl': ADMIN_URL,
                'storeUrl': STORE_URL,
                'searchKeyword': derive_search_keyword((readback or {}).get('name', name)),
                'backupPath': backup_path,
            }
        else:
            image_verified = remote_result.get('imageSha') == upload_sha
            summary = {
                'ok': True,
                'action': 'dry-run',
                'productId': remote_result.get('productId'),
                'name': name,
                'quantity': product['quantity'],
                'unit': unit,
                'price': product['price'],
                'expiryDate': product['expiryDate'],
                'online': product['allocateOnline'],
                'published': product['publishNow'],
                'imageVerified': image_verified,
                'adminUrl': ADMIN_URL,
                'storeUrl': STORE_URL,
                'searchKeyword': derive_search_keyword(name),
                'backupPath': None,
                'wouldCreate': remote_result.get('wouldCreate'),
                'duplicateOf': remote_result.get('duplicateOf'),
                'markerExists': remote_result.get('markerExists'),
                'identity': remote_result.get('identity'),
            }

        print(json.dumps(summary, ensure_ascii=False))
        return 0
    except IntakeError as err:
        if raw_manifest is not None and not dry_run:
            failed_doc = dict(raw_manifest)
            failed_doc['status'] = 'failed'
            failed_doc['blocker'] = err.message
            try:
                atomic_write_json(manifest_path, failed_doc)
            except OSError:
                pass
        print(json.dumps({
            'ok': False,
            'action': 'dry-run' if dry_run else 'create',
            'code': err.code,
            'message': err.message,
            'backupPath': backup_path,
        }, ensure_ascii=False))
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='shop_intake.py',
        description='Shop Suite Telegram product intake local wrapper.',
    )
    sub = parser.add_subparsers(dest='command', required=True)

    p_find = sub.add_parser('find', help='Search products on the server by keyword.')
    p_find.add_argument('keyword', help='Product name keyword to search for.')

    p_create = sub.add_parser('create', help='Create a product from a local manifest.')
    p_create.add_argument('manifest', help='Path to local manifest JSON file.')
    p_create.add_argument('--dry-run', action='store_true', help='Validate and simulate without writing or backing up.')

    p_readback = sub.add_parser('readback', help='Read back a product by productId.')
    p_readback.add_argument('product_id', help='Product ID to read back.')

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == 'find':
        return cmd_find(args.keyword)
    if args.command == 'create':
        return cmd_create(args.manifest, dry_run=args.dry_run)
    if args.command == 'readback':
        return cmd_readback(args.product_id)
    return 1


if __name__ == '__main__':
    sys.exit(main())
