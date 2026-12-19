# 血壓小幫手：居家血壓量測衛教與紀錄系統

115-1 Web 程式設計 期末專題｜組員：113029305 李佳蓁、113029418 李岱諭、113029415 陳戎慈

> 讓居家量測更容易理解，也讓每日血壓紀錄更有條理。

Django 5.2 + SQLite，手機優先的 RWD 網站。衛教內容依據衛生福利部國民健康署「居家量血壓 722」衛教資訊。

| 今天要做什麼 | 量血壓（分步引導） | 我的紀錄・722 週 | 就醫報告 | Quiz 答錯回饋 |
|---|---|---|---|---|
| <img src="docs/screenshots/home.png" width="160"> | <img src="docs/screenshots/measure.png" width="160"> | <img src="docs/screenshots/challenge.png" width="160"> | <img src="docs/screenshots/report.png" width="160"> | <img src="docs/screenshots/quiz.png" width="160"> |

---

## 一、快速開始（macOS / Windows）

```bash
git clone https://github.com/<帳號>/<repo 名稱>.git bp_helper
cd bp_helper
python3 -m venv .venv
source .venv/bin/activate          # Windows：.venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate           # 建立資料庫，並自動寫入 30 題預設 Quiz
python manage.py seed_demo         # （選用）建立展示帳號 demo / demo722bp、7 天示範紀錄與進行中的 722 週
python manage.py createsuperuser   # （選用）建立後台管理員，可到 /admin 修改題目
python manage.py runserver
```

打開 http://127.0.0.1:8000/

**用手機測試（同一個 Wi-Fi）：**

```bash
DJANGO_ALLOWED_HOSTS=* python manage.py runserver 0.0.0.0:8000
```

手機開 `http://<電腦的區網 IP>:8000/`，或在電腦開 `/qr/` 直接掃碼。

