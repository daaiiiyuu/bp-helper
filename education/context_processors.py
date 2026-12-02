"""
底部導覽列目前要亮哪一格（首頁／學習／量血壓／紀錄／我的）
依網址的 app 與名稱判斷，讓每個 Template 不用自己處理。
"""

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
