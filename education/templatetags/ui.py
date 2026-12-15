"""
介面小工具：{% icon "名稱" %} 輸出線條圖示（inline SVG）

為什麼不用 emoji：emoji 在不同手機長得不一樣（iPhone、Android、Windows 各一套），
大小、顏色也無法跟著網站配色調整，和底部導覽列的線條圖示混在一起會很雜。
這裡的圖示全部是 24×24、線寬 2 的同一種畫法，顏色跟著文字顏色（currentColor）。

用法：
    {% load ui %}
    {% icon "sun" %}                 → 一般圖示（裝飾用，螢幕報讀會略過）
    {% icon "sun" css="ic-sun" %}    → 加上自訂 class（例如早上用暖色）
"""
from django import template
from django.utils.html import format_html, mark_safe

register = template.Library()

# 每個圖示是 <svg viewBox="0 0 24 24"> 裡面的內容
ICONS = {
    # 時段
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4'
           'M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "moon": '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "timer": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M10 2h4"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
    # 學習
    "book": '<path d="M2 5h6a4 4 0 0 1 4 4v12a3 3 0 0 0-3-3H2zM22 5h-6a4 4 0 0 0-4 4v12a3 3 0 0 1 3-3h7z"/>',
    "checklist": '<rect x="5" y="4" width="14" height="18" rx="2"/><path d="M9 2.5h6v3H9zM9 13.5l2 2 4-4"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.2 9.2a3 3 0 0 1 5.7 1.1c0 2-2.9 2.4-2.9 4.2"/>'
            '<path d="M12 17.5h.01"/>',
    # 紀錄、722
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18"/>',
    "printer": '<path d="M6 9V3h12v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
    "pencil": '<path d="M4 20h4L19 9a2.1 2.1 0 0 0-3-3L5 17zM14 7l3 3"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "check-circle": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16.5 9"/>',
    # 量測工具
    "camera": '<path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/>'
              '<circle cx="12" cy="13.5" r="3.5"/>',
    "bluetooth": '<path d="M7 7l10 10-5 5V2l5 5L7 17"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.6 18.9A1.4 1.4 0 0 0 5.8 21h12.4a1.4 1.4 0 0 0 1.2-2.1L14 9V3M7 15h10"/>',
    "volume": '<path d="M11 5L6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>',
    # 帳號設定
    "key": '<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.7 12.3L20 3M16 7l3 3M14 9l2 2"/>',
    "download": '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
    "text-size": '<path d="M3 18l5-12 5 12M5 14h6M15 18v-4.5a3 3 0 0 1 6 0V18M15 15.5h6"/>',
    "log-out": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
    # 其他
    "phone": '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
    "share": '<path d="M12 3v12M8 7l4-4 4 4M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/>',
    "wifi-off": '<path d="M2 2l20 20M8.5 16.5a5 5 0 0 1 7 0M5 12.6a10 10 0 0 1 5.2-2.8M19 12.6a10 10 0 0 0-2.2-1.6'
                'M2 8.8a15 15 0 0 1 4.3-2.6M22 8.8A15 15 0 0 0 10.7 5M12 20h.01"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.5h.01"/>',
    "hourglass": '<path d="M6 2h12M6 22h12M7 2v4l5 6-5 6v4M17 2v4l-5 6 5 6v4"/>',
    "heart": '<path d="M12 20.5s-7.5-4.6-9.3-9.4A5 5 0 0 1 12 7.3a5 5 0 0 1 9.3 3.8c-1.8 4.8-9.3 9.4-9.3 9.4z"/>',
}


@register.simple_tag
def icon(name, css=""):
    body = ICONS.get(name)
    if body is None:                       # 打錯名字時在開發階段就看得出來
        raise template.TemplateSyntaxError(f"沒有這個圖示：{name}")
    cls = f"ic {css}".strip()
    return format_html('<svg class="{}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{}</svg>',
                       cls, mark_safe(body))
