"""
產生報告用的 ER 圖與系統架構圖（docs/diagrams/*.svg、*.png）

    python docs/make_diagrams.py

為什麼用程式產生、不手畫：老師要求「架構圖必須與實際程式一致」。
ER 圖的資料表、欄位、PK／FK、一對多關係，直接從 Django Model 讀出來；
架構圖裡的網址，直接從 urls.py 讀出來。程式改了，重跑一次圖就會跟著更新。
需要 Graphviz（macOS：brew install graphviz）。
"""
import os
import subprocess
import sys
from html import escape
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.apps import apps  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.urls import URLPattern, URLResolver, get_resolver  # noqa: E402

OUT = BASE / "docs" / "diagrams"
FONT = "Noto Sans CJK TC"
TEAL, INK, MUTED, SOFT, LINE = "#0e7c80", "#12344d", "#6b7c86", "#e3f3f2", "#b9cfcf"

TYPE_NAMES = {
    "BigAutoField": "bigint", "AutoField": "int", "ForeignKey": "bigint",
    "CharField": "varchar", "TextField": "text", "URLField": "varchar",
    "PositiveSmallIntegerField": "smallint", "BooleanField": "bool",
    "DateTimeField": "datetime", "DateField": "date", "TimeField": "time",
    "FileField": "varchar（檔案路徑）", "ImageField": "varchar（檔案路徑）",
}
USER_FIELDS = ["id", "username", "password", "is_staff", "date_joined"]   # 內建 User 只畫跟本專題有關的欄位


def render(dot_src, name):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.dot").write_text(dot_src, encoding="utf-8")
    for fmt in ("svg", "png"):
        args = ["dot", f"-T{fmt}", "-o", str(OUT / f"{name}.{fmt}")]
        if fmt == "png":
            args.insert(1, "-Gdpi=200")
        subprocess.run(args, input=dot_src.encode("utf-8"), check=True)
    print("✓", OUT / f"{name}.png")


# ------------------------------------------------------------------ ER 圖
def table_label(model, fields, note=""):
    meta = model._meta
    head = (f'<TR><TD COLSPAN="3" BGCOLOR="{TEAL}" ALIGN="LEFT">'
            f'<FONT COLOR="white" POINT-SIZE="13"><B>{escape(meta.db_table)}</B></FONT>'
            f'<FONT COLOR="white" POINT-SIZE="11">　{escape(str(meta.verbose_name))}{escape(note)}</FONT></TD></TR>')
    rows = []
    for f in fields:
        key = "PK" if f.primary_key else "FK" if f.is_relation else "UQ" if getattr(f, "unique", False) else ""
        name = f.column if f.is_relation else f.name
        typ = TYPE_NAMES.get(f.get_internal_type(), f.get_internal_type())
        label = str(f.verbose_name) if f.name not in ("id", "question") else ("主鍵" if f.name == "id" else "所屬題目")
        if f.name == "password":
            label = "密碼（雜湊，不存明碼）"
        color = TEAL if key in ("PK", "FK") else INK
        rows.append(
            f'<TR><TD ALIGN="LEFT" PORT="{escape(f.name)}">'
            + (f'<FONT COLOR="{color}"><B>{escape(key)}</B></FONT>' if key else " ") + "</TD>"
            f'<TD ALIGN="LEFT"><FONT COLOR="{INK}"><B>{escape(name)}</B></FONT> <FONT COLOR="{MUTED}" POINT-SIZE="9">{escape(typ)}</FONT></TD>'
            f'<TD ALIGN="LEFT"><FONT COLOR="{MUTED}" POINT-SIZE="10">{escape(label)}</FONT></TD></TR>')
    return (f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" COLOR="{LINE}" BGCOLOR="white">'
            + head + "".join(rows) + "</TABLE>>")


