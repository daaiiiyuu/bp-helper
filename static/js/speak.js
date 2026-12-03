/*
 * 語音朗讀
 *
 * 兩種聲音來源，依序嘗試：
 *   1. AI 預錄語音：按鈕上的 data-speak-audio（空白分隔的 MP3 網址，依序播放）
 *      由 python manage.py generate_speech 事先產生，聲音自然、每支手機都一樣
 *   2. 手機內建語音（Web Speech API）：沒有預錄檔、播放失敗，或使用者選擇只用手機語音時
 *      會自動挑手機裡最自然的中文語音（台灣中文、Natural／增強版優先）
 *
 * 按鈕用法：<button data-speak data-speak-text="文字" 或 data-speak-target="CSS 選擇器" [data-speak-audio="網址 網址"]>
 * 再按一次同一個按鈕＝停止；換頁時自動停止。
 *
 * 使用者設定（「我的」頁面，存在這台裝置的瀏覽器）：
 *   speakVoice  手機語音的 voiceURI（空＝自動挑選）
 *   speakRate   語速：0.75 慢／0.9 一般／1.05 快
 *   speakMode   "ai"（有預錄就用，預設）或 "device"（只用手機語音）
 */
(function () {
  "use strict";
  const synth = window.speechSynthesis;
  const hasSynth = !!synth && typeof SpeechSynthesisUtterance !== "undefined";
  const store = {
    get(k, d) { try { return localStorage.getItem(k) ?? d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
  };
  const prefs = () => ({
    voice: store.get("speakVoice", ""),
    rate: parseFloat(store.get("speakRate", "0.9")) || 0.9,
    mode: store.get("speakMode", "ai"),
  });

  /* ---------- 手機語音：依「自然程度」幫中文語音打分數 ---------- */
  function score(v) {
    let s = 0;
    const name = v.name || "", lang = v.lang || "";
    if (/zh[-_]TW/i.test(lang)) s += 100;
    else if (/zh[-_](Hant|HK)/i.test(lang)) s += 60;
    else if (/^zh/i.test(lang) || /^cmn/i.test(lang)) s += 40;
    else return -1;                                         // 不是中文就不考慮
    if (/natural|neural|online/i.test(name)) s += 30;      // 例如 Edge 的 Microsoft HsiaoChen Online (Natural)
    if (/premium|enhanced|增強|優化|高品質/i.test(name)) s += 25;  // iPhone／Mac 下載的增強版語音
    if (/google/i.test(name)) s += 15;
    if (/compact|精簡/i.test(name)) s -= 20;
    return s;
  }
  function chineseVoices() {
    if (!hasSynth) return [];
    return synth.getVoices().map(v => [score(v), v]).filter(([s]) => s >= 0)
      .sort((a, b) => b[0] - a[0]).map(([, v]) => v);
  }
  function pickVoice() {
    const list = chineseVoices(), want = prefs().voice;
    return (want && list.find(v => v.voiceURI === want)) || list[0] || null;
  }

  /* ---------- 播放狀態與按鈕外觀 ---------- */
  let activeBtn = null, audioEl = null, token = 0;
  function setBtn(btn, on) {
    if (!btn) return;
    btn.classList.toggle("speaking", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    const label = btn.querySelector("[data-speak-label]");
    if (label) {
      btn.dataset.labelIdle = btn.dataset.labelIdle || label.textContent;
      label.textContent = on ? "停止" : btn.dataset.labelIdle;
    }
  }
  function stop() {
    token++;
    if (audioEl) { audioEl.pause(); audioEl = null; }
    if (hasSynth) synth.cancel();
    setBtn(activeBtn, false);
    activeBtn = null;
  }
  function finish(my) { if (my === token) { setBtn(activeBtn, false); activeBtn = null; } }

  function speakDevice(text, my) {
    text = (text || "").replace(/\s+/g, " ").trim();
    if (!hasSynth || !text) { finish(my); return; }
    const u = new SpeechSynthesisUtterance(text);
    const v = pickVoice();
    u.lang = v ? v.lang : "zh-TW";
    if (v) u.voice = v;
    u.rate = prefs().rate;
    u.onend = u.onerror = () => finish(my);
    synth.speak(u);
  }

  /* AI 預錄語音：一段一段依序播放；任何一段失敗就整段改用手機語音 */
  function playClips(urls, fallbackText, my) {
    let i = 0;
    const next = () => {
      if (my !== token) return;
      if (i >= urls.length) { finish(my); return; }
      audioEl = new Audio(urls[i++]);
      audioEl.playbackRate = prefs().rate / 0.9;   // 預錄檔已是「稍慢」，以 0.9 為基準換算
      audioEl.preservesPitch = true;
      audioEl.onended = next;
      audioEl.onerror = () => { if (my === token) { audioEl = null; speakDevice(fallbackText, my); } };
      audioEl.play().catch(() => { if (my === token) speakDevice(fallbackText, my); });
    };
    next();
  }

  /* 對外的主要函式：urls 可以是空的（就直接用手機語音） */
  function play(urls, text, btn) {
    stop();
    const my = token;
    activeBtn = btn || null;
    setBtn(activeBtn, true);
    urls = (urls || []).filter(Boolean);
    if (urls.length && prefs().mode !== "device") playClips(urls, text, my);
    else speakDevice(text, my);
  }

  const supported = hasSynth || typeof Audio !== "undefined";
  if (!supported) document.querySelectorAll("[data-speak]").forEach(b => { b.hidden = true; });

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
    play((btn.dataset.speakAudio || "").split(" "), text, btn);
  });
  window.addEventListener("pagehide", stop);

  window.Speak = {
    supported, play, stop,
    say: (text, url) => play(url ? [url] : [], text),
    voices: chineseVoices,
    prefs, setPref: store.set,
    onVoicesChanged(cb) { if (hasSynth && synth.addEventListener) synth.addEventListener("voiceschanged", cb); },
  };
})();
