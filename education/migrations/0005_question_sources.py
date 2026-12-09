"""
題庫出處：替 30 題加上「類別」與「資料來源」，答題後顯示在解說下面。

資料由組員整理的題庫說明（生活血壓小挑戰_30題題庫）提供：
  - 題庫 30 題，6 類，每類 5 題；每題的來源原本只寫在 0002 的註解裡，這裡正式存進資料庫
  - 「缺測處理、尊重同意、互動自由」三題（Q15、Q24、Q30）是本專題的設計建議，
    不是獨立的臨床指引，畫面上會照實標示
只更新「題號與題目文字都沒被改過」的題目；管理者在後台改過的題目不會被覆蓋。
"""
from django.db import migrations, models

HPA_722 = ("國健署｜722量測原則", "https://www.hpa.gov.tw/4705/17466/n")
MOHW_722_3C = ("衛福部｜722與3C", "https://www.mohw.gov.tw/cp-16-87239-1.html")
HPA_BP = ("國健署｜血壓認識與管理", "https://www.hpa.gov.tw/Pages/Detail.aspx?nodeid=4705&pid=16550&sid=17705")
AHA_HOME = ("AHA｜居家血壓量測", "https://www.heart.org/en/health-topics/high-blood-pressure/"
            "understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/")
AHA_EMERGENCY = ("AHA｜急症警訊（台灣緊急電話 119）", "https://www.heart.org/en/health-topics/high-blood-pressure/"
                 "understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure")
DESIGN = ("本專題設計原則", "")
DESIGN_NOTE = "這題的處理方式是本專題的設計建議，不是獨立的臨床指引"

# (題號, 原始題目, 類別, 來源, [備註])
SOURCES = [
    (1, '剛買菜回家，想量血壓，你會先做什麼？', '量測前', HPA_722),
    (2, '剛喝完咖啡，現在要量血壓嗎？', '量測前', HPA_722),
    (3, '剛散步運動回來，哪個安排比較好？', '量測前', HPA_722),
    (4, '準備量血壓時突然想上廁所，你會？', '量測前', HPA_722),
    (5, '剛洗完熱水澡，怎麼安排量測？', '量測前', HPA_722),
    (6, '在餐桌旁量血壓，雙腳怎麼放比較好？', '量測姿勢', AHA_HOME),
    (7, '手臂放在哪裡比較適合量血壓？', '量測姿勢', AHA_HOME),
    (8, '天氣冷，穿著厚外套可以直接綁壓脈帶嗎？', '量測姿勢', AHA_HOME),
    (9, '家人正在和你聊天，血壓計開始充氣了，你會？', '量測姿勢', HPA_722),
    (10, '想買一台家用血壓計，怎麼挑比較好？', '量測姿勢', AHA_HOME),
    (11, '想了解自己一週的血壓變化，怎麼安排？', '量測習慣', HPA_722),
    (12, '早上起床後，什麼時候比較適合量？', '量測習慣', HPA_722),
    (13, '晚上準備睡覺，你想安排血壓紀錄，哪個時機較好？', '量測習慣', HPA_722),
    (14, '第一次量完後，第二次什麼時候量？', '量測習慣', AHA_HOME),
    (15, '今天早上忘了量血壓，你會？', '量測習慣', HPA_722, DESIGN_NOTE),
    (16, '兩次量出來的數字不完全一樣，怎麼記？', '紀錄與判讀', HPA_722),
    (17, '量完血壓後，你會留下哪些資料？', '紀錄與判讀', AHA_HOME),
    (18, '今天的血壓比昨天高一點，你會怎麼看？', '紀錄與判讀', AHA_HOME),
    (19, '最近幾天的血壓都偏高，下一步是？', '紀錄與判讀', HPA_BP),
    (20, '回診時，哪份紀錄最能幫助醫師了解血壓？', '紀錄與判讀', AHA_HOME),
    (21, '今天精神很好，沒有頭暈，還需要定期量血壓嗎？', '迷思與照護', HPA_BP),
    (22, '最近血壓變穩定了，可以自己停藥嗎？', '迷思與照護', AHA_HOME),
    (23, '在診間量得比較高，家裡比較低，怎麼辦？', '迷思與照護', HPA_BP),
    (24, '家人不擅長操作手機，怎麼幫他記錄比較好？', '迷思與照護', AHA_HOME, DESIGN_NOTE),
    (25, '突然出現胸痛、呼吸困難或說話不清，你會？', '迷思與照護', AHA_EMERGENCY),
    (26, '外食點餐時，想照顧血壓可以怎麼做？', '生活習慣', MOHW_722_3C),
    (27, '想開始規律活動，哪種方式比較適合？', '生活習慣', MOHW_722_3C),
    (28, '今天事情很多、心情緊張，量測前可以怎麼做？', '生活習慣', AHA_HOME),
    (29, '想養成量血壓的習慣，哪個方法比較實際？', '生活習慣', HPA_722),
    (30, '家人今天不想做衛教小挑戰，你會？', '生活習慣', DESIGN, DESIGN_NOTE),
]


def fill(apps, schema_editor):
    Question = apps.get_model("education", "Question")
    alias = schema_editor.connection.alias
    for order, text, category, (title, url), *note in SOURCES:
        Question.objects.using(alias).filter(order=order, text=text).update(
            category=category, source_title=title, source_url=url, source_note=note[0] if note else "",
        )


class Migration(migrations.Migration):
    dependencies = [("education", "0004_images")]
    operations = [
        migrations.AddField("question", "category", models.CharField(
            "類別", max_length=20, blank=True, help_text="例如：量測前、量測姿勢、量測習慣、紀錄與判讀、迷思與照護、生活習慣")),
        migrations.AddField("question", "source_title", models.CharField(
            "資料來源名稱", max_length=60, blank=True, help_text="答題後顯示，例如：國健署｜722量測原則")),
        migrations.AddField("question", "source_url", models.URLField("資料來源網址", max_length=300, blank=True)),
        migrations.AddField("question", "source_note", models.CharField(
            "來源備註", max_length=100, blank=True, help_text="例如：這題是本專題的設計建議，不是臨床指引")),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
