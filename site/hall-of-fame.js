/* Creator Spotlight / Crustacean Hall of Fame.
   Canonical counts: live https://bounty.crust.trade/api/contributors, with the dated
   same-origin /contributors.json snapshot as fallback. Per-slot public evidence
   (track, acceptance date, linked PR and its GitHub merge state) comes from the
   generated same-origin /spotlight.json (scripts/build_spotlight.py).
   No hardcoded totals or rankings. DOM is built with createElement/textContent only. */
(function (root) {
  "use strict";

  var HANDLE_RE = /^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/;
  var STALE_MS = 24 * 60 * 60 * 1000;
  var WEEK_MS = 7 * 24 * 60 * 60 * 1000;
  var REFRESH_MS = 5 * 60 * 1000;
  var LIVE_URL = "https://bounty.crust.trade/api/contributors";
  var FALLBACK_URL = "/contributors.json";
  var EVIDENCE_URL = "/spotlight.json";
  /* Live per-slot ledger from the same bounty service. Only slot_id, contributor, status and stage are read;
     every other field (including any claim or payout data) is ignored and never rendered. */
  var LIVE_SLOTS_URL = "https://bounty.crust.trade/api/bounties";
  var SLOT_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;
  var PUBLIC_REPOS = ["crust", "crust-svm", "percolator-crust", "pqai", "crypto-notes", "cuda-crust"];
  var PAGE_SIZE = 20;
  var HOME_ROWS = 9;

  function safeHandle(h) {
    return typeof h === "string" && HANDLE_RE.test(h) ? h : null;
  }

  function count(v) {
    var n = typeof v === "number" ? v : (typeof v === "string" && /^\d{1,6}$/.test(v) ? Number(v) : NaN);
    return Number.isSafeInteger(n) && n >= 0 ? n : null;
  }

  /* Allowlist: https://github.com/Solizardking/<public repo>/(issues|pull)/<n>[#issuecomment-<n>] */
  function safeEvidenceUrl(value) {
    if (typeof value !== "string" || value.length > 200) return null;
    var m = /^https:\/\/github\.com\/Solizardking\/([\w.-]+)\/(issues|pull)\/(\d{1,7})(?:#(issuecomment-\d{1,12}))?$/.exec(value);
    if (!m || PUBLIC_REPOS.indexOf(m[1].toLowerCase()) < 0) return null;
    return value;
  }

  function profileUrl(handle) {
    var h = safeHandle(handle);
    return h ? "https://github.com/" + h : null;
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

  function parseTime(iso) {
    if (typeof iso !== "string" || !iso) return NaN;
    var s = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? iso + "T00:00:00Z" : iso;
    return Date.parse(s);
  }

  function fmtUtc(iso) {
    var t = parseTime(iso);
    return Number.isNaN(t) ? "unknown time" : new Date(t).toISOString().slice(0, 16).replace("T", " ") + " UTC";
  }

  function fmtDay(iso) {
    var t = parseTime(iso);
    return Number.isNaN(t) ? "date unknown" : new Date(t).toISOString().slice(0, 10);
  }

  /* ---------- canonical rows ---------- */

  function rowsFromLive(payload, stats) {
    var byKey = new Map();
    payload.contributors.forEach(function (r) {
      var h = safeHandle(r && r.github);
      if (!h) { stats.malformed++; return; }
      var row = { github: h, paid: count(r.paid), accepted: count(r.accepted), active: count(r.active), conditional: count(r.conditional) };
      if (row.paid === null || row.accepted === null || row.active === null || row.conditional === null) { stats.malformed++; return; }
      row.slots = row.paid + row.accepted + row.active + row.conditional;
      if (Number.isSafeInteger(r.github_id) && r.github_id > 0) row.github_id = r.github_id;
      var key = h.toLowerCase();
      if (byKey.has(key)) { stats.duplicates++; return; } /* same account listed twice: keep first */
      byKey.set(key, row);
    });
    return Array.from(byKey.values());
  }

  function rowsFromDirectory(dir, stats) {
    var byKey = new Map();
    dir.contributors.forEach(function (c) {
      var h = safeHandle(c && c.github);
      if (!h) { stats.malformed++; return; }
      var key = h.toLowerCase();
      var row = byKey.get(key);
      if (row) stats.duplicates++;
      else { row = { github: h, paid: 0, accepted: 0, active: 0, conditional: 0, slots: 0, seen: new Set() }; byKey.set(key, row); }
      if (Number.isSafeInteger(c.github_id) && c.github_id > 0) row.github_id = c.github_id;
      (Array.isArray(c.bounties) ? c.bounties : []).forEach(function (b) {
        if (!b || typeof b !== "object") { stats.malformed++; return; }
        var st = b.status;
        if (st !== "paid" && st !== "accepted" && st !== "active" && st !== "conditional") return;
        var id = typeof b.slot_id === "string" ? b.slot_id : null;
        if (id) { if (row.seen.has(id)) { stats.duplicateSlots++; return; } row.seen.add(id); }
        row[st]++;
      });
    });
    var rows = [];
    byKey.forEach(function (row) {
      row.slots = row.paid + row.accepted + row.active + row.conditional;
      delete row.seen;
      if (row.slots) rows.push(row);
    });
    return rows;
  }

  function validLive(p) {
    return !!p && typeof p === "object" && Array.isArray(p.contributors);
  }

  /* ---------- evidence ---------- */

  function indexEvidence(ev, stats) {
    var map = new Map();
    if (!ev || typeof ev !== "object" || ev.schema !== "crust/creator-spotlight/v1" || !Array.isArray(ev.contributors)) return null;
    ev.contributors.forEach(function (c) {
      var h = safeHandle(c && c.github);
      if (!h) { stats.malformedEvidence++; return; }
      var slots = [];
      var seen = new Set();
      (Array.isArray(c.slots) ? c.slots : []).forEach(function (s) {
        if (!s || typeof s !== "object" || typeof s.slot_id !== "string") { stats.malformedEvidence++; return; }
        if (seen.has(s.slot_id)) { stats.duplicateSlots++; return; }
        seen.add(s.slot_id);
        var pr = null;
        if (s.pr && typeof s.pr === "object") {
          var pu = safeEvidenceUrl(s.pr.url);
          if (pu && pu.indexOf("/pull/") > 0 && pu.indexOf("#") < 0) {
            var g = s.pr.github;
            pr = { url: pu, github: (g === "merged" || g === "open" || g === "closed" || g === "draft") ? g : "unknown" };
            if (typeof s.pr.merged_at === "string" && !Number.isNaN(parseTime(s.pr.merged_at))) pr.merged_at = s.pr.merged_at;
          } else stats.badUrls++;
        }
        if (s.issue && !safeEvidenceUrl(s.issue)) stats.badUrls++;
        var refs = [];
        (Array.isArray(s.references) ? s.references : []).forEach(function (r) {
          var u = safeEvidenceUrl(r);
          if (u) { if (refs.indexOf(u) < 0) refs.push(u); } else stats.badUrls++;
        });
        slots.push({
          slot_id: s.slot_id,
          title: typeof s.title === "string" ? s.title.slice(0, 240) : "",
          status: (s.status === "paid" || s.status === "accepted" || s.status === "active" || s.status === "conditional") ? s.status : "unknown",
          track: typeof s.track === "string" && /^[A-Za-z -]{1,32}$/.test(s.track) ? s.track : "Other",
          issue: safeEvidenceUrl(s.issue),
          accepted_at: typeof s.accepted_at === "string" && !Number.isNaN(parseTime(s.accepted_at)) ? s.accepted_at : null,
          evidence: pr ? "implementation_pr" : "documentary",
          pr: pr,
          references: refs,
        });
      });
      var community = [];
      (Array.isArray(c.community_entries) ? c.community_entries : []).forEach(function (e) {
        var u = e && safeEvidenceUrl(e.receipt);
        if (!u) { if (e) stats.badUrls++; return; }
        community.push({ title: typeof e.title === "string" ? e.title.slice(0, 240) : "", receipt: u, status: typeof e.status === "string" ? e.status : "" });
      });
      var key = h.toLowerCase();
      var prev = map.get(key);
      if (prev) { stats.duplicates++; prev.slots = prev.slots.concat(slots); prev.community = prev.community.concat(community); return; }
      var rec = { github: h, slots: slots, community: community };
      if (Number.isSafeInteger(c.github_id) && c.github_id > 0) rec.github_id = c.github_id;
      map.set(key, rec);
    });
    return map;
  }

  function indexLiveSlots(payload, stats) {
    if (!payload || typeof payload !== "object" || !Array.isArray(payload.slots)) return null;
    var map = new Map();
    payload.slots.forEach(function (s) {
      if (!s || typeof s !== "object" || typeof s.slot_id !== "string" || !SLOT_ID_RE.test(s.slot_id)) { stats.malformedLiveSlots++; return; }
      var st = s.status;
      if (st === "active" && s.stage === "activation_requested") st = "conditional";
      if (st !== "paid" && st !== "accepted" && st !== "active" && st !== "conditional" && st !== "open") { stats.malformedLiveSlots++; return; }
      var who = safeHandle(s.contributor);
      if (map.has(s.slot_id)) { stats.duplicateSlots++; return; }
      map.set(s.slot_id, { status: st, contributor: who ? who.toLowerCase() : null });
    });
    return {
      slots: map,
      ledger_updated_at: typeof payload.ledger_updated_at === "string" && !Number.isNaN(parseTime(payload.ledger_updated_at)) ? payload.ledger_updated_at : null,
    };
  }

  function snapshotSlotIndex(snap) {
    if (!snap || typeof snap !== "object" || !Array.isArray(snap.contributors)) return null;
    var map = new Map();
    snap.contributors.forEach(function (c) {
      var h = safeHandle(c && c.github);
      if (!h) return;
      (Array.isArray(c.bounties) ? c.bounties : []).forEach(function (b) {
        if (!b || typeof b.slot_id !== "string" || !SLOT_ID_RE.test(b.slot_id)) return;
        if (["paid", "accepted", "active", "conditional"].indexOf(b.status) < 0) return;
        if (!map.has(b.slot_id)) map.set(b.slot_id, { status: b.status, contributor: h.toLowerCase() });
      });
    });
    return { slots: map, snapshot: typeof snap.snapshot === "string" ? snap.snapshot : null };
  }

  function ageText(iso, now) {
    var t = parseTime(iso);
    if (Number.isNaN(t)) return "age unknown";
    var mins = Math.max(0, Math.round((now - t) / 60000));
    if (mins < 120) return mins + " min old";
    var hrs = Math.round(mins / 60);
    if (hrs < 48) return hrs + " h old";
    return Math.round(hrs / 24) + " days old";
  }

  /* Reconcile one evidence slot against the authoritative per-slot source.
     Live per-slot ledger wins; otherwise live per-account counts can only *demote* a paid/accepted claim. */
  function reconcileSlot(slot, key, c, liveSlots, countsAreLive, recon) {
    slot.snapshot_status = slot.status;
    slot.status_state = "snapshot";
    slot.live_status = null;
    if (liveSlots) {
      var ls = liveSlots.slots.get(slot.slot_id);
      if (!ls || (ls.contributor && ls.contributor !== key) || ls.status === "open") {
        slot.status = "unverified";
        slot.status_state = "stale";
        recon.corrected++;
        return;
      }
      slot.live_status = ls.status;
      if (ls.status !== slot.status) {
        slot.status = ls.status;
        slot.status_state = "corrected";
        recon.corrected++;
      } else slot.status_state = "live";
      return;
    }
    if (countsAreLive) {
      /* No live per-slot data: a snapshot paid/accepted claim that the live counts cannot support is stale. */
      var claimsDone = slot.status === "accepted" || slot.status === "paid";
      if (slot.status === "paid" && !(c.paid > 0)) {
        slot.status = "unverified"; slot.status_state = "stale"; recon.stale++;
      } else if (claimsDone && !(c.done > 0)) {
        slot.status = "unverified"; slot.status_state = "stale"; recon.stale++;
      } else if (claimsDone && c.evidenceDone > c.done) {
        slot.status_state = "stale"; recon.stale++;
      } else if (c.evidenceMismatchAny) {
        slot.status_state = "stale"; recon.stale++;
      }
    }
  }

  /* ---------- model ---------- */

  function normalizeHallOfFame(livePayload, fallbackPayload, nowMs) {
    var m = buildModel({ live: livePayload, snapshot: fallbackPayload, evidence: null, nowMs: nowMs });
    m.contributors = rankView(m, {}).rows;
    return m;
  }

  function cmpHandle(a, b) {
    return a.github.toLowerCase().localeCompare(b.github.toLowerCase(), "en") || ((a.github_id || 0) - (b.github_id || 0));
  }

  /* Competition ranking ("1224"): equal scores share a rank. */
  function assignRanks(sorted, scoreOf) {
    var rank = 0, prev = null;
    sorted.forEach(function (c, i) {
      var s = scoreOf(c);
      if (prev === null || s !== prev) rank = i + 1;
      c.rank = rank;
      c.tied = false;
      prev = s;
    });
    for (var j = 0; j < sorted.length; j++) {
      if ((j > 0 && sorted[j].rank === sorted[j - 1].rank) || (j + 1 < sorted.length && sorted[j + 1].rank === sorted[j].rank)) sorted[j].tied = true;
    }
    return sorted;
  }

  function buildModel(opts) {
    var now = typeof opts.nowMs === "number" ? opts.nowMs : Date.now();
    var stats = { malformed: 0, duplicates: 0, duplicateSlots: 0, malformedEvidence: 0, badUrls: 0, malformedLiveSlots: 0 };
    var nowMs = now;
    var rows = [], state = "unavailable", timestamp = null, source = "unavailable";
    var live = opts.live, snap = opts.snapshot;

    if (validLive(live)) {
      rows = rowsFromLive(live, stats);
      timestamp = typeof live.last_sync === "string" && !Number.isNaN(parseTime(live.last_sync)) ? live.last_sync : null;
      var isRemote = typeof live.source === "string" && live.source.indexOf("github:") === 0;
      state = isRemote && timestamp && (now - parseTime(timestamp)) <= STALE_MS && (parseTime(timestamp) - now) < 10 * 60 * 1000 ? "live" : "stale";
      source = "https://bounty.crust.trade/api/contributors";
    } else if (snap && typeof snap === "object" && Array.isArray(snap.contributors)) {
      rows = rowsFromDirectory(snap, stats);
      timestamp = typeof snap.snapshot === "string" && !Number.isNaN(parseTime(snap.snapshot)) ? snap.snapshot : null;
      state = "snapshot";
      source = "/contributors.json";
    }

    var evidence = indexEvidence(opts.evidence, stats);
    var evMeta = null;
    if (evidence) {
      var src = opts.evidence.sources && opts.evidence.sources.github;
      evMeta = {
        ledger_updated_at: typeof opts.evidence.ledger_updated_at === "string" ? opts.evidence.ledger_updated_at : null,
        github_status: src && typeof src.status === "string" ? src.status : "unknown",
        github_fetched_at: src && typeof src.fetched_at === "string" ? src.fetched_at : null,
        ledger_commit: typeof opts.evidence.ledger_commit === "string" && /^[0-9a-f]{40}$/.test(opts.evidence.ledger_commit) ? opts.evidence.ledger_commit : null,
      };
    }

    var anchor = timestamp ? parseTime(timestamp) : now;
    var contributors = rows.map(function (r) {
      var key = r.github.toLowerCase();
      var ev = evidence ? evidence.get(key) : null;
      var c = Object.assign({}, r);
      if (!c.github_id && ev && ev.github_id) c.github_id = ev.github_id;
      c.evidence = ev ? ev.slots : null;
      c.community = ev ? ev.community : [];
      c.avatar = avatarUrl(c);
      c.done = c.accepted + c.paid; /* accepted awards, whether or not paid yet */
      if (ev) {
        var merged = new Set(), submitted = new Set(), tracks = new Set();
        var week = 0, firstAccepted = null, mergedCode = 0, documentary = 0;
        ev.slots.forEach(function (s) {
          tracks.add(s.track);
          var isAcc = s.status === "accepted" || s.status === "paid";
          if (s.pr) {
            if (s.pr.github === "merged") merged.add(s.pr.url); else submitted.add(s.pr.url);
          }
          if (isAcc) {
            if (s.evidence === "implementation_pr" && s.pr && s.pr.github === "merged") mergedCode++; else documentary++;
            var t = s.accepted_at ? parseTime(s.accepted_at) : NaN;
            if (!Number.isNaN(t)) {
              if (t >= anchor - WEEK_MS && t <= anchor + 60 * 60 * 1000) week++;
              if (firstAccepted === null || t < firstAccepted) firstAccepted = t;
            }
          }
        });
        submitted.forEach(function (u) { if (merged.has(u)) submitted.delete(u); });
        c.merged_prs = merged.size;
        c.unmerged_prs = submitted.size;
        c.tracks = Array.from(tracks).sort();
        c.week_accepted = week;
        c.merged_code_slots = mergedCode;
        c.documentary_slots = documentary;
        c.first_accepted_at = firstAccepted === null ? null : new Date(firstAccepted).toISOString();
        c.first_accepted_ms = firstAccepted;
        c.first_time = firstAccepted !== null && firstAccepted >= anchor - WEEK_MS;
        var evAcc = ev.slots.filter(function (s) { return s.status === "accepted" || s.status === "paid"; }).length;
        c.evidence_mismatch = evAcc !== c.done;
      } else {
        c.merged_prs = null; c.unmerged_prs = null; c.tracks = []; c.week_accepted = null;
        c.merged_code_slots = null; c.documentary_slots = null; c.first_accepted_at = null; c.first_time = false;
        c.evidence_mismatch = false;
      }
      return c;
    });

    /* ---- status reconciliation: live data wins over snapshot/enrichment ---- */
    var countsAreLive = state === "live" || state === "stale";
    var liveSlots = countsAreLive ? indexLiveSlots(opts.liveSlots, stats) : null;
    var snapIdx = snapshotSlotIndex(opts.snapshot);
    var recon = { mode: "snapshot", corrected: 0, stale: 0, ledger_match: "unknown", snapshot_vs_evidence: 0,
                  live_ledger_updated_at: liveSlots ? liveSlots.ledger_updated_at : null };
    if (evidence && liveSlots && liveSlots.ledger_updated_at && evMeta && evMeta.ledger_updated_at) {
      recon.ledger_match = liveSlots.ledger_updated_at === evMeta.ledger_updated_at ? "match" : "mismatch";
    } else if (evidence && snapIdx && snapIdx.snapshot && evMeta && evMeta.ledger_updated_at) {
      recon.ledger_match = snapIdx.snapshot === evMeta.ledger_updated_at ? "match" : "mismatch";
    }
    if (evidence && snapIdx) {
      evidence.forEach(function (ev) {
        ev.slots.forEach(function (sl) {
          var ss = snapIdx.slots.get(sl.slot_id);
          if (ss && ss.status !== sl.status) recon.snapshot_vs_evidence++;
        });
      });
    }
    contributors.forEach(function (c) {
      if (!c.evidence) return;
      var key = c.github.toLowerCase();
      c.evidenceDone = c.evidence.filter(function (s) { return s.status === "accepted" || s.status === "paid"; }).length;
      c.evidenceMismatchAny = c.evidenceDone !== c.done ||
        c.evidence.filter(function (s) { return s.status === "paid"; }).length !== c.paid ||
        c.evidence.filter(function (s) { return s.status === "accepted"; }).length !== c.accepted;
      c.evidence.forEach(function (s) { reconcileSlot(s, key, c, liveSlots, countsAreLive, recon); });
      if (!countsAreLive && snapIdx) {
        /* Offline: the fallback snapshot is the displayed source, so it wins over a disagreeing spotlight.json. */
        c.evidence.forEach(function (s) {
          var ss = snapIdx.slots.get(s.slot_id);
          if (ss && ss.status !== s.status) {
            s.snapshot_status = s.status;
            s.status = ss.status;
            s.status_state = "corrected";
            recon.corrected++;
          }
        });
      }
      /* recompute evidence-derived figures from reconciled statuses */
      var merged = new Set(), submitted = new Set(), week = 0, mergedCode = 0, documentary = 0;
      c.evidence.forEach(function (s) {
        var isAcc = s.status_state !== "stale" && (s.status === "accepted" || s.status === "paid");
        if (s.pr) { if (s.pr.github === "merged") merged.add(s.pr.url); else submitted.add(s.pr.url); }
        if (isAcc) {
          if (s.evidence === "implementation_pr" && s.pr && s.pr.github === "merged") mergedCode++; else documentary++;
          var t = s.accepted_at ? parseTime(s.accepted_at) : NaN;
          if (!Number.isNaN(t) && t >= anchor - WEEK_MS && t <= anchor + 60 * 60 * 1000) week++;
        }
      });
      submitted.forEach(function (u) { if (merged.has(u)) submitted.delete(u); });
      c.merged_prs = merged.size; c.unmerged_prs = submitted.size; c.week_accepted = week;
      c.merged_code_slots = mergedCode; c.documentary_slots = documentary;
      c.evidence_mismatch = c.evidence.filter(function (s) { return s.status === "accepted" || s.status === "paid"; }).length !== c.done;
      delete c.evidenceDone; delete c.evidenceMismatchAny;
    });
    if (liveSlots) recon.mode = "live-slots";
    else if (countsAreLive) recon.mode = "live-counts";

    var totals = { contributors: contributors.length, slots: 0, paid: 0, accepted: 0, active: 0, conditional: 0 };
    contributors.forEach(function (c) {
      totals.slots += c.slots; totals.paid += c.paid; totals.accepted += c.accepted; totals.active += c.active; totals.conditional += c.conditional;
    });

    /* "First accepted this week" is only meaningful once the record is older than a week. */
    var earliest = null;
    contributors.forEach(function (c) {
      if (typeof c.first_accepted_ms === "number" && (earliest === null || c.first_accepted_ms < earliest)) earliest = c.first_accepted_ms;
    });
    var historyLongerThanWeek = earliest !== null && earliest < anchor - WEEK_MS;
    contributors.forEach(function (c) { c.first_time = !!c.first_time && historyLongerThanWeek; delete c.first_accepted_ms; });

    var tracks = [];
    if (evidence) {
      var ts = new Set();
      contributors.forEach(function (c) { c.tracks.forEach(function (t) { ts.add(t); }); });
      tracks = Array.from(ts).sort();
    }

    return {
      state: state, timestamp: timestamp, source: source, totals: totals, stats: stats,
      evidence: evMeta, evidenceAvailable: !!evidence, tracks: tracks, anchor: anchor, recon: recon, now: nowMs,
      contributors: contributors,
    };
  }

  /* View: apply timeframe + track, then rank. Returns ranked rows (filtered by search separately). */
  function rankView(model, view) {
    view = view || {};
    var week = view.timeframe === "week";
    var track = view.track && view.track !== "all" ? view.track : null;
    var useEvidence = model.evidenceAvailable && (week || track);
    var rows = [];
    model.contributors.forEach(function (c) {
      var r = Object.assign({}, c);
      if (useEvidence) {
        if (!c.evidence) return;
        var acc = 0, paid = 0, active = 0, merged = new Set();
        c.evidence.forEach(function (s) {
          if (track && s.track !== track) return;
          if (week) {
            var t = s.accepted_at ? parseTime(s.accepted_at) : NaN;
            if (Number.isNaN(t) || t < model.anchor - WEEK_MS) return;
          }
          if (s.status_state === "stale") { /* stale snapshot status: not counted as accepted or paid */ }
          else if (s.status === "accepted") acc++;
          else if (s.status === "paid") paid++;
          else if (s.status === "active" || s.status === "conditional") { if (!week) active++; }
          if (s.status_state !== "stale" && (s.status === "accepted" || s.status === "paid") && s.pr && s.pr.github === "merged") merged.add(s.pr.url);
        });
        r.accepted = acc; r.paid = paid; r.active = active; r.done = acc + paid; r.merged_prs = merged.size;
        if (!r.done && !r.active) return;
      } else if (week) {
        return; /* week needs dated evidence */
      }
      rows.push(r);
    });
    var mode = view.sort === "merged" && model.evidenceAvailable ? "merged" : "accepted";
    rows.sort(function (a, b) {
      if (mode === "merged") return ((b.merged_prs || 0) - (a.merged_prs || 0)) || (b.done - a.done) || (b.active - a.active) || cmpHandle(a, b);
      return (b.done - a.done) || (b.active - a.active) || cmpHandle(a, b);
    });
    assignRanks(rows, function (c) { return mode === "merged" ? (c.merged_prs || 0) : c.done; });
    rows.forEach(function (c, i) { c.position = i + 1; });
    return { rows: rows, mode: mode, filtered: !!(week || track), evidenceUsed: !!useEvidence };
  }

  function rising(model) {
    if (!model.evidenceAvailable) return null;
    return model.contributors.filter(function (c) { return c.week_accepted > 0; })
      .sort(function (a, b) { return (b.week_accepted - a.week_accepted) || cmpHandle(a, b); });
  }

  function recentShips(model, limit) {
    if (!model.evidenceAvailable) return null;
    var out = [];
    model.contributors.forEach(function (c) {
      (c.evidence || []).forEach(function (s) {
        if (s.status_state !== "stale" && (s.status === "accepted" || s.status === "paid") && s.accepted_at) out.push({ github: c.github, slot: s });
      });
    });
    out.sort(function (a, b) { return parseTime(b.slot.accepted_at) - parseTime(a.slot.accepted_at) || a.slot.slot_id.localeCompare(b.slot.slot_id); });
    return out.slice(0, limit || 8);
  }

  root.CrustHallOfFame = {
    normalizeHallOfFame: normalizeHallOfFame,
    buildModel: buildModel,
    rankView: rankView,
    rising: rising,
    recentShips: recentShips,
    avatarUrl: avatarUrl,
    safeHandle: safeHandle,
    safeEvidenceUrl: safeEvidenceUrl,
    ageText: ageText,
    REFRESH_MS: REFRESH_MS,
  };

  if (typeof document === "undefined") return;

  /* ---------- DOM ---------- */

  var section = document.getElementById("hall-of-fame");
  if (!section) return;
  var MODE = section.getAttribute("data-spotlight-mode") === "directory" ? "directory" : "home";

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }
  function link(href, text, cls) {
    var a = el("a", cls, text);
    a.href = href;
    if (/^https:/.test(href)) { a.target = "_blank"; a.rel = "noopener noreferrer"; }
    return a;
  }

  var ui = {
    badge: $("hof-fresh"), badgeText: $("hof-fresh-text"), podium: $("hof-podium"), list: $("hof-list"),
    search: $("hof-search"), toggle: $("hof-toggle"), status: $("hof-status"), track: $("hof-track"),
    sort: $("hof-sort"), timeframe: $("hof-timeframe"), provenance: $("hof-provenance"),
    weekly: $("hof-weekly"), rising: $("hof-rising"), ships: $("hof-ships"), detail: $("hof-detail"),
    totals: $("hof-totals"), pager: $("hof-pager"), method: $("hof-method"),
  };

  var model = null;
  var view = { timeframe: "all", track: "all", sort: "accepted", q: "", page: 1, showAll: false };
  var lastSignature = null;
  var selected = null;
  var lastFocus = null;

  function makeAvatar(entry, big) {
    var box = el("span", "hof-avatar" + (big ? " hof-avatar-lg" : ""));
    box.setAttribute("aria-hidden", "true");
    if (entry.avatar && /^https:\/\/avatars\.githubusercontent\.com\//.test(entry.avatar)) {
      var img = document.createElement("img");
      img.src = entry.avatar;
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.width = 44; img.height = 44;
      img.referrerPolicy = "no-referrer";
      img.addEventListener("error", function () { box.textContent = initials(entry.github); });
      box.appendChild(img);
    } else box.textContent = initials(entry.github);
    return box;
  }

  function detailHref(handle) {
    return "/contributors.html?contributor=" + encodeURIComponent(handle) + "#hof-detail";
  }

  function handleButton(c) {
    if (MODE === "directory") {
      var b = el("button", "hof-handle hof-handle-btn", "@" + c.github);
      b.type = "button";
      b.setAttribute("aria-label", "Show details for @" + c.github);
      b.addEventListener("click", function () { openDetail(c.github, b); });
      return b;
    }
    var a = link(detailHref(c.github), "@" + c.github, "hof-handle");
    a.setAttribute("aria-label", "Show details for @" + c.github + " in the full directory");
    return a;
  }

  function statLine(c) {
    var s = el("div", "hof-stats");
    function item(n, label, verified) {
      var sp = el("span");
      sp.appendChild(el("strong", verified ? "hof-verified" : null, n));
      sp.appendChild(document.createTextNode(" " + label));
      s.appendChild(sp);
    }
    item(c.accepted, "accepted", c.accepted > 0);
    item(c.paid, "paid", c.paid > 0);
    if (c.active) item(c.active, "active", false);
    if (c.conditional) item(c.conditional, "requested", false);
    if (c.merged_prs !== null && c.merged_prs !== undefined) item(c.merged_prs, "merged PRs", c.merged_prs > 0);
    return s;
  }

  function badges(c) {
    var wrap = el("div", "hof-badges");
    (c.tracks || []).slice(0, 4).forEach(function (t) { wrap.appendChild(el("span", "hof-badge", t)); });
    if (c.first_time && c.done > 0) wrap.appendChild(el("span", "hof-badge hof-badge-new", "New: first accepted this week"));
    if (c.community && c.community.length) wrap.appendChild(el("span", "hof-badge", "Community challenge · no prize"));
    return wrap;
  }

  function rankLabel(c) {
    return (c.tied ? "=#" : "#") + c.rank;
  }

  function render() {
    if (!model) return;
    var q = view.q.trim().toLowerCase();
    var ranked = rankView(model, view);
    var rows = ranked.rows;
    var filtered = q ? rows.filter(function (c) { return c.github.toLowerCase().indexOf(q) >= 0; }) : rows;
    var searching = !!q;

    ui.podium.textContent = "";
    var podiumRows = searching ? [] : filtered.filter(function (c) { return c.rank <= 3 && (ranked.mode === "merged" ? c.merged_prs > 0 : c.done > 0); });
    podiumRows.forEach(function (c) {
      var card = el("article", "hof-podium-card");
      card.setAttribute("role", "listitem");
      card.dataset.rank = String(c.rank);
      var top = el("div", "hof-podium-top");
      top.appendChild(makeAvatar(c));
      var meta = el("div");
      var rk = el("span", "hof-rank", rankLabel(c));
      if (c.tied) rk.title = "Tied on " + (ranked.mode === "merged" ? "merged PRs" : "accepted awards");
      meta.appendChild(rk);
      meta.appendChild(document.createTextNode(" "));
      meta.appendChild(handleButton(c));
      top.appendChild(meta);
      card.appendChild(top);
      var bar = el("div", "hof-bar");
      var fill = el("i");
      var topScore = Math.max(1, ranked.mode === "merged" ? (podiumRows[0].merged_prs || 0) : podiumRows[0].done);
      var val = ranked.mode === "merged" ? (c.merged_prs || 0) : c.done;
      fill.style.width = Math.max(6, Math.round((val / topScore) * 100)) + "%";
      bar.appendChild(fill);
      bar.setAttribute("aria-hidden", "true");
      card.appendChild(bar);
      card.appendChild(statLine(c));
      var bd = badges(c);
      if (bd.childNodes.length) card.appendChild(bd);
      ui.podium.appendChild(card);
    });
    ui.podium.hidden = podiumRows.length === 0;

    ui.list.textContent = "";
    var rest = searching ? filtered : filtered.filter(function (c) { return podiumRows.indexOf(c) < 0; });
    var pageRows, pages = 1;
    if (MODE === "directory") {
      pages = Math.max(1, Math.ceil(rest.length / PAGE_SIZE));
      if (view.page > pages) view.page = pages;
      pageRows = rest.slice((view.page - 1) * PAGE_SIZE, view.page * PAGE_SIZE);
    } else {
      pageRows = (view.showAll || searching) ? rest : rest.slice(0, HOME_ROWS);
    }
    var base = MODE === "directory" ? (view.page - 1) * PAGE_SIZE : 0;
    pageRows.forEach(function (c, i) {
      var li = el("li", "hof-row");
      if (MODE === "directory") li.value = base + i + 1 + (searching ? 0 : podiumRows.length);
      var rk = el("span", "hof-rank", rankLabel(c));
      if (c.tied) rk.title = "Tied";
      li.appendChild(rk);
      li.appendChild(makeAvatar(c));
      var main = el("div", "hof-row-main");
      main.appendChild(handleButton(c));
      var bd = badges(c);
      if (bd.childNodes.length) main.appendChild(bd);
      li.appendChild(main);
      var cnt = el("span", "hof-row-counts");
      cnt.appendChild(el("strong", c.accepted > 0 ? "hof-verified" : null, c.accepted + " accepted"));
      cnt.appendChild(document.createTextNode(" · " + c.paid + " paid"));
      if (c.active) cnt.appendChild(document.createTextNode(" · " + c.active + " active"));
      if (c.merged_prs !== null && c.merged_prs !== undefined) cnt.appendChild(document.createTextNode(" · " + c.merged_prs + " merged PRs"));
      li.appendChild(cnt);
      ui.list.appendChild(li);
    });
    if (MODE === "directory" && rest.length) ui.list.setAttribute("start", String(base + 1 + (searching ? 0 : podiumRows.length)));

    if (ui.toggle) {
      ui.toggle.hidden = MODE !== "home" || searching || rest.length <= HOME_ROWS;
      ui.toggle.textContent = view.showAll ? "Show top 12" : "Show all " + rows.length + " contributors";
      ui.toggle.setAttribute("aria-expanded", view.showAll ? "true" : "false");
    }
    if (ui.pager) {
      ui.pager.textContent = "";
      ui.pager.hidden = MODE !== "directory" || pages <= 1;
      if (!ui.pager.hidden) {
        var prev = el("button", "btn small", "Previous"); prev.type = "button"; prev.disabled = view.page <= 1;
        var next = el("button", "btn small", "Next"); next.type = "button"; next.disabled = view.page >= pages;
        prev.addEventListener("click", function () { view.page--; render(); ui.list.focus({ preventScroll: true }); });
        next.addEventListener("click", function () { view.page++; render(); ui.list.focus({ preventScroll: true }); });
        ui.pager.appendChild(prev);
        ui.pager.appendChild(el("span", "hof-page-label", "Page " + view.page + " of " + pages));
        ui.pager.appendChild(next);
      }
    }
    if (ui.status) {
      var msg;
      if (model.state === "unavailable") msg = "Contributor data is unavailable right now: the live API and the dated snapshot both failed to load.";
      else if (!filtered.length) msg = searching ? "No contributor accounts match that search." : (view.timeframe === "week" ? "No accepted awards in the 7 days before the data timestamp for this filter." : "No contributor accounts match this filter.");
      else {
        msg = "Showing " + (pageRows.length + podiumRows.length) + " of " + filtered.length + " public GitHub contributor accounts" +
          (view.timeframe === "week" ? " with accepted awards in the last 7 days" : "") + (view.track !== "all" ? " in " + view.track : "") +
          ". Ranked by " + (ranked.mode === "merged" ? "distinct merged implementation PRs" : "distinct accepted awards") + "; ties share a rank.";
      }
      ui.status.textContent = msg;
    }
  }

  function renderTotals() {
    if (!ui.totals || !model) return;
    ui.totals.textContent = "";
    if (model.state === "unavailable") return;
    var t = model.totals;
    [["Public GitHub accounts", t.contributors], ["Accepted, not paid", t.accepted], ["Paid", t.paid], ["Active", t.active], ["Requested", t.conditional]].forEach(function (p) {
      var d = el("div", "hof-total");
      d.appendChild(el("strong", p[0] === "Accepted, not paid" && p[1] > 0 ? "hof-verified" : null, p[1]));
      d.appendChild(el("span", null, p[0]));
      ui.totals.appendChild(d);
    });
  }

  function renderProvenance(extra) {
    if (!ui.provenance || !model) return;
    var parts = [];
    if (model.state === "live") parts.push("Source: live " + model.source + " · checked " + fmtUtc(model.timestamp));
    else if (model.state === "stale") parts.push("Source: " + model.source + " (cached or stale, last sync " + fmtUtc(model.timestamp) + ")");
    else if (model.state === "snapshot") parts.push("Source: dated repository snapshot " + model.source + " from " + fmtUtc(model.timestamp) + " (live API unavailable" + (extra ? ": " + extra : "") + ")");
    else parts.push("Source: unavailable" + (extra ? " (" + extra + ")" : ""));
    if (model.evidenceAvailable) {
      var e = model.evidence;
      parts.push("Evidence: /spotlight.json from ledger " + fmtUtc(e.ledger_updated_at) + " (" + ageText(e.ledger_updated_at, model.now) + ")" +
        (e.ledger_commit ? ", ledger commit " + e.ledger_commit.slice(0, 8) : ", ledger commit not recorded") +
        "; GitHub PR states " + e.github_status + ", fetched " + fmtUtc(e.github_fetched_at));
    } else parts.push("Evidence: per-slot receipts unavailable; track and week filters are off");
    if (model.state === "snapshot") parts.push("Fallback snapshot age: " + ageText(model.timestamp, model.now));
    var rc = model.recon;
    if (rc && model.evidenceAvailable) {
      if (rc.mode === "live-slots") {
        parts.push("Slot statuses checked against the live ledger" + (rc.live_ledger_updated_at ? " (ledger " + fmtUtc(rc.live_ledger_updated_at) + ")" : "") +
          (rc.corrected ? "; " + rc.corrected + " slot status(es) overridden or unverified because the snapshot disagreed" : "; all agree"));
      } else if (rc.mode === "live-counts") {
        parts.push("Live per-slot ledger unavailable; slot statuses come from the snapshot" +
          (rc.stale ? " and " + rc.stale + " are marked stale where the live counts do not support them" : " and agree with the live counts"));
      } else parts.push("Slot statuses are from the dated snapshot (live API unavailable)");
      if (rc.ledger_match === "mismatch") parts.push("Snapshot ledger updated_at does not match the current ledger: snapshot is stale");
      else if (rc.ledger_match === "match") parts.push("Snapshot ledger updated_at matches the current ledger");
      if (rc.snapshot_vs_evidence) parts.push(rc.snapshot_vs_evidence + " slot(s) differ between /spotlight.json and /contributors.json");
    }
    parts.push("Auto-refresh every " + Math.round(REFRESH_MS / 60000) + " min");
    var s = model.stats;
    if (s.malformed || s.duplicates || s.duplicateSlots || s.badUrls || s.malformedEvidence) {
      parts.push("Skipped " + s.malformed + " malformed rows, " + (s.duplicates + s.duplicateSlots) + " duplicates, " + s.badUrls + " non-allowlisted links");
    }
    ui.provenance.textContent = parts.join(" · ");
  }

  function slotItem(s) {
    var li = el("li", "hof-receipt");
    li.appendChild(el("strong", null, s.title || s.slot_id));
    var meta = el("p", "hof-receipt-meta");
    var label = s.status === "conditional" ? "requested" : (s.status === "unverified" ? "not in live ledger" : s.status);
    var st = el("span", "hof-chip hof-chip-" + (s.status_state === "stale" ? "stale" : s.status), s.status_state === "stale" && s.status !== "unverified" ? label + " (stale)" : label);
    meta.appendChild(st);
    if (s.status_state === "corrected") meta.appendChild(el("span", "hof-chip hof-chip-corrected", (model && model.state === "snapshot" ? "fallback snapshot status" : "live status") + "; spotlight.json said " + s.snapshot_status));
    else if (s.status_state === "stale") meta.appendChild(el("span", "hof-chip hof-chip-stale", "stale snapshot: live data does not confirm this"));
    meta.appendChild(document.createTextNode(" · " + s.track + " · " + s.slot_id));
    if (s.accepted_at) meta.appendChild(document.createTextNode(" · accepted " + fmtDay(s.accepted_at)));
    li.appendChild(meta);
    var ev = el("p", "hof-receipt-links");
    if (s.pr) {
      var label = s.pr.github === "merged" ? "Implementation PR · merged" : (s.pr.github === "unknown" ? "Implementation PR · merge state unknown" : "Implementation PR · " + s.pr.github + ", not merged");
      var a = link(s.pr.url, label + " ↗", s.pr.github === "merged" ? "hof-verified-link" : null);
      ev.appendChild(a);
    } else ev.appendChild(el("span", "hof-doc", "Documentary evidence (no linked implementation PR)"));
    if (s.issue) { ev.appendChild(document.createTextNode(" · ")); ev.appendChild(link(s.issue, "Bounty issue ↗")); }
    s.references.forEach(function (r) {
      if (s.pr && r === s.pr.url) return;
      ev.appendChild(document.createTextNode(" · "));
      ev.appendChild(link(r, (r.indexOf("#issuecomment-") > 0 ? "Receipt ↗" : "Public record ↗")));
    });
    li.appendChild(ev);
    return li;
  }

  function renderDetail(handle) {
    if (!ui.detail || !model) return;
    var key = String(handle || "").toLowerCase();
    var c = model.contributors.filter(function (x) { return x.github.toLowerCase() === key; })[0];
    ui.detail.textContent = "";
    if (!c) {
      ui.detail.hidden = false;
      ui.detail.appendChild(el("p", null, "No public contributor record for that handle in the current data."));
      var close0 = el("button", "btn small", "Close"); close0.type = "button";
      close0.addEventListener("click", closeDetail);
      ui.detail.appendChild(close0);
      return;
    }
    ui.detail.hidden = false;
    var head = el("div", "hof-detail-head");
    head.appendChild(makeAvatar(c, true));
    var h = el("div");
    var title = el("h3", null, "@" + c.github);
    title.id = "hof-detail-title";
    h.appendChild(title);
    var ranked = rankView(model, { timeframe: "all", track: "all" }).rows.filter(function (x) { return x.github === c.github; })[0];
    h.appendChild(el("p", "fine", ranked ? "All-time rank " + rankLabel(ranked) + (ranked.tied ? " (tied)" : "") + " by distinct accepted awards" : ""));
    var gh = profileUrl(c.github);
    if (gh) h.appendChild(link(gh, "GitHub profile ↗", "fine"));
    head.appendChild(h);
    var close = el("button", "btn small hof-detail-close", "Close");
    close.type = "button";
    close.setAttribute("aria-label", "Close contributor details");
    close.addEventListener("click", closeDetail);
    head.appendChild(close);
    ui.detail.appendChild(head);
    ui.detail.appendChild(statLine(c));
    var bd = badges(c);
    if (bd.childNodes.length) ui.detail.appendChild(bd);
    if (c.evidence) {
      ui.detail.appendChild(el("p", "fine", "Accepted slots: " + c.merged_code_slots + " with a merged implementation PR · " + c.documentary_slots + " documentary or unmerged. " +
        c.merged_prs + " distinct merged PRs · " + c.unmerged_prs + " linked PRs not merged." + (c.evidence_mismatch ? " Note: slot evidence differs from the canonical count; the canonical count is shown." : "")));
      var ol = el("ol", "hof-receipts");
      ol.setAttribute("aria-label", "Award slots and public receipts for @" + c.github);
      var order = { paid: 0, accepted: 1, active: 2, conditional: 3, unknown: 4 };
      c.evidence.slice().sort(function (a, b) {
        return (order[a.status] - order[b.status]) || ((parseTime(b.accepted_at) || 0) - (parseTime(a.accepted_at) || 0)) || a.slot_id.localeCompare(b.slot_id);
      }).forEach(function (s) { ol.appendChild(slotItem(s)); });
      ui.detail.appendChild(ol);
    } else ui.detail.appendChild(el("p", "fine", "Per-slot receipts are unavailable right now."));
    if (c.community && c.community.length) {
      ui.detail.appendChild(el("h4", null, "Community challenge entries (no prize, not counted in rank)"));
      var ul = el("ul", "hof-receipts");
      c.community.forEach(function (e) {
        var li = el("li", "hof-receipt");
        li.appendChild(el("strong", null, e.title));
        var p = el("p", "hof-receipt-links");
        p.appendChild(link(e.receipt, "Review ↗"));
        li.appendChild(p);
        ul.appendChild(li);
      });
      ui.detail.appendChild(ul);
    }
    ui.detail.appendChild(el("p", "fine", "Accepted means approved for payout coordination, not paid. GitHub account, not a verified unique person."));
  }

  function openDetail(handle, from) {
    selected = handle;
    lastFocus = from || document.activeElement;
    renderDetail(handle);
    try {
      var u = new URL(location.href);
      u.searchParams.set("contributor", handle);
      history.replaceState(null, "", u.pathname + u.search + "#hof-detail");
    } catch (e) { /* ignore */ }
    ui.detail.focus({ preventScroll: false });
    ui.detail.scrollIntoView({ block: "start", behavior: prefersReduced() ? "auto" : "smooth" });
  }

  function closeDetail() {
    selected = null;
    if (ui.detail) { ui.detail.hidden = true; ui.detail.textContent = ""; }
    try {
      var u = new URL(location.href);
      u.searchParams.delete("contributor");
      history.replaceState(null, "", u.pathname + u.search);
    } catch (e) { /* ignore */ }
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  function prefersReduced() {
    return typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function renderSide() {
    if (!model) return;
    if (ui.weekly) {
      ui.weekly.textContent = "";
      var r = rising(model);
      if (!r) ui.weekly.appendChild(el("p", "fine", "Weekly spotlight unavailable: dated evidence did not load."));
      else if (!r.length) ui.weekly.appendChild(el("p", "fine", "No awards were accepted in the 7 days before the data timestamp."));
      else {
        var top = r[0].week_accepted;
        var leaders = r.filter(function (c) { return c.week_accepted === top; });
        leaders.slice(0, 3).forEach(function (c) {
          var card = el("div", "hof-weekly-card");
          card.appendChild(makeAvatar(c));
          var d = el("div");
          d.appendChild(handleButton(c));
          d.appendChild(el("p", "fine", c.week_accepted + " accepted in the last 7 days" + (leaders.length > 1 ? " (tied)" : "")));
          card.appendChild(d);
          ui.weekly.appendChild(card);
        });
        if (leaders.length > 3) ui.weekly.appendChild(el("p", "fine", "+ " + (leaders.length - 3) + " more tied"));
      }
    }
    if (ui.rising) {
      ui.rising.textContent = "";
      var rs = rising(model);
      if (!rs || !rs.length) ui.rising.appendChild(el("li", "fine", rs ? "No contributor has an award accepted in the last 7 days." : "Unavailable."));
      else rs.slice(0, 6).forEach(function (c) {
        var li = el("li", "hof-mini");
        li.appendChild(handleButton(c));
        li.appendChild(el("span", "hof-row-counts", "+" + c.week_accepted + " accepted this week" + (c.first_time ? " · first accepted" : "")));
        ui.rising.appendChild(li);
      });
    }
    if (ui.ships) {
      ui.ships.textContent = "";
      var ships = recentShips(model, 8);
      if (!ships || !ships.length) ui.ships.appendChild(el("li", "fine", ships ? "No dated acceptances recorded." : "Unavailable."));
      else ships.forEach(function (x) {
        var li = el("li", "hof-ship");
        li.appendChild(el("time", "hof-ship-time", fmtDay(x.slot.accepted_at)));
        var d = el("div");
        var c = model.contributors.filter(function (y) { return y.github === x.github; })[0];
        d.appendChild(handleButton(c));
        d.appendChild(el("span", null, " · " + x.slot.title));
        var p = el("p", "hof-receipt-links");
        var st = el("span", "hof-chip hof-chip-" + x.slot.status, x.slot.status);
        p.appendChild(st);
        if (x.slot.pr) {
          p.appendChild(document.createTextNode(" · "));
          p.appendChild(link(x.slot.pr.url, (x.slot.pr.github === "merged" ? "PR merged ↗" : "PR " + x.slot.pr.github + " ↗"), x.slot.pr.github === "merged" ? "hof-verified-link" : null));
        } else if (x.slot.issue) {
          p.appendChild(document.createTextNode(" · "));
          p.appendChild(link(x.slot.issue, "Documentary receipt ↗"));
        }
        d.appendChild(p);
        li.appendChild(d);
        ui.ships.appendChild(li);
      });
    }
  }

  function fillTracks() {
    if (!ui.track || !model) return;
    var current = view.track;
    ui.track.textContent = "";
    var all = el("option", null, "All tracks"); all.value = "all";
    ui.track.appendChild(all);
    model.tracks.forEach(function (t) { var o = el("option", null, t); o.value = t; ui.track.appendChild(o); });
    ui.track.value = model.tracks.indexOf(current) >= 0 ? current : "all";
    view.track = ui.track.value;
    ui.track.disabled = !model.evidenceAvailable;
    if (ui.timeframe) {
      var wk = ui.timeframe.querySelector('option[value="week"]');
      if (wk) wk.disabled = !model.evidenceAvailable;
    }
    if (ui.sort) {
      var m = ui.sort.querySelector('option[value="merged"]');
      if (m) m.disabled = !model.evidenceAvailable;
    }
  }

  function applyModel(m, extra) {
    model = m;
    if (ui.badge && ui.badgeText) {
      ui.badge.dataset.state = m.state === "live" ? "fresh" : (m.state === "unavailable" ? "offline" : "stale");
      if (m.state === "live") ui.badgeText.textContent = "LIVE · " + fmtUtc(m.timestamp);
      else if (m.state === "stale") ui.badgeText.textContent = "CACHED · " + fmtUtc(m.timestamp);
      else if (m.state === "snapshot") ui.badgeText.textContent = "DATED SNAPSHOT · " + fmtUtc(m.timestamp);
      else ui.badgeText.textContent = "UNAVAILABLE";
    }
    var sig = JSON.stringify(m.contributors.map(function (c) { return [c.github, c.accepted, c.paid, c.active]; }));
    var changed = lastSignature !== null && sig !== lastSignature;
    lastSignature = sig;
    fillTracks();
    renderTotals();
    renderProvenance(extra);
    render();
    renderSide();
    if (selected) renderDetail(selected);
    if (changed && !prefersReduced()) {
      section.classList.remove("hof-updated");
      void section.offsetWidth;
      section.classList.add("hof-updated");
    }
  }

  function fetchJson(url, ms) {
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, ms) : null;
    var opts = { cache: "no-cache", credentials: "omit", redirect: "error" };
    if (ctrl) opts.signal = ctrl.signal;
    return fetch(url, opts).then(function (r) {
      if (timer) clearTimeout(timer);
      if (!r.ok) { var err = new Error("HTTP " + r.status); err.status = r.status; throw err; }
      return r.json();
    }, function (e) { if (timer) clearTimeout(timer); throw e; });
  }

  function describe(e) {
    if (e && e.status === 429) return "HTTP 429 rate limited";
    if (e && e.status) return "HTTP " + e.status;
    if (e && e.name === "AbortError") return "timeout";
    return "unreachable or invalid JSON";
  }

  function load() {
    var evP = fetchJson(EVIDENCE_URL, 6000).catch(function () { return null; });
    var slotsP = fetchJson(LIVE_SLOTS_URL, 8000).catch(function () { return null; });
    var snapCmpP = fetchJson(FALLBACK_URL, 5000).catch(function () { return null; });
    var liveErr = null;
    return fetchJson(LIVE_URL, 6000).then(function (live) {
      if (!validLive(live)) throw new Error("bad shape");
      return live;
    }, function (e) { liveErr = describe(e); return null; }).then(function (live) {
      var snapP = live ? snapCmpP : snapCmpP.then(function (s) { if (!s) liveErr = (liveErr || "") + "; snapshot unavailable"; return s; });
      return Promise.all([snapP, evP, slotsP]).then(function (r) {
        applyModel(buildModel({ live: live, snapshot: r[0], evidence: r[1], liveSlots: live ? r[2] : null }), live ? null : liveErr);
      });
    });
  }

  if (ui.search) ui.search.addEventListener("input", function () { view.q = ui.search.value || ""; view.page = 1; render(); });
  if (ui.toggle) ui.toggle.addEventListener("click", function () { view.showAll = !view.showAll; render(); });
  if (ui.track) ui.track.addEventListener("change", function () { view.track = ui.track.value; view.page = 1; render(); });
  if (ui.sort) ui.sort.addEventListener("change", function () { view.sort = ui.sort.value; view.page = 1; render(); });
  if (ui.timeframe) ui.timeframe.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button[data-timeframe]");
    if (!b || b.disabled) return;
    view.timeframe = b.getAttribute("data-timeframe") === "week" ? "week" : "all";
    view.page = 1;
    Array.prototype.forEach.call(ui.timeframe.querySelectorAll("button[data-timeframe]"), function (x) {
      x.setAttribute("aria-pressed", x === b ? "true" : "false");
    });
    render();
  });
  if (ui.detail) {
    ui.detail.addEventListener("keydown", function (e) { if (e.key === "Escape") closeDetail(); });
  }

  try {
    var initial = new URL(location.href).searchParams.get("contributor");
    if (MODE === "directory" && safeHandle(initial)) selected = initial;
  } catch (e) { /* ignore */ }

  load();
  setInterval(function () { if (!document.hidden) load(); }, REFRESH_MS);
})(typeof globalThis !== "undefined" ? globalThis : window);
