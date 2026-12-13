// Renders the 22 Major Arcana card images used by the bot, from the
// soul-map-game skill's game page, so the bot's cards match the game.
// Usage: node tools/render_tarot.mjs /path/to/soul-map-game/assets/game.html
// Output: assets/tarot/00.png … 21.png (600×1000).
import { readFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const game = readFileSync(process.argv[2], 'utf8');
const grab = (start, end) => {
  const i = game.indexOf(start), j = game.indexOf(end, i);
  if (i < 0 || j < 0) throw new Error(`cannot find ${start}`);
  return game.slice(i, j);
};
const code = grab('const TAROT=', 'const cardArt=') + grab('const ROM=', '\n');
const out = join(dirname(fileURLToPath(import.meta.url)), '..', 'assets', 'tarot');
mkdirSync(out, { recursive: true });

const html = `<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Suez+One&display=swap" rel="stylesheet">
<style>
html,body{margin:0;background:#100c2e}
.c{width:600px;height:1000px;box-sizing:border-box;border:8px solid #f5c556;border-radius:48px;
 background:linear-gradient(#2b1f5e,#160f3d);display:flex;flex-direction:column;align-items:center;
 justify-content:space-between;padding:28px 26px;font-family:'Suez One',serif;color:#f6f1ff}
.rn{color:#f5c556;font-size:64px;line-height:1}
svg{width:100%;flex:1;min-height:0;margin:20px 0;border-radius:28px}
.cn{font-size:68px;line-height:1.1;text-align:center}
</style></head><body><div class="c" id="card"></div>
<script>${code}
window.show=i=>{document.getElementById('card').innerHTML=
 '<span class="rn">'+ROM[i]+'</span><svg viewBox="0 0 100 120"><rect width="100" height="120" rx="8" fill="'+AB+'"/>'+ART[i]()+'</svg><span class="cn">'+TAROT[i][0]+'</span>'};
</script></body></html>`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 600, height: 1000 } });
await page.setContent(html, { waitUntil: 'networkidle' });
await page.evaluate(() => document.fonts.ready);
for (let i = 0; i < 22; i++) {
  await page.evaluate(n => window.show(n), i);
  await page.locator('#card').screenshot({ path: join(out, `${String(i).padStart(2, '0')}.png`), omitBackground: false });
}
await browser.close();
console.log(`rendered 22 cards to ${out}`);
