// Look at the walk-through in a private headless Chrome, so nobody's own browser is touched.
// usage: node scripts/scene/browser.mjs shots VIEW[+evidence] ...   saves build/renders/web_VIEW.png
//        node scripts/scene/browser.mjs walk                          walks about, checks collisions and speed
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '../..'), [, , what, ...names] = process.argv;
const profile = mkdtempSync(join(tmpdir(), 'chronos-')), port = 9300 + process.pid % 400, web = 8950 + process.pid % 40;
const chromePath = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const server = spawn(join(root, '.venv/bin/chronos'), ['walk', '--no-browser', '--port', web], { stdio: ['ignore', 'pipe', 'inherit'], env: { ...process.env, PYTHONUNBUFFERED: '1' } });
const chrome = spawn(chromePath, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, '--no-first-run', '--use-angle=metal', '--window-size=1600,1000', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
const done = code => { server.kill(); chrome.once('exit', () => { try { rmSync(profile, { recursive: true, force: true }); } catch {} process.exit(code); }); chrome.kill(); setTimeout(() => process.exit(code), 4000); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const url = await new Promise(r => server.stdout.on('data', d => { const m = String(d).match(/http:\S+/); if (m) r(m[0]); }));
let target;
for (let i = 0; i < 100 && !target; i++) { await sleep(100); target = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(t => t.type === 'page')).catch(() => null); }
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const wait = new Map(), log = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { wait.get(d.id)(d); wait.delete(d.id); } else if (d.method === 'Runtime.exceptionThrown') log.push(d.params.exceptionDetails.exception?.description); else if (d.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(d.params.type)) log.push(d.params.args.map(a => a.value ?? a.description).join(' ')); };
const send = (method, params = {}) => new Promise(r => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const run = async expression => { const r = (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result; if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const open = async q => { await send('Page.navigate', { url: url + q }); for (let i = 0; i < 300; i++) { await sleep(100); const s = await run('document.body?.dataset.ready').catch(() => null); if (s) return s; } return 'timeout'; };
const shot = async f => { const r = await send('Page.captureScreenshot', { format: 'png' }); mkdirSync(join(root, 'build/renders'), { recursive: true }); writeFileSync(join(root, 'build/renders', f), Buffer.from(r.result.data, 'base64')); };
let failed = false;
try {
  await send('Runtime.enable'); await send('Page.enable');
  if (what === 'shots') {
    for (const n of names) {
      const [v, ...o] = n.split('+'), size = v === 'portrait' ? [900, 1500] : v === 'west_side' ? [1100, 1450] : /^(loc|pre)/.test(v) ? [1440, 1080] : [1600, 1000];
      await send('Emulation.setDeviceMetricsOverride', { width: size[0], height: size[1], deviceScaleFactor: 1, mobile: false });
      const t = Date.now(), s = await open(v === 'intro' ? '?shot' : `?shot&view=${v}${o.map(x => '&' + x).join('')}`);
      await sleep(400); await shot(`web_${n.replace('+', '_')}.png`);
      console.log(n, s, `${Date.now() - t} ms`);
    }
  } else {
    const ok = (name, good, note = '') => { console.log(`${good ? 'ok  ' : 'FAIL'} ${name} ${note}`); failed ||= !good; };
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 860, deviceScaleFactor: 1, mobile: false });
    ok('loads', await open('') === '1'); await shot('web_ui_intro.png');
    // press real keys, as a person would
    const key = (type, code, k) => send('Input.dispatchKeyEvent', { type, code, key: k, windowsVirtualKeyCode: k.length === 1 ? k.toUpperCase().charCodeAt(0) : { ArrowRight: 39, Escape: 27 }[k] });
    const tap = async (code, k) => { await key('keyDown', code, k); await key('keyUp', code, k); await sleep(250); };
    const [bx, by] = await run('(() => { const r = document.getElementById("go").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()');
    for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x: bx, y: by, button: 'left', clickCount: 1 });
    await sleep(300); ok('button starts the walk', await run('chronos.mode') === 'walk');
    const x0 = await run('chronos.pos.x'); await key('keyDown', 'KeyW', 'w'); await sleep(1500); await key('keyUp', 'KeyW', 'w'); const gone = await run('chronos.pos.x') - x0;
    ok('W walks forward', gone > 2 && gone < 5, `${gone.toFixed(1)} m in 1.5 s`);
    await tap('KeyE', 'e'); await run('chronos.pos.x = -66; chronos.pos.y = -6.5; chronos.look.yaw = -.55; chronos.look.pitch = .32'); await sleep(700); ok('E explains what is in view', /Corroborated|Observed|Inferred|Hypothetical/.test(await run('document.getElementById("what").textContent')), await run('document.getElementById("what").firstChild.textContent')); await shot('web_ui_evidence.png'); await tap('KeyE', 'e');
    await tap('KeyC', 'c'); await tap('ArrowRight', 'ArrowRight'); await tap('ArrowRight', 'ArrowRight'); await sleep(400); ok('C compares with the film', await run('chronos.mode') === 'compare' && await run('document.getElementById("then").naturalWidth') > 0); await shot('web_ui_compare.png'); await tap('KeyC', 'c');
    ok('C again returns to walking', await run('chronos.mode') === 'walk');
    await sleep(3500); const still = await run('chronos.stats.fps');
    // 60 random walks of 400 steps each: never inside a wall, never off the ground, never stuck for good
    const r = await run(`(() => { const c = chronos, W = c.walk; let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      const inRing = (g, x, y) => { let k = false; for (let i = 0, j = g.length - 1; i < g.length; j = i++) { const [a, b] = g[i], [d, e] = g[j]; if ((b > y) !== (e > y) && x < (d - a) * (y - b) / (e - b) + a) k = !k; } return k; };
      let inside = 0, fell = 0, stuck = 0, steps = 0, far = 0; const seen = new Set();
      for (let w = 0; w < 60; w++) { do { c.pos.x = -140 + rnd() * 190; c.pos.y = -24 + rnd() * 40; } while (W.solid.some(s => inRing(s.outer, c.pos.x, c.pos.y))); c.pushOut(c.pos); c.pos.z = c.groundAt(c.pos.x, c.pos.y);
        const x0 = c.pos.x, y0 = c.pos.y; let travelled = 0;
        for (let i = 0; i < 400; i++) { if (i % 25 === 0) c.look.yaw = rnd() * 6.283; c.keys.add('KeyW'); if (w % 2) c.keys.add('ShiftLeft'); const a = c.pos.x, b = c.pos.y; c.step(1 / 60); travelled += Math.hypot(c.pos.x - a, c.pos.y - b); steps++;
          if (W.solid.some(s => inRing(s.outer, c.pos.x, c.pos.y) && !s.holes.some(h => inRing(h, c.pos.x, c.pos.y)))) inside++;
          if (Math.abs(c.pos.z - c.groundAt(c.pos.x, c.pos.y)) > .2) fell++; seen.add(Math.round(c.pos.x / 5) + ',' + Math.round(c.pos.y / 5)); }
        c.keys.clear(); if (travelled < 2) stuck++; }
      // walk straight at the entrance and at the wall beside it
      const at = (x, y, yaw, n) => { c.pos.x = x; c.pos.y = y; c.look.yaw = yaw; c.keys.add('KeyW'); for (let i = 0; i < n; i++) c.step(1 / 60); c.keys.clear(); return [c.pos.x, c.pos.y].map(q => +q.toFixed(2)); };
      return { steps, inside, fell, stuck, cells: seen.size, door: at(-47.57, -8, -Math.PI / 2, 600), wall: at(-38, -8, -Math.PI / 2, 600), third: at(-30, -24, Math.PI, 600) }; })()`);
    ok('never inside a wall', r.inside === 0, `${r.inside} of ${r.steps} steps`); ok('stays on the ground', r.fell === 0, `${r.fell} steps off`); ok('never stuck', r.stuck === 0, `${r.stuck} of 60 walks`);
    ok('reaches the doors', r.door[1] < -20.3 && r.door[1] > -21.1, JSON.stringify(r.door)); ok('stopped by the Market front', r.wall[1] < -17.5 && r.wall[1] > -18.3, JSON.stringify(r.wall)); ok('stopped by the Third front', r.third[0] > -36.2 && r.third[0] < -35.4, JSON.stringify(r.third));
    console.log('     ground covered:', r.cells, 'squares of 5 m');
    // speed while moving and turning, drawing at twice this window's resolution as on a Retina screen
    await send('Emulation.setDeviceMetricsOverride', { width: 1512, height: 860, deviceScaleFactor: 2, mobile: false });
    const ms = await run(`(async () => { const c = chronos, gl = c.renderer.getContext(), px = new Uint8Array(4), out = {}; c.renderer.setPixelRatio(1.5);
      for (const [n, x, y, yaw, p] of [['street', -86, -6.5, -.12, .16], ['corner', -22, -5, 3.7, .5], ['entrance', -47.6, -10, -1.57, .2]]) { c.pos.x = x; c.pos.y = y; c.look.pitch = p; const t = [];
        for (let i = 0; i < 60; i++) { c.look.yaw = yaw + i * .004; await new Promise(requestAnimationFrame); const a = performance.now(); c.renderer.render(c.scene, c.camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); t.push(performance.now() - a); }
        t.sort((a, b) => a - b); out[n] = [t[30], t[56]].map(q => +q.toFixed(1)); } out.triangles = c.renderer.info.render.triangles; out.gpu = gl.getParameter(gl.RENDERER); return out; })()`);
    const worst = Math.max(...['street', 'corner', 'entrance'].map(k => ms[k][1]));
    ok('30 frames a second or better', worst < 33, `slowest typical frame ${worst} ms`); console.log('    ', JSON.stringify(ms), 'running rate', still?.toFixed(0));
  }
} catch (e) { console.error(e); failed = true; }
if (log.length) { console.log('browser messages:', [...new Set(log)].slice(0, 8)); }
done(failed ? 1 : 0);
