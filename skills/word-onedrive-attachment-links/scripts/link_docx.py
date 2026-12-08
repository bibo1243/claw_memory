"""將已確認的 HTTPS 分享網址嵌入既有 DOCX，保留未修改的 ZIP 成員。"""
import argparse
import copy
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P = 'http://schemas.openxmlformats.org/package/2006/relationships'
NS = {'w': W}
q = lambda name: '{' + W + '}' + name

def text(node):
    return ''.join(node.xpath('.//w:t/text()', namespaces=NS))

def slice_run(run, value, linked=False):
    result = copy.deepcopy(run)
    for child in list(result):
        if child.tag != q('rPr'):
            result.remove(child)
    if linked:
        props = result.find(q('rPr'))
        if props is None:
            props = E.Element(q('rPr'))
            result.insert(0, props)
        for tag in ('color', 'u'):
            for child in props.findall(q(tag)):
                props.remove(child)
        E.SubElement(props, q('color'), {q('val'): '0563C1'})
        E.SubElement(props, q('u'), {q('val'): 'single'})
    t = E.SubElement(result, q('t'))
    t.text = value
    t.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    return result

def patch(source, mapping_path, output):
    source, output = Path(source), Path(output)
    if source.resolve() == output.resolve() or output.exists():
        raise ValueError('請使用尚不存在的不同輸出檔名')
    mapping = json.loads(Path(mapping_path).read_text())
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError('需要非空白的附件文字與 HTTPS 網址對照表')
    for label, url in mapping.items():
        if not isinstance(label, str) or not label or not isinstance(url, str):
            raise ValueError('附件文字及網址均須為非空白字串')
        u = urlsplit(url)
        if u.scheme != 'https' or not u.netloc:
            raise ValueError('附件必須使用已核對的 HTTPS 分享網址')
    pattern = re.compile('|'.join(re.escape(k) + r'(?!\d)' for k in sorted(mapping, key=len, reverse=True)))
    with ZipFile(source) as z:
        infos = z.infolist()
        data = {i.filename: z.read(i) for i in infos}
    doc = E.fromstring(data['word/document.xml'])
    rels = E.fromstring(data['word/_rels/document.xml.rels'])
    original_text = text(doc)
    original_nums = [E.tostring(n) for n in doc.findall('.//' + q('numPr'))]
    ids = {r.get('Id') for r in rels}
    counts = dict.fromkeys(mapping, 0)
    for para in doc.findall('.//' + q('p')):
        # 只處理本段文字；不把巢狀文字方塊內文和外段混合。
        nodes = [t for t in para.findall('.//' + q('t')) if next(t.iterancestors(q('p'))) is para]
        values = ''.join(t.text or '' for t in nodes)
        for match in reversed(list(pattern.finditer(values))):
            nodes = [t for t in para.findall('.//' + q('t')) if next(t.iterancestors(q('p'))) is para]
            offsets, cursor = [], 0
            for t in nodes:
                offsets.append((cursor, cursor + len(t.text or ''), t))
                cursor += len(t.text or '')
            touched = [(a, b, t) for a, b, t in offsets if a < match.end() and b > match.start()]
            runs = [t.getparent() for _, _, t in touched]
            if not runs or len({id(x) for x in runs}) != len(runs):
                raise ValueError('附件範圍含複雜文字節點，請精準處理')
            for run in runs:
                if run.tag != q('r') or run.getparent() is not para or any(c.tag not in {q('rPr'), q('t')} for c in run) or len(run.findall(q('t'))) != 1:
                    raise ValueError('附件範圍涉及既有連結、欄位、修訂或複雜 XML，停止輸出')
            indexes = [para.index(run) for run in runs]
            if indexes != list(range(indexes[0], indexes[0] + len(indexes))):
                raise ValueError('附件範圍跨過書籤或其他 XML，停止輸出')
            rid_number = 1
            while 'rIdAttachment' + str(rid_number) in ids:
                rid_number += 1
            rid = 'rIdAttachment' + str(rid_number)
            ids.add(rid)
            E.SubElement(rels, '{' + P + '}Relationship', Id=rid, Type=R + '/hyperlink', Target=mapping[match.group()], TargetMode='External')
            hyperlink = E.Element(q('hyperlink'), {'{' + R + '}id': rid})
            for a, b, t in touched:
                hyperlink.append(slice_run(t.getparent(), (t.text or '')[max(0, match.start()-a):min(b-a, match.end()-a)], True))
            before = (touched[0][2].text or '')[:match.start()-touched[0][0]]
            after = (touched[-1][2].text or '')[match.end()-touched[-1][0]:]
            insertion = []
            if before:
                insertion.append(slice_run(runs[0], before))
            insertion.append(hyperlink)
            if after:
                insertion.append(slice_run(runs[-1], after))
            for run in runs:
                para.remove(run)
            for i, node in enumerate(insertion):
                para.insert(indexes[0] + i, node)
            counts[match.group()] += 1
            # 同段有多個待連結文字時，從尾端處理；較前段節點仍保持原位置。
    if any(v == 0 for v in counts.values()):
        raise ValueError('找不到附件文字：' + ', '.join(k for k, v in counts.items() if not v))
    assert text(doc) == original_text, '正文文字發生非預期變更'
    assert [E.tostring(n) for n in doc.findall('.//' + q('numPr'))] == original_nums, '大綱發生變更'
    data['word/document.xml'] = E.tostring(doc, xml_declaration=True, encoding='UTF-8', standalone=True)
    data['word/_rels/document.xml.rels'] = E.tostring(rels, xml_declaration=True, encoding='UTF-8', standalone=True)
    with output.open('xb') as handle, ZipFile(handle, 'w', ZIP_DEFLATED) as z:
        for info in infos:
            z.writestr(info, data[info.filename])
    with ZipFile(output) as z:
        assert z.testzip() is None
    print(json.dumps({'output': str(output.resolve()), 'counts': counts, 'hyperlinks_added': sum(counts.values())}, ensure_ascii=False))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('mapping')
    parser.add_argument('output')
    a = parser.parse_args()
    patch(a.source, a.mapping, a.output)
