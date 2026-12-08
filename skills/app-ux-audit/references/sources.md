# 來源、標準與平台差異

核對日期：2026-10-27。以下是本技能的官方參考來源與選用檢查，並非任何書籍的逐頁摘要，也不是完整無障礙符合性審查。門檻、平台支援或合規聲明應於執行時重新核對適用版本及例外。

## 設計心理學與易用性

- [Don Norman：《日常用品的設計》修訂版前言](https://jnd.org/preface-design-of-everyday-things-revised-edition/)：行動循環與認知、情緒的關聯，供任務卡點分析。
- [Don Norman：Emotional Design: People and Things](https://jnd.org/emotional-design-people-and-things/)：本能、行為與反思三層次，用於區分外觀感受、實際操作和產品意義。
- [Don Norman：Signifiers, Not Affordances](https://jnd.org/signifiers-not-affordances/)：區分可採取的行動與能讓人察覺該行動的線索，用於檢核入口、手勢和互動提示。
- [Nielsen Norman Group：10 Usability Heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/)：作為狀態、對應、一致、防錯、復原、記憶負擔及協助的審查框架；它們是啟發式原則，不是統一的量化及格線。
- [NN/g：How to Conduct a Heuristic Evaluation](https://www.nngroup.com/articles/how-to-conduct-a-heuristic-evaluation/)：專家走查與目標使用者研究各有用途，不能互相冒稱。

## 無障礙檢核

[WCAG 2.2 正文與符合性要求](https://www.w3.org/TR/WCAG22/#conformance-reqs) 是 Web 標準依據。只檢查以下子集，或自動掃描沒有錯誤，均不能宣稱整個 App 符合 WCAG 2.2 AA；正式符合性評估要涵蓋適用成功準則、完整頁面及完整流程等要求。

| 項目 | 適用判準與注意事項 | 一手來源 |
| --- | --- | --- |
| 文字對比 | Web AA 一般文字至少 4.5:1，大字至少 3:1；大字定義為至少 18 pt，或粗體至少 14 pt（依標準定義換算），另有附帶文字、標誌等例外。需取得實際色彩與字級。 | [1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) |
| 鍵盤操作 | Web A 原則上可用鍵盤操作；路徑本質必要等例外須確認。 | [2.1.1](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) |
| 焦點遮蔽 | Web AA 的最低要求是焦點元件不能被作者內容完全遮蔽；不是宣稱任何一點遮擋都違反此條。 | [2.4.11](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) |
| 內容重排 | 一般縱向 Web 內容於 320 CSS px 寬檢查重排；必要雙向內容等例外另核對。原生 App 使用平台大字級與視窗測試。 | [1.4.10](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html) |
| 拖曳替代 | Web AA 拖曳操作須有單一指標且不拖曳的替代，依必要性等例外判斷；只有鍵盤替代不一定滿足本條。 | [2.5.7](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html) |
| 可及認證 | Web AA 驗證流程中的認知測試須符合替代／輔助等條件；不可直接將所有密碼登入判不合規。 | [3.3.8](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html) |

## 目標尺寸不能混用單位

量測真正可操作的命中範圍及相鄰間距。CSS px、Apple pt、Android dp 與截圖的硬體像素不可直接視為相同。

| 平台／層級 | 參考值 | 判讀 |
| --- | --- | --- |
| Web WCAG 2.2 AA，2.5.8 | 24 × 24 CSS px | 間距、同頁等效操作、行內文字、未修改的原生控制、必要性等有例外，不能只看寬高判失敗。 |
| Web WCAG 2.2 AAA，2.5.5 | 44 × 44 CSS px | 屬 AAA，不能當作 AA 統一門檻；仍須查例外。 |
| Apple HIG iOS／iPadOS | 預設 44 × 44 pt；現行表列最小 28 × 28 pt | 平台指引，須併看間距、頻率與舒適度；不是跨 Apple 平台的統一要求。 |
| Apple HIG macOS | 預設 28 × 28 pt；現行表列最小 20 × 20 pt | 桌面與手機的輸入情境不同，按平台核對。 |
| Android | 建議至少 48 × 48 dp | 可擴大觸控區域而保留圖示尺寸；實測相鄰目標與誤觸。 |

來源：[W3C 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)、[W3C 2.5.5](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html)、[Apple HIG Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility)、[Android Touch target size](https://support.google.com/accessibility/android/answer/7101858?hl=en)。

原生 App 實測參考：[Apple 無障礙測試](https://developer.apple.com/documentation/accessibility/performing-accessibility-testing-for-your-app)、[系統無障礙功能測試](https://developer.apple.com/documentation/accessibility/testing-system-accessibility-features-in-your-app)。記錄 VoiceOver／TalkBack、大字級與降低動態效果的實際結果；無障礙樹檢查不等於真人輔助科技操作完成。
