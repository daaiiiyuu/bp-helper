/*
 * 換頁時的「載入中…」提示
 *
 * 為什麼要有：按下連結或送出表單後，下一頁還沒回來前舊畫面會停著不動，
 * 長輩不知道有沒有按到，常常一直重按。這裡在換頁時蓋上一層「載入中…」。
 *
 * 規則：
 *   - 只處理同網站、在同一個分頁打開的連結，以及真的送出的表單
 *   - 下載檔案（.csv 匯出、.ics 行事曆）不會換頁，不顯示；有 data-no-loading 的也不顯示
 *   - 等 0.3 秒才出現：網頁很快回來時就不會閃一下
 *   - 按「上一頁」回來（瀏覽器快取）時自動收起；12 秒後也一定收起，不會卡住畫面
 */
(function () {
  var overlay = null, showTimer = null, hideTimer = null;

  function build() {
    overlay = document.createElement("div");
    overlay.className = "page-loading";
    overlay.setAttribute("role", "status");
    overlay.setAttribute("aria-live", "polite");
    overlay.innerHTML = '<div class="page-loading-bar"></div>' +
      '<div class="page-loading-card"><span class="page-loading-spin" aria-hidden="true"></span>載入中…</div>';
    document.body.appendChild(overlay);
  }

  function show() {
    clearTimeout(showTimer); clearTimeout(hideTimer);
    showTimer = setTimeout(function () {
      if (!overlay) build();
      overlay.classList.add("on");
      hideTimer = setTimeout(hide, 12000);
    }, 300);
  }

  function hide() {
    clearTimeout(showTimer); clearTimeout(hideTimer);
    if (overlay) overlay.classList.remove("on");
  }

  function isDownload(url) {
    return /\.(csv|ics)$/i.test(url.pathname);
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.hasAttribute("download") || a.hasAttribute("data-no-loading")) return;
    if (a.target && a.target !== "_self") return;
    var url = new URL(a.href, location.href);
    if (url.origin !== location.origin || isDownload(url)) return;
    if (url.pathname === location.pathname && url.search === location.search && url.hash) return;  // 同頁錨點
    show();
  });

  // 表單：等其他程式處理完（可能會擋下送出，例如分步驟填寫）再決定要不要顯示
  document.addEventListener("submit", function (e) {
    var form = e.target;
    setTimeout(function () {
      if (e.defaultPrevented || form.hasAttribute("data-no-loading") || form.target === "_blank") return;
      var url = new URL(form.getAttribute("action") || location.href, location.href);
      if (url.origin !== location.origin || isDownload(url)) return;
      show();
    }, 0);
  });

  window.addEventListener("pageshow", hide);   // 按上一頁回來
  window.addEventListener("pagehide", hide);
})();
