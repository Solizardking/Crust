/* Animated, GitHub-backed Crustacean Hall of Fame & Bounty Leaderboard.
   Single canonical data pipeline: live https://bounty.crust.trade/api/contributors with
   dated fallback to same-origin /contributors.json. Zero hardcoded totals or rankings. */
(function (root) {
  "use strict";

  var HANDLE_RE = /^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/;
  var STALE_MS = 24 * 60 * 60 * 1000;
  var LIVE_URL = "https://bounty.crust.trade/api/contributors";
  var FALLBACK_URL = "/contributors.json";

  function safeHandle(h) {
    return typeof h === "string" && HANDLE_RE.test(h) ? h : null;
  }

  function avatarUrl(entry) {
    if (entry && Number.isSafeInteger(entry.github_id) && entry.github_id > 0) {
      return "https://avatars.githubusercontent.com/u/" + entry.github_id + "?s=96";
    }
    var h = safeHandle(entry && entry.github);
    return h ? "https://avatars.githubusercontent.com/" + h + "?s=96" : "";
  }

  function initials(handle) {
    return String(handle || "?").replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase() || "?";
  }

  function fmtUtc(iso) {
    if (!iso || typeof iso !== "string") return "unknown time";
    var d = new Date(iso);
    return Number.isNaN(+d) ? "unknown time" : d.toISOString().slice(0, 16).replace("T", " ") + " UTC";
  }

  function fromDirectoryFallback(dir) {
    if (!dir || !Array.isArray(dir.contributors)) return [];
    var rows = [];
    for (var i = 0; i < dir.contributors.length; i++) {
      var c = dir.contributors[i];
      var h = safeHandle(c && c.github);
      if (!h) continue;
      var paid = 0, accepted = 0, active = 0, conditional = 0;
      var list = Array.isArray(c.bounties) ? c.bounties : [];
      for (var j = 0; j < list.length; j++) {
        var st = list[j] && list[j].status;
        if (st === "paid") paid++;
        else if (st === "accepted") accepted++;
        else if (st === "active") active++;
        else if (st === "conditional") conditional++;
      }
      var slots = paid + accepted + active + conditional;
      if (!slots) continue;
      var row = { github: h, slots: slots, paid: paid, accepted: accepted, active: active, conditional: conditional };
      if (Number.isSafeInteger(c.github_id) && c.github_id > 0) row.github_id = c.github_id;
      rows.push(row);
    }
    return rows;
  }

  function sortRows(rows) {
    return rows.slice().sort(function (a, b) {
      var da = (a.paid || 0) + (a.accepted || 0);
      var db = (b.paid || 0) + (b.accepted || 0);
      return (db - da) || ((b.active || 0) - (a.active || 0)) ||
        a.github.toLowerCase().localeCompare(b.github.toLowerCase(), "en") ||
        ((a.github_id || 0) - (b.github_id || 0));
    });
  }

  function normalizeHallOfFame(livePayload, fallbackPayload, nowMs) {
    var now = typeof nowMs === "number" ? nowMs : Date.now();
    var rows = [];
    var state = "unavailable";
    var timestamp = null;
    var sourceLabel = "unavailable";

    if (livePayload && Array.isArray(livePayload.contributors)) {
      for (var i = 0; i < livePayload.contributors.length; i++) {
        var r = livePayload.contributors[i];
        var h = safeHandle(r && r.github);
        if (!h) continue;
        var row = {
          github: h,
          slots: Math.max(0, Number(r.slots) || 0),
          paid: Math.max(0, Number(r.paid) || 0),
          accepted: Math.max(0, Number(r.accepted) || 0),
          active: Math.max(0, Number(r.active) || 0),
          conditional: Math.max(0, Number(r.conditional) || 0),
        };
        if (Number.isSafeInteger(r.github_id) && r.github_id > 0) row.github_id = r.github_id;
        rows.push(row);
      }
      timestamp = typeof livePayload.last_sync === "string" ? livePayload.last_sync : null;
      var parsed = timestamp ? Date.parse(timestamp) : NaN;
      var isRemote = typeof livePayload.source === "string" && livePayload.source.indexOf("github:") === 0;
      state = isRemote && !Number.isNaN(parsed) && (now - parsed) <= STALE_MS ? "live" : "stale";
      sourceLabel = typeof livePayload.source === "string" ? livePayload.source : "bounty.crust.trade";
    } else if (fallbackPayload && Array.isArray(fallbackPayload.contributors)) {
      rows = fromDirectoryFallback(fallbackPayload);
      timestamp = typeof fallbackPayload.snapshot === "string" ? fallbackPayload.snapshot : null;
      state = "snapshot";
      sourceLabel = "/contributors.json";
    }

    var sorted = sortRows(rows);
    var totals = { contributors: sorted.length, paid: 0, accepted: 0, active: 0, conditional: 0 };
    for (var k = 0; k < sorted.length; k++) {
      totals.paid += sorted[k].paid;
      totals.accepted += sorted[k].accepted;
      totals.active += sorted[k].active;
      totals.conditional += sorted[k].conditional;
    }
    return {
      state: state,
      timestamp: timestamp,
      source: sourceLabel,
      totals: totals,
      contributors: sorted.map(function (c, idx) {
        return Object.assign({ rank: idx + 1, avatar: avatarUrl(c) }, c);
      }),
    };
  }

  root.CrustHallOfFame = {
    normalizeHallOfFame: normalizeHallOfFame,
    avatarUrl: avatarUrl,
    safeHandle: safeHandle,
  };

  if (typeof document === "undefined") return;

  var section = document.getElementById("hall-of-fame");
  if (!section) return;

  var badgeEl = document.getElementById("hof-fresh");
  var badgeText = document.getElementById("hof-fresh-text");
  var podiumEl = document.getElementById("hof-podium");
  var listEl = document.getElementById("hof-list");
  var searchEl = document.getElementById("hof-search");
  var toggleEl = document.getElementById("hof-toggle");
  var statusEl = document.getElementById("hof-status");
  var showAll = false;
  var model = null;

  function makeAvatar(entry) {
    var box = document.createElement("span");
    box.className = "hof-avatar";
    box.setAttribute("aria-hidden", "true");
    if (entry.avatar) {
      var img = document.createElement("img");
      img.src = entry.avatar;
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.width = 44;
      img.height = 44;
      img.addEventListener("error", function () {
        box.textContent = initials(entry.github);
      });
      box.appendChild(img);
    } else {
      box.textContent = initials(entry.github);
    }
    return box;
  }

  function render() {
    if (!model) return;
    var q = (searchEl && searchEl.value || "").trim().toLowerCase();
    var filtered = model.contributors.filter(function (c) {
      return !q || c.github.toLowerCase().indexOf(q) >= 0;
    });
    var topScore = Math.max(1, model.contributors[0] ? (model.contributors[0].paid + model.contributors[0].accepted) : 1);

    podiumEl.textContent = "";
    if (!q) {
      filtered.slice(0, 3).forEach(function (c) {
        var card = document.createElement("article");
        card.className = "hof-podium-card";
        card.dataset.rank = String(c.rank);
        var top = document.createElement("div");
        top.className = "hof-podium-top";
        top.appendChild(makeAvatar(c));
        var meta = document.createElement("div");
        var rank = document.createElement("span");
        rank.className = "hof-rank";
        rank.textContent = "#" + c.rank;
        var link = document.createElement("a");
        link.className = "hof-handle";
        link.href = "https://github.com/" + c.github;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = " @" + c.github;
        meta.appendChild(rank);
        meta.appendChild(link);
        top.appendChild(meta);
        card.appendChild(top);

        var bar = document.createElement("div");
        bar.className = "hof-bar";
        var fill = document.createElement("i");
        var done = c.paid + c.accepted;
        fill.style.width = Math.max(6, Math.round((done / topScore) * 100)) + "%";
        bar.appendChild(fill);
        card.appendChild(bar);

        var stats = document.createElement("div");
        stats.className = "hof-stats";
        var s1 = document.createElement("span");
        var b1 = document.createElement("strong"); b1.textContent = String(done);
        s1.appendChild(b1); s1.appendChild(document.createTextNode(" accepted"));
        var s2 = document.createElement("span");
        var b2 = document.createElement("strong"); b2.textContent = String(c.active);
        s2.appendChild(b2); s2.appendChild(document.createTextNode(" active"));
        stats.appendChild(s1);
        stats.appendChild(s2);
        if (c.paid) {
          var s3 = document.createElement("span");
          var b3 = document.createElement("strong"); b3.textContent = String(c.paid);
          s3.appendChild(b3); s3.appendChild(document.createTextNode(" paid"));
          stats.appendChild(s3);
        }
        card.appendChild(stats);
        podiumEl.appendChild(card);
      });
    }
    podiumEl.hidden = !!q || filtered.length === 0;

    listEl.textContent = "";
    var rest = q ? filtered : filtered.slice(3);
    var limit = showAll || q ? rest.length : 9;
    rest.slice(0, limit).forEach(function (c) {
      var li = document.createElement("li");
      li.className = "hof-row";
      var rk = document.createElement("span");
      rk.className = "hof-rank";
      rk.textContent = "#" + c.rank;
      li.appendChild(rk);
      li.appendChild(makeAvatar(c));
      var main = document.createElement("div");
      main.className = "hof-row-main";
      var link = document.createElement("a");
      link.className = "hof-handle";
      link.href = "https://github.com/" + c.github;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "@" + c.github;
      main.appendChild(link);
      li.appendChild(main);
      var cnt = document.createElement("span");
      cnt.className = "hof-row-counts";
      var done = c.paid + c.accepted;
      var st = document.createElement("strong");
      st.textContent = done + " accepted";
      cnt.appendChild(st);
      if (c.active) cnt.appendChild(document.createTextNode(" · " + c.active + " active"));
      li.appendChild(cnt);
      listEl.appendChild(li);
    });

    if (toggleEl) {
      toggleEl.hidden = !!q || rest.length <= 9;
      toggleEl.textContent = showAll ? "Show top 12" : "Show all " + model.totals.contributors + " contributors";
    }
    if (statusEl) {
      statusEl.textContent = filtered.length
        ? "Showing " + (q ? filtered.length : Math.min(model.totals.contributors, showAll ? model.totals.contributors : 12)) +
          " of " + filtered.length + " public GitHub contributor accounts (" + model.totals.accepted + " accepted, " + model.totals.active + " active)."
        : "No contributor accounts match that filter.";
    }
  }

  function applyModel(m) {
    model = m;
    if (badgeEl && badgeText) {
      badgeEl.dataset.state = m.state === "live" ? "fresh" : (m.state === "unavailable" ? "offline" : "stale");
      if (m.state === "live") badgeText.textContent = "LIVE · " + fmtUtc(m.timestamp);
      else if (m.state === "stale") badgeText.textContent = "CACHED · " + fmtUtc(m.timestamp);
      else if (m.state === "snapshot") badgeText.textContent = "DATED SNAPSHOT · " + fmtUtc(m.timestamp);
      else badgeText.textContent = "UNAVAILABLE";
    }
    render();
  }

  if (searchEl) searchEl.addEventListener("input", render);
  if (toggleEl) toggleEl.addEventListener("click", function () { showAll = !showAll; render(); });

  function fetchWithTimeout(url, ms) {
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, ms) : null;
    return fetch(url, ctrl ? { signal: ctrl.signal } : undefined)
      .then(function (r) { if (timer) clearTimeout(timer); if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .catch(function (e) { if (timer) clearTimeout(timer); throw e; });
  }

  fetchWithTimeout(LIVE_URL, 6000)
    .then(function (live) { applyModel(normalizeHallOfFame(live, null)); })
    .catch(function () {
      return fetchWithTimeout(FALLBACK_URL, 5000)
        .then(function (snap) { applyModel(normalizeHallOfFame(null, snap)); })
        .catch(function () { applyModel(normalizeHallOfFame(null, null)); });
    });
})(typeof globalThis !== "undefined" ? globalThis : window);
