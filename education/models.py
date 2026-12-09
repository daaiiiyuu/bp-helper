"""
Quiz 題庫的資料結構。

題目放在資料庫裡（而不是寫死在程式），
衛教人員可以直接從 /admin 後台新增或修改題目。
預設題庫（30 題）寫在 migrations/0002_seed_quiz.py；已經建好的資料庫由 0003_refresh_quiz.py 更新。

圖片（從後台上傳）：
  Question.image — 題目的配圖（選填），顯示在題目下方
  StepImage      — 替換某個衛教主題某一頁的示意圖；刪掉就恢復成原本的 SVG 示意圖
上傳的檔案存在 MEDIA_ROOT（專案的 media/ 資料夾），不會進 GitHub。
"""
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models

from .images import shrink_field

# ---- 上傳圖片的限制 ----
MAX_IMAGE_MB = 5
IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "webp", "gif"]  # 不收 SVG：SVG 裡可以藏 JavaScript


def validate_image_size(file):
    if file.size > MAX_IMAGE_MB * 1024 * 1024:
        raise ValidationError(f"圖片太大了（{file.size / 1024 / 1024:.1f} MB），請小於 {MAX_IMAGE_MB} MB")


IMAGE_VALIDATORS = [FileExtensionValidator(IMAGE_EXTENSIONS), validate_image_size]
IMAGE_HELP = f"JPG／PNG／WebP／GIF，最大 {MAX_IMAGE_MB} MB；上傳後會自動縮成手機適合的大小（長邊 1200 像素），並去掉照片裡的拍攝地點"


class Question(models.Model):
    order = models.PositiveSmallIntegerField("題號", unique=True)
    text = models.CharField("題目", max_length=200)
    explanation = models.TextField("解說（答錯時顯示）")
    tip = models.CharField("小提醒", max_length=200, blank=True)
    # 答錯時「返回重新複習」要跳到哪個衛教主題（對應 content.TOPICS 的 slug）
    topic_slug = models.CharField("相關衛教主題", max_length=30, blank=True,
                                  help_text="prepare、posture、722、steps 或 record；答錯時「返回重新複習」會連到這個主題")
    # 題庫出處（組員整理：6 類 × 5 題），答題後顯示在解說下面
    category = models.CharField("類別", max_length=20, blank=True,
                                help_text="例如：量測前、量測姿勢、量測習慣、紀錄與判讀、迷思與照護、生活習慣")
    source_title = models.CharField("資料來源名稱", max_length=60, blank=True,
                                    help_text="答題後顯示，例如：國健署｜722量測原則")
    source_url = models.URLField("資料來源網址", max_length=300, blank=True)
    source_note = models.CharField("來源備註", max_length=100, blank=True,
                                   help_text="例如：這題是本專題的設計建議，不是臨床指引")
    image = models.ImageField("題目圖片（選填）", upload_to="quiz/", blank=True,
                              validators=IMAGE_VALIDATORS, help_text=IMAGE_HELP)
    image_alt = models.CharField("圖片說明（選填）", max_length=100, blank=True,
                                 help_text="給看不到圖的人（例如用螢幕報讀）知道圖片在畫什麼")

    class Meta:
        ordering = ["order"]
        verbose_name = "測驗題目"
        verbose_name_plural = "測驗題目"

    def __str__(self):
        return f"Q{self.order}. {self.text}"

    def save(self, *args, **kwargs):
        shrink_field(self)   # 新上傳的圖先縮小（見 education/images.py）
        super().save(*args, **kwargs)

    @property
    def correct_choice(self):
        return self.choices.filter(is_correct=True).first()


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices")
    label = models.CharField("選項代號", max_length=1)  # A / B / C / D
    text = models.CharField("選項內容", max_length=100)
    is_correct = models.BooleanField("正確答案", default=False)

    class Meta:
        ordering = ["label"]
        verbose_name = "選項"
        verbose_name_plural = "選項"

    def __str__(self):
        return f"{self.label}. {self.text}"


class StepImage(models.Model):
    """
    替換衛教主題某一頁的示意圖。
    衛教文字仍在 education/content.py；這裡只存「哪個主題第幾頁要換成哪張圖」。
    """
    topic_slug = models.CharField("衛教主題", max_length=30)
    step = models.PositiveSmallIntegerField("第幾頁")
    image = models.ImageField("圖片", upload_to="steps/", validators=IMAGE_VALIDATORS, help_text=IMAGE_HELP)
    alt = models.CharField("圖片說明（選填）", max_length=100, blank=True,
                           help_text="給看不到圖的人知道圖片在畫什麼；沒填就用該頁標題")
    updated_at = models.DateTimeField("更新時間", auto_now=True)

    class Meta:
        ordering = ["topic_slug", "step"]
        constraints = [models.UniqueConstraint(fields=["topic_slug", "step"], name="one_image_per_step")]
        verbose_name = "衛教圖片"
        verbose_name_plural = "衛教圖片"

    def __str__(self):
        return self.page_label

    @property
    def page_label(self):
        from .content import TOPIC_BY_SLUG
        topic = TOPIC_BY_SLUG.get(self.topic_slug)
        if topic is None or not 1 <= self.step <= len(topic["steps"]):
            return f"{self.topic_slug} 第 {self.step} 頁（找不到這一頁）"
        return f"{topic['title']}｜第 {self.step} 頁：{topic['steps'][self.step - 1]['title']}"

    def save(self, *args, **kwargs):
        shrink_field(self)   # 新上傳的圖先縮小（見 education/images.py）
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        # 刪除紀錄時一併刪掉硬碟上的圖檔，避免 media/ 越堆越多
        storage, name = self.image.storage, self.image.name
        super().delete(*args, **kwargs)
        if name:
            storage.delete(name)
