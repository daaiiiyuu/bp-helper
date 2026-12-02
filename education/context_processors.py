"""
底部導覽列目前要亮哪一格（首頁／學習／量血壓／紀錄／我的）
依網址的 app 與名稱判斷，讓每個 Template 不用自己處理。
"""

import os

from django.conf import settings

CSS_FILE = os.path.join(settings.BASE_DIR, "static", "css", "site.css")

LEARN = {"topics", "topic", "topic_step", "quiz_start", "quiz_question", "quiz_result", "checklist", "qr"}


def nav(request):
    match = getattr(request, "resolver_match", None)
    if match is None:
        return {"nav_active": ""}
    ns, name = match.namespace, match.url_name
    if ns == "education":
        active = "learn" if name in LEARN else "home"
    elif ns == "records":
        active = "record" if name == "create" else "records"
    elif ns == "accounts":
        active = "me"
    else:
        active = ""
    return {"nav_active": active}


def static_version(request):
    """
    CSS 網址後面加上檔案修改時間（site.css?v=1764650000）。
    CSS 一更新網址就變，瀏覽器一定會重新下載，不會拿舊的快取配新版網頁而「版面跑掉」。
    """
    try:
        v = int(os.path.getmtime(CSS_FILE))
    except OSError:
        v = 0
    return {"static_v": v}
