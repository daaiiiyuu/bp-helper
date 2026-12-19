"""
PWA（加到手機主畫面）需要的三個網址：
  /manifest.webmanifest — App 名稱、圖示、全螢幕設定
  /sw.js                — Service Worker；必須放在網站最上層路徑，才能管理整個網站
  /offline/             — 沒有網路時顯示的頁面
"""
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import never_cache


def manifest(request):
    data = {
        "name": "血壓小幫手",
        "short_name": "血壓小幫手",   # 手機主畫面圖示下面的名字（太長會被截斷，5 個字剛好）
        "description": "居家血壓量測衛教與紀錄：學會 722 正確量法，記錄每天的血壓",
        "lang": "zh-Hant-TW",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        # 從主畫面打開時，Android 會用這個顏色＋圖示顯示啟動畫面；用品牌色，不要接近白色（看起來像當掉）
        "background_color": "#0e7c80",
        "theme_color": "#0e7c80",
        "icons": [
            {"src": static("icons/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("icons/icon-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("icons/maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return JsonResponse(data, content_type="application/manifest+json",
                        json_dumps_params={"ensure_ascii": False})


@never_cache
def service_worker(request):
    js = (settings.BASE_DIR / "static" / "sw.js").read_text(encoding="utf-8")
    return HttpResponse(js, content_type="application/javascript; charset=utf-8")


def offline(request):
    return render(request, "education/offline.html")
