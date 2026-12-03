/* 藍牙血壓資料解析的測試：node records/js_tests/ble_bp.test.js（Django 測試也會自動呼叫） */
const assert = require("assert");
const path = require("path");
const { sfloat, parseBloodPressureMeasurement, demoPacket } =
  require(path.join(__dirname, "..", "..", "static", "js", "ble_bp.js"));

const dv = bytes => new DataView(Uint8Array.from(bytes).buffer);

// SFLOAT 基本值
assert.strictEqual(sfloat(0x0078), 120);              // 120 × 10^0
assert.strictEqual(sfloat(0xF4B0), 120);              // 1200 × 10^-1
assert.ok(Number.isNaN(sfloat(0x07FF)));              // NaN
assert.strictEqual(sfloat(0x0FFF), -1);               // 負數 mantissa

// 只有血壓（mmHg）：flags=0
let r = parseBloodPressureMeasurement(dv([0x00, 0x78,0x00, 0x50,0x00, 0x5D,0x00]));
assert.deepStrictEqual([r.systolic, r.diastolic, r.map, r.pulse, r.unit], [120, 80, 93, null, "mmHg"]);

// 有時間＋心跳：flags=0x06
r = parseBloodPressureMeasurement(dv([0x06, 0x7E,0x00, 0x52,0x00, 0x61,0x00,
  0xEA,0x07, 12, 3, 8, 30, 0,   0x48,0x00]));
assert.deepStrictEqual([r.systolic, r.diastolic, r.pulse], [126, 82, 72]);
assert.strictEqual(r.timestamp.getFullYear(), 2026);
assert.strictEqual(r.timestamp.getHours(), 8);

// 只有心跳、沒有時間：flags=0x04（心跳緊接在平均動脈壓後面）
r = parseBloodPressureMeasurement(dv([0x04, 0x82,0x00, 0x55,0x00, 0x64,0x00, 0x41,0x00]));
assert.deepStrictEqual([r.systolic, r.diastolic, r.pulse], [130, 85, 65]);

// 單位 kPa：16.0 kPa ≈ 120 mmHg、10.7 kPa ≈ 80 mmHg（SFLOAT 次方 -1）
r = parseBloodPressureMeasurement(dv([0x01, 0xA0,0xF0, 0x6B,0xF0, 0x7C,0xF0]));
assert.deepStrictEqual([r.systolic, r.diastolic, r.unit], [120, 80, "kPa→mmHg"]);

// 使用者編號＋量測狀態也不會讓心跳讀錯位置：flags=0x1C
r = parseBloodPressureMeasurement(dv([0x1C, 0x78,0x00, 0x50,0x00, 0x5D,0x00, 0x46,0x00, 0x01, 0x00,0x00]));
assert.strictEqual(r.pulse, 70);

// 資料太短要報錯
assert.throws(() => parseBloodPressureMeasurement(dv([0x00, 0x78])));
// 無效的血壓值（NaN）要報錯
assert.throws(() => parseBloodPressureMeasurement(dv([0x00, 0xFF,0x07, 0x50,0x00, 0x5D,0x00])));

// 示範模式產生的封包，走同一個解析流程
r = parseBloodPressureMeasurement(demoPacket(126, 82, 72));
assert.deepStrictEqual([r.systolic, r.diastolic, r.pulse], [126, 82, 72]);
assert.ok(r.timestamp instanceof Date);

console.log("ble_bp: all tests passed");
