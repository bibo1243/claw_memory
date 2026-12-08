#!/bin/bash
# 取消排班範例腳本
# 取消「份兒家-保育股」2026/02/12 - 2026/03/11 的所有排班

# 請替換為實際的員工資料
EMPLOYEES=(
    "員工A(101)::0000000001"
    "員工B(102)::0000000002"
    "員工C(103)::0000000003"
    "員工D(104)::0000000004"
    "員工E(105)::0000000005"
)

# 構建命令
CMD="python3 $(dirname "$0")/cancel_schedule_range.py \
    --start-date 20260212 \
    --end-date 20260311 \
    --group '份兒家-保育股'"

# 添加所有員工
for emp in "${EMPLOYEES[@]}"; do
    CMD="$CMD --employee '$emp'"
done

# 添加截圖路徑
CMD="$CMD --screenshot artifacts/screenshots/cancel_20260212_20260311.png"

echo "執行命令:"
echo "$CMD"
echo ""

# 執行
eval $CMD
