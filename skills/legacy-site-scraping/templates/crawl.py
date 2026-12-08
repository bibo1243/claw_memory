#!/usr/bin/env python3
"""舊式靜態網站全站爬取模板 — 實戰驗證於 minlun.org.tw《論語講要》23 頁全書
改 BASE、PAGES、導覽詞後即可用。輸出: content/*.txt (UTF-8)"""
import re
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://example.org/book/"
OUT = Path(__file__).parent / "content"
OUT.mkdir(exist_ok=True)

# 從索引頁整理出的頁面清單：(頁代碼, 說明)
PAGES = [
    ("00", "目錄"), ("01", "序"), ("02", "開卷語"),
    *[(f"03-{i:02d}", f"上論 {i:02d}") for i in range(1, 11)],
    *[(f"04-{i:02d}", f"下論 {i:02d}") for i in range(1, 11)],
]


class TextExtractor(HTMLParser):
    """取 <p> 段落文字。
    關鍵: 遇新 <p> start tag 即 flush 前一段 —— FrontPage 的 <p> 常無 </p>，
    等關閉標籤會抽出零段落。"""

    SKIP = {"script", "style", "title"}

    def __init__(self):
        super().__init__()
        self.paras = []
        self.cur = None
        self.skip_depth = 0
        self.in_p = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        elif tag == "p":
            self._flush()
            self.in_p += 1
            self.cur = []

    def _flush(self):
        if self.cur is not None:
            text = "".join(self.cur)
            text = re.sub(r"[ \t\r\n]+", " ", text).strip()
            text = re.sub(r"\u3000+", "\u3000", text).strip()
            if text and text != "\u3000":
                self.paras.append(text)
        self.cur = None

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth:
            self.skip_depth -= 1
        elif tag == "p" and self.in_p:
            self.in_p = 0
            self._flush()

    def handle_data(self, data):
        if self.in_p and self.skip_depth == 0 and self.cur is not None:
            self.cur.append(data)

    def handle_entityref(self, name):
        if self.in_p and self.cur is not None:
            self.cur.append({"nbsp": " ", "amp": "&", "lt": "<", "gt": ">"}.get(name, ""))

    def handle_charref(self, name):
        if self.in_p and self.cur is not None:
            try:
                self.cur.append(chr(int(name)))
            except ValueError:
                pass


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def decode_smart(raw):
    """meta charset 會說謊（宣告 big5 實為 utf-8，同站混用）。
    UTF-8 strict 解 Big5 位元組幾乎必失敗 → 先試 utf-8，失敗即 big5。
    注意: 反方向（big5 解 utf-8）不報錯、只產生無聲假字，故順序不能顛倒；
    也不要用 U+FFFD 計數驗證 Big5 結果。"""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("big5", errors="replace")


def main():
    ok, fail = [], []
    for pid, label in PAGES:
        url = f"{BASE}{pid}.htm"
        try:
            html = decode_smart(fetch(url))
        except Exception as e:
            print(f"[FAIL] {pid}: {e}")
            fail.append(pid)
            continue
        p = TextExtractor()
        p.feed(html)
        nav_words = ("回目錄", "下一頁", "上一頁", "下一篇", "上一篇")
        body = [t for t in p.paras if not any(w in t and len(t) < 15 for w in nav_words)]
        out = OUT / f"{pid}.txt"
        out.write_text("\n\n".join(body), encoding="utf-8")
        ok.append((pid, len(body)))
        print(f"[OK] {pid} ({label}): {len(body)} 段, {out.stat().st_size} bytes")
        time.sleep(0.6)  # 禮貌限速
    print(f"\n完成: {len(ok)} 頁, 失敗: {fail or '無'}")


if __name__ == "__main__":
    main()
