// AI 提案 → 使用者確認卡 → 逐項/全部同意後套用（personal-habits 模式）
// 模式：AI 在回覆文字尾端附多個 ```json {"action","payload"} ``` 區塊；
// 前端解析、用既有表單的同一套 normalize 驗證、渲染確認卡；使用者按下才寫入。
// 本檔為可複製的模板，函式名依專案調整。

export const AI_ACTIONS = new Set([
  "add_item",        // payload 含新物件欄位
  "update_item",     // payload: { target: 現有名稱/id, ...只放要改的欄位 }
  "set_setting"      // payload: { key 值 }
]);

// 1) 解析：抓出所有 json 區塊，非法 action 直接略過
export function parseActions(text) {
  const out = [];
  for (const match of String(text || "").matchAll(/```json\s*([\s\S]*?)```/g)) {
    let obj;
    try { obj = JSON.parse(match[1]); } catch { continue; }
    if (!obj || typeof obj !== "object" || !AI_ACTIONS.has(obj.action)) continue;
    if (!obj.payload || typeof obj.payload !== "object") continue;
    out.push({ action: obj.action, payload: obj.payload });
  }
  return out;
}

// 2) 驗證：與手動表單共用同一套 normalize（clamp/型別檢查），AI 不能繞過規則。
//    update 型草案：undefined 欄位不覆蓋；target 以 id 或名稱找現有項目；回傳 targetId 與差異摘要。
function definedFields(payload, keys) {
  const out = {};
  for (const k of keys) {
    if (payload[k] !== undefined && payload[k] !== null && payload[k] !== "") out[k] = payload[k];
  }
  return out;
}

// validateAction(action, payload, currentState) -> { normalized, summary, targetId? }
//   summary 為人類可讀單行（update 要顯示 old → new 差異）。
// applyAction(prevState, action, normalized, targetId) -> { state, events }
//   add 型要擋重複同名；update 型以 targetId 找 index。

// 3) UI：訊息物件 { role:"bot", text(已剝除json), proposals:[{action,payload,summary,targetId,done}] }
export function renderProposalCards(msg, msgIndex) {
  if (!msg.proposals?.length) return "";
  const pending = msg.proposals.filter((p) => !p.done).length;
  const cards = msg.proposals.map((p, i) => `
    <div class="proposal-card ${p.done ? "is-done" : ""}">
      <p class="proposal-title">${p.done ? "✅ 已建立" : `📋 草案 ${i + 1}`}</p>
      <p class="proposal-summary">${escapeHtml(p.summary)}</p>
      ${p.done ? "" : `<div class="proposal-actions">
        <button data-apply="${msgIndex}:${i}">同意</button></div>`}
    </div>`).join("");
  const all = pending > 1
    ? `<button class="apply-all" data-apply-all="${msgIndex}">✨ 全部同意（${pending} 項）</button>` : "";
  return `<div class="proposal-group">${cards}${all}</div>`;
}

// 4) 套用：逐筆走與手動操作相同的 applyMutation（驗證→套用→persist→音效）。
//    全部同意時逐筆套、失敗不中斷、最後 toast 成功數。done 卡不再可按。
