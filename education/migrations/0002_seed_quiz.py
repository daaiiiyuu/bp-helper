"""預設 30 題生活血壓小挑戰；migrate 時寫入，之後可由既有 admin 編輯。
來源：生活血壓小挑戰_30題題庫.xlsx／生活情境題庫。
原表僅有健康小提醒，因此 explanation 與 tip 使用相同文字。
適用尚未執行原本 0002 題庫 migration 的專案。
"""

from django.db import migrations


QUIZ = [
    # Q01｜量測前｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 1,
        "text": '剛買菜回家，想量血壓，你會先做什麼？',
        "choices": [
            ('A', '直接量', False),
            ('B', '坐著安靜休息至少5分鐘', True),
            ('C', '邊整理東西邊量', False),
        ],
        "explanation": '先讓身體休息一下，量出的數字更能反映安靜時的血壓。',
        "tip": '先讓身體休息一下，量出的數字更能反映安靜時的血壓。',
        "topic": 'prepare',
    },
    # Q02｜量測前｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 2,
        "text": '剛喝完咖啡，現在要量血壓嗎？',
        "choices": [
            ('A', '至少等30分鐘再量', True),
            ('B', '現在就量', False),
            ('C', '喝杯茶再量', False),
        ],
        "explanation": '咖啡因可能影響血壓，量測前半小時避免咖啡及茶。',
        "tip": '咖啡因可能影響血壓，量測前半小時避免咖啡及茶。',
        "topic": 'prepare',
    },
    # Q03｜量測前｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 3,
        "text": '剛散步運動回來，哪個安排比較好？',
        "choices": [
            ('A', '站著馬上量', False),
            ('B', '喝咖啡後量', False),
            ('C', '運動後至少等30分鐘再量', True),
        ],
        "explanation": '運動會讓血壓暫時變動，等身體恢復後再測量。',
        "tip": '運動會讓血壓暫時變動，等身體恢復後再測量。',
        "topic": 'prepare',
    },
    # Q04｜量測前｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 4,
        "text": '準備量血壓時突然想上廁所，你會？',
        "choices": [
            ('A', '忍一下先量', False),
            ('B', '先上廁所，再休息後量', True),
            ('C', '量到一半再去', False),
        ],
        "explanation": '膀胱太滿可能影響血壓，先排尿再開始會更合適。',
        "tip": '膀胱太滿可能影響血壓，先排尿再開始會更合適。',
        "topic": 'prepare',
    },
    # Q05｜量測前｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 5,
        "text": '剛洗完熱水澡，怎麼安排量測？',
        "choices": [
            ('A', '等至少30分鐘', True),
            ('B', '立刻量', False),
            ('C', '一邊吹頭髮一邊量', False),
        ],
        "explanation": '洗澡可能暫時影響血壓，建議與量測間隔半小時。',
        "tip": '洗澡可能暫時影響血壓，建議與量測間隔半小時。',
        "topic": 'prepare',
    },
    # Q06｜量測姿勢｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 6,
        "text": '在餐桌旁量血壓，雙腳怎麼放比較好？',
        "choices": [
            ('A', '翹腳', False),
            ('B', '踮腳', False),
            ('C', '平放地面', True),
        ],
        "explanation": '雙腳平放、背部有支撐，可以減少姿勢帶來的影響。',
        "tip": '雙腳平放、背部有支撐，可以減少姿勢帶來的影響。',
        "topic": 'posture',
    },
    # Q07｜量測姿勢｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 7,
        "text": '手臂放在哪裡比較適合量血壓？',
        "choices": [
            ('A', '桌上有支撐，與心臟同高', True),
            ('B', '自然垂在身旁', False),
            ('C', '高舉過頭', False),
        ],
        "explanation": '讓手臂有支撐並與心臟同高，能減少高度造成的誤差。',
        "tip": '讓手臂有支撐並與心臟同高，能減少高度造成的誤差。',
        "topic": 'posture',
    },
    # Q08｜量測姿勢｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 8,
        "text": '天氣冷，穿著厚外套可以直接綁壓脈帶嗎？',
        "choices": [
            ('A', '直接套在外套上', False),
            ('B', '露出上臂再綁', True),
            ('C', '把外套袖口緊緊捲起', False),
        ],
        "explanation": '壓脈帶應接觸裸露上臂，避免厚衣或緊袖影響測量。',
        "tip": '壓脈帶應接觸裸露上臂，避免厚衣或緊袖影響測量。',
        "topic": 'posture',
    },
    # Q09｜量測姿勢｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 9,
        "text": '家人正在和你聊天，血壓計開始充氣了，你會？',
        "choices": [
            ('A', '繼續聊天', False),
            ('B', '邊講邊比手勢', False),
            ('C', '先安靜，量完再聊', True),
        ],
        "explanation": '量測時保持安靜、不移動，有助於取得較可靠的讀數。',
        "tip": '量測時保持安靜、不移動，有助於取得較可靠的讀數。',
        "topic": 'posture',
    },
    # Q10｜量測姿勢｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 10,
        "text": '想買一台家用血壓計，怎麼挑比較好？',
        "choices": [
            ('A', '選經驗證的上臂式血壓計及合適袖帶', True),
            ('B', '只看外觀', False),
            ('C', '只看螢幕大小', False),
        ],
        "explanation": '選擇經準確性驗證的上臂式血壓計，並確認袖帶尺寸合適。',
        "tip": '選擇經準確性驗證的上臂式血壓計，並確認袖帶尺寸合適。',
        "topic": 'posture',
    },
    # Q11｜量測習慣｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 11,
        "text": '想了解自己一週的血壓變化，怎麼安排？',
        "choices": [
            ('A', '只在週末量', False),
            ('B', '連續7天早晚各量一回，每回兩遍', True),
            ('C', '只在不舒服時量', False),
        ],
        "explanation": '這就是722原則，規律量測可幫助了解血壓趨勢。',
        "tip": '這就是722原則，規律量測可幫助了解血壓趨勢。',
        "topic": '722',
    },
    # Q12｜量測習慣｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 12,
        "text": '早上起床後，什麼時候比較適合量？',
        "choices": [
            ('A', '早餐和咖啡後馬上量', False),
            ('B', '運動後馬上量', False),
            ('C', '排尿後、早餐前，休息再量', True),
        ],
        "explanation": '早上可在起床後排尿、早餐前量測，並先安靜休息。',
        "tip": '早上可在起床後排尿、早餐前量測，並先安靜休息。',
        "topic": '722',
    },
    # Q13｜量測習慣｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 13,
        "text": '晚上準備睡覺，你想安排血壓紀錄，哪個時機較好？',
        "choices": [
            ('A', '睡前安靜休息後', True),
            ('B', '剛洗完澡', False),
            ('C', '吃宵夜時', False),
        ],
        "explanation": '晚間可在睡前固定時段量測，避免剛洗澡或飲食後測量。',
        "tip": '晚間可在睡前固定時段量測，避免剛洗澡或飲食後測量。',
        "topic": '722',
    },
    # Q14｜量測習慣｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 14,
        "text": '第一次量完後，第二次什麼時候量？',
        "choices": [
            ('A', '立刻連按', False),
            ('B', '間隔至少1分鐘', True),
            ('C', '隔天才量', False),
        ],
        "explanation": '同一回量兩次，間隔至少1分鐘，能減少單次讀數的影響。',
        "tip": '同一回量兩次，間隔至少1分鐘，能減少單次讀數的影響。',
        "topic": '722',
    },
    # Q15｜量測習慣｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 15,
        "text": '今天早上忘了量血壓，你會？',
        "choices": [
            ('A', '明天一次量四遍補回來', False),
            ('B', '隨便填一個數字', False),
            ('C', '如實留空，下一個時段繼續量', True),
        ],
        "explanation": '不需要補造數字；如實記錄缺測，持續原本的量測計畫。',
        "tip": '不需要補造數字；如實記錄缺測，持續原本的量測計畫。',
        "topic": '722',
    },
    # Q16｜紀錄與判讀｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 16,
        "text": '兩次量出來的數字不完全一樣，怎麼記？',
        "choices": [
            ('A', '保留兩次讀數並看平均', True),
            ('B', '只記較低的', False),
            ('C', '只記較高的', False),
        ],
        "explanation": '血壓會自然變動，保留原始讀數與平均值更有參考價值。',
        "tip": '血壓會自然變動，保留原始讀數與平均值更有參考價值。',
        "topic": 'record',
    },
    # Q17｜紀錄與判讀｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 17,
        "text": '量完血壓後，你會留下哪些資料？',
        "choices": [
            ('A', '只寫今天正常', False),
            ('B', '日期、時間與血壓讀數', True),
            ('C', '只寫心情', False),
        ],
        "explanation": '日期、時間與實際讀數可以幫助你和醫師了解變化。',
        "tip": '日期、時間與實際讀數可以幫助你和醫師了解變化。',
        "topic": 'record',
    },
    # Q18｜紀錄與判讀｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 18,
        "text": '今天的血壓比昨天高一點，你會怎麼看？',
        "choices": [
            ('A', '直接判定得了高血壓', False),
            ('B', '刪掉今天的紀錄', False),
            ('C', '先確認量測方式，觀察多日趨勢', True),
        ],
        "explanation": '單次讀數不能直接確診，規律量測與長期趨勢更有意義。',
        "tip": '單次讀數不能直接確診，規律量測與長期趨勢更有意義。',
        "topic": 'record',
    },
    # Q19｜紀錄與判讀｜來源：https://www.hpa.gov.tw/Pages/Detail.aspx?nodeid=4705&pid=16550&sid=17705
    {
        "order": 19,
        "text": '最近幾天的血壓都偏高，下一步是？',
        "choices": [
            ('A', '帶紀錄向醫療人員諮詢', True),
            ('B', '自己加藥', False),
            ('C', '等有症狀再處理', False),
        ],
        "explanation": '持續偏高值得專業評估，帶上紀錄有助於醫師判斷。',
        "tip": '持續偏高值得專業評估，帶上紀錄有助於醫師判斷。',
        "topic": 'record',
    },
    # Q20｜紀錄與判讀｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 20,
        "text": '回診時，哪份紀錄最能幫助醫師了解血壓？',
        "choices": [
            ('A', '只挑最低的一筆', False),
            ('B', '完整的多日血壓紀錄', True),
            ('C', '只記回診當天', False),
        ],
        "explanation": '完整紀錄能反映日常變化，不必刻意挑選好看的數字。',
        "tip": '完整紀錄能反映日常變化，不必刻意挑選好看的數字。',
        "topic": 'record',
    },
    # Q21｜迷思與照護｜來源：https://www.hpa.gov.tw/Pages/Detail.aspx?nodeid=4705&pid=16550&sid=17705
    {
        "order": 21,
        "text": '今天精神很好，沒有頭暈，還需要定期量血壓嗎？',
        "choices": [
            ('A', '不舒服才需要', False),
            ('B', '只有吃藥的人需要', False),
            ('C', '仍然值得定期量測', True),
        ],
        "explanation": '血壓偏高可能沒有明顯症狀，不能只靠感覺判斷。',
        "tip": '血壓偏高可能沒有明顯症狀，不能只靠感覺判斷。',
        "topic": 'care',
    },
    # Q22｜迷思與照護｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 22,
        "text": '最近血壓變穩定了，可以自己停藥嗎？',
        "choices": [
            ('A', '先與開藥醫師討論', True),
            ('B', '先停幾天看看', False),
            ('C', '改成想到才吃', False),
        ],
        "explanation": '血壓穩定可能與治療有關，不宜自行停藥或改劑量。',
        "tip": '血壓穩定可能與治療有關，不宜自行停藥或改劑量。',
        "topic": 'care',
    },
    # Q23｜迷思與照護｜來源：https://www.hpa.gov.tw/Pages/Detail.aspx?nodeid=4705&pid=16550&sid=17705
    {
        "order": 23,
        "text": '在診間量得比較高，家裡比較低，怎麼辦？',
        "choices": [
            ('A', '只相信較低的', False),
            ('B', '保留居家紀錄，請醫師評估', True),
            ('C', '以後不量了', False),
        ],
        "explanation": '環境與緊張可能影響讀數，居家紀錄可協助專業判斷。',
        "tip": '環境與緊張可能影響讀數，居家紀錄可協助專業判斷。',
        "topic": 'care',
    },
    # Q24｜迷思與照護｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 24,
        "text": '家人不擅長操作手機，怎麼幫他記錄比較好？',
        "choices": [
            ('A', '替他猜一個數字', False),
            ('B', '只記自己覺得重要的', False),
            ('C', '徵得同意後協助記下實際讀數', True),
        ],
        "explanation": '協助紀錄時尊重本人意願，並保留真實的量測資訊。',
        "tip": '協助紀錄時尊重本人意願，並保留真實的量測資訊。',
        "topic": 'care',
    },
    # Q25｜迷思與照護｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/when-to-call-911-for-high-blood-pressure
    {
        "order": 25,
        "text": '突然出現胸痛、呼吸困難或說話不清，你會？',
        "choices": [
            ('A', '立即撥119求助', True),
            ('B', '先完成一週紀錄', False),
            ('C', '睡一覺再看看', False),
        ],
        "explanation": '這些可能是急症警訊，應立即求助，不要為了量血壓延誤就醫。',
        "tip": '這些可能是急症警訊，應立即求助，不要為了量血壓延誤就醫。',
        "topic": 'care',
    },
    # Q26｜生活習慣｜來源：https://www.mohw.gov.tw/cp-16-87239-1.html
    {
        "order": 26,
        "text": '外食點餐時，想照顧血壓可以怎麼做？',
        "choices": [
            ('A', '多加醬汁', False),
            ('B', '請店家少鹽、醬汁另外放', True),
            ('C', '用醃菜取代青菜', False),
        ],
        "explanation": '減少額外的鹽與醬料，有助於控制鈉攝取。',
        "tip": '減少額外的鹽與醬料，有助於控制鈉攝取。',
        "topic": 'lifestyle',
    },
    # Q27｜生活習慣｜來源：https://www.mohw.gov.tw/cp-16-87239-1.html
    {
        "order": 27,
        "text": '想開始規律活動，哪種方式比較適合？',
        "choices": [
            ('A', '完全不動', False),
            ('B', '第一天就挑戰極限', False),
            ('C', '依身體狀況循序增加活動', True),
        ],
        "explanation": '規律且適合自身狀況的活動有助健康；有疾病或不適時先諮詢專業人員。',
        "tip": '規律且適合自身狀況的活動有助健康；有疾病或不適時先諮詢專業人員。',
        "topic": 'lifestyle',
    },
    # Q28｜生活習慣｜來源：https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home/
    {
        "order": 28,
        "text": '今天事情很多、心情緊張，量測前可以怎麼做？',
        "choices": [
            ('A', '找安靜地方坐下休息', True),
            ('B', '邊處理工作邊量', False),
            ('C', '快速量完就好', False),
        ],
        "explanation": '先留一段安靜時間，避免緊張和活動干擾讀數。',
        "tip": '先留一段安靜時間，避免緊張和活動干擾讀數。',
        "topic": 'lifestyle',
    },
    # Q29｜生活習慣｜來源：https://www.hpa.gov.tw/4705/17466/n
    {
        "order": 29,
        "text": '想養成量血壓的習慣，哪個方法比較實際？',
        "choices": [
            ('A', '想到才量', False),
            ('B', '設定固定早晚提醒', True),
            ('C', '每次改不同時間', False),
        ],
        "explanation": '固定時段能幫助建立習慣，也讓不同日期的紀錄更容易比較。',
        "tip": '固定時段能幫助建立習慣，也讓不同日期的紀錄更容易比較。',
        "topic": 'lifestyle',
    },
    # Q30｜生活習慣｜來源：設計原則（非醫療指引）
    {
        "order": 30,
        "text": '家人今天不想做衛教小挑戰，你會？',
        "choices": [
            ('A', '要求他全部答完', False),
            ('B', '用分數責備他', False),
            ('C', '讓他自由選擇，提供需要的衛教', True),
        ],
        "explanation": '衛教是協助理解與建立習慣，不是考試；尊重使用者的步調。',
        "tip": '衛教是協助理解與建立習慣，不是考試；尊重使用者的步調。',
        "topic": 'lifestyle',
    },
]


def seed(apps, schema_editor):
    Question = apps.get_model("education", "Question")
    Choice = apps.get_model("education", "Choice")
    alias = schema_editor.connection.alias
    for q in QUIZ:
        question = Question.objects.using(alias).create(
            order=q["order"], text=q["text"], explanation=q["explanation"],
            tip=q["tip"], topic_slug=q["topic"],
        )
        for label, text, correct in q["choices"]:
            Choice.objects.using(alias).create(
                question=question, label=label, text=text, is_correct=correct,
            )


def unseed(apps, schema_editor):
    Question = apps.get_model("education", "Question")
    alias = schema_editor.connection.alias
    # 同時比對題號與原始題目，避免只按 order 刪除其他題目。
    # 若管理員已改過題目文字，回滾時保留該題。
    for q in QUIZ:
        Question.objects.using(alias).filter(
            order=q["order"], text=q["text"],
        ).delete()


class Migration(migrations.Migration):
    dependencies = [("education", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
