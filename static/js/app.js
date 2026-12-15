(function () {
  "use strict";

  function showToast(msg, kind) {
    var root = document.getElementById("toast-root");
    if (!root || !msg) return;
    var el = document.createElement("div");
    el.className = "toast " + (kind === "err" ? "toast-err" : kind === "ok" ? "toast-ok" : "");
    var span = document.createElement("span");
    span.textContent = msg;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-ghost btn-sm";
    btn.setAttribute("aria-label", "Tutup");
    btn.textContent = "×";
    btn.addEventListener("click", function () { el.remove(); });
    el.appendChild(span);
    el.appendChild(btn);
    root.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.remove(); }, 4200);
  }
  window.ugToast = showToast;

  function applyTheme(next) {
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("ug_theme", next); } catch (e) {}
    fetch("/prefs/theme", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: "theme=" + encodeURIComponent(next)
    }).catch(function () {});
  }

  document.addEventListener("click", function (e) {
    var themeBtn = e.target.closest("[data-theme-toggle]");
    if (themeBtn) {
      var cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      applyTheme(cur === "dark" ? "light" : "dark");
      return;
    }

    var toggleBtn = e.target.closest("[data-toggle]");
    if (toggleBtn) {
      var id = toggleBtn.getAttribute("data-toggle");
      var target = document.getElementById(id);
      if (target) {
        var open = target.classList.toggle("is-open");
        toggleBtn.setAttribute("aria-expanded", open ? "true" : "false");
      }
      return;
    }

    // Close open dropdowns when clicking outside
    if (!e.target.closest(".dropdown-wrap")) {
      document.querySelectorAll(".dropdown-menu.is-open").forEach(function (m) {
        m.classList.remove("is-open");
      });
    }

    var copyBtn = e.target.closest("[data-copy], [data-copy-target]");
    if (copyBtn) {
      var text = copyBtn.getAttribute("data-copy");
      if (!text) {
        var src = document.getElementById(copyBtn.getAttribute("data-copy-target"));
        text = src ? (src.value !== undefined ? src.value : src.textContent) : "";
      }
      if (text) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).catch(function () {});
        }
        var oldLabel = copyBtn.textContent;
        copyBtn.textContent = "Disalin";
        showToast("Kode disalin ke clipboard.", "ok");
        setTimeout(function () { copyBtn.textContent = oldLabel; }, 1400);
      }
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      document.querySelectorAll(".dropdown-menu.is-open, .mobile-drawer.is-open").forEach(function (el) {
        el.classList.remove("is-open");
      });
    }
  });

  function initCountdowns(scope) {
    (scope || document).querySelectorAll("[data-cooldown]").forEach(function (btn) {
      if (btn.dataset.cdInit === "1") return;
      btn.dataset.cdInit = "1";
      var rem = parseInt(btn.getAttribute("data-cooldown") || "0", 10);
      if (rem <= 0) return;
      var baseText = btn.getAttribute("data-label") || btn.textContent;
      btn.disabled = true;
      var timer = setInterval(function () {
        if (!document.body.contains(btn)) { clearInterval(timer); return; }
        rem -= 1;
        if (rem <= 0) {
          clearInterval(timer);
          btn.disabled = false;
          btn.textContent = baseText;
        } else {
          btn.textContent = baseText + " (" + rem + "s)";
        }
      }, 1000);
    });
  }

  function initToasts(scope) {
    (scope || document).querySelectorAll("[data-auto-dismiss]").forEach(function (t) {
      setTimeout(function () { if (t.parentNode) t.remove(); }, 4200);
    });
  }

  function initQuizWorkspace(scope) {
    var root = (scope || document).getElementById ? document.getElementById("quiz-workspace") : null;
    if (!root || root.dataset.quizInit === "1") return;
    root.dataset.quizInit = "1";

    var form = document.getElementById("quiz-form");
    var cards = Array.prototype.slice.call(root.querySelectorAll(".quiz-card"));
    var hudBoxes = Array.prototype.slice.call(root.querySelectorAll("[data-q-jump]"));
    var prevBtn = document.getElementById("quiz-prev-btn");
    var nextBtn = document.getElementById("quiz-next-btn");
    var submitBtn = document.getElementById("quiz-submit-btn");
    var posLabel = document.getElementById("quiz-pos-label");
    var ansLabels = root.querySelectorAll("[data-answered-label]");
    var timerLabels = root.querySelectorAll("[data-timer-label]");
    var timerBar = document.getElementById("quiz-timer-bar");
    var recoveryBtn = document.getElementById("quiz-recovery-btn");
    var bonusBanner = document.getElementById("quiz-bonus-banner");
    var hud = document.getElementById("quiz-hud");
    var hudToggle = document.getElementById("quiz-hud-toggle");
    var total = cards.length;
    var cur = 0;
    var inProcess = {};
    var totalSecs = parseInt(root.getAttribute("data-duration") || "600", 10);
    var leftSecs = totalSecs;
    var submitted = false;

    if (window.innerWidth < 768 && hud) {
      hud.classList.add("is-collapsed");
    }
    if (hudToggle && hud) {
      hudToggle.addEventListener("click", function () {
        hud.classList.toggle("is-collapsed");
      });
    }

    function updateIndicators() {
      var answeredCount = 0;
      for (var i = 0; i < total; i++) {
        var checked = form.querySelector('input[name="q_' + i + '"]:checked');
        var isAns = Boolean(checked) && !inProcess[i];
        if (isAns) answeredCount++;

        var box = hudBoxes[i];
        if (box) {
          box.classList.toggle("q-box--done", isAns);
          box.classList.toggle("is-current", i === cur);
        }

        var card = cards[i];
        if (card) {
          card.querySelectorAll(".q-option").forEach(function (opt) {
            var inp = opt.querySelector("input");
            opt.classList.toggle("is-selected", Boolean(inp && inp.checked));
          });
          var badge = card.querySelector("[data-q-status]");
          if (badge) {
            badge.className = "chip " + (isAns ? "chip-ok" : "");
            badge.textContent = isAns ? badge.getAttribute("data-done-text") : badge.getAttribute("data-pending-text");
          }
        }
      }

      ansLabels.forEach(function (el) {
        el.textContent = answeredCount + " / " + total;
      });
      if (posLabel) posLabel.textContent = (cur + 1) + " / " + total;
      if (prevBtn) prevBtn.disabled = cur === 0;
      if (nextBtn) nextBtn.disabled = cur >= total - 1;
      if (submitBtn) {
        var emphasize = (cur >= total - 1) || (answeredCount === total);
        submitBtn.className = "btn " + (emphasize ? "btn-primary" : "btn-secondary");
      }
    }

    function goTo(idx) {
      if (idx < 0 || idx >= total) return;
      cur = idx;
      cards.forEach(function (c, i) { c.classList.toggle("is-active", i === cur); });
      updateIndicators();
      root.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    hudBoxes.forEach(function (btn) {
      btn.addEventListener("click", function () {
        goTo(parseInt(btn.getAttribute("data-q-jump"), 10));
      });
    });
    if (prevBtn) prevBtn.addEventListener("click", function () { goTo(cur - 1); });
    if (nextBtn) nextBtn.addEventListener("click", function () { goTo(cur + 1); });

    form.addEventListener("change", function (e) {
      var m = (e.target.name || "").match(/^q_(\d+)$/);
      if (m) {
        inProcess[parseInt(m[1], 10)] = false;
        updateIndicators();
      }
    });

    root.querySelectorAll("[data-q-status]").forEach(function (badge) {
      badge.addEventListener("click", function () {
        if (submitted) return;
        var idx = parseInt(badge.getAttribute("data-q-idx"), 10);
        inProcess[idx] = !inProcess[idx];
        updateIndicators();
      });
    });

    if (recoveryBtn) {
      recoveryBtn.addEventListener("click", function () {
        if (submitted) return;
        leftSecs += 300;
        totalSecs = Math.max(totalSecs, leftSecs);
        if (bonusBanner) bonusBanner.style.display = "block";
        recoveryBtn.disabled = true;
      });
    }

    var interval = setInterval(function () {
      if (submitted || !document.body.contains(root)) {
        clearInterval(interval);
        return;
      }
      leftSecs = Math.max(0, leftSecs - 1);
      var m = String(Math.floor(leftSecs / 60)).padStart(2, "0");
      var s = String(leftSecs % 60).padStart(2, "0");
      timerLabels.forEach(function (el) { el.textContent = m + ":" + s; });
      if (timerBar) timerBar.style.width = Math.max(0, Math.min(100, (leftSecs / totalSecs) * 100)) + "%";
      if (leftSecs <= 0) {
        submitted = true;
        clearInterval(interval);
        if (window.htmx) htmx.trigger(form, "submit");
        else form.submit();
      }
    }, 1000);

    form.addEventListener("htmx:beforeRequest", function () {
      submitted = true;
      clearInterval(interval);
    });

    updateIndicators();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initCountdowns(document);
    initToasts(document);
    initQuizWorkspace(document);

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    }
  });

  document.body.addEventListener("htmx:afterSwap", function (e) {
    initCountdowns(e.detail.target);
    initToasts(e.detail.target);
    initQuizWorkspace(e.detail.target);

    if (e.detail.target && e.detail.target.id === "quiz-result-area") {
      var cards = document.querySelectorAll(".quiz-card");
      cards.forEach(function (c) { c.classList.add("is-active"); });
      var form = document.getElementById("quiz-form");
      if (form) {
        form.classList.add("show-all");
        form.querySelectorAll("input[type='radio']").forEach(function (r) { r.disabled = true; });
      }
      var topNav = document.getElementById("quiz-nav-bar");
      if (topNav) topNav.style.display = "none";
      var modal = document.getElementById("quiz-score-modal");
      if (modal) {
        modal.querySelectorAll("[data-close-modal]").forEach(function (btn) {
          btn.addEventListener("click", function () { modal.remove(); });
        });
      }
      var modeToggle = document.getElementById("quiz-review-mode-btn");
      if (modeToggle && form) {
        var showingAll = true;
        modeToggle.addEventListener("click", function () {
          showingAll = !showingAll;
          form.classList.toggle("show-all", showingAll);
          cards.forEach(function (c, i) { c.classList.toggle("is-active", showingAll || i === 0); });
          if (topNav) topNav.style.display = showingAll ? "none" : "flex";
          modeToggle.textContent = showingAll
            ? modeToggle.getAttribute("data-single-label")
            : modeToggle.getAttribute("data-all-label");
        });
      }
    }
  });
})();