**Windows 一鍵更新：** 雙擊專案資料夾裡的 `update_windows.bat`（實際步驟寫在 `windows/update.ps1`；`.bat` 只負責呼叫，因為批次檔放中文會被 cmd 切壞）。它會從 GitHub 抓最新版（`git pull`）、第一次執行時建立 `.venv`、安裝 `requirements.txt` 的套件、執行 `migrate`。更新完要把正在執行的網站關掉再重開。第一次在 Windows 使用：先安裝 [Git for Windows](https://git-scm.com/download/win) 與 [Python](https://www.python.org/downloads/)（勾選 Add python.exe to PATH），再 `git clone` 這個 repo；`.env`（API Key）不在 GitHub 上，要在 Windows 另外建立。每台電腦的 `db.sqlite3` 是分開的，帳號與紀錄不會互相同步。

**Windows 上線（固定網址、背景執行）：** 網站由 `windows/serve.py` 執行：安全模式（`DEBUG=0`）、用 waitress（Windows 可用的正式 WSGI 伺服器）加 WhiteNoise 提供靜態檔，只聽 `127.0.0.1:8000`，再由 [Tailscale Funnel](https://tailscale.com/kb/1223/funnel) 對外提供固定的 https 網址（`https://<電腦名稱>.<tailnet>.ts.net`），加到主畫面的捷徑會一直有效。工作排程器的 `BPHelper` 在開機時於背景執行它，不用開任何視窗；輸出寫在 `.demo/server.log`。`update_windows.bat` 更新完會自動重啟網站；`start_windows.bat` 用來手動重啟。兩者都會要求系統管理員權限（背景網站可能以系統管理員身分執行）。第一次設定 Funnel：系統管理員 PowerShell 執行 `tailscale funnel --bg 8000`。

**執行測試：** `python manage.py test`（119 個以上的測試，其中包含藍牙解析器的 JavaScript 測試；push 到 GitHub 時也會由 GitHub Actions 自動執行，設定在 `.github/workflows/tests.yml`）

---

## 二、功能對照期中提案

### Must Have（全部完成）

| 提案項目 | 實作內容 | 網址 |
|---|---|---|
| 響應式首頁與衛教頁面（手機可用） | mobile-first CSS；手機有底部導覽列，電腦版改成頂部導覽 | `/` |
| 正確量測步驟圖文（依國健署資料） | 4 個主題、13 頁，一頁一步驟，每頁都有示意圖與資料來源；看完的主題會打勾 | `/learn/` |
| 衛教 Quiz 與結果回饋 | 題庫 30 題情境題，**每次隨機抽 5 題、選項位置也隨機**（作答中重新整理不會變，按「再測一次」才重抽）；選完立即顯示對錯；答錯會給解說、小提醒，以及「返回重新複習」對應主題（Teach-back）；最後有逐題回顧 | `/quiz/` |
| 量測前檢查清單 | 6 項全部打勾才算完成；完成後 1 小時內去輸入血壓，就不用再勾一次 | `/checklist/` |
| 血壓紀錄新增與查詢（個人帳號） | 註冊／登入；**量測時間自動帶入按下儲存當下的時間**（不用手打，要補登過去的紀錄再勾選「補登」）；時段（早上／晚上）依時間自動選好；輸入第 1、2 遍數值後**自動取平均**（722 原則）；可以修改、刪除；每人只看得到自己的紀錄 | `/records/` |
| 手機掃碼即可開啟 | 自動產生本站網址的 QR Code，可以列印給門診使用 | `/qr/` |

### 讓人「記得量、願意量」（期中後新增）

提案中「民眾回家後容易忘記怎麼量、也容易忘記量」的問題，用下面這條流程解決：
**開始 722 週 → 一鍵加入手機行事曆 → 手機提醒去量 → 第 7 天列印就醫報告給醫師**

| 功能 | 說明 | 網址 |
|---|---|---|
| 我的 722 週 | 選擇今天或明天開始，連續 7 天 × 早晚共 14 格；格子分成「已量／待量／錯過」，顯示「第 N 天、還剩幾次」；存檔時也會顯示目前進度 | `/records/722/start/` |
| 加入行事曆 | 依使用者自己設定的「起床後」「睡前」時間，產生 `.ics` 檔（14 個量測提醒 ＋ 一年後再做一次 722 的提醒），iPhone／Android 內建行事曆時間到就會響；不需要推播伺服器 | `/records/722/<id>/calendar.ics` |
| 每天提醒量血壓 | 「設定」頁勾選起床後／睡前與時間，產生每天重複（`RRULE:FREQ=DAILY`）的 `.ics`；722 週結束後平常也能固定量。不存資料庫，要停止就在手機行事曆刪除「所有未來的事件」 | `/records/reminder.ics` |
| 就醫報告 | 一張 A4：7 天逐筆數值、早上／晚上／整體平均、量測方式與資料來源，最上面留有手寫姓名欄、勾選量測手臂；可直接列印或存成 PDF | `/records/722/<id>/report/` |

### 介面設計：讓第一次用的長輩也看得懂

| 頁面 | 設計 |
|---|---|
| 底部導覽 | 5 格：首頁／學習／**＋量血壓**／紀錄／我的；最常用的「量血壓」是中間突出的圓形按鈕。圖示用線條 SVG，不用 emoji，在每支手機上長得都一樣 |
| 首頁（登入後） | 「今天」卡片：早上、晚上各一格，顯示量了沒與數值；大按鈕依時間變成「量早上的血壓」或「量晚上的血壓」，兩次都量完就顯示鼓勵 |
| 首頁（未登入） | 三個依序的步驟卡：① 學怎麼量 → ② 小測驗 → ③ 開始記錄 |
| 量血壓 | 一步一頁：① 準備 → ② 第 1 遍 → ③ 第 2 遍 → ④ 確認儲存。每個數字一個大輸入框，旁邊是**血壓計螢幕示意圖**，正在填的那一行會亮起來、數字即時顯示，對照實機就知道哪個是收縮壓；最後一步顯示兩遍平均值再儲存。沒有 JavaScript 時四步會全部攤開，一樣能用 |
| 我的紀錄 | 722 進度 → 依日期分組的紀錄（☀️ 早上／🌙 晚上）→ 趨勢圖；篩選與匯出平常收起來 |

### 不用手打：拍照辨識、藍牙讀取

在「量血壓」的第 1 遍／第 2 遍頁面，除了手動輸入，還可以：

| 方式 | 怎麼運作 | 限制 |
|---|---|---|
| 📷 **拍照辨識** | 手機直接開相機拍血壓計螢幕 → 瀏覽器先縮小照片 → `POST /records/recognize/` → Django 呼叫 AI 影像辨識（**Google Gemini** 或 **Anthropic Claude**）→ 回傳收縮壓／舒張壓／心跳並填入欄位 | 需要設定 API Key（見下方）與網路；每個帳號每天最多 30 次（`VISION_DAILY_LIMIT`） |
| 🔵 **藍牙讀取** | 瀏覽器的 Web Bluetooth 連線到血壓計，讀取藍牙聯盟標準「血壓服務」（Blood Pressure Service 0x1810）的量測值（0x2A35），量完自動帶入 | 只支援 Android／電腦版 Chrome、Edge（iPhone 不支援）；網址必須是 https 或 localhost；血壓計要支援標準藍牙血壓協定 |
| 🧪 **模擬藍牙血壓計** | 網址加 `?demo=1` 才會出現。用符合標準格式的假資料，走跟真的藍牙**同一個**解析程式（`static/js/ble_bp.js`），給沒有藍牙血壓計時展示用 | 畫面上會標示「【示範】」 |

**安全設計**
- 自動帶入的數字一律**標黃色、請使用者對照血壓計確認**，不會自動存檔；使用者改過數字，黃色就會消失
- 照片只在記憶體中處理，**不會存在伺服器**；上傳前在手機上就重新壓縮，照片裡的 GPS 等拍攝資訊會被去掉
- AI 看不清楚時會回報失敗、請使用者重拍或手動輸入，不會用猜的；讀到的數字也會用跟手動輸入相同的規則檢查（範圍、收縮壓必須大於舒張壓）
- 拍照辨識只是「幫忙輸入」，不做任何判讀或醫療建議

**設定 API Key（拍照辨識用）**：Gemini 或 Claude 擇一

| | Google Gemini | Anthropic Claude |
|---|---|---|
| 費用 | 有免費方案（有每日次數限制），不用儲值 | 需要儲值 |
| 申請 | https://aistudio.google.com → Get API key | https://platform.claude.com |
| `.env` 要填 | `GEMINI_API_KEY=` | `ANTHROPIC_API_KEY=` |
| 預設模型 | `gemini-3.5-flash-lite`（實測約 1 秒；`gemini-3.5-flash` 要 30～60 秒，會超過網站 30 秒的等待上限） | `claude-haiku-5-5` |
| 資料使用 | 免費方案上傳的內容**可能被 Google 用於改善產品**，所以畫面上會提醒使用者只拍血壓計螢幕 | 依 Anthropic API 條款（使用前請自行確認） |

```bash
cp .env.example .env     # 複製範本
open -e .env             # 在 GEMINI_API_KEY= 或 ANTHROPIC_API_KEY= 後面貼上你的 Key，存檔
```
設定完要重新啟動 `runserver`。兩個都填時用 `VISION_PROVIDER=gemini` 或 `claude` 指定。

- `.env` 已寫在 `.gitignore`，**不會被上傳到 GitHub**；`.env.example` 只是範本
- 沒有設定 Key 時，網站照常運作，按鈕會顯示「拍照辨識（未設定）」，其他功能不受影響
- 自動測試會檢查程式碼裡沒有寫死任何 API Key；測試時用假的回應，不需要 Key 也能跑完全部測試

### 降低每次量測的阻力

| 功能 | 說明 |
|---|---|
| 量測時間自動帶入 | 預設使用按下「儲存」當下的時間；要補登過去的紀錄才勾選「補登」 |
| 熟練後簡化檢查清單 | 前 3 次逐項勾選 6 項；之後改成一個「我已完成量測前準備」確認，清單收合起來，點開還看得到 |
| 記住我（90 天） | 登入頁預設勾選，長輩不用常常重新登入；用別人的手機時可以取消 |
| 字體大小（標準／大／特大） | 頂部「Aa」按鈕依序切換：標準 17px → 大 22px（約 1.3 倍）→ 特大 27px（約 1.6 倍），會記在這台裝置。導覽列、步驟列、圖表、數字輸入框都一起放大；特大時部分並排的區塊改成上下排。已在 360px／390px 寬度、三種字級下逐頁檢查不會超出畫面 |
| 防止重複送出 | 網路慢時連按兩下「儲存」只會存一筆 |
| 🔊 語音朗讀 | 衛教每一頁、測驗題目與選項、答題解說、檢查清單都有「朗讀」按鈕，再按一次停止。**有 AI 預錄語音就播預錄檔**（自然、每支手機都一樣）；沒有的內容用**手機內建語音**，並自動挑最自然的中文語音（台灣中文、Natural／增強版優先）。「我的」頁面可以選語音、調語速（慢／一般／快）、試聽（`static/js/speak.js`） |
| ⏱️ 靜坐 5 分鐘倒數 | 量血壓「準備」步驟與檢查清單頁。依國健署「量測前靜坐休息五分鐘」。倒數時保持螢幕亮著（Screen Wake Lock）；時間到會震動＋提示音＋語音提醒，並自動勾選「已靜坐休息 5 分鐘」（可取消）。用結束時間計算剩餘秒數，手機切到背景也不會算錯（`static/js/rest_timer.js`） |
| 📱 加到主畫面（PWA） | 有 App 圖示、全螢幕開啟；Android／電腦版 Chrome 顯示「加到主畫面」按鈕，iPhone 顯示「分享 → 加入主畫面」教學。Service Worker **只快取公開檔案**（CSS、JS、圖示），血壓紀錄等網頁一律向伺服器要、不存在手機快取；沒網路時顯示離線頁（`education/pwa.py`、`static/sw.js`）。需要 https 或 localhost |
| 帳號設定 | 修改密碼（本站不收 Email，所以無法寄信重設密碼）、下載全部紀錄、刪除帳號（需再輸入密碼，血壓紀錄會一併刪除） |

### Nice to Have

| 提案項目 | 狀態 |
|---|---|
| 血壓折線趨勢圖 | ✅ 完成：收縮壓、舒張壓兩條線，加上國健署參考值虛線；伺服器端產生 SVG，不需要外部套件 |
| 依日期篩選紀錄 | ✅ 完成 |
| 紀錄匯出 CSV | ✅ 完成（會套用目前的篩選條件；加了 BOM，用 Excel 開中文不會變亂碼） |
| 每日量測提醒 | ✅ 以「加入行事曆」實作：722 週 14 次提醒＋設定頁的每天提醒（見上方）；LINE 推播列為未來展望 |
| 更多互動題型 | ⏳ 尚未實作 |

### 額外加上的功能

- **7 天平均**：平均只算早上、晚上兩個時段；超過國健署參考值 120/80 mmHg 時，會顯示國健署的建議原文與來源（不做診斷）
- **自動時間**：畫面上有即時時鐘；儲存時用伺服器時間（Asia/Taipei），所以就算頁面開著很久才送出，時間也是對的
- **輸入防呆**：收縮壓必須大於舒張壓、不能選未來時間、數值超出合理範圍會提示，第 2 遍要嘛三格都填、要嘛三格都空

---

## 三、系統架構（對應提案第 08 頁）

| Django 元件 | 本專案中的位置 |
|---|---|
| URL Routing | `config/urls.py` → `education/urls.py`、`records/urls.py`、`accounts/urls.py` |
| View | `education/views.py`（衛教、Quiz 判分、檢查清單、QR）、`records/views.py`（紀錄新增／查詢／篩選／CSV） |
| Template | `templates/base.html`（共用版型）＋各 app 的 `templates/` |
| Model | `records/models.py`（血壓紀錄）、`education/models.py`（Quiz 題目、選項） |
| SQLite Database | `db.sqlite3` |

### 資料表：`BloodPressureRecord`

| 欄位 | 型別 | 說明 |
|---|---|---|
| id | BigAutoField | 紀錄編號（主鍵） |
| user | FK → User | 這筆紀錄屬於誰（個人帳號） |
| systolic | PositiveSmallInteger | 收縮壓（mmHg），兩遍時存平均值 |
| diastolic | PositiveSmallInteger | 舒張壓（mmHg） |
| pulse | PositiveSmallInteger | 心跳（次／分鐘） |
| measured_at | DateTime | 量測日期與時間 |
| period | Char | 早上／晚上／其他（用來計算 722 進度） |
| readings_count | PositiveSmallInteger | 1 = 單次；2 = 兩遍平均 |
| checklist_done | Boolean | 是否完成量測前檢查 |
| note | Char | 備註 |
| created_at | DateTime | 建立時間 |

> 數值範圍限制（收縮壓 50–260、舒張壓 30–160、心跳 30–220）只是為了擋掉打錯字，**不是醫療判讀標準**。

### 資料表：`Challenge722`（我的 722 週）

| 欄位 | 型別 | 說明 |
|---|---|---|
| user | FK → User | 誰的挑戰 |
| start_date | Date | 開始日期；結束日 = 開始日 + 6 天 |
| morning_time | Time | 平常起床後的時間（只用來產生行事曆提醒） |
| evening_time | Time | 平常睡前的時間 |
| created_at | DateTime | 建立時間（最新的一筆就是目前的挑戰） |

挑戰本身不另外存「完成了哪幾格」，而是用期間內的 `BloodPressureRecord`（時段為早上／晚上）即時計算（`records/progress.py`），所以修改或刪除紀錄後，進度和報告會自動更新。

### Quiz：`Question` / `Choice`

題目存在資料庫中，預設 30 題寫在 `education/migrations/0002_seed_quiz.py` 的 `QUIZ`；衛教人員也可以從 `/admin` 新增或修改題目。

**修改題庫的方式**：改 `0002_seed_quiz.py` 的 `QUIZ` 之後，已經執行過 0002 的資料庫不會自動更新，所以要再新增一個 refresh migration（參考 `0003_refresh_quiz.py`，複製一份改名成 `0005_refresh_quiz.py`、`dependencies` 改成 `0004_images`），大家 `migrate` 後就會換成新題目。

題目的 `topic` 對應答錯時「返回重新複習」的主題：`prepare`、`posture`、`722`、`steps` 是網站上的四個主題，`record` 會對應到 `steps`（見 `education/content.py` 的 `REVIEW_TOPIC_ALIASES`）；`care`、`lifestyle` 目前沒有對應主題，答錯時不顯示複習按鈕。

---

## 四、專案結構

```
bp_helper/
├── config/              專案設定（settings、根 URL）
├── education/           首頁、衛教主題、Quiz、檢查清單、QR Code
│   ├── content.py       ★ 衛教文字與檢查清單都在這裡，要改內容就改這個檔案
│   ├── models.py        Quiz 題目／選項
│   ├── context_processors.py   底部導覽列目前亮哪一格
│   ├── migrations/0002_seed_quiz.py   ★ 題庫（30 題）
│   ├── migrations/0003_refresh_quiz.py  已建好的資料庫換成新題庫
│   ├── migrations/0004_images.py        題目圖片、衛教圖片（後台上傳）
│   └── templates/education/illus/     示意圖（inline SVG）
├── records/             血壓紀錄
│   ├── forms.py         輸入表單（兩遍取平均、檢查清單、防呆）
│   ├── charts.py        趨勢圖座標計算
│   ├── progress.py      722 進度計算（格子狀態、平均值）
│   ├── calendar.py      產生 .ics 行事曆檔（722 週、每天提醒）
│   ├── vision.py        拍照辨識血壓（Gemini／Claude 影像辨識）
│   ├── js_tests/        藍牙解析器的 JavaScript 測試
│   └── management/commands/seed_demo.py   展示用假資料
├── accounts/            註冊／登入（記住我）、修改密碼、刪除帳號
├── templates/base.html  共用版型與導覽列
└── static/css/site.css  全站樣式
```

---

## 四之一、預錄語音（Gemini 或 Mac 內建語音）

衛教 13 頁、題庫（題目、選項、解說）、檢查清單、提示語都是固定內容，所以**事先錄好一次**，存成 MP3 放在 `static/speech/` 並一起進 GitHub。之後播放時不需要 API Key、不呼叫任何服務，老師拿到 ZIP 也聽得到。

| 聲音來源 | 指令 | 優點 | 限制 |
|---|---|---|---|
| Google Gemini | `python manage.py generate_speech` | 最自然，可以指定語氣（預設溫暖、稍慢） | 需要 `.env` 的 `GEMINI_API_KEY`；**免費方案的語音額度很少**，可能要分好幾天才錄得完 |
| Mac 內建語音 | `python manage.py generate_speech --engine macos` | 不用 Key、不限次數、一分鐘內錄完 | 只能在 Mac 上產生；音質取決於下載的聲音 |

使用 Mac 語音前，建議先到「系統設定 → 輔助使用 → 朗讀內容 → 系統聲音 → 管理聲音」下載**中文（台灣）**的「美佳」**優化（Enhanced）或高品質（Premium）**版本，然後用 `python manage.py generate_speech --list-voices` 確認，程式會自動挑最好的那個。

```bash
python manage.py generate_speech --dry-run   # 看還缺幾段
python manage.py generate_speech             # Gemini（預設聲音 Sulafat：溫暖；--voice 可換）
python manage.py generate_speech --engine macos            # Mac 內建語音（--voice 可指定、--rate 調語速）
```

- **可以中斷**：已經產生的會跳過。Gemini 遇到「每分鐘」額度會自動等一下再繼續；遇到「每天」額度會停下來，並顯示上限次數
- **同一段朗讀最好用同一種聲音**：換聲音來源或聲音前，先 `rm static/speech/*.mp3` 清空再重錄
- **測驗選項是隨機排序的**：題目、每個選項、A／B／C 分開錄，播放時依畫面上的順序接起來
- **內容改了**：檔名是「文字內容的雜湊」，文字一改就會被視為新的一段；重新執行指令補上即可，`--prune` 可刪掉不再使用的舊檔
- 只要其中一段沒有預錄，那一整段朗讀就改用手機語音，避免講到一半聲音換人
- 對照表：`static/speech/index.json`（每個檔案對應哪一句話、用哪個聲音）

---

## 五、管理後台與上傳圖片

網址：`/admin/`。第一次使用先建立管理員：`python manage.py createsuperuser`。

| 後台項目 | 可以做什麼 |
|---|---|
| 衛教與測驗 → 測驗題目 | 新增／修改題目與選項；可上傳**題目圖片**（顯示在題目下方）。存檔時會檢查「至少 2 個選項、剛好 1 個正確答案」 |
| 衛教與測驗 → 衛教圖片 | 選「哪個主題的第幾頁」並上傳圖片，就會**替換那一頁的示意圖**；刪掉這筆就恢復成原本的 SVG 示意圖 |
| 血壓紀錄 | 查看所有人的血壓紀錄與 722 週挑戰 |
| 認證與授權 → 使用者 | 管理帳號；勾「工作人員狀態」＋「超級使用者狀態」即可成為共同管理者 |

圖片限制：JPG／PNG／WebP／GIF，最大 5 MB（不收 SVG，因為 SVG 裡可以藏程式碼）。

**上傳的圖片存在哪裡**：專案的 `media/` 資料夾。它跟 `db.sqlite3` 一樣是「網站資料」，不會進 GitHub（已寫在 `.gitignore`）。換電腦或部署時要連同 `db.sqlite3` 一起複製 `media/`。
正式上線（`DEBUG=0`）時，Django 不會提供 `media/` 的檔案，要在主機設定：PythonAnywhere 的 Web 頁面 → Static files 再加一列，URL 填 `/media/`、Directory 填專案的 `media` 資料夾路徑。

**注意**：題目若之後又用 refresh migration（例如 `0005_refresh_quiz`）整批重建，後台改過的題目與題目圖片都會被換掉；衛教圖片不受影響。

---

### 上傳圖片自動縮小

後台上傳的衛教圖片、題目圖片，存檔時會自動：依 EXIF 轉正 → 長邊縮到 1200 像素 → 存成 WebP → 去掉 EXIF（含拍攝地點 GPS）→ 檔名加內容雜湊。
圖片網址會隨內容改變，所以手機可以快取 30 天。這個功能做出來之前就上傳的圖，執行一次：

```bash
python manage.py shrink_images --dry-run   # 先看會處理哪些、目前多大
python manage.py shrink_images             # 縮小並換掉原檔
```

---

### 全班同時使用的壓力測試（`docs/loadtest.py`）

模擬 N 位同學「同一秒」掃 QR Code，各自完成：註冊 → 看衛教 → 小測驗 5 題 → 新增一筆血壓 → 看紀錄（每人 19 個請求）。
在 2 核心的雲端主機上、安全模式（`demo.sh` 的設定）實測：

| 同時人數 | 全部完成 | 錯誤 | 最慢的步驟（送出註冊：密碼雜湊運算） |
|---|---|---|---|
| 30 | 8.0 秒 | 0 | 中位數 2.7 秒、最慢 3.3 秒 |
| 60 | 17.3 秒 | 0 | — |

60 人同時註冊原本會出現 `database is locked`，在 `config/settings.py` 加上 20 秒等候與 IMMEDIATE 交易（[Django 官方 SQLite notes](https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes) 的建議）、開啟 WAL 讓讀寫互不阻擋（[SQLite 官方文件](https://www.sqlite.org/wal.html)）後消失。
這個測試不含網路（Cloudflare Tunnel、現場 Wi-Fi）；Cloudflare Quick Tunnel 每條最多同時 200 個進行中的請求。

### 報告用圖（`docs/make_diagrams.py`）

ER 圖、系統架構圖、「儲存一筆血壓」功能追蹤圖，直接從 Model 與 urls.py 產生，輸出在 `docs/diagrams/`。程式改了重跑一次即可（需要 Graphviz：`brew install graphviz`）。

---

## 五之一、上線安全設定

`config/settings.py` 用環境變數區分「本機開發」和「上線」：

| 環境變數 | 本機預設 | 上線時 |
|---|---|---|
| `DJANGO_DEBUG` | `1` | 設為 `0` |
| `DJANGO_SECRET_KEY` | 開發用假金鑰 | **必填**；`DEBUG=0` 卻沒設定時會直接報錯，避免把不安全的設定推上線 |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | 你的網域 |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | 空 | `https://你的網域` |
| `DJANGO_SSL_REDIRECT` | — | 預設 `1`（http 自動轉 https）；前面已經是 https 的 Tunnel 設 `0` |
| `DJANGO_SERVE_MEDIA` | — | `1` = 後台上傳的圖片由 Django 提供（`demo.sh` 會開）；正式主機改由主機設定 |

`DEBUG=0` 時會自動開啟 HTTPS-only Cookie、HSTS、HTTPS 轉址，網址打錯或系統出錯時顯示友善的錯誤頁（`templates/404.html`、`500.html`、`403_csrf.html`），不會露出程式碼與設定；錯誤細節只印在終端機。資料庫 `db.sqlite3` 與 `.venv/` 都寫在 `.gitignore`，不會被上傳到 GitHub。

---

## 五之二、上台 Demo：一鍵開給大家用（`demo.sh`）

不用架主機，直接用自己的 Mac 當伺服器，透過 Cloudflare Tunnel 產生一個 https 網址，台下觀眾用任何網路（4G／5G、別的 Wi-Fi）都能開。

```bash
brew install cloudflared          # 只要裝一次
cd ~/Downloads/bp_helper
./demo.sh                         # 按 Ctrl+C 關閉
```

`demo.sh` 會自動：
1. 在 `.env` 產生 `DJANGO_SECRET_KEY`（第一次才會；只存在自己電腦）
2. 用**安全模式**（`DEBUG=0`）啟動 Django，只開放 `127.0.0.1` 給 Tunnel 連，允許 `*.trycloudflare.com`
3. 關掉上次沒關乾淨、占用 8000 port 的程式
4. 開 Tunnel（`--protocol http2`，避開會擋 QUIC 的網路），等連線註冊完成才印網址
5. 印出網址與 QR Code，並在瀏覽器打開 `/qr/` 頁，可以直接投影給台下掃

注意事項：
- 每次執行網址都不同；終端機不要關、電腦不要睡眠（可在「系統設定 → 電池」暫時關掉自動睡眠）。
- 安全模式下登入 Cookie 只走 https，電腦上也請用印出來的 https 網址開，不要用 `http://127.0.0.1:8000`。
- 執行紀錄在 `.demo/`（`django.log` 看錯誤、`tunnel.log` 看連線），已寫在 `.gitignore`。
- Tunnel 出現 `429` 代表短時間開太多次，等 5～10 分鐘再執行。
- 拍照辨識共用同一把 Gemini 免費 Key，台下很多人同時拍可能把當天額度用完；用完時網站會請使用者改成手動輸入。

---

## 六、部署上線（W15 里程碑）— 以 PythonAnywhere 免費方案為例

1. 註冊 PythonAnywhere，開一個 **Bash console**：
   ```bash
   git clone <你們的 repo>   # 或用 Files 頁面上傳 zip 後 unzip
   cd bp_helper
   python3.12 -m venv ~/.venv-bp && source ~/.venv-bp/bin/activate
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   ```
2. **Web** 頁面 → Add a new web app → Manual configuration → Python 3.12
   - Virtualenv：`/home/<帳號>/.venv-bp`
   - Static files：URL 填 `/static/`，Directory 填 `/home/<帳號>/bp_helper/staticfiles`
3. 編輯 WSGI configuration file，換成：
   ```python
   import os, sys
   path = "/home/<帳號>/bp_helper"
   if path not in sys.path:
       sys.path.insert(0, path)
   os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
   os.environ["DJANGO_DEBUG"] = "0"
   os.environ["DJANGO_SECRET_KEY"] = "<一串很長的隨機字串>"
   os.environ["DJANGO_ALLOWED_HOSTS"] = "<帳號>.pythonanywhere.com"
   os.environ["DJANGO_CSRF_TRUSTED_ORIGINS"] = "https://<帳號>.pythonanywhere.com"
   from django.core.wsgi import get_wsgi_application
   application = get_wsgi_application()
   ```
   產生 SECRET_KEY：`python -c "import secrets; print(secrets.token_urlsafe(50))"`
4. 按 **Reload**，打開 `https://<帳號>.pythonanywhere.com/qr/`，印出 QR Code 就能用手機掃碼開啟。

---

## 七、分工對照（提案第 09 頁）

| 組員 | 負責 | 主要檔案 |
|---|---|---|
| 李佳蓁｜內容與前端 | 衛教內容、前端版面與 RWD | `education/content.py`、`templates/`、`static/css/site.css`、`illus/` |
| 李岱諭｜後端與資料庫 | Model、View、登入與血壓紀錄、部署 | `records/`、`accounts/`、`config/settings.py` |
| 陳戎慈｜互動與呈現 | 操作流程、Quiz、檢查清單、紀錄呈現 | `education/views.py`（Quiz）、`0002_seed_quiz.py`、`record_list.html` |

---

## 八、資料來源

- 衛生福利部國民健康署「居家量血壓 722」衛教資訊：https://www.mohw.gov.tw/cp-16-81625-1.html
- 衛生福利部新聞稿（健康成人 7 天平均參考值 120/80 mmHg）：https://www.mohw.gov.tw/cp-6651-78746-1.html

### 單次血壓警語（`records/alerts.py`）

用「兩遍平均後」的數值判斷，儲存前（確認頁）與儲存後（紀錄頁最上方，只顯示一次）都會提醒，歷史紀錄旁也會標示。

| 等級 | 門檻 | 網站的提醒 | 出處 |
|---|---|---|---|
| 非常高 | 收縮壓 > 180 或 舒張壓 > 120 mmHg | 有胸痛、呼吸急促、背痛、麻木、無力、視力改變、說話困難 → 立即撥 119（附撥號按鈕）；沒有 → 安靜休息至少 1 分鐘再量，仍一樣高請盡快聯絡醫療人員 | [AHA｜When to call 911 for high blood pressure](https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure) |
| 偏低 | 收縮壓 < 90 或 舒張壓 < 60 mmHg | 沒有不舒服通常不用擔心，可靜坐 5 分鐘再量；頭暈、噁心等 → 聯絡醫療人員；昏倒或意識不清 → 119 | [AHA｜Low blood pressure](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/low-blood-pressure-when-blood-pressure-is-too-low)、[Mayo Clinic｜Low blood pressure](https://www.mayoclinic.org/diseases-conditions/low-blood-pressure/symptoms-causes/syc-20355465)、國健署 722 |

介於中間的「偏高」不做單次警語：單次讀數不能直接確診（題庫 Q18），改看 7 天平均是否超過國健署參考值 120/80。警語文字屬醫療相關內容，正式上線前應請醫護專業人員審閱。

### 小測驗題庫（30 題，6 類 × 5 題，組員整理）

每題的類別與出處存在資料庫（`Question.category / source_title / source_url / source_note`，由 migration `0005_question_sources` 寫入），答題後顯示在解說下面，後台可以修改。

| 類別 | 題號 | 主要出處 |
|---|---|---|
| 量測前 | Q01–Q05 | 國健署｜722量測原則 |
| 量測姿勢 | Q06–Q10 | AHA｜居家血壓量測（Q09：國健署 722） |
| 量測習慣 | Q11–Q15 | 國健署｜722量測原則（Q14：AHA 居家量測） |
| 紀錄與判讀 | Q16–Q20 | AHA｜居家血壓量測、國健署 722、國健署｜血壓認識與管理 |
| 迷思與照護 | Q21–Q25 | 國健署｜血壓認識與管理、AHA｜居家量測、AHA｜急症警訊 |
| 生活習慣 | Q26–Q30 | 衛福部｜722與3C、AHA、國健署 722；Q30 為設計原則 |

出處網址：
- 國健署｜722量測原則：https://www.hpa.gov.tw/4705/17466/n
- 衛福部｜722與3C：https://www.mohw.gov.tw/cp-16-87239-1.html
- 國健署｜血壓認識與管理：https://www.hpa.gov.tw/Pages/Detail.aspx?nodeid=4705&pid=16550&sid=17705
- AHA｜居家血壓量測：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
- AHA｜急症警訊（台灣緊急電話 119）：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure

**安全界線**：題庫適用一般成人衛教，不是診斷工具；孕婦、特殊疾病或有個別治療目標者，依醫療人員建議。正式上線前應請醫護專業人員審閱。
**設計說明**：缺測處理（Q15）、尊重同意（Q24）、互動自由（Q30）是本專題的設計建議，不是獨立的臨床指引，網站上會照實標示。

本網站僅供衛教與紀錄使用，不能取代醫師的診斷。
