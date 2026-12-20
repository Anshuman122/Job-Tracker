(function () {
  "use strict";

  var STATUS_KEY = "jt.status.v1";
  var PORTALS = ["linkedin", "indeed", "naukri", "glassdoor", "google"];
  var isPortal = function (job) { return PORTALS.indexOf(job.source) !== -1; };
  var POSTS = ["telegram", "hackernews"];
  var isPost = function (job) { return POSTS.indexOf(job.source) !== -1; };
  var DAY = 24 * 60 * 60 * 1000;
  var PAGE = 200;

  var state = {
    data: null,
    view: "all",
    status: loadStatus(),
    limit: PAGE,
  };

  var $ = function (id) { return document.getElementById(id); };

  function loadStatus() {
    try { return JSON.parse(localStorage.getItem(STATUS_KEY)) || {}; } catch (e) { return {}; }
  }
  function saveStatus() {
    localStorage.setItem(STATUS_KEY, JSON.stringify(state.status));
  }
  function setStatus(uid, value) {
    if (state.status[uid] === value) delete state.status[uid];
    else state.status[uid] = value;
    saveStatus();
    render();
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "class") node.className = attrs[k];
      else if (k === "text") node.textContent = attrs[k];
      else if (k.indexOf("on") === 0) node.addEventListener(k.slice(2), attrs[k]);
      else node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  function safeUrl(url) {
    return /^https?:\/\//i.test(url || "") ? url : "#";
  }

  function ago(iso) {
    if (!iso) return "";
    var t = Date.parse(iso);
    if (isNaN(t)) return "";
    var days = Math.floor((Date.now() - t) / DAY);
    if (days <= 0) return "aaj";
    if (days === 1) return "kal";
    if (days < 30) return days + " din pehle";
    var months = Math.floor(days / 30);
    return months + " mahine pehle";
  }

  function isNew(job) {
    var t = Date.parse(job.first_seen || "");
    return !isNaN(t) && Date.now() - t < DAY;
  }

  function hasExp(job) {
    return job.exp_min !== null && job.exp_min !== undefined;
  }

  function expLabel(job) {
    if (!hasExp(job)) return null;
    var lo = job.exp_min, hi = job.exp_max;
    if (lo === 0 && (hi === null || hi === undefined || hi <= 1)) return "Fresher";
    return hi !== null && hi !== undefined ? lo + "-" + hi + " yrs" : lo + "+ yrs";
  }

  var EXP_FROM = { range: "portal ne bataya", level: "company ka level", text: "description se", title: "title se" };

  function fillSelect(select, values, label, extra, counts) {
    var keep = select.value;
    select.innerHTML = "";
    select.appendChild(el("option", { value: "", text: label }));
    var allowed = values.slice();
    (extra || []).forEach(function (o) {
      select.appendChild(el("option", { value: o[0], text: o[1] }));
      allowed.push(o[0]);
    });
    values.forEach(function (v) {
      select.appendChild(el("option", { value: v, text: counts ? v + " (" + counts[v] + ")" : v }));
    });
    select.value = allowed.indexOf(keep) !== -1 ? keep : "";
  }

  function filtered() {
    var q = $("q").value.trim().toLowerCase();
    var company = $("company").value;
    var source = $("source").value;
    var onlyNew = $("only-new").checked;
    var onlyExp = $("only-exp").checked;
    return state.data.jobs.filter(function (job) {
      if (onlyExp && !hasExp(job)) return false;
      var st = state.status[job.uid];
      if (state.view === "all" && st === "hidden") return false;
      if (state.view !== "all" && st !== state.view) return false;
      if (company && job.company !== company) return false;
      if (source === "@careers" && (isPortal(job) || isPost(job))) return false;
      else if (source === "@portals" && !isPortal(job)) return false;
      else if (source === "@posts" && !isPost(job)) return false;
      else if (source && source.charAt(0) !== "@" && job.source !== source) return false;
      if (onlyNew && !isNew(job)) return false;
      if (q) {
        var hay = (job.title + " " + job.company + " " + (job.location || "") + " " + (job.department || "")).toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    });
  }

  function card(job) {
    var st = state.status[job.uid];
    var url = safeUrl(job.url);
    var exp = expLabel(job);
    var sub = el("div", { class: "sub" }, [
      exp
        ? el("span", { class: "badge exp", text: exp, title: "Experience (" + (EXP_FROM[job.exp_source] || "") + ")" })
        : el("span", { class: "badge exp unknown", text: "exp ?", title: "Job me experience likha nahi mila" }),
      el("b", { text: job.company }),
      job.location ? el("span", { text: job.location }) : null,
      job.posted_at ? el("span", { text: "posted " + ago(job.posted_at) }) : null,
      el("span", { class: "badge", text: job.source }),
      isNew(job) ? el("span", { class: "badge new", text: "NEW" }) : null,
      st ? el("span", { class: "badge status", text: st }) : null,
    ]);
    var actions = el("div", { class: "actions" }, [
      el("a", { class: "btn primary", href: url, target: "_blank", rel: "noopener noreferrer", text: "Apply →" }),
      job.post_url && safeUrl(job.post_url) !== url
        ? el("a", { class: "btn", href: safeUrl(job.post_url), target: "_blank", rel: "noopener noreferrer",
            text: "Post ↗", title: "Original hiring post" })
        : null,
      el("button", { class: "btn" + (st === "saved" ? " on" : ""), type: "button", text: st === "saved" ? "★ Saved" : "☆ Save",
        onclick: function () { setStatus(job.uid, "saved"); } }),
      el("button", { class: "btn" + (st === "applied" ? " on" : ""), type: "button", text: "✓ Applied",
        onclick: function () { setStatus(job.uid, "applied"); } }),
      el("button", { class: "btn" + (st === "hidden" ? " on" : ""), type: "button", text: st === "hidden" ? "Unhide" : "Hide",
        onclick: function () { setStatus(job.uid, "hidden"); } }),
    ]);
    return el("li", { class: "job" + (st === "applied" ? " applied" : "") }, [
      el("div", { class: "main" }, [
        el("h2", {}, [el("a", { href: url, target: "_blank", rel: "noopener noreferrer", text: job.title })]),
        sub,
      ]),
      actions,
    ]);
  }

  function counts() {
    var c = { all: 0, saved: 0, applied: 0, hidden: 0 };
    state.data.jobs.forEach(function (job) {
      var st = state.status[job.uid];
      if (st !== "hidden") c.all++;
      if (st && c[st] !== undefined) c[st]++;
    });
    Object.keys(c).forEach(function (k) { $("n-" + k).textContent = c[k] ? "(" + c[k] + ")" : ""; });
  }

  function render() {
    if (!state.data) return;
    counts();
    var jobs = filtered();
    var list = $("list");
    list.innerHTML = "";
    jobs.slice(0, state.limit).forEach(function (job) { list.appendChild(card(job)); });
    if (jobs.length > state.limit) {
      list.appendChild(el("li", {}, [el("button", { class: "btn", type: "button", text: "Aur dikhao (" + (jobs.length - state.limit) + ")",
        onclick: function () { state.limit += PAGE; render(); } })]));
    }
    var fresh = jobs.filter(isNew).length;
    $("summary").textContent = jobs.length + " jobs" + (fresh ? " · " + fresh + " naye (24 ghante)" : "");
    $("empty").hidden = jobs.length !== 0;
  }

  function showMeta(data) {
    var when = data.updated_at ? new Date(data.updated_at).toLocaleString() : "?";
    $("meta").textContent = data.count + " matching jobs · last change " + when;
    var stats = data.companies || {};
    var names = Object.keys(stats);
    var bad = names.filter(function (n) { return !stats[n].ok; });
    var withMatch = names.filter(function (n) { return stats[n].ok && stats[n].matched; });
    $("health").textContent = names.length + " companies/sources tracked · " + withMatch.length +
      " me matching jobs" + (bad.length ? " · " + bad.length + " me issue (hover karo)" : " · sab theek");
    $("health").title = bad.map(function (n) { return n + ": " + (stats[n].error || ""); }).join("\n");
  }

  function load() {
    var url = window.JT_CONFIG.dataUrl + (window.JT_CONFIG.dataUrl.indexOf("?") === -1 ? "?" : "&") + "t=" + Date.now();
    fetch(url, { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (data) {
        data.jobs = data.jobs || [];
        state.data = data;
        var uniq = function (key) {
          return Array.from(new Set(data.jobs.map(function (j) { return j[key]; }).filter(Boolean))).sort();
        };
        var perCompany = {};
        data.jobs.forEach(function (j) { perCompany[j.company] = (perCompany[j.company] || 0) + 1; });
        var companies = uniq("company");
        fillSelect($("company"), companies,
          "Sab companies (" + companies.length + " me matching jobs)", null, perCompany);
        fillSelect($("source"), uniq("source"), "Sab sources",
          [["@careers", "Career pages (official)"], ["@portals", "Job portals"], ["@posts", "Hiring posts"]]);
        showMeta(data);
        render();
      })
      .catch(function (err) {
        $("meta").textContent = "Jobs load nahi hue: " + err.message + ". Crawler ek baar chalne do.";
      });
  }

  document.querySelectorAll(".tab").forEach(function (tab) {
    tab.addEventListener("click", function () {
      document.querySelectorAll(".tab").forEach(function (t) { t.classList.remove("active"); });
      tab.classList.add("active");
      state.view = tab.getAttribute("data-view");
      state.limit = PAGE;
      render();
    });
  });
  ["q", "company", "source", "only-new", "only-exp"].forEach(function (id) {
    $(id).addEventListener("input", function () { state.limit = PAGE; render(); });
  });

  load();
  setInterval(load, 5 * 60 * 1000); // refresh every 5 minutes while open
})();
