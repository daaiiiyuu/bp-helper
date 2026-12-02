"""
把題庫更新成 0002_seed_quiz.py 目前的內容（30 題、每題 A/B/C 三個選項）

為什麼需要這個檔案：
  題庫改在 0002 裡，但「已經執行過 0002 的資料庫」（例如組員自己電腦上的 db.sqlite3）
  不會再執行一次 0002，所以題目會停在舊的 5 題。
  這個 migration 會刪掉舊題目，再依 0002 的 QUIZ 重新建立。

注意：會清掉在 /admin 後台手動修改過的題目。之後要改題庫，請改 0002 的 QUIZ，
再新增一個像這樣的 migration（例如 0004_refresh_quiz.py）。
"""
from importlib import import_module

from django.db import migrations

# migration 檔名以數字開頭，不能直接 import，改用 import_module
seed_module = import_module("education.migrations.0002_seed_quiz")


def refresh(apps, schema_editor):
    Question = apps.get_model("education", "Question")
    Question.objects.all().delete()  # Choice 會因為 ForeignKey CASCADE 一起刪掉
    seed_module.seed(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("education", "0002_seed_quiz")]
    # 往回 migrate 時不做任何事（題目維持現狀）
    operations = [migrations.RunPython(refresh, migrations.RunPython.noop)]
