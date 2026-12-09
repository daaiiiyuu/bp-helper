"""
URL Routing：分配首頁、衛教、測驗、紀錄等網址（提案第 08 頁）
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "居家量血壓小幫手｜管理後台"
admin.site.site_title = "居家量血壓小幫手 後台"
admin.site.index_title = "管理"

from education import pwa

urlpatterns = [
    # 加到主畫面（PWA）
    path("manifest.webmanifest", pwa.manifest, name="manifest"),
    path("sw.js", pwa.service_worker, name="service_worker"),
    path("offline/", pwa.offline, name="offline"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),   # 註冊／登入／登出
    path("records/", include("records.urls")),     # 血壓紀錄
    path("", include("education.urls")),           # 首頁、衛教主題、Quiz、檢查清單
]

# 後台上傳的圖片：開發模式與 demo.sh 由 Django 直接提供；正式上線時改由主機設定（見 README）
# （django.conf.urls.static 在 DEBUG=0 時什麼都不做，所以這裡直接掛 serve；serve 會擋掉 ../ 之類的路徑）
def media(request, path):
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    # 上傳的圖片檔名含內容雜湊（education/images.py），圖換了網址就會變 → 可以讓手機快取 30 天，第二次打開不用再下載
    response["Cache-Control"] = "public, max-age=2592000, immutable"
    return response


if settings.SERVE_MEDIA:
    urlpatterns += [re_path(r"^%s(?P<path>.*)$" % settings.MEDIA_URL.lstrip("/"), media)]
