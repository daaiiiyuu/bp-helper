/* 換頁「載入中…」的測試：node education/js_tests/loading.test.js（Django 測試也會自動呼叫）
   用假的 document／window 跑 static/js/loading.js，檢查哪些點擊會、哪些不會顯示提示。 */
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

function setup(page) {
  const handlers = {};
  const winHandlers = {};
  let overlay = null;
  const doc = {
    addEventListener: (t, fn) => { handlers[t] = fn; },
    createElement: () => {
      const cls = new Set();
      overlay = { classList: { add: c => cls.add(c), remove: c => cls.delete(c), has: c => cls.has(c) },
                  setAttribute() {}, set innerHTML(v) {}, set className(v) {} };
      return overlay;
    },
    body: { appendChild() {} },
  };
  const ctx = {
    document: doc, URL,
    location: new URL(page),
    window: { addEventListener: (t, fn) => { winHandlers[t] = fn; } },
    // 0.3 秒的延遲直接執行；12 秒的自動收起不執行（才看得到狀態）
    setTimeout: (fn, ms) => { if (ms <= 300) fn(); return 1; },
    clearTimeout() {},
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "..", "static", "js", "loading.js"), "utf8"), ctx);
  const isOn = () => !!overlay && overlay.classList.has("on");
  const click = (href, attrs = {}, ev = {}) => {
    const a = { href, target: attrs.target || "", hasAttribute: n => n in attrs };
    handlers.click(Object.assign({ defaultPrevented: false, button: 0, target: { closest: () => a } }, ev));
    return isOn();
  };
  const submit = (action, prevented = false, attrs = {}) => {
    const form = { getAttribute: () => action, hasAttribute: n => n in attrs, target: "" };
    handlers.submit({ target: form, defaultPrevented: prevented });
    return isOn();
  };
  return { click, submit, isOn, pageshow: () => winHandlers.pageshow() };
}

const PAGE = "https://desktopatmyhome.example.ts.net/records/";

// 一般換頁：會顯示
let t = setup(PAGE);
assert.strictEqual(t.click("/records/new/"), true);
t.pageshow();                                         // 按上一頁回來要收起
assert.strictEqual(t.isOn(), false);

// 不該顯示的情況
assert.strictEqual(setup(PAGE).click("/records/export.csv"), false);                 // 下載 CSV
assert.strictEqual(setup(PAGE).click("/records/722/3/calendar.ics"), false);         // 下載行事曆
assert.strictEqual(setup(PAGE).click("https://www.hpa.gov.tw/x", { target: "_blank" }), false);  // 外部來源（新分頁）
assert.strictEqual(setup(PAGE).click("https://www.hpa.gov.tw/x"), false);            // 外部網站
assert.strictEqual(setup(PAGE).click("/records/", {}, { ctrlKey: true }), false);    // Ctrl＋點（開新分頁）
assert.strictEqual(setup(PAGE).click("/records/#top"), false);                       // 同頁錨點
assert.strictEqual(setup(PAGE).click("/x/", { "data-no-loading": "" }), false);      // 標記不要顯示

// 表單
assert.strictEqual(setup(PAGE).submit("/records/new/"), true);                       // 真的送出
assert.strictEqual(setup(PAGE).submit("/records/new/", true), false);                // 被程式擋下（分步驟填寫）
assert.strictEqual(setup(PAGE).submit("/records/reminder.ics"), false);              // 每天提醒：下載行事曆檔
assert.strictEqual(setup(PAGE).submit(null), true);                                  // 沒寫 action＝送回本頁

console.log("loading.js OK");
