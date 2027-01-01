// Makes a .webp from each .svg file, and a .png too if --png is given. Uses the browser and the fonts that the site already has: node render.cjs
const fs = require('node:fs'), path = require('node:path'), {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
(async () => {
  const files = JSON.parse(fs.readFileSync(path.join(__dirname, 'manifest.json'))).files, only = process.argv.slice(2).filter((word) => word !== '--png'), keep = process.argv.includes('--png');
  const font = (name, file) => `@font-face{font-family:${name};src:url(data:font/woff2;base64,${fs.readFileSync(path.join(__dirname, '../../site/fonts', file)).toString('base64')});font-weight:100 900}`;
  const browser = await chromium.launch(), page = await browser.newPage();
  for (const {file} of files) {
    const name = file.slice(0, -4);
    if (only.length && !only.includes(name)) continue;
    const svg = fs.readFileSync(path.join(__dirname, file), 'utf8'), [w, h] = svg.match(/width="(\d+)" height="(\d+)"/).slice(1).map(Number);
    await page.setViewportSize({width: w, height: h});
    await page.setContent(`<style>${font('Inter', 'inter.woff2')}${font("'JetBrains Mono'", 'jetbrains-mono.woff2')}body{margin:0;background:#000}svg{display:block}</style>${svg}`);
    await page.evaluate(() => document.fonts.ready);
    const out = path.join(__dirname, name + '.png');
    await page.screenshot({path: out});
    execFileSync('python3', ['-c', 'import sys;from PIL import Image;a=Image.open(sys.argv[1]).convert("RGB");a.save(sys.argv[2],quality=86,method=6)', out, path.join(__dirname, name + '.webp')]);
    if (!keep) fs.unlinkSync(out);
  }
  await browser.close();
})();
