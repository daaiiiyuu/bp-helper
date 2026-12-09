"""
後台：測驗題目（含選項、題目圖片）、衛教圖片
"""
from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet
from django.utils.html import format_html

from .content import TOPICS
from .models import Choice, Question, StepImage


def thumbnail(image, size=120):
    """後台列表與編輯頁的圖片預覽"""
    if not image:
        return "—"
    return format_html('<img src="{}" style="max-width:{}px;max-height:{}px;border-radius:6px">',
                       image.url, size, size)


# ------------------------------------------------------------------
# 測驗題目
# ------------------------------------------------------------------
class OneCorrectChoiceFormSet(BaseInlineFormSet):
    """存檔前檢查：至少 2 個選項，而且剛好 1 個正確答案"""

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        kept = [f for f in self.forms
                if f.cleaned_data and not f.cleaned_data.get("DELETE", False)]
        if len(kept) < 2:
            raise ValidationError("每題至少要有 2 個選項")
        correct = sum(1 for f in kept if f.cleaned_data.get("is_correct"))
        if correct != 1:
            raise ValidationError(f"每題要剛好勾 1 個正確答案（現在勾了 {correct} 個）")


class ChoiceInline(admin.TabularInline):
    model = Choice
    formset = OneCorrectChoiceFormSet
    extra = 0
    min_num = 2
    fields = ("label", "text", "is_correct")


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("order", "text", "category", "source_title", "has_image")
    list_display_links = ("order", "text")
    list_filter = ("category", "source_title", "topic_slug")
    search_fields = ("text", "explanation")
    ordering = ("order",)
    inlines = [ChoiceInline]
    readonly_fields = ("image_preview",)
    fieldsets = (
        (None, {"fields": ("order", "text", "topic_slug")}),
        ("答題後的說明", {"fields": ("explanation", "tip")}),
        ("出處", {
            "fields": ("category", "source_title", "source_url", "source_note"),
            "description": "答題後會顯示「資料來源」連結。題目內容要有可查證的出處；"
                           "如果是本專題自己的設計建議，請在備註寫清楚，不要寫成醫療指引。",
        }),
        ("題目圖片（選填）", {
            "fields": ("image", "image_preview", "image_alt"),
            "description": "上傳後，圖片會顯示在題目下方。出題時選項順序會打亂，畫面上的選項編號 1／2／3 依位置重新編，"
                           "所以解說裡不要寫「答案是第 2 個」這種字。",
        }),
    )

    @admin.display(description="目前的圖片")
    def image_preview(self, obj):
        return thumbnail(obj.image, 240) if obj else "—"

    @admin.display(description="有圖片", boolean=True)
    def has_image(self, obj):
        return bool(obj.image)


# ------------------------------------------------------------------
# 衛教圖片：選「哪個主題的第幾頁」，上傳圖片就會替換那頁的示意圖
# ------------------------------------------------------------------
def page_choices():
    return [(f"{t['slug']}:{i}", f"{t['title']}｜第 {i} 頁：{step['title']}")
            for t in TOPICS for i, step in enumerate(t["steps"], start=1)]


class StepImageForm(forms.ModelForm):
    page = forms.ChoiceField(label="要替換哪一頁", choices=page_choices)

    class Meta:
        model = StepImage
        fields = ["page", "image", "alt"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["page"].initial = f"{self.instance.topic_slug}:{self.instance.step}"

    def clean(self):
        data = super().clean()
        page = data.get("page")
        if page:
            slug, step = page.split(":")
            self.instance.topic_slug, self.instance.step = slug, int(step)
            # 同一頁只能有一張圖
            dup = StepImage.objects.filter(topic_slug=slug, step=int(step)).exclude(pk=self.instance.pk)
            if dup.exists():
                raise ValidationError("這一頁已經有上傳過圖片了，請到列表點那一筆直接換圖")
        return data


@admin.register(StepImage)
class StepImageAdmin(admin.ModelAdmin):
    form = StepImageForm
    list_display = ("page_label", "preview", "updated_at")
    readonly_fields = ("current",)
    fields = ("page", "image", "current", "alt")

    @admin.display(description="頁面")
    def page_label(self, obj):
        return obj.page_label

    @admin.display(description="圖片")
    def preview(self, obj):
        return thumbnail(obj.image, 80)

    @admin.display(description="目前的圖片")
    def current(self, obj):
        return thumbnail(obj.image, 240) if obj and obj.pk else "—"

    def save_model(self, request, obj, form, change):
        # 換圖時刪掉舊的檔案
        if change and "image" in form.changed_data:
            old = StepImage.objects.get(pk=obj.pk).image
            super().save_model(request, obj, form, change)
            if old and old.name != obj.image.name:
                old.storage.delete(old.name)
            return
        super().save_model(request, obj, form, change)

    def delete_queryset(self, request, queryset):
        # 列表勾選批次刪除時也要刪檔案（逐筆呼叫 model 的 delete）
        for obj in queryset:
            obj.delete()