def er_diagram():
    concrete = lambda m: [f for f in m._meta.get_fields() if f.concrete]  # noqa: E731
    models = [m for app in ("records", "education") for m in apps.get_app_config(app).get_models()]
    lines = [
        "digraph ER {",
        f'  graph [rankdir=LR, fontname="{FONT}", nodesep=0.5, ranksep=1.1, bgcolor="white", pad=0.3];',
        f'  node [shape=plaintext, fontname="{FONT}"];',
        f'  edge [fontname="{FONT}", fontsize=11, color="{TEAL}", fontcolor="{INK}", penwidth=1.6];',
    ]
    user_fields = [User._meta.get_field(n) for n in USER_FIELDS]
    lines.append(f'  auth_user [label={table_label(User, user_fields, "（Django 內建）")}];')
    for m in models:
        lines.append(f"  {m._meta.db_table} [label={table_label(m, concrete(m))}];")

    # 一對多：從 Model 的 ForeignKey 自動畫出來
    for m in models:
        for f in concrete(m):
            if f.is_relation:
                parent = f.related_model._meta.db_table
                lines.append(
                    f'  {parent}:id -> {m._meta.db_table}:{f.name} '
                    f'[label=" 1 : N\\n on_delete={f.remote_field.on_delete.__name__} ", '
                    f'arrowhead=crow, arrowtail=tee, dir=both];')

    # 沒有 FK、但程式裡有對應關係的部分，用虛線標示（照實說明，不假裝是 FK）
    lines += [
        f'  topics [shape=box, style="rounded,dashed", color="{MUTED}", fontcolor="{MUTED}", fontsize=11, '
        f'label="衛教主題 TOPICS（4 個主題、13 頁）\\n寫在 education/content.py，不是資料表"];',
        f'  topics -> education_question:topic_slug [style=dashed, color="{MUTED}", arrowhead=none, label=" topic_slug 對應主題 "];',
        f'  topics -> education_stepimage:topic_slug [style=dashed, color="{MUTED}", arrowhead=none, label=" topic_slug＋step\\n 每頁最多 1 張 "];',
        f'  records_challenge722:start_date -> records_bloodpressurerecord:measured_at [style=dashed, color="{MUTED}", '
        f'arrowhead=none, constraint=false, label=" 同一使用者、7 天區間\\n 程式即時計算進度（不另存 FK） "];',
        "}",
    ]
    render("\n".join(lines), "er")


# ------------------------------------------------------------------ 架構圖
def list_urls(resolver=None, prefix=""):
    """攤平 urls.py，回傳 [(網址, view 名稱)]"""
    resolver = resolver or get_resolver()
    out = []
    for p in resolver.url_patterns:
        route = prefix + str(p.pattern).lstrip("^").rstrip("$")
        if isinstance(p, URLResolver):
            if route.startswith("admin"):
                out.append(("/admin/", "Django admin"))
                continue
            out += list_urls(p, route)
        elif isinstance(p, URLPattern):
            cb = p.callback
            name = getattr(cb, "view_class", cb).__name__
            out.append(("/" + route, name))
    return out


