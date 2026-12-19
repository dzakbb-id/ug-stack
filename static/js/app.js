(function () {
  "use strict";

  document.documentElement.classList.add("js-ready");

  var prefersReduced = Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );

  function dismissToastEl(el) {
    if (!el || !el.parentNode || el.classList.contains("is-closing")) return;
    el.classList.add("is-closing");
    setTimeout(function () { if (el.parentNode) el.remove(); }, prefersReduced ? 10 : 180);
  }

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
    btn.addEventListener("click", function () { dismissToastEl(el); });
    el.appendChild(span);
    el.appendChild(btn);
    root.appendChild(el);
    setTimeout(function () { dismissToastEl(el); }, 4200);
  }
  window.ugToast = showToast;

  function syncThemeMeta(theme) {
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute("content", theme === "dark" ? "#09090B" : "#FAFAFA");
    }
    var btn = document.querySelector("[data-theme-toggle]");
    if (btn) {
      var sun = btn.querySelector("[data-icon-sun]");
      var moon = btn.querySelector("[data-icon-moon]");
      if (sun && moon) {
        sun.style.display = theme === "dark" ? "inline-flex" : "none";
        moon.style.display = theme === "dark" ? "none" : "inline-flex";
      }
    }
  }

  function applyTheme(next) {
    document.documentElement.setAttribute("data-theme", next);
    syncThemeMeta(next);
    try { localStorage.setItem("ug_theme", next); } catch (e) {}
    fetch("/prefs/theme", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: "theme=" + encodeURIComponent(next)
    }).catch(function () {});
  }

  /* Pattern 3: Line-by-line Scroll Reveal (IntersectionObserver threshold 0.12, once per element, 40ms stagger max 240ms) */
  var revealObserver = null;
  function getRevealObserver() {
    if (revealObserver) return revealObserver;
    if (prefersReduced || typeof IntersectionObserver === "undefined") return null;
    revealObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-revealed");
            revealObserver.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -12px 0px" }
    );
    return revealObserver;
  }

  function revealIfVisible(el) {
    if (!el || el.classList.contains("is-revealed")) return true;
    var rect = el.getBoundingClientRect();
    var vh = window.innerHeight || document.documentElement.clientHeight || 800;
    if (rect.top < vh * 0.98 && rect.bottom > 0) {
      el.classList.add("is-revealed");
      if (revealObserver) revealObserver.unobserve(el);
      return true;
    }
    return false;
  }

  function initScrollReveal(scope) {
    var root = scope || document;
    var nodes = root.querySelectorAll("[data-reveal]");
    if (!nodes.length) return;
    var obs = getRevealObserver();
    var parentCounters = new WeakMap();
    var pending = [];

    nodes.forEach(function (el) {
      if (el.dataset.revealInit === "1") return;
      el.dataset.revealInit = "1";
      var parent = el.parentElement || document.body;
      var localIdx = parentCounters.get(parent) || 0;
      parentCounters.set(parent, localIdx + 1);
      var explicitDelay = el.getAttribute("data-reveal-delay");
      var delay = explicitDelay !== null
        ? Math.min(240, Math.max(0, parseInt(explicitDelay, 10) || 0))
        : Math.min(240, localIdx * 40);
      el.style.setProperty("--reveal-delay", delay + "ms");
      if (!obs) {
        el.classList.add("is-revealed");
      } else {
        obs.observe(el);
        pending.push(el);
      }
    });

    if (pending.length) {
      requestAnimationFrame(function () {
        pending.forEach(function (el) {
          revealIfVisible(el);
        });
      });
      setTimeout(function () {
        pending.forEach(function (el) {
          if (!el.classList.contains("is-revealed")) {
            var rect = el.getBoundingClientRect();
            var vh = window.innerHeight || 800;
            if (rect.top < vh || rect.height > vh * 0.85) {
              el.classList.add("is-revealed");
              if (revealObserver) revealObserver.unobserve(el);
            }
          }
        });
      }, 650);
    }
  }

  /* Pattern 2: Hero Code Editor Line-by-line Typing Animation */
  var activeTypingRuns = new Set();

  function cancelCodeTyping(scope) {
    activeTypingRuns.forEach(function (run) {
      if (!scope || scope === document || !document.body.contains(run.el) || scope.contains(run.el)) {
        run.cancel();
        activeTypingRuns.delete(run);
      }
    });
  }

  function renderCodeLines(targetEl, lines, showCursor) {
    var frag = document.createDocumentFragment();
    for (var i = 0; i < lines.length; i++) {
      var row = document.createElement("div");
      row.className = "code-line-row";

      var num = document.createElement("span");
      num.className = "code-line-num";
      num.setAttribute("aria-hidden", "true");
      num.textContent = String(i + 1).padStart(2, "0");

      var txt = document.createElement("span");
      txt.className = "code-line-text";
      txt.textContent = lines[i] === "" ? " " : lines[i];

      if (showCursor && i === lines.length - 1) {
        var cursor = document.createElement("span");
        cursor.className = "code-typing-cursor";
        cursor.setAttribute("aria-hidden", "true");
        txt.appendChild(cursor);
      }

      row.appendChild(num);
      row.appendChild(txt);
      frag.appendChild(row);
    }
    targetEl.textContent = "";
    targetEl.appendChild(frag);
  }

  function initCodeTyping(scope) {
    var root = scope || document;
    var editors = root.querySelectorAll("[data-code-typing]");
    if (!editors.length) return;

    editors.forEach(function (stage) {
      if (stage.dataset.typingInit === "1") return;
      stage.dataset.typingInit = "1";

      var sourceEl = stage.querySelector("[data-code-source]");
      var liveEl = stage.querySelector("[data-code-live]");
      if (!liveEl) return;

      var raw = "";
      if (sourceEl) {
        raw = sourceEl.content ? (sourceEl.content.textContent || "") : (sourceEl.textContent || "");
      } else {
        raw = liveEl.textContent || "";
      }
      var fullLines = raw.replace(/\r\n/g, "\n").split("\n");
      if (!fullLines.length) return;

      if (prefersReduced) {
        renderCodeLines(liveEl, fullLines, true);
        return;
      }

      var preEl = liveEl.parentElement;
      if (preEl && preEl.offsetHeight > 0) {
        stage.style.minHeight = preEl.offsetHeight + "px";
      }

      var totalChars = Math.max(1, raw.length);
      var charStepMs = Math.max(10, Math.min(20, Math.floor(1500 / totalChars)));
      var linePauseMs = 45;
      var lineIdx = 0;
      var charIdx = 0;
      var timerId = 0;
      var cancelled = false;
      var finished = false;

      var runHandle = {
        el: stage,
        cancel: function () {
          cancelled = true;
          if (timerId) {
            clearTimeout(timerId);
            timerId = 0;
          }
        },
        finishNow: function () {
          if (finished || cancelled) return;
          finished = true;
          if (timerId) {
            clearTimeout(timerId);
            timerId = 0;
          }
          renderCodeLines(liveEl, fullLines, true);
          activeTypingRuns.delete(runHandle);
        }
      };

      activeTypingRuns.add(runHandle);

      stage.addEventListener("click", function () {
        runHandle.finishNow();
      }, { once: true });

      function step() {
        if (cancelled || finished || !document.body.contains(stage)) {
          runHandle.cancel();
          activeTypingRuns.delete(runHandle);
          return;
        }

        var currentLine = fullLines[lineIdx];
        var chunk = totalChars > 140 ? 2 : 1;
        charIdx = Math.min(currentLine.length, charIdx + chunk);

        var shown = fullLines.slice(0, lineIdx);
        shown.push(currentLine.slice(0, charIdx));
        renderCodeLines(liveEl, shown, true);

        if (charIdx >= currentLine.length) {
          lineIdx += 1;
          charIdx = 0;
          if (lineIdx >= fullLines.length) {
            finished = true;
            activeTypingRuns.delete(runHandle);
            return;
          }
          timerId = setTimeout(step, linePauseMs);
        } else {
          timerId = setTimeout(step, charStepMs);
        }
      }

      renderCodeLines(liveEl, [""], true);
      timerId = setTimeout(step, 80);
    });
  }

  /* Thin Reading Progress Bar on long pages */
  function initReadingProgress() {
    var bar = document.getElementById("reading-progress-bar");
    var hasLongView = Boolean(document.querySelector("[data-reading-progress]"));
    if (!bar) return;
    if (!hasLongView) {
      bar.classList.remove("is-visible");
      return;
    }
    var ticking = false;
    function updateBar() {
      ticking = false;
      var doc = document.documentElement;
      var maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
      var ratio = Math.max(0, Math.min(1, window.scrollY / maxScroll));
      bar.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
      bar.classList.toggle("is-visible", window.scrollY > 12);
    }
    window.addEventListener(
      "scroll",
      function () {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(updateBar);
        }
      },
      { passive: true }
    );
    updateBar();
  }

  /* Global Top Loading Bar & Async Button Loading State */
  function initGlobalLoader() {
    var loader = document.getElementById("global-loader");
    var activeCount = 0;

    function startLoader() {
      if (!loader) return;
      activeCount += 1;
      loader.classList.remove("is-done");
      loader.classList.add("is-loading");
    }

    function stopLoader() {
      if (!loader) return;
      activeCount = Math.max(0, activeCount - 1);
      if (activeCount === 0) {
        loader.classList.remove("is-loading");
        loader.classList.add("is-done");
        setTimeout(function () {
          if (activeCount === 0) {
            loader.classList.remove("is-done");
            loader.style.transform = "";
          }
        }, 240);
      }
    }

    document.body.addEventListener("htmx:beforeRequest", function (e) {
      startLoader();
      var elt = e.detail && e.detail.elt;
      if (elt) {
        var btn = elt.matches && elt.matches("[data-loading-btn]")
          ? elt
          : elt.querySelector && elt.querySelector("[data-loading-btn]");
        if (btn) {
          btn.classList.add("is-loading");
          btn.setAttribute("aria-busy", "true");
          btn.disabled = true;
          e.detail._ugLoadingBtn = btn;
        }
      }
    });

    function clearBtnState(e) {
      stopLoader();
      var btn = e.detail && e.detail._ugLoadingBtn;
      if (!btn && e.detail && e.detail.elt && e.detail.elt.querySelector) {
        btn = e.detail.elt.querySelector("[data-loading-btn].is-loading");
      }
      if (btn) {
        btn.classList.remove("is-loading");
        btn.removeAttribute("aria-busy");
        if (!btn.hasAttribute("data-cooldown")) {
          btn.disabled = false;
        }
      }
    }

    document.body.addEventListener("htmx:afterRequest", clearBtnState);
    document.body.addEventListener("htmx:responseError", clearBtnState);
    document.body.addEventListener("htmx:sendError", clearBtnState);

    document.body.addEventListener("htmx:beforeSwap", function (e) {
      var tgt = e.detail && e.detail.target;
      if (tgt) {
        cancelCodeTyping(tgt);
      }
    });

    document.addEventListener("click", function (e) {
      var a = e.target.closest("a[href]");
      if (!a) return;
      if (
        e.defaultPrevented ||
        a.target === "_blank" ||
        a.hasAttribute("download") ||
        a.hasAttribute("hx-get") ||
        a.hasAttribute("data-card-level") ||
        a.hasAttribute("data-global-level")
      ) {
        return;
      }
      var href = a.getAttribute("href") || "";
      if (!href || href.startsWith("#")) return;
      try {
        var url = new URL(href, window.location.origin);
        if (url.origin === window.location.origin) startLoader();
      } catch (err) {}
    });
  }

  /* Per-card Beginner / Intermediate / Professional selector on /exercises */
  function selectCardLevel(card, levelKey) {
    if (!card) return;
    card.querySelectorAll("[data-card-level]").forEach(function (btn) {
      var match = btn.getAttribute("data-card-level") === levelKey;
      btn.classList.toggle("is-active", match);
      btn.setAttribute("aria-pressed", match ? "true" : "false");
    });

    var startBtn = card.querySelector("[data-card-start]");
    if (startBtn) {
      var langKey = card.getAttribute("data-quiz-card");
      startBtn.setAttribute("href", "/quiz/" + encodeURIComponent(langKey) + "?level=" + encodeURIComponent(levelKey));
    }

    var scoreEl = card.querySelector("[data-card-score]");
    if (scoreEl) {
      var scores = {};
      try {
        scores = JSON.parse(card.getAttribute("data-level-scores") || "{}");
      } catch (err) {
        scores = {};
      }
      var passPct = parseInt(card.getAttribute("data-pass-pct") || "70", 10);
      var lblPass = card.getAttribute("data-lbl-pass") || "Lulus";
      var lblBest = card.getAttribute("data-lbl-best") || "Terbaik";
      var lblDefault = card.getAttribute("data-lbl-default") || "20 SOAL";
      var val = scores[levelKey];
      if (typeof val === "number") {
        scoreEl.className = "chip " + (val >= passPct ? "chip-ok" : "chip-warn");
        scoreEl.textContent = (val >= passPct ? lblPass + " · " : lblBest + ": ") + Math.round(val) + "%";
      } else {
        scoreEl.className = "keycap";
        scoreEl.textContent = lblDefault;
      }
    }
  }

  function initExerciseLevelCards(scope) {
    var root = (scope || document);
    var cards = root.querySelectorAll("[data-quiz-card]");
    if (!cards.length) return;

    cards.forEach(function (card) {
      if (card.dataset.lvlInit === "1") return;
      card.dataset.lvlInit = "1";
      card.querySelectorAll("[data-card-level]").forEach(function (btn) {
        btn.addEventListener("click", function (e) {
          e.preventDefault();
          selectCardLevel(card, btn.getAttribute("data-card-level"));
        });
      });
    });

    root.querySelectorAll("[data-global-level]").forEach(function (gBtn) {
      if (gBtn.dataset.gInit === "1") return;
      gBtn.dataset.gInit = "1";
      gBtn.addEventListener("click", function (e) {
        e.preventDefault();
        var chosen = gBtn.getAttribute("data-global-level");
        root.querySelectorAll("[data-global-level]").forEach(function (b) {
          b.classList.toggle("is-active", b === gBtn);
        });
        document.querySelectorAll("[data-quiz-card]").forEach(function (card) {
          selectCardLevel(card, chosen);
        });
        if (window.history && window.history.replaceState) {
          window.history.replaceState(null, "", "/exercises?level=" + encodeURIComponent(chosen));
        }
      });
    });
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

    if (!e.target.closest(".dropdown-wrap")) {
      document.querySelectorAll(".dropdown-menu.is-open").forEach(function (m) {
        m.classList.remove("is-open");
      });
      document.querySelectorAll('[data-toggle="lang-menu"]').forEach(function (b) {
        b.setAttribute("aria-expanded", "false");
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
        var copiedLabel = copyBtn.getAttribute("data-copied-label") || "Disalin";
        copyBtn.textContent = copiedLabel;
        showToast(copyBtn.getAttribute("data-copied-toast") || "Kode disalin ke clipboard.", "ok");
        setTimeout(function () { copyBtn.textContent = oldLabel; }, 1400);
      }
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      document.querySelectorAll(".dropdown-menu.is-open, .mobile-drawer.is-open").forEach(function (el) {
        el.classList.remove("is-open");
      });
      document.querySelectorAll("[data-toggle]").forEach(function (b) {
        b.setAttribute("aria-expanded", "false");
      });
      var modal = document.getElementById("quiz-score-modal");
      if (modal) {
        modal.classList.add("is-closing");
        setTimeout(function () { if (modal.parentNode) modal.remove(); }, 180);
      }
    }
  });

  function initCountdowns(scope) {
    (scope || document).querySelectorAll("[data-cooldown]").forEach(function (btn) {
      if (btn.dataset.cdInit === "1") return;
      btn.dataset.cdInit = "1";
      var rem = parseInt(btn.getAttribute("data-cooldown") || "0", 10);
      if (rem <= 0) return;
      var labelSpan = btn.querySelector("[data-btn-label]");
      var baseText = btn.getAttribute("data-label") || (labelSpan ? labelSpan.textContent : btn.textContent);
      btn.disabled = true;
      var setLabel = function (val) {
        if (labelSpan) labelSpan.textContent = val;
        else btn.textContent = val;
      };
      var timer = setInterval(function () {
        if (!document.body.contains(btn)) { clearInterval(timer); return; }
        rem -= 1;
        if (rem <= 0) {
          clearInterval(timer);
          btn.removeAttribute("data-cooldown");
          btn.disabled = false;
          setLabel(baseText);
        } else {
          setLabel(baseText + " (" + rem + "s)");
        }
      }, 1000);
    });
  }

  function initToasts(scope) {
    (scope || document).querySelectorAll("[data-auto-dismiss]").forEach(function (t) {
      if (t.dataset.tInit === "1") return;
      t.dataset.tInit = "1";
      setTimeout(function () { dismissToastEl(t); }, 4200);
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
        submitBtn.classList.toggle("btn-primary", emphasize);
        submitBtn.classList.toggle("btn-secondary", !emphasize);
      }
    }

    function goTo(idx) {
      if (idx < 0 || idx >= total) return;
      cur = idx;
      cards.forEach(function (c, i) { c.classList.toggle("is-active", i === cur); });
      updateIndicators();
      root.scrollIntoView({ behavior: prefersReduced ? "auto" : "smooth", block: "start" });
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
    syncThemeMeta(document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light");
    initScrollReveal(document);
    initCodeTyping(document);
    initReadingProgress();
    initGlobalLoader();
    initExerciseLevelCards(document);
    initCountdowns(document);
    initToasts(document);
    initQuizWorkspace(document);

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").then(function (reg) {
        if (reg && reg.update) reg.update().catch(function () {});
      }).catch(function () {});
    }
  });

  document.body.addEventListener("htmx:afterSwap", function (e) {
    var tgt = e.detail && e.detail.target;
    initScrollReveal(tgt);
    initCodeTyping(tgt);
    initExerciseLevelCards(tgt);
    initCountdowns(tgt);
    initToasts(tgt);
    initQuizWorkspace(tgt);

    if (tgt && tgt.id === "quiz-result-area") {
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
          btn.addEventListener("click", function () {
            modal.classList.add("is-closing");
            setTimeout(function () { if (modal.parentNode) modal.remove(); }, prefersReduced ? 10 : 180);
          });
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
