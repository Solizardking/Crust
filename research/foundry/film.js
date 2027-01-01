// A recording of the local /foundry page and of a real terminal run, frame by frame. Captions are added for the film.
//   node film.js URL TERMINAL.json FRAMES_FOLDER
// TERMINAL.json is [{show, seconds, lines: [[time, text]]}]: the command as shown, how long it took, and what it printed.
// ffmpeg -framerate 25 -i FRAMES_FOLDER/%05d.jpg -c:v libx264 -crf 20 -pix_fmt yuv420p film.mp4
const {chromium} = require('playwright'), fs = require('fs');
const [url, term, out] = process.argv.slice(2), FPS = 25, W = 1280, H = 720;
(async () => {
  const b = await chromium.launch(), p = await b.newPage({viewport: {width: W, height: H}, deviceScaleFactor: 1.5, reducedMotion: 'reduce'});
  let n = 0;
  const shot = async () => p.screenshot({path: `${out}/${String(n++).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 92});
  const hold = async (s) => { const first = `${out}/${String(n).padStart(5, '0')}.jpg`; await shot(); for (let i = 1; i < s * FPS; i++) fs.copyFileSync(first, `${out}/${String(n++).padStart(5, '0')}.jpg`); };
  const layer = async () => p.evaluate(() => {
    const el = (id, css) => { const e = document.createElement('div'); e.id = id; Object.assign(e.style, css); document.body.append(e); return e; };
    el('film-text', {position: 'fixed', left: '0', right: '0', bottom: '0', padding: '20px 420px 22px 40px', background: 'rgba(0,0,0,.94)', borderTop: '1px solid #14F195', color: '#fff', font: '600 22px/1.3 Inter, sans-serif', zIndex: 99});
    el('film-label', {position: 'fixed', right: '32px', bottom: '20px', padding: '5px 12px', background: '#000', border: '1px solid #fbbf24', borderRadius: '20px', color: '#fbbf24', font: '500 13px/1.4 "JetBrains Mono", monospace', zIndex: 99}).textContent = 'LOCAL DEMO · MADE-UP MONEY · NOT AUDITED';
    Object.assign(el('film-dot', {position: 'fixed', width: '22px', height: '22px', borderRadius: '50%', background: 'rgba(20,241,149,.55)', border: '2px solid #fff', zIndex: 100, left: '640px', top: '420px'}).style, {marginLeft: '-11px', marginTop: '-11px'});
  });
  const say = (t) => p.evaluate((t) => { document.getElementById('film-text').textContent = t; }, t);
  let at = [640, 420];
  const move = async (to, s = .5) => { const from = at; for (let i = 1; i <= s * FPS; i++) { const k = i / (s * FPS), e = k * k * (3 - 2 * k); at = [from[0] + (to[0] - from[0]) * e, from[1] + (to[1] - from[1]) * e]; await p.evaluate(([x, y]) => { const d = document.getElementById('film-dot'); d.style.left = `${x}px`; d.style.top = `${y}px`; }, at); await shot(); } };
  const scroll = async (sel, s = .9) => { const [a, z] = await p.evaluate((sel) => { const e = [...document.querySelectorAll('#panel h2, #panel h3, #panel p.notice')].find((x) => x.textContent.startsWith(sel)); return [scrollY, Math.min(Math.max(0, e.getBoundingClientRect().top + scrollY - 40), document.documentElement.scrollHeight - innerHeight)]; }, sel);
    for (let i = 1; i <= s * FPS; i++) { const k = i / (s * FPS), e = k * k * (3 - 2 * k); await p.evaluate((y) => scrollTo(0, y), a + (z - a) * e); await shot(); } };
  const step = async (name) => { const go = p.locator('#steps button', {hasText: name}); await p.evaluate(() => document.getElementById('work').scrollIntoView()); const box = await go.boundingBox(); await move([box.x + 30, box.y + box.height / 2], .5); await go.click(); await p.waitForTimeout(120); };

  await p.goto(url); await p.waitForSelector('#find'); await layer();
  await say('This fund should pay each invoice only once. How would you know?'); await hold(4.5);
  await step('Specify'); await say('The rules are written in the program itself.'); await hold(2); await scroll('The source'); await hold(2.5);
  await step('Build'); await say('The compiler made it twice: the same 8,584 bytes.'); await hold(4);
  await step('Prove'); await say('7 of 7 written rules hold on the compiled bytes, for every input.'); await hold(4);
  await scroll('A model of the program'); await say('Lean checked 8 theorems about a model. No theorem connects the model and the bytes.'); await hold(5);
  await step('Verify'); await say('So both ran the same 1,200 calls, beside Agave 4.5.2. No difference.'); await hold(5);
  await scroll('Earlier attempts'); await say('It failed three times before. Those runs stay on the page.'); await hold(4);

  const runs = JSON.parse(fs.readFileSync(term)), q = p;
  await q.goto('about:blank'); await q.setContent('<body style="margin:0;background:#000"><pre id="t" style="margin:0;padding:34px 40px;color:#e5e5e5;font:18px/1.6 \'JetBrains Mono\',\'DejaVu Sans Mono\',monospace;white-space:pre-wrap"></pre></body>'); await layer(); await q.evaluate(() => { document.getElementById('film-dot').style.display = 'none'; });
  const put = (t) => q.evaluate((t) => { document.getElementById('t').textContent += t; }, t);
  await say('Repeat it from a clean copy. This is the real output.');
  for (const r of runs) {
    await put('$ '); for (let i = 0; i < r.show.length; i += 3) { await put(r.show.slice(i, i + 3)); await shot(); }
    await put('\n'); await hold(.3);
    if (r.seconds > 3) { await put(`[the film skips ${r.seconds} seconds of waiting]\n`); await hold(1); }
    for (const [, line] of r.lines) { await put(line + '\n'); await shot(); await shot(); await shot(); }
    await put('\n'); await hold(1.2);
  }
  await hold(3.3);

  await p.goto(url + '#pay_once/share'); await p.reload(); await p.waitForSelector('#panel h2'); await layer(); await p.evaluate(() => document.getElementById('work').scrollIntoView());
  await say('The passport lists which files belong together. It is not a proof by itself.'); await hold(3.5);
  await scroll('Every file'); await say('Your browser hashes every file again.'); await hold(3.5);
  await say('Nobody else has repeated it yet. You could be the first.'); await hold(3.5);
  console.log(n, 'frames', n / FPS, 'seconds'); await b.close();
})();