def arch_diagram():
    urls = list_urls()
    by_app = {"education": [], "records": [], "accounts": []}
    for route, view in urls:
        app = ("records" if route.startswith("/records") else "accounts" if route.startswith("/accounts")
               else "education" if not route.startswith(("/admin", "/media", "/manifest", "/sw", "/offline")) else None)
        if app:
            by_app[app].append((route, view))

    def url_table(app, title):
        rows = "".join(
            f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="{INK}">{escape(r)}</FONT></TD>'
            f'<TD ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="{TEAL}">{escape(v)}</FONT></TD></TR>'
            for r, v in by_app[app])
        return (f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" COLOR="{LINE}" BGCOLOR="white">'
                f'<TR><TD COLSPAN="2" BGCOLOR="{SOFT}"><B>{escape(title)}</B></TD></TR>'
                f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="{MUTED}">URL</FONT></TD>'
                f'<TD ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="{MUTED}">View</FONT></TD></TR>{rows}</TABLE>>')

    box = f'shape=box, style="rounded,filled", fillcolor="white", color="{LINE}", fontcolor="{INK}"'
    dot = f"""
digraph ARCH {{
  graph [rankdir=TB, fontname="{FONT}", nodesep=0.35, ranksep=0.45, bgcolor="white", pad=0.3, newrank=true];
  node [fontname="{FONT}", fontsize=12];
  edge [fontname="{FONT}", fontsize=10, color="{TEAL}", fontcolor="{INK}", penwidth=1.4];

  user [{box}, fillcolor="{SOFT}", label="使用者：手機／電腦瀏覽器（可加到主畫面 PWA）\\nHTML 表單＋JavaScript（兩遍平均、靜坐計時、朗讀、警語預覽）"];
  ble [{box}, style="rounded,dashed", label="藍牙血壓計\\n（Web Bluetooth，瀏覽器直接讀取）"];
  tunnel [{box}, label="Cloudflare Tunnel（https 網址＋QR Code）→ Django runserver（demo.sh）"];
  urls [{box}, label="URL Routing　config/urls.py → include(app.urls)"];

  subgraph cluster_views {{
    label="View（處理請求、驗證表單、查詢／寫入資料）"; fontcolor="{INK}"; color="{LINE}"; style="rounded";
    edu [shape=plaintext, label={url_table("education", "education：首頁、衛教、Quiz、檢查清單")}];
    rec [shape=plaintext, label={url_table("records", "records：血壓紀錄 CRUD、722 週、報告")}];
    acc [shape=plaintext, label={url_table("accounts", "accounts：註冊、登入、帳號設定")}];
  }}

  tpl [{box}, label="Template　templates/base.html＋各 app 的 templates/\\n（大字三段、底部導覽、朗讀按鈕）"];
  static [{box}, label="Static　CSS／JS／預錄語音 MP3（189 段）\\nService Worker 只快取公開檔案"];
  model [{box}, label="Model（ORM）\\nBloodPressureRecord・Challenge722・Question・Choice・StepImage・User"];
  db [shape=cylinder, style=filled, fillcolor="{SOFT}", color="{TEAL}", fontcolor="{INK}", label="SQLite\\ndb.sqlite3"];
  session [{box}, label="Session\\n（這次測驗抽到的題目、選項順序）"];
  gemini [{box}, style="rounded,dashed", label="Google Gemini API\\n拍照辨識血壓數字（照片不存檔）"];

  user -> tunnel [label=" HTTPS 請求 "];
  ble -> user [style=dashed, label=" 量測值 "];
  tunnel -> urls -> rec;
  urls -> edu; urls -> acc;
  edu -> tpl; rec -> tpl; acc -> tpl;
  edu -> model; rec -> model; acc -> model;
  edu -> session [style=dashed];
  model -> db [label=" SQL "];
  rec -> gemini [style=dashed, label=" 照片 → JSON "];
  tpl -> user [label=" 回傳 HTML ", constraint=false];
  static -> user [style=dashed, constraint=false];
  {{ rank=same; tpl; static; }}
  {{ rank=same; model; session; gemini; }}
}}"""
    render(dot, "architecture")


# ------------------------------------------------------------------ 功能追蹤：儲存一筆血壓
def trace_diagram():
    """老師要求：選一項實際功能，追蹤 前端 → 後端 → 資料庫 → 畫面。函式名稱都對應到實際程式"""
    lanes = [
        ("① 前端", "records/templates/records/record_form.html",
         "4 步驟：量測前檢查 → 第 1 遍 → 第 2 遍 → 確認\nJavaScript 即時算兩遍平均，非常高／偏低先顯示警語預覽\n送出 POST /records/new/（含 CSRF token）"),
        ("② URL", "records/urls.py",
         'path("new/", views.record_create, name="create")'),
        ("③ View＋Form 驗證", "records/views.py・records/forms.py",
         "record_create()：@login_required\nRecordForm.clean()：數值範圍、收縮壓 > 舒張壓、量測前檢查、時間不可在未來\nto_record_values()：兩遍平均（四捨五入）"),
        ("④ Model → 資料庫", "records/models.py",
         "BloodPressureRecord.objects.create(user=request.user, …)\n→ INSERT INTO records_bloodpressurerecord"),
        ("⑤ 查詢＋計算", "records/progress.py・records/alerts.py",
         "compute_progress()：SELECT 這位使用者 7 天內的紀錄 → 722 進度\nassess()：> 180/120 或 < 90/60 → 記在 session，下一頁顯示警語"),
        ("⑥ 回饋畫面", "records/views.py record_list() → record_list.html",
         "redirect /records/ → SELECT 紀錄（依日期分組、分頁）\n顯示：已儲存訊息、警語、722 打勾格、趨勢圖"),
    ]
    nodes, edges = [], []
    for i, (step, file, body) in enumerate(lanes):
        nodes.append(
            f'  s{i} [shape=box, style="rounded,filled", fillcolor="{"#e3f3f2" if i in (0, 5) else "white"}", '
            f'color="{LINE}", fontcolor="{INK}", label=<<B>{escape(step)}</B>　<FONT COLOR="{TEAL}" POINT-SIZE="11">{escape(file)}</FONT><BR/>'
            + "<BR/>".join(f'<FONT POINT-SIZE="11">{escape(line)}</FONT>' for line in body.split("\n")) + ">];")
        if i:
            edges.append(f"  s{i-1} -> s{i};")
    dot = "\n".join([
        "digraph TRACE {",
        f'  graph [rankdir=TB, fontname="{FONT}", nodesep=0.3, ranksep=0.28, bgcolor="white", pad=0.25];',
        f'  node [fontname="{FONT}", fontsize=12, margin="0.25,0.12", width=7.5];',
        f'  edge [color="{TEAL}", penwidth=1.6];',
        *nodes, *edges, "}"])
    render(dot, "trace_save_record")


