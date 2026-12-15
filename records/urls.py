from django.urls import path

from . import views

app_name = "records"

urlpatterns = [
    path("", views.record_list, name="list"),                    # ⑥ 歷史紀錄
    path("new/", views.record_create, name="create"),            # ⑤ 輸入血壓
    path("<int:pk>/edit/", views.record_edit, name="edit"),
    path("<int:pk>/delete/", views.record_delete, name="delete"),
    path("export.csv", views.export_csv, name="export"),
    path("recognize/", views.recognize_photo, name="recognize"),   # 拍照辨識血壓（回傳 JSON）
    path("reminder.ics", views.daily_ics, name="daily_ics"),     # 每天提醒量血壓（行事曆檔）
    # 我的 722 週
    path("722/start/", views.challenge_start, name="challenge_start"),
    path("722/<int:pk>/", views.challenge_detail, name="challenge"),
    path("722/<int:pk>/calendar.ics", views.challenge_ics, name="challenge_ics"),
    path("722/<int:pk>/report/", views.challenge_report, name="challenge_report"),
]
