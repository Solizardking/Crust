// The Foundry page. It shows recorded files, and hashes them again in this browser. It has no wallet and runs no proof.

/** What a recorded status means here. Anything else is unknown, and only these words are ever shown. */
export const STATES = {
  checked: ['Checked by the author', 'ours'], independent: ['Checked by somebody else', 'ok'], not_run: ['Not run', 'warn'],
  skipped: ['Skipped', 'warn'], unsupported: ['Unsupported', 'warn'], failed: ['Failed', 'bad'], unknown: ['Unknown', ''],
};
export const state = (status) => STATES[Object.hasOwn(STATES, status) ? status : 'unknown'];

/** Checks the programs of the catalog that fit what somebody wrote. */
export const find = (programs, text) => {
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return programs.filter((p) => { const all = [p.id, p.title, p.summary, p.group].join(' ').toLowerCase(); return words.every((w) => all.includes(w)); });
};

/** The kit of a passport ID, also of an earlier passport, or null. An ID that is not a SHA-256 never matches. */
export const lookup = (index, id) => /^[0-9a-f]{64}$/.test(id) ? Object.keys(index.kits).find((k) => index.kits[k].passport_id === id || Object.hasOwn(index.kits[k].earlier ?? {}, id)) ?? null : null;

export const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, '0')).join('');

const VIEWS = {
  pay_once: [['choose', 'Choose'], ['specify', 'Specify'], ['build', 'Build'], ['prove', 'Prove'], ['verify', 'Verify'], ['share', 'Share']],
  crust402: [['story', 'What happened'], ['books', 'The books'], ['missing', 'What is missing'], ['share', 'Passport']],
};
const STEP_NAMES = {source: 'Source', build: 'Build', rules: 'Rules on the bytes', lean: 'Theorems in Lean', model: 'Model and bank', crust_bank: 'Crust bank', agave: 'Agave bank', second_person: 'A second person'};
const PLAIN = {
  no_invoice_twice: 'No invoice is paid twice, in any history of calls', paid_is_the_sum: 'The fund’s total is the sum of its payments', nothing_is_lost: 'Money only moves. None is made or lost',
  only_the_owner_pays: 'Only a call that the owner signed can pay', refusal_changes_nothing: 'A refused call changes nothing', owner_stays: 'The owner never changes',
  a_paid_invoice_is_refused: 'A paid invoice is refused for ever', the_story: 'One small story runs as written',
};