# ------------------------------------------------------------------ 投影片版（字大、只留重點）
SLIDE_FIELDS = {   # 每張表只畫 PK、FK 與幾個重點欄位；欄位名稱若被改掉，這裡會直接報錯，圖不會和程式脫節
    "auth_user": ["id", "username", "password"],
    "records_bloodpressurerecord": ["id", "user", "measured_at", "period", "systolic", "diastolic", "pulse"],
    "records_challenge722": ["id", "user", "start_date", "morning_time", "evening_time"],
    "education_question": ["id", "order", "text", "category", "source_title"],
    "education_choice": ["id", "question", "text", "is_correct"],
    "education_stepimage": ["id", "topic_slug", "step", "image"],
}


def slide_table(model, fields, note=""):
    meta = model._meta
    rows = []
    for name in fields:
        f = meta.get_field(name)
        key = "PK" if f.primary_key else "FK" if f.is_relation else ""
        col = f.column if f.is_relation else f.name
        label = "主鍵" if name == "id" else ("所屬使用者" if name == "user" else "所屬題目" if name == "question"
                                           else "密碼（雜湊）" if name == "password" else str(f.verbose_name))
        rows.append(
            f'<TR><TD ALIGN="LEFT" PORT="{name}_l"><FONT POINT-SIZE="20" COLOR="{TEAL}"><B>{key or " "}</B></FONT></TD>'
            f'<TD ALIGN="LEFT"><FONT POINT-SIZE="20" COLOR="{INK}">{escape(col)}</FONT></TD>'
            f'<TD ALIGN="LEFT" PORT="{name}_r"><FONT POINT-SIZE="18" COLOR="{MUTED}">{escape(label)}</FONT></TD></TR>')
    head = (f'<TR><TD COLSPAN="3" BGCOLOR="{TEAL}" ALIGN="LEFT"><FONT COLOR="white" POINT-SIZE="23"><B>'
            f'{escape(str(meta.verbose_name))}</B>{escape(note)}</FONT><FONT COLOR="white" POINT-SIZE="15">　{escape(meta.db_table)}</FONT></TD></TR>')
    return (f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="6" COLOR="{LINE}" BGCOLOR="white">'
            + head + "".join(rows) + "</TABLE>>")


def er_slide():
    by_table = {m._meta.db_table: m for app in ("records", "education") for m in apps.get_app_config(app).get_models()}
    by_table["auth_user"] = User
    lines = ["digraph ERS {",
             f'  graph [rankdir=LR, fontname="{FONT}", nodesep=0.4, ranksep=0.9, bgcolor="white", pad=0.2];',
             f'  node [shape=plaintext, fontname="{FONT}"];',
             f'  edge [fontname="{FONT}", fontsize=19, color="{TEAL}", fontcolor="{INK}", penwidth=2.4, arrowhead=crow, arrowtail=tee, dir=both];']
    for table, fields in SLIDE_FIELDS.items():
        note = "（Django 內建）" if table == "auth_user" else ""
        lines.append(f"  {table} [label={slide_table(by_table[table], fields, note)}];")
    for table, model in by_table.items():
        for f in model._meta.concrete_fields:
            if f.is_relation and table in SLIDE_FIELDS:
                lines.append(f'  {f.related_model._meta.db_table}:id_r:e -> {table}:{f.name}_l:w [label=" 1 : N "];')
    # 排成四欄：使用者 → 紀錄／722 週 ｜ 題目、衛教圖片 → 選項（不可見的邊只用來排版，不代表關聯）
    lines += ['  records_challenge722 -> education_question [style=invis];',
              '  records_bloodpressurerecord -> education_stepimage [style=invis];', "}"]
    render("\n".join(lines), "er_slide")


