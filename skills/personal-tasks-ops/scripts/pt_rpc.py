#!/usr/bin/env python3
"""personal-tasks stdio-proxy JSON-RPC helper（MCP 工具未載入時的替代路徑）。

用法：
  pt_rpc.py views                               # 列出 tags / projects（id、parentId、count）
  pt_rpc.py tasks                               # 傾印全部任務（id / status / title / tags，自動翻頁）
  pt_rpc.py tagview <tag名稱>                    # 查某標籤視圖下的任務
  pt_rpc.py addtag <task_id> <tag> [<tag>…]      # 併入新標籤（保留原有；tags 是整串取代，此命令已安全合併）
  pt_rpc.py setparent <tag名稱> <父tag名稱>       # 把標籤掛到父標籤下（tag 階層）

注意：各工具參數若與此腳本假設不符，以 tools/list 回傳的 schema 為準。
"""
import json
import subprocess
import sys
import time

PROXY = "/Users/leegary/.hermes/scripts/pt_mcp_stdio_proxy.py"


class Rpc:
    """逐行讀 stdout、以請求 id 配對回應（proxy 會輸出 token refreshed 等非 JSON 行）。"""

    def __init__(self):
        self.proc = subprocess.Popen(
            ["python3", PROXY], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True)
        self.next_id = 0

    def call(self, method, params=None):
        self.next_id += 1
        rid = self.next_id
        msg = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("proxy closed stream")
            try:
                obj = json.loads(line)
            except Exception:
                continue  # 非 JSON 行（如 token refreshed），略過
            if obj.get("id") == rid:
                if "error" in obj:
                    raise RuntimeError(f"{method}: {obj['error']}")
                return obj["result"]

    def tcall(self, name, args):
        """tools/call 並解開雙層 JSON（result.content[0].text 是字串）。"""
        r = self.call("tools/call", {"name": name, "arguments": args})
        return json.loads(r["content"][0]["text"])

    def close(self):
        self.proc.kill()


def main():
    rpc = Rpc()
    try:
        rpc.call("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                "clientInfo": {"name": "pt_rpc", "version": "1"}})
        rpc.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        rpc.proc.stdin.flush()

        cmd = sys.argv[1] if len(sys.argv) > 1 else "views"

        if cmd == "views":
            v = rpc.tcall("list_views", {})
            for x in v.get("tags", []):
                print(f"tag | {x['name']} | id={x['id']} | parent={x.get('parentId', '')} | count={x.get('count')}")
            for x in v.get("projects", []):
                print(f"project | {x['name']} | id={x['id']} | count={x.get('count')}")

        elif cmd == "tasks":
            cursor = None
            while True:
                args = {"view": "all", "limit": 100}
                if cursor:
                    args["cursor"] = cursor
                page = rpc.tcall("query_tasks", args)
                for t in page.get("tasks", []):
                    print(json.dumps({"id": t["id"], "status": t.get("status"),
                                      "title": t.get("title"), "tags": t.get("tags")},
                                     ensure_ascii=False))
                cursor = page.get("next_cursor")
                if not cursor or not page.get("tasks"):
                    break

        elif cmd == "tagview":
            name = sys.argv[2]
            for t in rpc.tcall("query_tasks", {"view": "tag", "view_name": name,
                                               "limit": 100}).get("tasks", []):
                print(t["id"], "|", t.get("status"), "|", t.get("title"))

        elif cmd == "addtag":
            task_id, new_tags = sys.argv[2], sys.argv[3:]
            cur = rpc.tcall("get_task", {"task_id": task_id})
            task = cur.get("task", cur)  # 相容 {"task":{...}} 與裸任務物件兩種回傳
            merged = list(dict.fromkeys(task.get("tags", []) + new_tags))
            res = rpc.tcall("update_task", {
                "task_id": task_id, "tags": merged,
                "client_mutation_id": f"ptrpc-{task_id[:8]}-{int(time.time())}"})
            print(json.dumps(res.get("task", {}).get("tags", merged), ensure_ascii=False))

        elif cmd == "setparent":
            name, parent = sys.argv[2], sys.argv[3]
            v = rpc.tcall("list_views", {})
            ids = {x["name"]: x["id"] for x in v.get("tags", [])}
            rpc.tcall("update_taxonomy_item", {
                "type": "tag", "item_id": ids[name], "parent_id": ids[parent],
                "client_mutation_id": f"ptrpc-{abs(hash(name)) % 10**8}-{int(time.time())}"})
            print("OK", name, "->", parent)

        else:
            sys.exit(__doc__)
    finally:
        rpc.close()


if __name__ == "__main__":
    main()
