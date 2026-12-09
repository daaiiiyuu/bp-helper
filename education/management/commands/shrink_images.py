"""
把「已經上傳過」的衛教圖片、題目圖片縮小（新上傳的圖會自動縮，不用跑這個）。

    python manage.py shrink_images            # 縮小並換掉原檔
    python manage.py shrink_images --dry-run  # 只列出會處理哪些、目前多大

規則同 education/images.py：長邊最多 1200 像素、存成 WebP、去掉 EXIF（含拍攝地點）。
已經是縮好的檔案（.webp 而且長邊不超過 1200）會跳過。
"""
from django.core.management.base import BaseCommand
from PIL import Image

from education.images import MAX_SIDE, shrink
from education.models import Question, StepImage


def _needs_work(field):
    if not field.name.lower().endswith(".webp"):
        return True
    try:
        with field.storage.open(field.name) as f:
            return max(Image.open(f).size) > MAX_SIDE
    except Exception:
        return False


class Command(BaseCommand):
    help = "把已上傳的衛教圖片、題目圖片縮小成適合手機的大小"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="只列出，不修改")

    def handle(self, *args, dry_run=False, **opts):
        before = after = done = 0
        items = [(o, f"衛教圖片 {o}") for o in StepImage.objects.exclude(image="")]
        items += [(o, f"題目圖片 Q{o.order}") for o in Question.objects.exclude(image="")]
        for obj, label in items:
            field = obj.image
            if not field.storage.exists(field.name):
                self.stdout.write(self.style.WARNING(f"找不到檔案，跳過：{label}（{field.name}）"))
                continue
            size = field.storage.size(field.name)
            if not _needs_work(field):
                self.stdout.write(f"已經是縮好的：{label}（{size / 1024:.0f} KB）")
                continue
            if dry_run:
                self.stdout.write(f"會縮小：{label}（目前 {size / 1024:.0f} KB）")
                continue
            with field.storage.open(field.name) as f:
                smaller = shrink(f)
            if smaller is None:
                self.stdout.write(f"不處理（動畫 GIF 或讀不出來）：{label}")
                continue
            old_name = field.name
            field.save(smaller.name, smaller, save=False)
            type(obj).objects.filter(pk=obj.pk).update(image=field.name)   # 不觸發 save()，避免重複縮
            field.storage.delete(old_name)
            new_size = field.storage.size(field.name)
            before, after, done = before + size, after + new_size, done + 1
            self.stdout.write(self.style.SUCCESS(
                f"✓ {label}：{size / 1024:.0f} KB → {new_size / 1024:.0f} KB"))
        if done:
            self.stdout.write(self.style.SUCCESS(
                f"完成 {done} 張，共 {before / 1024 / 1024:.1f} MB → {after / 1024 / 1024:.2f} MB"))
        elif not dry_run:
            self.stdout.write("沒有需要縮小的圖片")