def arch_slide():
    box = f'shape=box, style="rounded,filled", fillcolor="white", color="{TEAL}", fontcolor="{INK}", penwidth=1.8'
    dot = f"""
digraph ARCHS {{
  graph [rankdir=TB, fontname="{FONT}", nodesep=0.5, ranksep=0.55, bgcolor="white", pad=0.2, newrank=true];
  node [fontname="{FONT}", fontsize=22, margin="0.2,0.1"];
  edge [fontname="{FONT}", fontsize=18, color="{TEAL}", fontcolor="{INK}", penwidth=2.2];
  user [{box}, fillcolor="{SOFT}", label="使用者\n手機／電腦瀏覽器\n（可加到主畫面）"];
  tunnel [{box}, label="Cloudflare Tunnel\nhttps 網址＋QR Code"];
  urls [{box}, label="URL Routing\nconfig/urls.py"];
  subgraph cluster_v {{ label="View"; fontsize=22; fontcolor="{INK}"; color="{LINE}"; style="rounded";
    edu [{box}, label="education\n衛教・小測驗・檢查清單"];
    rec [{box}, label="records\n血壓紀錄 CRUD・722 週・報告"];
    acc [{box}, label="accounts\n註冊・登入・設定"];
  }}
  model [{box}, label="Model（ORM）"];
  db [shape=cylinder, style=filled, fillcolor="{SOFT}", color="{TEAL}", fontcolor="{INK}", label="SQLite\ndb.sqlite3"];
  tpl [{box}, label="Template＋Static\nHTML・CSS・JS・預錄語音"];
  gemini [{box}, style="rounded,dashed", label="Gemini API\n拍照辨識"];
  user -> tunnel -> urls;
  urls -> edu; urls -> rec; urls -> acc;
  edu -> model; rec -> model; acc -> model;
  model -> db [label=" SQL "];
  rec -> gemini [style=dashed];
  edu -> tpl; rec -> tpl; acc -> tpl;
  tpl -> user [label=" 回傳畫面 ", constraint=false, style=dashed];
  {{ rank=same; user; tunnel; urls; }}
  {{ rank=same; tpl; model; gemini; }}
}}"""
    render(dot, "architecture_slide")


def trace_slide():
    """投影片版的功能追蹤：每步一行重點，字大"""
    steps = [
        ("① 前端", "record_form.html", "4 步驟輸入、JS 算兩遍平均、送出 POST"),
        ("② URL", "records/urls.py", "new/ → record_create"),
        ("③ View＋Form", "views.py・forms.py", "登入檢查、RecordForm 驗證、兩遍平均"),
        ("④ Model", "models.py", "BloodPressureRecord.create → INSERT"),
        ("⑤ 計算", "progress.py・alerts.py", "722 進度、非常高／偏低警語"),
        ("⑥ 畫面", "record_list.html", "已儲存、警語、722 打勾格、趨勢圖"),
    ]
    nodes = []
    for i, (step, file, what) in enumerate(steps):
        fill = SOFT if i in (0, 5) else "white"
        nodes.append(f'  s{i} [shape=box, style="rounded,filled", fillcolor="{fill}", color="{TEAL}", penwidth=1.8, '
                     f'label=<<B><FONT POINT-SIZE="20" COLOR="{INK}">{escape(step)}</FONT></B>　'
                     f'<FONT POINT-SIZE="16" COLOR="{TEAL}">{escape(file)}</FONT><BR/>'
                     f'<FONT POINT-SIZE="17" COLOR="{INK}">{escape(what)}</FONT>>];')
    dot = "\n".join(["digraph TS {",
                      f'  graph [rankdir=TB, fontname="{FONT}", ranksep=0.22, bgcolor="white", pad=0.2];',
                      f'  node [fontname="{FONT}", margin="0.3,0.12", width=6.6];',
                      f'  edge [color="{TEAL}", penwidth=2.2];',
                      *nodes, *[f"  s{i} -> s{i+1};" for i in range(len(steps) - 1)], "}"])
    render(dot, "trace_slide")


if __name__ == "__main__":
    er_diagram()
    arch_diagram()
    trace_diagram()
    er_slide()
    arch_slide()
    trace_slide()
