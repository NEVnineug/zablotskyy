/* Клініка Заблоцького — interactions. No dependencies. */
(function () {
  "use strict";

  var $ = function (s, root) { return (root || document).querySelector(s); };
  var $$ = function (s, root) { return Array.prototype.slice.call((root || document).querySelectorAll(s)); };
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- City (Київ / Львів) — remembered between visits ---------- */
  var CITIES = {
    kyiv: { name: "Київ", phone: "+380674115010" },
    lviv: { name: "Львів", phone: "+380982709911" }
  };
  function fmt(p) {
    var d = p.replace(/\D/g, "");
    return "+38 0" + d.slice(3, 5) + " " + d.slice(5, 8) + " " + d.slice(8, 10) + " " + d.slice(10);
  }
  function setCity(id, save) {
    var c = CITIES[id];
    if (!c) return;
    document.documentElement.dataset.city = id;
    $$("[data-city]").forEach(function (b) { if (b.tagName === "BUTTON") b.setAttribute("aria-pressed", String(b.dataset.city === id)); });
    $$("[data-city-phone]").forEach(function (a) { a.href = "tel:" + c.phone; });
    $$("[data-city-phone-label]").forEach(function (el) { el.textContent = fmt(c.phone); });
    $$("[data-city-name]").forEach(function (el) { el.textContent = c.name; });
    $$("[data-city-filter]").forEach(function (el) { el.hidden = el.dataset.cityFilter !== id; });
    $$("[data-city-tab]").forEach(function (b) { b.setAttribute("aria-selected", String(b.dataset.cityTab === id)); });
    if (save) { try { localStorage.setItem("zb-city", id); } catch (e) {} }
  }
  var savedCity = null;
  try { savedCity = localStorage.getItem("zb-city"); } catch (e) {}
  setCity(savedCity || "kyiv", false);
  document.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-city], [data-city-tab]");
    if (b) setCity(b.dataset.city || b.dataset.cityTab, true);
  });

  /* ---------- Header: shadow on scroll, mobile action bar ---------- */
  var header = $("[data-header]");
  var bar = $("[data-action-bar]");
  var onScroll = function () {
    var y = window.scrollY;
    if (header) header.classList.toggle("is-scrolled", y > 8);
    if (bar) bar.classList.toggle("is-visible", y > 420);
  };
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  /* ---------- Focus trap + scroll lock helpers ---------- */
  var lastFocus = null;
  function lock(on) { document.body.classList.toggle("is-locked", on); }
  function trap(container, e) {
    if (e.key !== "Tab") return;
    var f = $$('a[href], button:not([disabled]), input:not([type="hidden"]):not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])', container)
      .filter(function (el) { return el.offsetParent !== null; });
    if (!f.length) return;
    var first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  /* ---------- Mobile drawer ---------- */
  var drawer = $("[data-drawer]");
  var burger = $("[data-drawer-open]");
  function openDrawer() {
    lastFocus = document.activeElement;
    drawer.classList.add("is-open");
    drawer.setAttribute("aria-hidden", "false");
    burger.setAttribute("aria-expanded", "true");
    lock(true);
    setTimeout(function () { var c = $("[data-drawer-close].icon-btn", drawer); if (c) c.focus(); }, 50);
  }
  function closeDrawer() {
    drawer.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    burger.setAttribute("aria-expanded", "false");
    lock(false);
    if (lastFocus) lastFocus.focus();
  }
  if (drawer && burger) {
    burger.addEventListener("click", openDrawer);
    $$("[data-drawer-close]", drawer).forEach(function (b) { b.addEventListener("click", closeDrawer); });
    drawer.addEventListener("keydown", function (e) { if (e.key === "Escape") closeDrawer(); trap(drawer, e); });
    $$("a", drawer).forEach(function (a) { a.addEventListener("click", function () { if (!a.href.startsWith("tel:")) closeDrawer(); }); });
  }

  /* ---------- Booking modal (3 steps) ---------- */
  var modal = $("[data-modal]");
  var form = $("[data-booking-form]");
  var success = $("[data-booking-success]");
  var step = 1;

  function showStep(n) {
    step = n;
    $$(".form-step", form).forEach(function (fs) { fs.hidden = Number(fs.dataset.step) !== n; });
    $$(".modal__progress span", modal).forEach(function (s, i) { s.classList.toggle("is-done", i < n); });
    var first = $('.form-step[data-step="' + n + '"] input, .form-step[data-step="' + n + '"] select', form);
    if (first && n > 1) first.focus();
  }
  function openModal(opts) {
    if (!modal) return;
    opts = opts || {};
    lastFocus = document.activeElement;
    if (drawer && drawer.classList.contains("is-open")) closeDrawer();
    form.hidden = false;
    success.hidden = true;
    if (opts.kind) {
      var r = $('input[name="patient"][value="' + opts.kind + '"]', form);
      if (r) { r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); }
    }
    if (opts.service) {
      var sel = $("[data-topic]", form);
      if (sel && $('option[value="' + opts.service + '"]', sel)) sel.value = opts.service;
    }
    var city = document.documentElement.dataset.city;
    var loc = $('input[name="location"][data-city-value="' + city + '"]', form);
    if (loc && !$('input[name="location"]:checked', form)) loc.checked = true;
    showStep(1);
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    lock(true);
    setTimeout(function () { var f = $('input[name="patient"]:checked', form) || $('input[name="patient"]', form); if (f) f.focus(); }, 60);
  }
  function closeModal() {
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    lock(false);
    if (lastFocus) lastFocus.focus();
  }

  if (modal && form) {
    document.addEventListener("click", function (e) {
      var t = e.target.closest("[data-book]");
      if (t) { e.preventDefault(); openModal({ kind: t.dataset.bookKind, service: t.dataset.bookService }); }
    });
    $$("[data-modal-close]", modal).forEach(function (b) { b.addEventListener("click", closeModal); });
    modal.addEventListener("keydown", function (e) { trap(modal, e); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && modal.classList.contains("is-open")) closeModal(); });

    form.addEventListener("change", function (e) {
      if (e.target.name === "patient") {
        var isChild = e.target.value === "child";
        $("[data-child-age]", form).hidden = !isChild;
        var topic = $("[data-topic]", form);
        if (isChild && !topic.value) topic.value = "child-center";
        if (!isChild && topic.value === "child-center") topic.value = "";
      }
    });

    var validateStep = function (n) {
      var fs = $('.form-step[data-step="' + n + '"]', form);
      var ok = true;
      if (n === 1 && !$('input[name="patient"]:checked', form)) { toast("Оберіть, для кого запис"); return false; }
      if (n === 2 && !$('input[name="location"]:checked', form)) { toast("Оберіть місто"); return false; }
      if (n === 3) {
        var name = $("#b-name", form), phone = $("#b-phone", form);
        ok = setInvalid(name, name.value.trim().length < 2) && ok;
        ok = setInvalid(phone, phone.value.replace(/\D/g, "").length < 12) && ok;
        if (!$('input[name="consent"]', form).checked) { toast("Потрібна згода на обробку даних"); ok = false; }
        if (!ok) { var bad = $('[aria-invalid="true"]', fs); if (bad) bad.focus(); }
      }
      return ok;
    };
    function setInvalid(input, bad) {
      input.setAttribute("aria-invalid", String(bad));
      var err = input.parentNode.querySelector(".field__error");
      if (err) err.hidden = !bad;
      return !bad;
    }
    $$("[data-next]", form).forEach(function (b) { b.addEventListener("click", function () { if (validateStep(step)) showStep(step + 1); }); });
    $$("[data-prev]", form).forEach(function (b) { b.addEventListener("click", function () { showStep(step - 1); }); });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!validateStep(3)) return;
      var payload = {};
      new FormData(form).forEach(function (v, k) { payload[k] = v; });
      payload.page = location.pathname;
      payload.city = document.documentElement.dataset.city || "kyiv";
      /* Integration point: send `payload` to the clinic CRM / Binotel / e-mail
         endpoint. Configure the URL in <body data-booking-endpoint="...">. */
      var endpoint = document.body.dataset.bookingEndpoint;
      var done = function () { form.hidden = true; success.hidden = false; success.setAttribute("tabindex", "-1"); success.focus(); $$(".modal__progress span", modal).forEach(function (s) { s.classList.add("is-done"); }); form.reset(); $("[data-child-age]", form).hidden = true; };
      if (endpoint && window.fetch) {
        fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
          .then(done, function () { toast("Не вдалося надіслати. Будь ласка, зателефонуйте нам."); });
      } else {
        done();
      }
    });

    // Phone mask: +38 0XX XXX XX XX
    var phoneInput = $("[data-phone-input]", form);
    if (phoneInput) {
      phoneInput.addEventListener("focus", function () {
        if (!phoneInput.value) phoneInput.value = "+38 0";
        setTimeout(function () { var n = phoneInput.value.length; try { phoneInput.setSelectionRange(n, n); } catch (err) {} }, 0);
      });
      phoneInput.addEventListener("input", function () {
        var raw = phoneInput.value.replace(/\D/g, "");
        var i = raw.indexOf("380"), local;
        if (i === 0) local = raw.slice(3);
        else if (i > 0) local = raw.slice(0, i) + raw.slice(i + 3);
        else local = raw.replace(/^(38)?0?/, "");
        local = local.replace(/^0/, "");
        var d = "380" + local;
        d = d.slice(0, 12);
        var out = "+38 0" + d.slice(3, 5);
        if (d.length > 5) out += " " + d.slice(5, 8);
        if (d.length > 8) out += " " + d.slice(8, 10);
        if (d.length > 10) out += " " + d.slice(10, 12);
        phoneInput.value = out;
        if (phoneInput.getAttribute("aria-invalid") === "true" && d.length === 12) setInvalid(phoneInput, false);
      });
    }
  }

  /* ---------- Toast ---------- */
  var toastEl = $("[data-toast]"), toastTimer;
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove("is-visible"); }, 2600);
  }

  /* ---------- Reveal on scroll ---------- */
  var revealEls = $$(".reveal");
  if ("IntersectionObserver" in window && !reduceMotion) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("is-in"); io.unobserve(en.target); } });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("is-in"); });
  }

  /* ---------- Animated counters ---------- */
  $$("[data-count]").forEach(function (el) {
    var target = parseFloat(el.dataset.count);
    if (reduceMotion || !("IntersectionObserver" in window)) return;
    var start = null;
    el.textContent = "0";
    var o = new IntersectionObserver(function (en) {
      if (!en[0].isIntersecting) return;
      o.disconnect();
      var tick = function (t) {
        if (!start) start = t;
        var p = Math.min((t - start) / 1400, 1);
        var eased = 1 - Math.pow(1 - p, 3);
        el.textContent = Math.round(target * eased).toLocaleString("uk-UA");
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }, { threshold: 0.6 });
    o.observe(el);
  });

  /* ---------- Tabs (generic + health ruler) ---------- */
  $$("[data-tabs]").forEach(function (root) {
    var tabs = $$('[role="tab"]', root);
    var panels = $$('[role="tabpanel"]', root);
    function select(tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
      });
      panels.forEach(function (p) { p.hidden = p.id !== tab.getAttribute("aria-controls"); });
      if (focus) tab.focus();
      if (tab.scrollIntoView && root.hasAttribute("data-tabs-scroll")) tab.scrollIntoView({ block: "nearest", inline: "center", behavior: reduceMotion ? "auto" : "smooth" });
    }
    tabs.forEach(function (t, i) {
      t.addEventListener("click", function () { select(t, false); });
      t.addEventListener("keydown", function (e) {
        var k = e.key, n = null;
        if (k === "ArrowRight") n = tabs[(i + 1) % tabs.length];
        if (k === "ArrowLeft") n = tabs[(i - 1 + tabs.length) % tabs.length];
        if (k === "Home") n = tabs[0];
        if (k === "End") n = tabs[tabs.length - 1];
        if (n) { e.preventDefault(); select(n, true); }
      });
    });
  });

  /* ---------- YouTube facade (loads the player only on click) ---------- */
  $$("[data-youtube]").forEach(function (box) {
    var btn = $("button", box);
    btn.addEventListener("click", function () {
      var f = document.createElement("iframe");
      f.src = "https://www.youtube-nocookie.com/embed/" + box.dataset.youtube + "?autoplay=1&rel=0";
      f.title = btn.getAttribute("aria-label") || "Відео";
      f.allow = "accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture";
      f.allowFullscreen = true;
      box.innerHTML = "";
      box.appendChild(f);
    });
  });

  /* ---------- Filters (services page) ---------- */
  $$("[data-filter-group]").forEach(function (group) {
    var target = $(group.dataset.filterGroup);
    var chips = $$("[data-filter]", group);
    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        var f = chip.dataset.filter;
        chips.forEach(function (c) { c.setAttribute("aria-pressed", String(c === chip)); });
        $$("[data-audience]", target).forEach(function (card) {
          card.hidden = !(f === "all" || card.dataset.audience.split(" ").indexOf(f) !== -1);
        });
      });
    });
  });

  /* ---------- FAQ search + categories ---------- */
  var faqRoot = $("[data-faq]");
  if (faqRoot) {
    var search = $("[data-faq-search]", faqRoot);
    var catChips = $$("[data-faq-cat]", faqRoot);
    var items = $$("details", faqRoot);
    var empty = $("[data-faq-empty]", faqRoot);
    var current = "all";
    var apply = function () {
      var q = (search.value || "").trim().toLowerCase();
      var shown = 0;
      items.forEach(function (d) {
        var matchCat = current === "all" || d.dataset.cat === current;
        var matchQ = !q || d.textContent.toLowerCase().indexOf(q) !== -1;
        d.hidden = !(matchCat && matchQ);
        if (!d.hidden) shown++;
        if (q && !d.hidden) d.open = true;
      });
      empty.hidden = shown !== 0;
    };
    search.addEventListener("input", apply);
    catChips.forEach(function (c) {
      c.addEventListener("click", function () {
        current = c.dataset.faqCat;
        catChips.forEach(function (x) { x.setAttribute("aria-pressed", String(x === c)); });
        apply();
      });
    });
  }

  /* ---------- Table of contents: highlight current section ---------- */
  var toc = $("[data-toc]");
  if (toc && "IntersectionObserver" in window) {
    var links = $$("a", toc);
    var map = {};
    links.forEach(function (a) { map[a.getAttribute("href").slice(1)] = a; });
    var tio = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          links.forEach(function (a) { a.classList.remove("is-active"); });
          var a = map[en.target.id];
          if (a) a.classList.add("is-active");
        }
      });
    }, { rootMargin: "-30% 0px -60% 0px" });
    Object.keys(map).forEach(function (id) { var s = document.getElementById(id); if (s) tio.observe(s); });
  }
})();
