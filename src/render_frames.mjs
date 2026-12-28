// Self-contained parallel Playwright frame renderer for daily-shorts canvas/SVG styles.
// Usage: node src/render_frames.mjs <project_dir> [--fps 30] [--workers 4] [--size 1080x1920] --out <video.mp4>
// Also supports stills mode: node src/render_frames.mjs <project_dir> --stills 0,2.5,7.0 --stills-dir <dir>
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
// Resolve playwright-core from local node_modules, global npm, or lemo-opuscar if present
let playwright;
const searchPaths = [
  process.cwd(),
  path.join(process.env.HOME || '', 'lemo-opuscar'),
  '/usr/local/lib/node_modules',
  '/opt/nvm/current/lib/node_modules',
];
for (const p of searchPaths) {
  try {
    playwright = require(require.resolve('playwright-core', { paths: [p] }));
    break;
  } catch {}
}
if (!playwright) {
  try {
    playwright = require('playwright');
  } catch {
    console.error('playwright-core not found. Run: npm install --no-save playwright-core && npx playwright-core install chromium-headless-shell');
    process.exit(1);
  }
}

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.ttf': 'font/ttf',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.json': 'application/json',
  '.mp3': 'audio/mpeg',
};

function startServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const reqPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const target = path.join(rootDir, reqPath === '/' ? 'index.html' : reqPath);
      if (!target.startsWith(rootDir) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(target).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(target).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, url: `http://127.0.0.1:${addr.port}/` });
    });
  });
}

async function openPage(url, W, H) {
  const browser = await playwright.chromium.launch({
    headless: true,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--disable-gpu-sandbox',
      '--use-gl=angle',
      '--use-angle=swiftshader-webgl',
      '--enable-unsafe-swiftshader',
    ],
  });
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('pageerror', (err) => console.error('[pageerror]', err.message));
  await page.goto(url, { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction(() => window.READY === true, { timeout: 30000 });
  return { browser, page };
}

const args = process.argv.slice(2);
const opt = (k, d) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : d;
};

const projectDir = path.resolve(args[0] || '.');
const [W, H] = (opt('--size', '1080x1920')).split('x').map(Number);
const FPS = Number(opt('--fps', '30'));
const WK = Math.max(1, Number(opt('--workers', '4')));
const stillsArg = opt('--stills', '');
const outPath = path.resolve(opt('--out', path.join(projectDir, 'video_silent.mp4')));

const { server, url } = await startServer(projectDir);
try {
  if (stillsArg) {
    const stillsDir = path.resolve(opt('--stills-dir', path.join(projectDir, 'stills')));
    fs.mkdirSync(stillsDir, { recursive: true });
    const times = stillsArg.split(',').map(Number).filter((n) => !Number.isNaN(n));
    const { browser, page } = await openPage(url, W, H);
    for (const t of times) {
      await page.evaluate((sec) => window.render(sec), t);
      const file = path.join(stillsDir, `t_${t.toFixed(1)}.jpg`);
      await page.screenshot({ path: file, type: 'jpeg', quality: 90 });
      console.log(`still: ${file}`);
    }
    await browser.close();
  } else {
    const probe = await openPage(url, W, H);
    const DUR = await probe.page.evaluate(() => window.DUR);
    await probe.browser.close();
    if (!(DUR > 0)) throw new Error(`Invalid window.DUR: ${DUR}`);

    const TOTAL = Math.round(DUR * FPS);
    const per = Math.ceil(TOTAL / WK);
    const outDir = path.dirname(outPath);
    fs.mkdirSync(outDir, { recursive: true });
    const segDir = fs.mkdtempSync(path.join(outDir, '.render-segs-'));
    const t0 = Date.now();
    console.log(`Rendering ${TOTAL} frames (${DUR.toFixed(2)}s @ ${FPS}fps, ${W}x${H}, ${WK} workers)...`);

    try {
      await Promise.all(
        Array.from({ length: WK }, async (_, w) => {
          const a = w * per;
          const b = Math.min(TOTAL, a + per);
          if (a >= b) return;
          const { browser, page } = await openPage(url, W, H);
          const segFile = `seg_${w}.mp4`;
          const ff = spawn(
            'ffmpeg',
            [
              '-y', '-loglevel', 'error',
              '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
              '-c:v', 'libx264', '-preset', 'medium', '-crf', '22',
              '-maxrate', '3400k', '-bufsize', '6800k', '-pix_fmt', 'yuv420p',
              segFile,
            ],
            { cwd: segDir, stdio: ['pipe', 'inherit', 'inherit'] },
          );
          const done = new Promise((res) => ff.on('close', res));
          for (let f = a; f < b; f++) {
            await page.evaluate((sec) => window.render(sec), f / FPS);
            const buf = await page.screenshot({ type: 'jpeg', quality: 92 });
            if (!ff.stdin.write(buf)) {
              await Promise.race([new Promise((res) => ff.stdin.once('drain', res)), done]);
            }
            if ((f - a) % 90 === 0) {
              console.log(`  w${w} ${f - a}/${b - a}  (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
            }
          }
          ff.stdin.end();
          const code = await done;
          await browser.close();
          if (code !== 0) throw new Error(`ffmpeg worker ${w} exited with ${code}`);
        }),
      );

      const listPath = path.join(segDir, 'segs.txt');
      const lines = [];
      for (let w = 0; w < WK; w++) {
        const sf = path.join(segDir, `seg_${w}.mp4`);
        if (fs.existsSync(sf)) lines.push(`file '${sf}'`);
      }
      fs.writeFileSync(listPath, lines.join('\n') + '\n');
      execFileSync(
        'ffmpeg',
        ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', listPath, '-c', 'copy', outPath],
        { stdio: 'inherit' },
      );
      console.log(`Done: ${outPath} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
    } finally {
      fs.rmSync(segDir, { recursive: true, force: true });
    }
  }
} finally {
  server.close();
}
