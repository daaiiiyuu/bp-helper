"""
URL Routing：分配首頁、衛教、測驗、紀錄等網址（提案第 08 頁）
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "居家量血壓小幫手｜管理後台"
admin.site.site_title = "居家量血壓小幫手 後台"
admin.site.index_title = "管理"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),   # 註冊／登入／登出
    path("records/", include("records.urls")),     # 血壓紀錄
    path("", include("education.urls")),           # 首頁、衛教主題、Quiz、檢查清單
]

# 開發模式（runserver）由 Django 直接提供上傳的圖片；正式上線時改由主機設定（見 README）
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
