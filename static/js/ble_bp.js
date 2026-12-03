/*
 * 藍牙讀取血壓計（Web Bluetooth）
 *
 * 讀的是藍牙聯盟（Bluetooth SIG）標準的「血壓服務」Blood Pressure Service（0x1810）
 * 裡的「血壓量測值」Blood Pressure Measurement（0x2A35）。
 * 只有實作這個標準的血壓計讀得到；有些廠牌用自家協定，就讀不到。
 *
 * 瀏覽器支援：Android／電腦版的 Chrome、Edge；iPhone／iPad 不支援。
 * 而且網頁必須是 HTTPS（或 localhost）才能用藍牙。
 *
 * 0x2A35 的資料格式（小端序 little-endian）：
 *   byte 0      flags：bit0 單位（0=mmHg、1=kPa）、bit1 有時間、bit2 有心跳、bit3 有使用者編號、bit4 有量測狀態
 *   byte 1-2    收縮壓 SFLOAT
 *   byte 3-4    舒張壓 SFLOAT
 *   byte 5-6    平均動脈壓 SFLOAT
 *   (bit1) 7 bytes 時間：年(2) 月 日 時 分 秒
 *   (bit2) 2 bytes 心跳 SFLOAT
 *   (bit3) 1 byte  使用者編號
 *   (bit4) 2 bytes 量測狀態
 */
(function (root) {
  "use strict";

  const KPA_TO_MMHG = 7.50062;

  /* SFLOAT（IEEE-11073 16-bit）：高 4 bit 是有號的 10 的次方，低 12 bit 是有號的數值 */
  function sfloat(raw) {
    if (raw === 0x07ff || raw === 0x0800 || raw === 0x0801) return NaN;  // NaN／NRes／保留
    if (raw === 0x07fe) return Infinity;
    if (raw === 0x0802) return -Infinity;
    let mantissa = raw & 0x0fff;
    let exponent = raw >> 12;
    if (mantissa >= 0x0800) mantissa -= 0x1000;  // 12-bit 補數
    if (exponent >= 0x08) exponent -= 0x10;      // 4-bit 補數
    return mantissa * Math.pow(10, exponent);
  }

  /* 解析一筆 0x2A35 量測值；view 是 DataView */
  function parseBloodPressureMeasurement(view) {
    if (view.byteLength < 7) throw new Error("資料長度不足");
    const flags = view.getUint8(0);
    const isKpa = (flags & 0x01) !== 0;
    let offset = 1;
    const read = () => { const v = sfloat(view.getUint16(offset, true)); offset += 2; return v; };
    const toMmHg = v => (isKpa ? v * KPA_TO_MMHG : v);

    const result = {
      systolic: Math.round(toMmHg(read())),
      diastolic: Math.round(toMmHg(read())),
      map: Math.round(toMmHg(read())),
      unit: isKpa ? "kPa→mmHg" : "mmHg",
      timestamp: null,
      pulse: null,
    };
    if (flags & 0x02) {
      const y = view.getUint16(offset, true);
      const [mo, d, h, mi, s] = [2, 3, 4, 5, 6].map(i => view.getUint8(offset + i));
      offset += 7;
      if (y && mo && d) result.timestamp = new Date(y, mo - 1, d, h, mi, s);
    }
    if (flags & 0x04) result.pulse = Math.round(read());
    if (!Number.isFinite(result.systolic) || !Number.isFinite(result.diastolic)) {
      throw new Error("血壓計傳來的數值無效");
    }
    return result;
  }

  /*
   * 連線到血壓計並等待量測值。
   * 血壓計連上後常會一次傳來好幾筆舊紀錄，這裡取「最後收到的一筆」，
   * 收到之後再等 1.5 秒確定沒有更多資料才結束。
   */
  async function readFromDevice(onStatus) {
    const device = await navigator.bluetooth.requestDevice({ filters: [{ services: ["blood_pressure"] }] });
    onStatus("連線中…");
    const server = await device.gatt.connect();
    const service = await server.getPrimaryService("blood_pressure");
    const ch = await service.getCharacteristic("blood_pressure_measurement");

    return new Promise((resolve, reject) => {
      let latest = null, settle = null;
      const finish = () => {
        ch.stopNotifications().catch(() => {});
        if (device.gatt.connected) device.gatt.disconnect();
      };
      const giveUp = setTimeout(() => { finish(); reject(new Error("等太久沒有收到量測資料")); }, 120000);
      ch.addEventListener("characteristicvaluechanged", e => {
        try { latest = parseBloodPressureMeasurement(e.target.value); } catch (err) { return; }
        clearTimeout(settle);
        settle = setTimeout(() => { clearTimeout(giveUp); finish(); resolve(latest); }, 1500);
      });
      ch.startNotifications()
        .then(() => onStatus("已連線。請在血壓計上按開始量測，量完會自動帶入…"))
        .catch(err => { clearTimeout(giveUp); finish(); reject(err); });
    });
  }

  /* 示範模式：組出一筆符合標準格式的假資料，走「同一個」解析流程（不是直接塞數字） */
  function demoPacket(systolic, diastolic, pulse) {
    const buf = new DataView(new ArrayBuffer(16));
    buf.setUint8(0, 0x06);                       // 有時間、有心跳、單位 mmHg
    buf.setUint16(1, systolic, true);            // SFLOAT 次方 0，就是整數本身
    buf.setUint16(3, diastolic, true);
    buf.setUint16(5, Math.round((systolic + 2 * diastolic) / 3), true);
    const now = new Date();
    buf.setUint16(7, now.getFullYear(), true);
    [now.getMonth() + 1, now.getDate(), now.getHours(), now.getMinutes(), now.getSeconds()]
      .forEach((v, i) => buf.setUint8(9 + i, v));
    buf.setUint16(14, pulse, true);
    return buf;
  }

  const api = { sfloat, parseBloodPressureMeasurement, readFromDevice, demoPacket,
                supported: () => typeof navigator !== "undefined" && !!navigator.bluetooth };
  if (typeof module !== "undefined" && module.exports) module.exports = api;  // 給 Node 測試用
  else root.BleBP = api;
})(typeof window !== "undefined" ? window : globalThis);