if (typeof document !== 'undefined') {
  const $ = (id) => document.getElementById(id), data = {}, hashes = {};
  const size = (n) => `${n.toLocaleString('en-US')} bytes`;

  /** A new element. Strings become text, so nothing from a file is ever read as HTML. */
  function h(tag, more = {}, ...inside) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(more)) k === 'on' ? e.addEventListener('click', v) : e.setAttribute(k, v);
    e.append(...inside.flat().filter((x) => x !== null && x !== undefined));
    return e;
  }
  const chip = (text, kind = '') => h('span', {class: `chip ${kind}`.trim()}, text);
  const stateChip = (status) => chip(...state(status));
  const facts = (rows) => h('dl', {class: 'facts'}, rows.filter(Boolean).map(([k, ...v]) => h('div', {}, h('dt', {}, k), h('dd', {}, ...v))));
  const code = (text) => h('code', {}, text);
  const list = (items) => h('ul', {}, items.map((x) => h('li', {}, x)));
  /** An address that names the bytes. It works as long as this exact file is here, and never gives another one. */
  const lasting = (kit, file) => `/foundry/sha256/${data.index.kits[kit].files[file].sha256}`;
  const save = (kit, file, text) => h('a', {class: 'btn small', href: lasting(kit, file), download: file}, text);

  async function get(path) {
    const r = await fetch(path);
    if (!r.ok) throw Error(`${path} answered ${r.status}`);
    return r.arrayBuffer();
  }
  const text = (buffer) => new TextDecoder().decode(buffer);

  /** Reads every file of a kit and compares its hash with the index. */
  async function load(kit) {
    data[kit] ??= {};
    hashes[kit] ??= {};
    for (const [file, {sha256}] of Object.entries(data.index.kits[kit].files)) {
      try {
        const raw = await get(`/foundry/evidence/${kit}/${file}`);
        data[kit][file] = raw;
        hashes[kit][file] = globalThis.crypto?.subtle ? (hex(await crypto.subtle.digest('SHA-256', raw)) === sha256 ? 'same' : 'different') : 'unknown';
      } catch { hashes[kit][file] = 'missing'; }
    }
  }
  const json = (kit, file) => JSON.parse(text(data[kit][file]));
  const HASH = {same: ['Hash matches in your browser', 'ok'], different: ['Different bytes: do not use it', 'bad'], unknown: ['Your browser could not hash it', 'warn'], missing: ['The file is missing', 'bad']};
  const hashRows = (kit, files) => facts(files.map((f) => [f, h('div', {class: 'state'}, chip(...HASH[hashes[kit][f]])), h('a', {href: lasting(kit, f)}, code(data.index.kits[kit].files[f].sha256))]));

  const draw = {
    choose() {
      const results = h('div', {class: 'picks', tabindex: '0', role: 'region', 'aria-label': 'Examples'}), count = h('p', {class: 'fine', role: 'status'});
      const box = h('input', {id: 'find', type: 'search', autocomplete: 'off', placeholder: 'invoice, savings, game'});
      const show = () => {
        const found = find(data.index.catalog.programs, box.value);
        count.textContent = `${found.length} of ${data.index.catalog.programs.length} examples`;
        results.replaceChildren(...found.map((p) => h('article', {}, h('h3', {}, p.title), p.id === 'pay_once' ? chip('Full path here', 'ours') : chip('Rules only'), h('p', {}, `${p.summary}. ${p.group}, ${p.reported_byte_rules === null ? 'rule count not recorded' : `${p.reported_byte_rules} rules`}, ${size(p.elf_bytes)}.`), h('p', {class: 'fine'}, h('a', {href: `https://github.com/Solizardking/Crust/blob/${data.index.catalog.revision}/examples/programs/${p.id}.crust`}, `${p.id}.crust`), ` at ${data.index.catalog.revision.slice(0, 9)}, ${data.index.catalog.license}, for ${data.index.catalog.target}`))));
        if (!found.length) results.append(h('article', {}, h('p', {}, 'Nothing fits. Try another word.')));
      };
      box.addEventListener('input', show);
      show();
      return [h('h2', {}, 'Choose an example'), h('p', {}, 'This page walks one of them all the way: a fund that pays each invoice once. For the others, the author recorded rules that hold on their bytes, and nothing more is claimed here.'),
        h('div', {class: 'search'}, h('label', {for: 'find'}, 'Search the examples'), box, count), results, next('specify', 'Use “Pay each invoice once”')];
    },
    specify() {
      const r = json('pay_once', 'receipt.json'), rules = r.steps.rules;
      return [h('h2', {}, 'What should be true?'), h('p', {}, 'In words: whoever owns the fund can pay an invoice. The same invoice can never be paid from this fund a second time. The program’s own rules say it like this:'),
        h('ul', {}, rules.rules.map((x) => h('li', {}, code(x.rule), ` in ${x.instruction}`))),
        h('p', {class: 'notice'}, 'A rule that nobody wrote is not checked. Nothing here says that an invoice is fair, or that somebody earned the money.'),
        h('h3', {}, 'The source'), h('pre', {tabindex: '0', 'aria-label': 'Source of pay_once.crust'}, text(data.pay_once['pay_once.crust'])),
        h('div', {class: 'go'}, save('pay_once', 'pay_once.crust', 'Download the source')), next('build', 'Next: the bytes')];
    },
    build() {
      const r = json('pay_once', 'receipt.json'), b = r.steps.build, m = json('pay_once', 'measured.json');
      return [h('h2', {}, 'From source to bytes'), h('p', {}, 'The Crust compiler made the program twice and got the same bytes. It was recorded before, and this page compiles nothing.'),
        facts([['Status', stateChip(b.status)], ['Program', size(b.elf_bytes)], ['SHA-256', code(b.elf_sha256)], ['Source', size(r.steps.source.bytes), ', ', code(r.steps.source.sha256)], ['License', r.steps.source.license], ['Compiler files', code(b.compiler_sha256[Object.keys(b.compiler_sha256)[0]] ?? '–'), ` and ${Object.keys(b.compiler_sha256).length - 1} more in the receipt`]]),
        h('h3', {}, 'What a call costs'), facts(Object.entries(m.compute_units).map(([k, v]) => [k, `${v.middle.toLocaleString('en-US')} compute units in the middle, ${v.lowest.toLocaleString('en-US')} to ${v.highest.toLocaleString('en-US')}, over ${v.calls} accepted calls`])),
        h('p', {class: 'fine'}, `Time and memory of this one run, on ${m.machine}: rules ${m.seconds.rules} s, Lean ${m.seconds.lean} s, Crust bank ${m.seconds['crust bank']} s, Agave ${m.seconds.agave} s, at most ${m.peak_memory_mib['Lean or Agave']} MiB. Another machine will differ.`),
        h('div', {class: 'go'}, save('pay_once', 'pay_once.so', 'Download the program')), next('prove', 'Next: the proof')];
    },
    prove() {
      const r = json('pay_once', 'receipt.json'), {rules, lean} = r.steps;
      return [h('h2', {}, 'Two proofs, about two things'),
        h('h3', {}, 'The compiled bytes'), facts([['Status', stateChip(rules.status)], ['Result', `${rules.proved} of ${rules.stated} written rules hold for every input`], ['Checker', rules.checker], ['Ways through the program', String(rules.paths)]]),
        h('h3', {}, 'A model of the program'), facts([['Status', stateChip(lean.status)], ['Checker', lean.checker], ...Object.entries(lean.theorems).map(([name, axioms]) => [name, PLAIN[name] ?? name, h('br'), h('span', {class: 'fine'}, axioms.length ? `Uses ${axioms.join(', ')}` : 'Uses no axiom')])]),
        h('p', {class: 'notice'}, 'The model was written by hand from the source. No theorem says that the bytes do what the model does. They were only compared, on the calls of the next step.'),
        h('h3', {}, 'What the byte checker relies on'), list(rules.limits), h('div', {class: 'go'}, save('pay_once', 'proof.json', 'Download the proof receipt')), next('verify', 'Next: run it')];
    },
    verify() {
      const r = json('pay_once', 'receipt.json'), {model, crust_bank: bank, agave, second_person: second} = r.steps;
      return [h('h2', {}, 'The same calls, three times'), h('p', {}, `${bank.calls.toLocaleString('en-US')} made-up calls ran in a Crust bank, in the bank of Agave 4.5.2, and through the Lean model. ${bank.taken} were accepted and ${bank.refused} refused.`),
        facts([[STEP_NAMES.model, stateChip(model.status), ` ${model.different} different`], [STEP_NAMES.agave, stateChip(agave.status), agave.status === 'checked' ? ` ${agave.accounts_compared.toLocaleString('en-US')} accounts compared, ${agave.different} different` : ` ${agave.why}`], ['Compared with Agave', agave.compared ?? '–'], ['Hash of all results', code(bank.facts_sha256)], [STEP_NAMES.second_person, stateChip(second.status), ` ${second.why ?? ''}`], ['Never seen in these calls', model.reasons_never_seen.join(', ') || 'nothing']]),
        h('h3', {}, 'Repeat it yourself'), h('p', {}, 'You need Python 3.12 or newer, and Lean 4.36.0 for the model. Without Lean or Agave, those steps say that they were not compared.'),
        h('pre', {tabindex: '0', 'aria-label': 'Commands'}, 'git clone --branch claude/foundry https://github.com/Solizardking/Crust.git\ncd Crust\npython3 -m venv .venv\n.venv/bin/pip install z3-solver==5.5.0 solders==0.29.0\n.venv/bin/python research/foundry/golden.py check evidence/foundry/pay_once'),
        h('p', {class: 'fine'}, 'If the author runs it again, that is a repeat. Only another person on another machine makes it independent.'),
        h('h3', {}, 'Earlier attempts'), facts(data.index.attempts.map((a) => [`${a.n}. ${a.date}`, stateChip(a.status), ` ${a.says}`])), next('share', 'Next: the passport')];
    },
    share() {
      const kit = view, name = data.index.kits[kit].passport, p = json(kit, name), id = data.index.kits[kit].passport_id;
      const search = h('input', {id: 'pass', autocomplete: 'off', spellcheck: 'false', placeholder: '64 letters and digits'}), answer = h('p', {role: 'status'});
      search.addEventListener('input', () => {
        const wanted = search.value.trim().toLowerCase(), found = lookup(data.index, wanted);
        answer.textContent = !wanted ? '' : found ? `Found: ${found === 'pay_once' ? 'Pay each invoice once' : 'Crust402, simulated'}${data.index.kits[found].passport_id === wanted ? '' : ', an earlier passport. A newer one is here'}.` : 'No passport with this ID is here. That says nothing about the program.';
      });
      const files = Object.keys(data.index.kits[kit].files);
      return [h('h2', {}, 'The Proof Passport'), h('p', {}, 'A passport lists which files belong together. Its ID is the hash of the passport file, so a changed passport has another ID. It is a pointer to evidence, and not a proof by itself.'),
        h('div', {class: 'state'}, kit === 'crust402' ? chip(p.status, 'warn') : null, chip('Not audited', 'warn'), chip('No independent repeat yet', 'warn')),
        facts([['Passport ID', code(id)], ['Program', code(p.elf_sha256)], ['Receipt', code(p.foundry?.receipt_sha256 ?? p.receipt_sha256)], ...(p.source ? [['Source commit', code(p.source.commit)]] : []), ['What it says', p.scope], ...(p.not_verified ? [['Not verified', p.not_verified]] : [])]),
        h('h3', {}, 'Every file'), h('p', {class: 'fine'}, 'Each hash is also a link to exactly this file. If the file ever changes, the old link finds nothing.'), hashRows(kit, files), h('div', {class: 'go'}, files.map((f) => save(kit, f, f))),
        h('h3', {}, 'Look up a passport'), h('div', {class: 'search'}, h('label', {for: 'pass'}, 'Passport ID'), search, answer),
        h('p', {class: 'fine'}, h('a', {href: 'https://crust.trade/proofs'}, 'All published passports'), ' · ', h('a', {href: 'https://crust.trade/evidence.html'}, 'Evidence'), ' · ', h('a', {href: 'https://benchmarks.crust.trade/'}, 'Benchmarks'), ' · ', h('a', {href: 'https://crust.trade/mcp-portal.html'}, 'Agent tools'))];
    },
    story() {
      const r = json('crust402', 'workbench.json');
      return [h('h2', {}, 'An invoice, a payment and a delivery'), h('div', {class: 'state'}, chip(r.label, 'warn'), chip('Network: not run', 'warn'), chip('Signatures: not run', 'warn')),
        h('p', {}, 'Cem sells a small file, and Ben pays from his fund. The program is the real one. The people, the money and the bank are made up, and nobody signed anything.'),
        h('ol', {class: 'tale'}, r.story.map((x) => { const no = x.error || !x.ok; return h('li', {}, h('b', {class: 'label'}, x.step), h('span', {}, x.says), h('span', {class: no ? 'no' : 'yes'}, x.error ? `Refused: ${x.error}` : x.ok ? 'Done' : `Refused: ${x.answer}`)); })), next('books', 'Next: the books')];
    },
    books() {
      const r = json('crust402', 'workbench.json'), b = r.books, n = (x) => `${x.toLocaleString('en-US')} test lamports`;
      return [h('h2', {}, 'Do the books agree?'), facts(r.invoices.map((i) => [`Invoice ${i.id}`, n(i.amount), h('br'), i.says])),
        facts([['The program paid', n(b.paid_says_the_program)], ['Fits an invoice', n(b.handed_over_or_settled)], ['Fits no invoice', n(b.paid_but_for_no_invoice)], ['Ben’s permission left', n(b.left)]]),
        h('p', {class: 'notice'}, 'One payment fits no invoice, because Ben paid too little. The books show it and do not guess. Somebody has to talk about it.'),
        h('h3', {}, 'After a restart'), h('p', {}, `The journal holds ${r.journal.events} events. Reading it from the start gives the same books. A line that was written twice counts once, and a last line that was cut off does not count.`),
        facts([['Same after a restart', r.journal.same_after_a_restart ? 'yes' : 'no'], ['After a power cut', r.journal.after_a_power_cut], ['Python and TypeScript', typeof r.sdk.instructions_compared === 'number' ? `${r.sdk.instructions_compared} instructions compared, ${r.sdk.different} different` : `not run, ${r.sdk.why}`]]), next('missing', 'Next: what is missing')];
    },
    missing() {
      const r = json('crust402', 'workbench.json'), p = json('crust402', 'workbench-passport.json');
      return [h('h2', {}, 'This is not a payment service'), facts([['Network', r.network], ['Signatures', r.signatures], ['Security review', r.security_review], ['A second person', stateChip(p.independent_replay)], ['Rules for the delivery', `${p.recorded_theorems.length} theorems about a model, recorded in `, code(r.files['rules for the delivery'].file)]]),
        h('p', {}, 'Before real money, somebody else must repeat this, the seller must know who paid on a real network, the service must be run and watched by people, and the owner must say yes. None of that has happened.'), next('share', 'Next: the passport')];
    },
  };

  let view = 'pay_once', step = 'choose';
  const next = (to, words) => h('p', {class: 'go'}, h('button', {class: 'btn primary', type: 'button', on: () => go(view, to, true)}, words));

  function go(newView, newStep, move) {
    view = Object.hasOwn(VIEWS, newView) ? newView : 'pay_once';
    step = VIEWS[view].some(([k]) => k === newStep) ? newStep : VIEWS[view][0][0];
    history.replaceState(null, '', `#${view}/${step}`);
    for (const t of document.querySelectorAll('[role=tab]')) { const on = t.dataset.view === view; t.setAttribute('aria-selected', String(on)); t.tabIndex = on ? 0 : -1; }
    $('work').setAttribute('aria-labelledby', `tab-${view}`);
    $('steps').replaceChildren(...VIEWS[view].map(([k, name], i) => h('button', {type: 'button', ...(k === step ? {'aria-current': 'step'} : {}), on: () => go(view, k, true)}, h('b', {}, String(i + 1)), name)));
    const broken = Object.entries(hashes[view] ?? {}).filter(([, v]) => v === 'missing' || v === 'different');
    let body;
    try { body = draw[step](); } catch { body = [h('h2', {}, 'This step has no evidence to show'), h('p', {class: 'notice'}, 'A recorded file is missing or cannot be read, so nothing is claimed here.')]; }
    if (broken.length) body.unshift(h('p', {class: 'notice', role: 'alert'}, `Do not rely on this page: ${broken.map(([f, v]) => `${f} is ${v}`).join(', ')}.`));
    $('panel').replaceChildren(...body);
    if (move) { $('work').scrollIntoView({block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'}); $('work').focus({preventScroll: true}); }
  }
  const from = () => location.hash.slice(1).split('/');

  for (const t of document.querySelectorAll('[role=tab]')) {
    t.addEventListener('click', () => go(t.dataset.view));
    t.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { const other = [...document.querySelectorAll('[role=tab]')].find((x) => x !== t); go(other.dataset.view); other.focus(); } });
  }
  try {
    data.index = JSON.parse(text(await get('/foundry/index.json')));
    await Promise.all(Object.keys(data.index.kits).map(load));
    go(...from());
    addEventListener('hashchange', () => go(...from()));
  } catch {
    $('panel').replaceChildren(h('h2', {}, 'The evidence is not here'), h('p', {class: 'notice'}, 'The recorded files could not be read, so this page claims nothing. Try again, or read evidence/foundry in the repository.'));
  }
}
