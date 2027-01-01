// crust.trade/factory. Shows recorded files and hashes them again in this browser. It runs no program and has no wallet.

/** What a recorded fact is called here. Green is only for somebody else's run. A word that is not in this list is shown as unknown. */
export const FACTS = {
  checked_by_author: ['Checked by the author', 'ours'], repeated_by_someone_else: ['Repeated by somebody else', 'ok'], failed: ['Failed', 'bad'], not_run: ['Not run', 'warn'],
  blocked: ['Blocked', 'warn'], unsupported: ['Unsupported', 'warn'], observed: ['Observed', 'warn'], simulated: ['Simulated', 'warn'], unknown: ['Unknown', ''],
};
export const STATIONS = {build: 'Build', verification: 'Prove', replay: 'Replay', performance: 'Measure', passport: 'Passport', review: 'Second person'};
export const fact = (f) => FACTS[Object.hasOwn(FACTS, f) ? f : 'unknown'];
export const find = (programs, text, group) => {
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return programs.filter((p) => (!group || p.group === group) && words.every((w) => [p.id, p.title, p.summary, p.group].join(' ').toLowerCase().includes(w)));
};
/** One sentence for a station, from its numbers. */
export const say = (name, s, rules) => {
  const n = (x) => Number(x).toLocaleString('en-US');
  if (!['checked_by_author', 'repeated_by_someone_else'].includes(s.fact)) return `${s.why ?? 'It did not pass'}.`.replace(/^./, (c) => c.toUpperCase());
  return {
    build: () => `Built twice from the same source, with the same ${n(s.elf_bytes)} bytes both times.`,
    verification: () => `All ${n(s.proved)} rules hold for every input, on the compiled bytes.`,
    replay: () => `${n(s.calls)} calls beside a separate model. ${s.different ? n(s.different) : 'None'} came out different.`,
    performance: () => Object.entries(s.compute_units).map(([k, v]) => `${k} ${v.lowest === v.highest ? n(v.middle) : `${n(v.lowest)} to ${n(v.highest)}`}`).join(', ') + ' compute units.',
    passport: () => 'One list that names the source, the program and the proof by their hashes.',
    review: () => `Repeated by ${s.receipts.map((r) => r.by).join(', ')}.`,
  }[name]();
};
export const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, '0')).join('');

