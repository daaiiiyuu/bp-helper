"""
上傳圖片自動縮小：後台上傳的衛教圖片、題目圖片，存檔前先縮成適合手機看的大小。

為什麼需要：手機拍的照片常常 3～5 MB、4000 像素寬，但畫面上最多只顯示約 700 像素寬。
原圖要從我們的電腦經過 Cloudflare Tunnel 傳到觀眾手機，一張就要好幾秒。
縮小後檔案會小很多（實際縮了多少，執行 python manage.py shrink_images 會逐張列出）。

做的事：
  1. 依照片的 EXIF 方向轉正（不然直拍的照片可能會躺著）
  2. 長邊縮到最多 MAX_SIDE 像素（不放大小圖）
  3. 存成 WebP（同樣畫質檔案比 JPG 小；iPhone iOS 14 以上、Android、電腦瀏覽器都支援）
  4. 不保留 EXIF —— 照片裡可能有拍攝地點（GPS），上傳到網站前一併去掉，保護隱私
  5. 檔名加上內容的雜湊值：圖片換了，網址就跟著換，所以瀏覽器可以放心長時間快取

動畫 GIF 不處理（轉檔會失去動畫）。
"""
import hashlib
import io
from pathlib import PurePosixPath

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_SIDE = 1200      # 長邊上限（像素）：手機 3 倍螢幕顯示 400 點寬時仍清楚
QUALITY = 80         # WebP 品質：80 肉眼幾乎看不出差別


def shrink(uploaded):
    """
    傳入上傳的檔案（UploadedFile / FieldFile），回傳縮小後的 ContentFile；
    不需要處理（動畫 GIF、讀不出來）時回傳 None，保留原檔。
    """
    uploaded.seek(0)
    try:
        img = Image.open(uploaded)
        img.load()
    except Exception:
        return None
    if getattr(img, "is_animated", False):
        return None

    img = ImageOps.exif_transpose(img)
    img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=QUALITY, method=6)   # 不傳 exif=，所以 EXIF（含 GPS）不會寫進去
    data = buf.getvalue()

    stem = PurePosixPath(uploaded.name).stem[:40] or "image"
    digest = hashlib.sha1(data).hexdigest()[:10]
    return ContentFile(data, name=f"{stem}-{digest}.webp")


def shrink_field(instance, field_name="image"):
    """model.save() 前呼叫：只有「這次新上傳的檔案」才縮小，已經存好的不重複處理"""
    field = getattr(instance, field_name)
    if not field or getattr(field, "_committed", True):
        return
    smaller = shrink(field.file)
    if smaller is not None:
        field.save(smaller.name, smaller, save=False)
