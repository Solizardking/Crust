// SPDX-License-Identifier: Apache-2.0
// Progressive enhancement only: zero network requests, zero inline handlers.
// All evidence cards, tiers, tables, and <details> work natively without JS.

(() => {
  const filterButtons = Array.from(document.querySelectorAll("[data-filter]"));
  const cards = Array.from(document.querySelectorAll(".evidence-card"));
  const statusEl = document.getElementById("filter-live-status");
  const expandBtn = document.getElementById("expand-all-details");
  const collapseBtn = document.getElementById("collapse-all-details");

  if (!cards.length) return;

  const applyFilter = (tag) => {
    let visible = 0;
    for (const card of cards) {
      const tags = (card.getAttribute("data-tags") || "").split(/\s+/).filter(Boolean);
      const match = tag === "all" || tags.includes(tag);
      card.hidden = !match;
      if (match) visible += 1;
    }
    for (const btn of filterButtons) {
      const active = btn.getAttribute("data-filter") === tag;
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }
    if (statusEl) {
      statusEl.textContent = `Showing ${visible} of ${cards.length} fictional cards (filter: ${tag}).`;
    }
  };

  for (const btn of filterButtons) {
    btn.addEventListener("click", () => {
      applyFilter(btn.getAttribute("data-filter") || "all");
    });
  }

  const toggleAllDetails = (openState) => {
    const boxes = document.querySelectorAll(".evidence-card details");
    for (const d of boxes) {
      d.open = openState;
    }
    if (statusEl) {
      statusEl.textContent = openState
        ? `Expanded raw provenance details on ${boxes.length} cards.`
        : `Collapsed raw provenance details on ${boxes.length} cards.`;
    }
  };

  if (expandBtn) expandBtn.addEventListener("click", () => toggleAllDetails(true));
  if (collapseBtn) collapseBtn.addEventListener("click", () => toggleAllDetails(false));
})();