if (typeof document !== 'undefined') {
  const $ = (id) => document.getElementById(id), front = $('front'), one = $('one');
  const title = document.title;
  let index = null, detailed = false, turn = 0;

  /** A new element. Strings become text, so nothing from a file is ever read as HTML. */
  const h = (tag, more = {}, ...inside) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(more)) k === 'on' ? e.addEventListener('click', v) : e.setAttribute(k, v);
    e.append(...inside.flat().filter((x) => x !== null && x !== undefined));
    return e;
  };
  const chip = ([text, kind]) => h('span', {class: `chip ${kind}`.trim()}, text);
  const sha = async (buffer) => hex(await crypto.subtle.digest('SHA-256', buffer));
  async function get(path) {
    const r = await fetch(path);
    if (!r.ok) throw Error(`${path} answered ${r.status}`);
    return r.arrayBuffer();
  }
  const parse = (buffer) => JSON.parse(new TextDecoder().decode(buffer));
  const command = (text) => {
    const button = h('button', {type: 'button', class: 'btn small', on: async () => {
      try { await navigator.clipboard.writeText(text); button.textContent = 'Copied'; } catch { button.textContent = 'Select it by hand'; }
      setTimeout(() => { button.textContent = 'Copy'; }, 2000);
    }}, 'Copy');
    return h('div', {class: 'cmd'}, h('code', {}, text), button);
  };

  function list() {
    const found = find(index.programs, $('q').value, $('group').value);
    $('count').textContent = found.length ? `${found.length} of ${index.programs.length} programs` : 'Nothing found. Try one word, or choose All.';
    $('list').replaceChildren(...found.map((p) => h('li', {}, h('span', {class: 'label'}, p.group), h('h3', {}, h('a', {href: `#${p.id}`}, p.title)), h('p', {}, `${p.summary}.`),
      p.facts.replay === 'not_run' ? h('p', {class: 'fine'}, 'Not replayed yet') : null)));
  }

  function lines() {
    $('all-lines').replaceChildren(...index.lines.map((l) => h('article', {class: 'card', id: l.id}, h('span', {class: 'label'}, l.state), h('h3', {}, l.name), h('p', {}, l.what),
      h('ul', {}, l.evidence.map(([text, url]) => h('li', {}, h('a', {href: url}, text)))), h('div', {}, h('span', {class: 'label'}, 'Not there yet'), h('ul', {}, l.not_yet.map((x) => h('li', {}, x)))))));
  }

  const pairs = (s) => Object.entries(s).filter(([k, v]) => !['process', 'fact', 'what', 'assumptions', 'compute_units', 'receipts', 'why'].includes(k) && v !== null && !(Array.isArray(v) && !v.length));
  function station(name, s, m) {
    const more = detailed ? h('div', {class: 'more'}, s.what ? h('span', {}, `Meaning: ${s.what}.`) : null, h('span', {}, `Work: ${s.process.replaceAll('_', ' ')}`), pairs(s).map(([k, v]) => h('span', {class: 'hash'}, `${k.replaceAll('_', ' ')}: `, h('code', {}, String(v)))),
      s.assumptions ? h('ul', {}, s.assumptions.map((a) => h('li', {}, a))) : null) : null;
    return h('li', {}, h('b', {}, STATIONS[name]), h('p', {}, say(name, s, m.inputs.properties)), chip(fact(s.fact)), more);
  }

  async function open(id) {
    const mine = ++turn, row = index.programs.find((p) => p.id === id);
    const [raw, source] = await Promise.all([get(`/factory-runs/${id}.json`), get(`/factory-runs/${id}.crust.txt`)]);
    const m = parse(raw), good = [await sha(raw) === row.manifest_sha256, await sha(source) === m.inputs.source.sha256];
    if (mine !== turn) return;
    const draw = (focus) => {
      const radio = (value, text) => { const i = h('input', {type: 'radio', name: 'mode', value}); i.checked = detailed === (value === 'detailed'); i.addEventListener('change', () => { detailed = value === 'detailed'; draw(value); }); return h('label', {}, i, h('span', {}, text)); };
      const link = (file, text) => h('a', {class: 'btn small', href: `/factory-runs/${file}`, download: file}, text);
      one.replaceChildren(h('div', {class: 'one'},
        h('div', {class: 'top'}, h('a', {href: '#programs'}, '← All programs'), h('p', {class: 'label'}, `${m.group} · ${m.label}`), h('h1', {tabindex: '-1', id: 'name'}, m.title), h('p', {class: 'lede'}, `${m.summary}.`),
          h('fieldset', {class: 'mode'}, h('legend', {class: 'vh'}, 'How much to show'), radio('simple', 'Simple'), radio('detailed', 'Detailed'))),
        good.every(Boolean) ? null : h('div', {class: 'not', role: 'alert'}, h('h2', {}, 'These files do not belong together'), h('p', {}, `The ${good[0] ? 'source' : 'record'} has another hash than the one listed. Do not use it. Reload the page, and tell us if it stays.`)),
        h('div', {}, h('h2', {}, 'The line'), h('ol', {class: 'stations'}, Object.keys(STATIONS).map((s) => station(s, m.stations[s], m)))),
        h('div', {}, h('h2', {}, 'What was proved'), h('ul', {class: 'rules'}, (detailed ? m.inputs.properties : m.inputs.properties.slice(0, 4)).map((r) => h('li', {}, h('span', {}, detailed ? `${r.instruction}, line ${r.line}` : r.instruction), h('code', {}, r.rule)))),
          !detailed && m.inputs.properties.length > 4 ? h('p', {class: 'fine'}, `And ${m.inputs.properties.length - 4} more. Choose Detailed to see all of them.`) : null),
        h('div', {class: 'not'}, h('h2', {}, 'What this does not tell you'), h('ul', {}, m.not_covered.map((x) => h('li', {}, x)))),
        h('div', {}, h('h2', {}, 'The source'), h('pre', {class: 'src', tabindex: '0', 'aria-label': `Source of ${m.title}`}, h('code', {}, new TextDecoder().decode(source))),
          h('p', {class: 'fine'}, good.every(Boolean) ? 'Your browser has just hashed the source and the record. Both are the files that the list names. That says nothing about who made them.' : 'A hash does not match.'),
          h('div', {class: 'acts'}, link(`${id}.crust.txt`, 'Save the source'), link(`${id}.json`, 'Save the record'))),
        h('div', {}, h('h2', {}, 'Repeat it on your machine'), h('div', {class: 'cmds'}, command('git clone https://github.com/Solizardking/Crust && cd Crust && git switch claude/factory'), command('pip install z3-solver==5.5.0 solders==0.29.0'), command(`python3 tools/factory.py make ${id} my-${id.replaceAll('_', '-')}`)),
          h('p', {class: 'fine'}, 'It says whether your files are the same as the recorded ones. Then ', h('a', {href: '/program-library.html#replay-challenge'}, 'send what you saw'), '.'))));
      if (focus) one.querySelector(`input[value=${focus}]`).focus();
    };
    draw();
    front.hidden = true; one.hidden = false; document.title = `${m.title} · Crust Factory`; scrollTo(0, 0); $('name').focus({preventScroll: true});
  }

  async function route() {
    const id = location.hash.slice(1);
    if (index.programs.some((p) => p.id === id)) {
      try { await open(id); } catch (e) { front.hidden = true; one.hidden = false; one.replaceChildren(h('div', {class: 'one', role: 'alert'}, h('h1', {}, 'This record did not load'), h('p', {}, `${e.message}. Check your connection and try again.`), h('a', {class: 'btn', href: '#programs'}, 'All programs'))); }
      return;
    }
    turn++; const was = !one.hidden;
    one.hidden = true; front.hidden = false; document.title = title;
    if (was && id) $(id)?.scrollIntoView();
  }

  (async () => {
    try { index = parse(await get('/factory.json')); } catch (e) { $('count').textContent = `The list did not load: ${e.message}. Reload the page to try again.`; return; }
    for (const g of [...new Set(index.programs.map((p) => p.group))].sort()) $('group').append(h('option', {value: g}, g));
    $('q').addEventListener('input', list); $('group').addEventListener('change', list); $('search').addEventListener('submit', (e) => e.preventDefault());
    list(); lines(); addEventListener('hashchange', route); await route();
  })();
}
