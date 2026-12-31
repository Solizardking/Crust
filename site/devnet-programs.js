"use strict";
// Empty until publishers opt in and public evidence is reviewed.
const records = [];
const box=document.getElementById("records");
const search=document.getElementById("search");
function render(){
  const query=search.value.trim().toLowerCase();
  const matches=records.filter(r=>[r.name,r.status,r.evidence].join(" ").toLowerCase().includes(query));
  box.replaceChildren();
  if(!matches.length){const p=document.createElement("p");p.textContent=records.length?"No matching entries.":"No published entries yet. The catalog is ready for opt-in receipts.";box.append(p);return;}
  for(const r of matches){const item=document.createElement("article");const title=document.createElement("h2");title.textContent=r.name;const status=document.createElement("p");status.textContent=r.status;const evidence=document.createElement("code");evidence.textContent=r.evidence;item.append(title,status,evidence);box.append(item);}
}
search.addEventListener("input",render);render();
