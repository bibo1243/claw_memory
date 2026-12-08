from __future__ import annotations

from pathlib import Path
from typing import Any


async def close_obstructing_overlays(page) -> dict[str, Any]:
    """Close date pickers and similar floating widgets before evidence screenshots."""
    try:
        await page.keyboard.press("Escape")
    except Exception:
        pass

    try:
        result = await page.evaluate(
            """() => {
                const hidden = [];
                const clean = (value) => (value || '').replace(/\\s+/g, ' ').trim();
                const looksLikeDatePopup = (el) => {
                    const text = clean(el.innerText || el.textContent || '');
                    const cls = String(el.className || '');
                    const id = String(el.id || '');
                    const marker = `${cls} ${id}`;
                    const dateClass = /datepicker|datetimepicker|ui-datepicker|daterangepicker|flatpickr|calendar-table|bootstrap-datetimepicker/i.test(marker);
                    const monthText = /\\d{4}|一月|二月|三月|四月|五月|六月|七月|八月|九月|十月|十一月|十二月|January|February|March|April|May|June|July|August|September|October|November|December/.test(text);
                    const weekdayText = /日\\s*一\\s*二\\s*三\\s*四\\s*五\\s*六|Sun|Mon|Tue|Wed|Thu|Fri|Sat/.test(text);
                    return dateClass || (monthText && weekdayText && text.length < 900);
                };
                const visible = (el) => {
                    const rect = el.getBoundingClientRect();
                    const style = getComputedStyle(el);
                    return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden';
                };

                try { window.$?.datepicker?._hideDatepicker?.(); } catch (_) {}
                try { window.$?.('.datepicker, .datetimepicker, .ui-datepicker, .bootstrap-datetimepicker-widget, .daterangepicker, .flatpickr-calendar').hide(); } catch (_) {}
                try { document.activeElement?.blur?.(); } catch (_) {}

                Array.from(document.querySelectorAll('body *')).forEach((el) => {
                    if (!visible(el) || !looksLikeDatePopup(el)) return;
                    const style = getComputedStyle(el);
                    const z = Number(style.zIndex);
                    const floating = ['absolute', 'fixed'].includes(style.position) || Number.isFinite(z) && z >= 100;
                    if (!floating) return;
                    hidden.push({
                        tag: el.tagName,
                        id: el.id || '',
                        className: String(el.className || '').slice(0, 120),
                        text: clean(el.innerText || el.textContent || '').slice(0, 120),
                    });
                    el.setAttribute('data-aurora-screenshot-hidden', '1');
                    el.style.setProperty('display', 'none', 'important');
                    el.style.setProperty('visibility', 'hidden', 'important');
                    el.style.setProperty('pointer-events', 'none', 'important');
                });

                document.body.click();
                window.scrollBy(0, 1);
                window.scrollBy(0, -1);
                return { hiddenCount: hidden.length, hidden };
            }"""
        )
    except Exception as exc:
        result = {"error": str(exc), "hiddenCount": 0, "hidden": []}

    try:
        await page.wait_for_timeout(350)
    except Exception:
        pass
    return result


async def safe_screenshot(page, path: str | Path, *, full_page: bool = True, **kwargs):
    await close_obstructing_overlays(page)
    return await page.screenshot(path=str(path), full_page=full_page, **kwargs)
