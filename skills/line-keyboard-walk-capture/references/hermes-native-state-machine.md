# Hermes 原生走訪：版本 2026-09-13.3

本檔取代先前逐步 Tab/Home/Down 與右鍵複製狀態機。完整規則只保留在上一層 SKILL.md，避免重複文件互相衝突。

唯一入口：`scripts/line_review_batch.py`。Hermes 透過 terminal 一次啟動它，程序內使用既有 CuaDriverBackend，固定主視窗、建立最多 15 個候選、檢查草稿、整段複製、逐筆保存、離線時間篩選。不得同時手動使用 computer_use 操作 LINE。

錯誤就是本次失敗證據；不要臨場改規則或將標記 prepared、一次截圖、單則右鍵複製當成學會走訪。時間與內容完整性須依 result.json、原始文字與 window 檔核對。
