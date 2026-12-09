"""
單次血壓的安全警語：量到「非常高」或「偏低」時提醒使用者下一步怎麼做。

門檻與建議全部照下列出處，不自行增減：
  - 非常高：AHA「When to call 911 for high blood pressure」
      讀數高於 180/120 mm Hg 為高血壓危象（收縮壓或舒張壓任一超過即算）。
      有胸痛、呼吸急促、背痛、麻木、無力、視力改變、說話困難 → 立即撥急救電話（台灣 119），不要等。
      沒有這些症狀 → 至少等 1 分鐘再量一次；仍一樣高 → 盡快聯絡醫療人員。
  - 偏低：AHA「Low blood pressure – when blood pressure is too low」
      低於 90/60 mm Hg 為低血壓（任一低於即算）；單次偏低若沒有症狀通常不用擔心；
      頭暈、噁心等症狀 → 聯絡醫療人員。
      「昏倒、意識不清 → 撥 119」依 Mayo Clinic：極低血壓／休克症狀（含意識混亂）要撥急救電話。
  - 休息後再量：國健署 722「量測前靜坐休息 5 分鐘」，量測前的準備沒做好是讀數異常的常見原因。

介於中間的「偏高」不在這裡提醒：單次讀數不能直接確診（題庫 Q18），
改由 7 天平均與國健署參考值 120/80 比較（records/progress.py）。
用「兩遍平均後」存進資料庫的數值判斷，和畫面上顯示的一致。
本網站不是診斷工具，警語只是提醒下一步，不判斷是否生病。
"""

VERY_HIGH_SYS, VERY_HIGH_DIA = 180, 120   # 高於（>）才算
LOW_SYS, LOW_DIA = 90, 60                 # 低於（<）才算

SOURCE_AHA_CRISIS = {
    "name": "AHA｜急症警訊：血壓高於 180/120 時怎麼辦",
    "url": "https://www.heart.org/en/health-topics/high-blood-pressure/"
           "understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure",
}
SOURCE_AHA_LOW = {
    "name": "AHA｜低血壓：血壓太低時",
    "url": "https://www.heart.org/en/health-topics/high-blood-pressure/"
           "the-facts-about-high-blood-pressure/low-blood-pressure-when-blood-pressure-is-too-low",
}
SOURCE_MAYO_LOW = {
    "name": "Mayo Clinic｜低血壓（休克症狀要撥急救電話）",
    "url": "https://www.mayoclinic.org/diseases-conditions/low-blood-pressure/symptoms-causes/syc-20355465",
}

ALERT_SOURCES = {"crisis": SOURCE_AHA_CRISIS, "low": SOURCE_AHA_LOW, "mayo": SOURCE_MAYO_LOW}

VERY_HIGH = "very_high"
LOW = "low"


def assess(systolic, diastolic):
    """回傳 VERY_HIGH、LOW 或 None（不需要警語）"""
    if systolic is None or diastolic is None:
        return None
    if systolic > VERY_HIGH_SYS or diastolic > VERY_HIGH_DIA:
        return VERY_HIGH
    if systolic < LOW_SYS or diastolic < LOW_DIA:
        return LOW
    return None


def thresholds():
    """給前端（儲存前的預覽）用，避免 JavaScript 另外寫一份數字"""
    return {"very_high_sys": VERY_HIGH_SYS, "very_high_dia": VERY_HIGH_DIA,
            "low_sys": LOW_SYS, "low_dia": LOW_DIA}
