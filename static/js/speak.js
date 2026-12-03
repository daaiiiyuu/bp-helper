/*
 * 語音朗讀：用瀏覽器內建的語音合成（Web Speech API），不用網路服務、不用 API Key。
 *
 * 用法：在按鈕加上 data-speak，朗讀內容二選一：
 *   data-speak-text="要唸的文字"
 *   data-speak-target="CSS 選擇器"   （唸出這些元素的文字，依序接起來）
 *
 * 再按一次同一個按鈕就停止；換頁時自動停止。
 * 瀏覽器不支援語音時，所有朗讀按鈕會自動隱藏。
 */
(function () {
  "use strict";
  const synth = window.speechSynthesis;
  const buttons = () => document.querySelectorAll("[data-speak]");

  if (!synth || typeof SpeechSynthesisUtterance === "undefined") {
    buttons().forEach(b => { b.hidden = true; });
    window.Speak = { say() {}, stop() {}, supported: false };
    return;
  }

  /* 優先用台灣中文語音，沒有就用其他中文語音；有些手機的語音清單是非同步載入的 */
  let voice = null;
  function pickVoice() {
    const voices = synth.getVoices();
    voice = voices.find(v => /zh[-_]TW/i.test(v.lang))
         || voices.find(v => /zh[-_](Hant|HK)/i.test(v.lang))
         || voices.find(v => /^zh/i.test(v.lang)) || null;
  }
  pickVoice();
  if (typeof synth.addEventListener === "function") synth.addEventListener("voiceschanged", pickVoice);

  let activeBtn = null;
  function reset() {
    if (activeBtn) {
      activeBtn.classList.remove("speaking");
      activeBtn.setAttribute("aria-pressed", "false");
      const label = activeBtn.querySelector("[data-speak-label]");
      if (label) label.textContent = activeBtn.dataset.labelIdle || "朗讀";
    }
    activeBtn = null;
  }

  function say(text, btn) {
    synth.cancel();
    reset();
    text = (text || "").replace(/\s+/g, " ").trim();
    if (!text) return;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = voice ? voice.lang : "zh-TW";
    if (voice) u.voice = voice;
    u.rate = 0.9;  // 比預設慢一點，長輩比較聽得清楚
    u.onend = u.onerror = () => { if (activeBtn === btn) reset(); };
    if (btn) {
      activeBtn = btn;
      btn.classList.add("speaking");
      btn.setAttribute("aria-pressed", "true");
      const label = btn.querySelector("[data-speak-label]");
      if (label) { btn.dataset.labelIdle = btn.dataset.labelIdle || label.textContent; label.textContent = "停止"; }
    }
    synth.speak(u);
  }

  function stop() { synth.cancel(); reset(); }

  document.addEventListener("click", e => {
    const btn = e.target.closest("[data-speak]");
    if (!btn) return;
    e.preventDefault();
    if (btn === activeBtn) { stop(); return; }   // 正在唸的按鈕再按一次＝停止
    let text = btn.dataset.speakText || "";
    if (btn.dataset.speakTarget) {
      text = [...document.querySelectorAll(btn.dataset.speakTarget)]
        .map(el => el.innerText || el.textContent).join("。");
    }
    say(text, btn);
  });
  window.addEventListener("pagehide", stop);

  window.Speak = { say, stop, supported: true };
})();
