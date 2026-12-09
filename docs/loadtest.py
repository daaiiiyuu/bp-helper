"""
壓力測試：模擬全班同時掃 QR Code 使用網站（註冊 → 衛教 → 小測驗 5 題 → 新增血壓 → 看紀錄）

    pip install requests
    ./demo.sh                                            # 先用 demo.sh 開網站（安全模式）
    python docs/loadtest.py http://127.0.0.1:8000 30     # 另開一個終端機：30 人同時

注意：會真的建立測試帳號（load＊＊＊＊＊_編號）與血壓紀錄，測完可以到後台刪掉。
"""

import re, sys, threading, time, statistics, random
import requests
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 30
HDR = {"X-Forwarded-Proto": "https"}            # 模擬經過 Tunnel（https）
CHECKS = ["no_stimulant", "no_hold_urine", "rested", "posture_ok", "cuff_ok", "quiet"]
times, errors, lock = [], [], threading.Lock()
start = threading.Barrier(N)
tag = str(int(time.time()))[-5:]

def req(s, method, path, step, **kw):
    t = time.perf_counter()
    hdr = {**HDR, "Referer": B.replace("http://", "https://") + path, "Origin": B.replace("http://", "https://")}
    try:
        r = s.request(method, B + path, headers=hdr, timeout=60, allow_redirects=False, **kw)
        for _ in range(10):                      # 自己跟著轉址，才能在每一步把 Secure cookie 改成 http 也送得出去
            for c in s.cookies: c.secure = False
            if not r.is_redirect: break
            loc = r.headers["Location"]
            r = s.get(loc if loc.startswith("http") else B + loc, headers=hdr, timeout=60, allow_redirects=False)
    except Exception as e:
        with lock: errors.append((step, repr(e)[:80]))
        return None
    for c in s.cookies: c.secure = False
    dt = time.perf_counter() - t
    with lock:
        times.append((step, dt))
        if r.status_code >= 400: errors.append((step, r.status_code))
    return r

def csrf(s): return s.cookies.get("csrftoken")

def student(i):
    s = requests.Session()
    start.wait()
    req(s, "GET", "/", "首頁")
    req(s, "GET", "/accounts/signup/", "註冊頁")
    pw = "Pw-722-test-" + str(i)
    req(s, "POST", "/accounts/signup/", "送出註冊",
        data={"username": f"load{tag}_{i}", "password1": pw, "password2": pw, "csrfmiddlewaretoken": csrf(s)})
    req(s, "GET", "/learn/posture/1/", "衛教頁")
    r = req(s, "GET", "/quiz/", "開始測驗")
    for n in range(1, 6):
        r = req(s, "GET", f"/quiz/{n}/", "測驗題目")
        ids = re.findall(r'name="choice" value="(\d+)"', r.text) if r is not None else []
        if ids:
            req(s, "POST", f"/quiz/{n}/", "作答", data={"choice": random.choice(ids), "csrfmiddlewaretoken": csrf(s)})
    req(s, "GET", "/quiz/result/", "測驗結果")
    req(s, "GET", "/records/new/", "量血壓頁")
    data = {"systolic_1": 120 + i % 15, "diastolic_1": 78, "pulse_1": 70,
            "systolic_2": 118 + i % 15, "diastolic_2": 76, "pulse_2": 71,
            "period": "morning", "csrfmiddlewaretoken": csrf(s), **{f"check_{k}": "on" for k in CHECKS}}
    r = req(s, "POST", "/records/new/", "儲存血壓", data=data)
    if r is not None and "已儲存" not in r.text:
        with lock: errors.append(("儲存血壓", "沒有出現已儲存"))
    req(s, "GET", "/records/", "紀錄頁")

t0 = time.perf_counter()
th = [threading.Thread(target=student, args=(i,)) for i in range(N)]
[t.start() for t in th]; [t.join() for t in th]
total = time.perf_counter() - t0
by = {}
for step, dt in times: by.setdefault(step, []).append(dt)
print(f"{N} 人同時操作，全部完成 {total:.1f} 秒，共 {len(times)} 個請求，錯誤 {len(errors)} 個")
print(f"{'步驟':<8} {'次數':>4} {'中位數':>8} {'最慢':>8}")
for step, v in by.items():
    print(f"{step:<8} {len(v):>4} {statistics.median(v)*1000:>6.0f}ms {max(v)*1000:>6.0f}ms")
from collections import Counter
if errors: print("錯誤：", Counter(errors).most_common(8))
