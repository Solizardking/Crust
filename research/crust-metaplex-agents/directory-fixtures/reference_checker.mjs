// SPDX-License-Identifier: Apache-2.0
// Independent Node.js reference evaluator for MPL-02 inert agent directory fixtures.
// Revision domain (aligned across all 4 tracks): integer in [1, 1_000_000].
// Zero third-party dependencies (Node built-ins `node:crypto`, `node:fs`, `node:path`, `node:url` only).
// Offline synthetic research only; zero network calls.

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const MIN_REVISION = 1;
const MAX_REVISION = 1000000;
const ALLOWED_STATUSES = new Set(["active", "deprecated", "draft"]);
const ALLOWED_SERVICES = new Set(["metadata-lint", "fixture-diff", "receipt-verify", "schema-audit"]);

function canonicalize(value) {
  if (Array.isArray(value)) {
    return "[" + value.map(canonicalize).join(",") + "]";
  }
  if (value !== null && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonicalize(value[k])).join(",") + "}";
  }
  return JSON.stringify(value);
}

function sha256Hex(text) {
  return crypto.createHash("sha256").update(text, "utf8").digest("hex");
}

function endpointScheme(ep) {
  if (typeof ep !== "string") return "";
  const idx = ep.indexOf("://");
  if (idx <= 0) return "";
  return ep.slice(0, idx).toLowerCase();
}

function isValidRevision(raw) {
  return typeof raw === "number" && Number.isInteger(raw) && raw >= MIN_REVISION && raw <= MAX_REVISION;
}

function validateRecord(rec, existingIds, declaredDigest = null) {
  const agentId = typeof rec.agent_id === "string" ? rec.agent_id.trim() : "";
  const displayName = typeof rec.display_name === "string" ? rec.display_name.trim() : "";
  const status = typeof rec.status === "string" ? rec.status : "";
  const service = typeof rec.service_kind === "string" ? rec.service_kind : "";
  const scheme = endpointScheme(rec.endpoint);
  const actualDigest = sha256Hex(canonicalize(rec));
  const digestOk = declaredDigest === null ? true : declaredDigest === actualDigest;

  if (!agentId) return { verdict: "err_missing_id", record_sha256: actualDigest };
  if (existingIds.has(agentId)) return { verdict: "err_duplicate_id", record_sha256: actualDigest };
  if (!displayName) return { verdict: "err_missing_name", record_sha256: actualDigest };
  if (!isValidRevision(rec.revision)) return { verdict: "err_revision_out_of_range", record_sha256: actualDigest };
  if (!ALLOWED_STATUSES.has(status)) return { verdict: "err_bad_status", record_sha256: actualDigest };
  if (!ALLOWED_SERVICES.has(service)) return { verdict: "err_unknown_service", record_sha256: actualDigest };
  if (scheme !== "inert") return { verdict: "err_non_inert_endpoint", record_sha256: actualDigest };
  if (!digestOk) return { verdict: "err_digest_mismatch", record_sha256: actualDigest };
  return { verdict: "ok", record_sha256: actualDigest };
}

function lookupVerdict(byId, agentId, includeInactive) {
  const rec = byId.get(agentId);
  if (!rec) return "not_found";
  if (!ALLOWED_STATUSES.has(rec.status)) return "err_bad_status";
  if (rec.status === "active") return "found_active";
  if (rec.status === "deprecated") return includeInactive ? "found_deprecated" : "hidden_inactive";
  if (rec.status === "draft") return includeInactive ? "found_draft" : "hidden_inactive";
  return "err_bad_status";
}

function filterIds(canonicalRecords, wantService, activeOnly) {
  return canonicalRecords
    .filter((rec) => {
      if (activeOnly && rec.status !== "active") return false;
      if (wantService === "*") return true;
      return rec.service_kind === wantService;
    })
    .map((rec) => rec.agent_id);
}

function canonicalDirectoryDigest(records) {
  const sorted = [...records].sort((a, b) => (a.agent_id < b.agent_id ? -1 : a.agent_id > b.agent_id ? 1 : 0));
  return {
    sorted_ids: sorted.map((r) => r.agent_id),
    root_sha256: sha256Hex(canonicalize(sorted)),
    sorted,
  };
}

function main() {
  const fixturesPath = process.argv[2] || path.join(path.dirname(fileURLToPath(import.meta.url)), "fixtures.json");
  const data = JSON.parse(fs.readFileSync(fixturesPath, "utf8"));

  const seen = new Set();
  const validResults = [];
  for (const rec of data.valid_directory) {
    const res = validateRecord(rec, seen, null);
    if (res.verdict === "ok") seen.add(rec.agent_id);
    validResults.push({
      agent_id: rec.agent_id,
      verdict: res.verdict,
      record_sha256: res.record_sha256,
      grants_authority: false,
    });
  }

  const canon = canonicalDirectoryDigest(data.valid_directory);
  const shuffledRecords = data.shuffled_order_indices.map((idx) => {
    const src = data.valid_directory[idx];
    const rev = {};
    for (const k of Object.keys(src).reverse()) rev[k] = src[k];
    return rev;
  });
  const shuffledCanon = canonicalDirectoryDigest(shuffledRecords);

  const invalidResults = [];
  for (const item of data.invalid_fixtures) {
    const declared = Object.prototype.hasOwnProperty.call(item, "tamper_declared_digest")
      ? item.tamper_declared_digest
      : null;
    const res = validateRecord(item.record, seen, declared);
    invalidResults.push({
      case_id: item.case_id,
      expected_verdict: item.expected_verdict,
      verdict: res.verdict,
      matched_expected: res.verdict === item.expected_verdict,
      record_sha256: res.record_sha256,
    });
  }

  const byId = new Map(canon.sorted.map((r) => [r.agent_id, r]));
  const lookupResults = data.lookup_queries.map((q) => ({
    query_id: q.query_id,
    agent_id: q.agent_id,
    include_inactive: q.include_inactive,
    verdict: lookupVerdict(byId, q.agent_id, q.include_inactive),
  }));

  const filterResults = data.filter_queries.map((q) => ({
    query_id: q.query_id,
    want_service: q.want_service,
    active_only: q.active_only,
    matched_ids: filterIds(canon.sorted, q.want_service, q.active_only),
  }));

  const report = {
    runtime: "nodejs",
    node_version: process.version,
    ordering_invariant: canon.root_sha256 === shuffledCanon.root_sha256,
    canonical_order: canon.sorted_ids,
    canonical_root_sha256: canon.root_sha256,
    shuffled_root_sha256: shuffledCanon.root_sha256,
    valid_results: validResults,
    invalid_results: invalidResults,
    lookup_results: lookupResults,
    filter_results: filterResults,
  };
  process.stdout.write(canonicalize(report) + "\n");
}

main();
