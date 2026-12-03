/*
 * 靜坐 5 分鐘倒數計時
 * - 用「結束時間 − 現在」計算剩餘秒數：手機切到背景、計時器變慢時，回來仍然是正確時間
 * - 倒數時請瀏覽器保持螢幕亮著（Screen Wake Lock，不支援的手機就略過）
 * - 時間到：震動、提示音、語音「時間到，可以開始量血壓了」，並自動勾選「已靜坐休息 5 分鐘」
 */
(function () {
  "use strict";
  const pad = n => String(n).padStart(2, "0");
  const fmt = s => `${pad(Math.floor(s / 60))}:${pad(s % 60)}`;

  document.querySelectorAll("[data-rest-timer]").forEach(box => {
    const total = parseInt(box.dataset.seconds, 10) || 300;
    const $ = sel => box.querySelector(sel);
    const timeEl = $("[data-rt-time]"), msg = $("[data-rt-msg]"), bar = $("[data-rt-bar]");
    const startBtn = $("[data-rt-start]"), resetBtn = $("[data-rt-reset]");
    let endAt = null, remain = total, ticker = null, wakeLock = null, audio = null;

    function render() {
      timeEl.textContent = fmt(remain);
      bar.style.width = `${(1 - remain / total) * 100}%`;
    }
    async function keepAwake(on) {
      try {
        if (on && "wakeLock" in navigator) wakeLock = await navigator.wakeLock.request("screen");
        else if (!on && wakeLock) { await wakeLock.release(); wakeLock = null; }
      } catch (e) { /* 不支援或被拒絕就算了，不影響計時 */ }
    }
    function beep() {
      try {
        if (!audio) return;
        [0, 0.35].forEach(t => {
          const osc = audio.createOscillator(), gain = audio.createGain();
          osc.frequency.value = 880; gain.gain.value = 0.2;
          osc.connect(gain); gain.connect(audio.destination);
          osc.start(audio.currentTime + t); osc.stop(audio.currentTime + t + 0.25);
        });
      } catch (e) {}
    }
    function finish() {
      clearInterval(ticker); ticker = null; endAt = null; remain = 0; render();
      keepAwake(false);
      box.classList.remove("running"); box.classList.add("done");
      msg.textContent = "✓ 時間到，可以開始量血壓了";
      startBtn.hidden = true; resetBtn.hidden = false;
      if (navigator.vibrate) navigator.vibrate([300, 150, 300]);
      beep();
      if (window.Speak) window.Speak.say("時間到，可以開始量血壓了", box.dataset.doneAudio);
      // 自動勾選「已經靜坐休息 5 分鐘」（使用者仍可自己取消）
      const cb = box.dataset.check && document.querySelector(`input[name="${box.dataset.check}"]`);
      if (cb && !cb.checked) {
        cb.checked = true;
        cb.dispatchEvent(new Event("change", { bubbles: true }));
        msg.textContent += "（已幫你勾選「靜坐休息 5 分鐘」）";
      }
    }
    function tick() {
      remain = Math.max(0, Math.ceil((endAt - Date.now()) / 1000));
      render();
      if (remain <= 0) finish();
    }
    function start() {
      // 第一次按按鈕時準備好提示音（瀏覽器規定聲音要由使用者動作啟動）
      try { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); } catch (e) {}
      endAt = Date.now() + remain * 1000;
      ticker = setInterval(tick, 250);
      keepAwake(true);
      box.classList.add("running"); box.classList.remove("done");
      msg.textContent = "放鬆坐好，不說話、不移動…";
      startBtn.textContent = "暫停"; resetBtn.hidden = false;
      tick();
    }
    function pause() {
      clearInterval(ticker); ticker = null;
      remain = Math.max(0, Math.ceil((endAt - Date.now()) / 1000)); endAt = null;
      keepAwake(false);
      box.classList.remove("running");
      msg.textContent = "已暫停";
      startBtn.textContent = "繼續";
      render();
    }
    function reset() {
      clearInterval(ticker); ticker = null; endAt = null; remain = total;
      keepAwake(false);
      box.classList.remove("running", "done");
      msg.textContent = "量之前先靜坐休息 5 分鐘";
      startBtn.textContent = "開始靜坐 5 分鐘"; startBtn.hidden = false; resetBtn.hidden = true;
      render();
    }
    startBtn.addEventListener("click", () => (ticker ? pause() : start()));
    resetBtn.addEventListener("click", reset);
    // 從背景切回來時，螢幕保持亮著的設定會被取消，要重新要一次
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && ticker) { keepAwake(true); tick(); }
    });
    render();
  });
})();
