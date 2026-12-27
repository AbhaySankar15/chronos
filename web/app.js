import * as THREE from 'three';
import { GLTFLoader } from '/scene/three/loaders/GLTFLoader.js';
import { HDRLoader } from '/scene/three/loaders/HDRLoader.js';
import { makeCrowd, crowdUniforms, SHADE_GLSL } from './crowd.js';

const $ = id => document.getElementById(id), S = '/scene/';
const query = new URLSearchParams(location.search);
const EYE = 1.68, RADIUS = 0.32;
const json = f => fetch(S + f).then(r => { if (!r.ok) throw new Error(f + ' is missing. Run: chronos scene'); return r.json(); });
const LEVELS = {
  corroborated: ['#2f8f5b', 'Corroborated: two or more sources agree'], observed: ['#3b78c2', 'Observed: seen in one source'],
  inferred: ['#e8c21c', 'Inferred: worked out from partial evidence'], hypothetical: ['#cf2f3f', 'Hypothetical: a plausible guess'], unknown: ['#8b8780', 'Unknown: the sources do not say'],
};

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance', reversedDepthBuffer: true, preserveDrawingBuffer: query.has('shot') });
// a filmic curve with a little more contrast and colour than the default
THREE.ShaderChunk.tonemapping_pars_fragment = THREE.ShaderChunk.tonemapping_pars_fragment.replace('vec3 CustomToneMapping( vec3 color ) { return color; }',
  'vec3 CustomToneMapping( vec3 color ) { vec3 c = AgXToneMapping( color ); float l = dot( c, vec3( .2126, .7152, .0722 ) ); return pow( max( mix( vec3( l ), c, 1.28 ), 0. ), vec3( 1.22 ) ) * 1.12; }');
renderer.toneMapping = THREE.CustomToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.domElement.tabIndex = 0;
document.body.prepend(renderer.domElement);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(62, 1, 0.08, 1500);
const world = (x, y, z) => new THREE.Vector3(x, z, -y);              // street axes (along, left, up) -> screen axes

const shared = { uEvidence: { value: 0 }, uGrime: { value: null }, uBake: { value: 4 }, uOpen: { value: 1.2 } };

/* Put the light worked out beforehand, and the shadows of moving things, into a material. */
function soften(s, soft, lit) {
  s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_begin>', THREE.ShaderChunk.lights_fragment_begin
    .replace(/directLight\.color \*= \( directLight\.visible && receiveShadow \) \? getShadow\( directionalShadowMap[^;]*;/, m0 => {
      const call = m0.match(/getShadow\([^;]*\)(?= : 1\.0;)/)[0];
      return `{ vec3 sc = vDirectionalShadowCoord[ i ].xyz / vDirectionalShadowCoord[ i ].w;
        vec2 e = abs(sc.xy - .5) * 2.; float edge = smoothstep(.93, .99, max(e.x, e.y));
        directLight.color *= mix(${call}, ${lit}, edge) * crowdShade(vAt, vFace); }`; }))
    .replace('#include <lights_fragment_maps>', `
      vec3 soft = ${soft};
      irradiance += soft;
      radiance += getIBLRadiance(geometryViewDir, geometryNormal, material.roughness) * clamp(dot(soft, vec3(.333)) / uOpen, 0., 1.);`);
}

/* Materials: live sun with sharp shadows, plus the soft light worked out beforehand and stored at the mesh corners. */
function dress(mat, name, level, moves) {
  const m = mat.clone();
  m.envMapIntensity = 1;
  m.shadowSide = THREE.DoubleSide;                                   // walls are open shells, so both sides must cast shadows
  for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) t.anisotropy = 8;
  if (m.normalMap) m.normalScale.setScalar(name === 'setts' ? 1.3 : 1);
  const ground = ['setts', 'asphalt', 'pavement', 'joint'].includes(name), wall = !!m.map && !ground;
  if (name === 'globe' || name === 'lantern') m.emissive.set(0x181612);
  const own = { uLevel: { value: new THREE.Color(LEVELS[level][0]) }, uDirt: { value: name === 'standin' ? 0 : ground ? 0.55 : wall ? 0.8 : 0.4 } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, shared, crowdUniforms, own);
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
      attribute vec4 _bake; attribute vec4 _dirt; varying vec4 vBake; varying vec2 vDirt; varying vec3 vAt, vFace, vOwn;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
      vBake = _bake; vDirt = _dirt.rg; vAt = (modelMatrix * vec4(position, 1.)).xyz; vOwn = ${moves ? 'position' : 'vAt'}; vFace = ${moves ? 'normalize(mat3(modelMatrix) * normal)' : 'normal'};`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec4 vBake; varying vec2 vDirt; varying vec3 vAt, vFace, vOwn;
      uniform float uEvidence, uBake, uDirt, uOpen; uniform vec3 uLevel; uniform sampler2D uGrime; ${SHADE_GLSL}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
      {
        ${ground ? `
        vec3 a = texture2D(uGrime, vAt.xz / vec2(31., 19.)).rgb, b = texture2D(uGrime, vAt.xz / vec2(5.3, 4.1) + .37).rgb, c = texture2D(uGrime, vAt.xz / 1.7).rgb;
        float wear = (a.r - .5) * .9 + (b.g - .5) * .45 + (c.b - .5) * .45;
        float stain = smoothstep(.60, .74, b.r * .55 + a.g * .5) * .6;                      // horses, oil, coal dust
        diffuseColor.rgb *= (1. + wear * uDirt) * (1. - stain * vec3(.75, .85, .95) * uDirt);`
      : `
        vec2 q = abs(vFace.x) > abs(vFace.z) ? vOwn.zy : vOwn.xy;
        vec3 a = texture2D(uGrime, q / vec2(9.7, 13.1)).rgb, b = texture2D(uGrime, q / vec2(1.3, 11.)).rgb;    // the second is stretched into rain streaks
        diffuseColor.rgb *= 1. + ((a.r - .5) * .35 + (b.g - .5) * .30 * step(abs(vFace.y), .5)) * uDirt;`}
        float shelter = smoothstep(.05, .75, vDirt.r);
        diffuseColor.rgb *= mix(vec3(1.), vec3(.60, .55, .49), shelter * uDirt);             // soot and dust gather in corners
        diffuseColor.rgb = mix(diffuseColor.rgb, uLevel * uLevel * (.35 + .65 * dot(diffuseColor.rgb, vec3(.6))), uEvidence);
      }`);
    soften(s, 'vBake.rgb * vBake.rgb * uBake', 'vBake.a');
  };
  m.customProgramCacheKey = () => (ground ? 'g' : 'w') + (moves ? 'm' : '');
  return m;
}

/* ---- walking ---- */
let walk, views, evidence, names, sun, crowd;
const pos = { x: 0, y: 0, z: 0 }, look = { yaw: 0, pitch: 0 }, keys = new Set();
let mode = 'intro', viewIndex = 0, inspect = false, lift = 0, wanted = true;

const crossings = (ring, x, y) => { let c = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [ax, ay] = ring[i], [bx, by] = ring[j]; if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) c = !c; } return c; };
const within = (p, x, y) => crossings(p.outer, x, y) && !p.holes.some(h => crossings(h, x, y));
function groundAt(x, y) {
  const g = walk.ground, i = Math.min(Math.max((x - g[0][0]) / 5, 0), g.length - 1.001), k = Math.floor(i);
  return g[k][1] + (g[k + 1][1] - g[k][1]) * (i - k) + (walk.pavement.some(p => within(p, x, y)) ? walk.step : 0);
}
function pushOut(p) {
  for (let round = 0; round < 4; round++) {
    let moved = false;
    for (const s of walk.solid) for (const ring of [s.outer, ...s.holes]) {
      let best = 1e9, bx = 0, by = 0;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [ax, ay] = ring[j], [cx, cy] = ring[i], dx = cx - ax, dy = cy - ay, t = Math.min(1, Math.max(0, ((p.x - ax) * dx + (p.y - ay) * dy) / (dx * dx + dy * dy || 1)));
        const qx = ax + t * dx, qy = ay + t * dy, d = Math.hypot(p.x - qx, p.y - qy);
        if (d < best) { best = d; bx = qx; by = qy; }
      }
      const inside = within(s, p.x, p.y);
      if (best < RADIUS || inside) {
        const sg = inside ? -1 : 1, d = best || 1e-4;
        const k = (inside ? RADIUS + best : RADIUS - best) + 1e-4;
        p.x += sg * (p.x - bx) / d * k; p.y += sg * (p.y - by) / d * k; moved = true;
      }
    }
    for (const [cx, cy, r] of walk.round) { const d = Math.hypot(p.x - cx, p.y - cy) || 1e-4, k = r + RADIUS - d; if (k > 0) { p.x += (p.x - cx) / d * k; p.y += (p.y - cy) / d * k; moved = true; } }
    if (!moved) break;
  }
  const [x0, y0, x1, y1] = walk.bounds;
  p.x = Math.min(x1, Math.max(x0, p.x)); p.y = Math.min(y1, Math.max(y0, p.y));
}
function step(dt) {
  const f = (keys.has('KeyW') || keys.has('ArrowUp')) - (keys.has('KeyS') || keys.has('ArrowDown')), r = (keys.has('KeyD') || keys.has('ArrowRight')) - (keys.has('KeyA') || keys.has('ArrowLeft'));
  if (f || r) {
    const v = (keys.has('ShiftLeft') || keys.has('ShiftRight') ? 6.5 : 2.3) * dt / Math.hypot(f, r), c = Math.cos(look.yaw), s = Math.sin(look.yaw);
    const dx = (c * f + s * r) * v, dy = (s * f - c * r) * v, n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / .12));
    for (let i = 0; i < n; i++) { pos.x += dx / n; pos.y += dy / n; if (crowd?.on) crowd.block(pos); pushOut(pos); }
  }
  const g = groundAt(pos.x, pos.y);
  pos.z += (g - pos.z) * Math.min(1, dt * 14);
}
function eye() {
  camera.position.copy(world(pos.x, pos.y, pos.z + EYE + lift));
  const c = Math.cos(look.pitch);
  camera.lookAt(camera.position.clone().add(world(Math.cos(look.yaw) * c, Math.sin(look.yaw) * c, Math.sin(look.pitch))));
}

/* The sharp shadow map covers the area round the walker and is redrawn only after some distance. */
const lamp = new THREE.DirectionalLight(0xffffff, 1), shadowAt = new THREE.Vector3(1e9, 0, 0);
function moveShadow(force) {
  const at = camera.position.clone().setY(0);
  if (!force && at.distanceTo(shadowAt) < 9) return;
  shadowAt.copy(at);
  lamp.target.position.copy(at); lamp.position.copy(at).addScaledVector(sun, 260);
  lamp.target.updateMatrixWorld(); lamp.updateMatrixWorld();
  renderer.shadowMap.needsUpdate = true;
}

/* ---- comparing with 1906 ---- */
let veiled = [];
function stand(v) {
  for (const o of veiled) o.visible = true;                          // some photographs were taken from inside a building
  veiled = v?.hide ? things.filter(o => v.hide.includes(o.userData.key[0])) : []; for (const o of veiled) o.visible = false;
  if (!v) return;
  const R = v.R, W = innerWidth, H = innerHeight, [w, h] = v.size;
  camera.position.copy(world(...v.centre));
  const dir = world(...R[2]), up = world(...R[1]).negate();
  camera.up.copy(up); camera.lookAt(camera.position.clone().add(dir)); camera.up.set(0, 1, 0);
  const vh = Math.max(h, w * H / W), vw = vh * W / H;
  camera.fov = 2 * Math.atan(vh / 2 / v.focal) * 180 / Math.PI; camera.aspect = vw / vh;
  camera.setViewOffset(vw, vh, (w - vw) / 2 - v.pp[0] + vw / 2, (h - vh) / 2 - v.pp[1] + vh / 2, vw, vh);
  camera.updateProjectionMatrix();
  const k = H / vh, im = $('then');
  if (v.image) { im.src = S + v.image; Object.assign(im.style, { width: w * k + 'px', height: h * k + 'px', left: (W - w * k) / 2 + 'px', top: (H - h * k) / 2 + 'px', opacity: $('mix').value / 100 }); $('label').textContent = v.label; }
  moveShadow(true);
}
function setMode(m) {
  mode = m;
  const cmp = m === 'compare';
  $('intro').hidden = m !== 'intro'; $('then').hidden = $('bar').hidden = !cmp; $('hint').hidden = m === 'intro' || cmp; $('dot').hidden = m !== 'walk';
  if (crowd) crowd.on = cmp ? false : wanted; if (cmp) { document.exitPointerLock?.(); stand(views.compare[viewIndex]); } else { stand(null); camera.clearViewOffset(); camera.fov = 62; resize(); }
  $('hint').textContent = 'E: evidence   P: people on or off   C: compare with 1906   Esc: menu';
}
function resize() {
  renderer.setSize(innerWidth, innerHeight);
  if (mode === 'compare') return stand(views.compare[viewIndex]);
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
}

/* ---- evidence view ---- */
const ray = new THREE.Raycaster(), things = [];
const titles = { shaft: 'Main floors', crown: 'Upper floors and cornice', dome: 'Dome and lantern', base: 'Lower floors', entrance: 'Entrance', doorway: 'Doors', shopfronts: 'Shop fronts', ornament: 'Carved ornament',
  west_side: 'West wall', south_side: 'Rear wall', blinds: 'Window blinds', signs: 'Signs', boards: 'Shop name', shop_names: 'Shop name', front: 'Front', lower: 'Lower floors', side: 'Side and back walls', roof: 'Roof', awnings: 'Awnings', shed: 'Covered walkway', fire_escape: 'Fire escape', cable_car: 'Cable car', wagons: 'Wagon', motor: 'Motor car', axle0: 'Wheels', axle1: 'Wheels', people: 'Someone passing', horses: 'Horse', island: 'Traffic island', fountain: "Lotta's Fountain", wire_poles: 'Telegraph poles', far_street: 'Distant street', ferry: 'Ferry Building', paving: 'Paving', tracks: 'Cable-car tracks', kerbs: 'Kerbs', posts: 'Lamps, clock and poles' };
function explain() {
  if (!inspect || mode === 'intro') return;
  ray.setFromCamera(new THREE.Vector2(), camera);
  let hit = ray.intersectObjects(things, false)[0]; const box = $('what'), who = crowd?.on ? crowd.hit(ray.ray.origin, ray.ray.direction) : null;
  if (who && (!hit || who[0] < hit.distance)) hit = { object: { userData: { key: ['crowd', '', who[1]] } } };
  if (!hit) { box.textContent = 'Point the dot at something to see how it is known.'; return; }
  const [set, , part] = hit.object.userData.key, e = evidence[set + '|' + part];
  box.replaceChildren(Object.assign(document.createElement('b'), { textContent: `${names[set]}: ${(titles[part] || part).toLowerCase()}` }), document.createTextNode(LEVELS[e.level][1] + '. ' + e.note));
  if (e.sources?.length) box.append(Object.assign(document.createElement('div'), { className: 'dim', textContent: 'Sources: ' + e.sources.join('; ') }));
}

/* ---- start ---- */
async function start() {
  const hdr = f => new HDRLoader().loadAsync(S + f).then(t => { t.mapping = THREE.EquirectangularReflectionMapping; return t; });
  const [glb, skyView, skyLight, light, grime, w, v, e, nm] = await Promise.all([new GLTFLoader().loadAsync(S + 'scene.glb'), hdr('textures/sky_view.hdr'), hdr('textures/sky_light.hdr'), json('light.json'),
    new THREE.TextureLoader().loadAsync(S + 'textures/grime.png'), json('walk.json'), json('views.json'), json('evidence.json'), json('names.json')]);
  walk = w; views = v; evidence = e; names = nm;
  grime.wrapS = grime.wrapT = THREE.RepeatWrapping; shared.uGrime.value = grime; shared.uBake.value = light.bake_scale * 1.45; shared.uOpen.value = light.sky_light;      // a little brighter in the shade, as eyes adapt
  scene.background = skyView;
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromEquirectangular(skyLight).texture;
  scene.fog = new THREE.FogExp2(new THREE.Color(.62, .68, .74), .00062);
  sun = world(...light.sun).normalize();
  lamp.color.setRGB(...light.sun_light); lamp.castShadow = true;
  Object.assign(lamp.shadow.camera, { left: -52, right: 52, top: 52, bottom: -52, near: 1, far: 460 });
  lamp.shadow.mapSize.set(4096, 4096); lamp.shadow.radius = 1.6; lamp.shadow.bias = -0.00004; lamp.shadow.normalBias = 0.055;
  scene.add(lamp, lamp.target);
  glb.scene.updateMatrixWorld(true);
  const cache = {};
  glb.scene.traverse(o => {
    if (!o.isMesh) return;
    const key = o.name.includes('|') ? o.name.split('|') : o.parent.name.split('|'), lv = evidence[key[0] + '|' + key[2]].level;
    o.userData.key = key; o.castShadow = !['paving', 'tracks', 'kerbs'].includes(key[2]) && !key[0].startsWith('go-'); o.receiveShadow = true;
    const moves = key[0].startsWith('go-');
    o.material = cache[key[1] + lv + moves] ??= dress(o.material, key[1], lv, moves);
    things.push(o);
  });
  scene.add(glb.scene);
  [pos.x, pos.y] = walk.start; look.yaw = walk.start[2] * Math.PI / 180; look.pitch = .27; pos.z = groundAt(pos.x, pos.y);
  resize(); eye(); moveShadow(true);
  // windows should mirror the street, not an empty sky: photograph the scene once from the middle of the road
  const cubeT = new THREE.WebGLCubeRenderTarget(256, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }), cube = new THREE.CubeCamera(.1, 800, cubeT);
  cube.position.copy(world(-40, -4, 4)); renderer.toneMapping = THREE.NoToneMapping; cube.update(renderer, scene); renderer.toneMapping = THREE.CustomToneMapping;
  scene.environment = pm.fromCubemap(cubeT.texture).texture;
  crowd = await makeCrowd({ S, json, walk, groundAt, scene, things, shared, sun, soften, level: LEVELS.inferred[0] });
  crowd.settle(null);
  $('key').replaceChildren(...Object.values(LEVELS).map(([c, t]) => { const li = document.createElement('li'), i = document.createElement('i'); i.style.background = c; li.append(i, t); return li; }));
  $('go').disabled = false; $('go').textContent = 'Start walking'; $('go').focus();
  wire(); fromQuery();
  renderer.setAnimationLoop(frame);
}
let last = 0, slow = 0, ratio = Math.min(devicePixelRatio, 1.5), tick = 0;
renderer.setPixelRatio(ratio);
const stats = { frames: 0, since: 0, fps: 0 };
function frame(t) {
  const dt = Math.min(.05, (t - last) / 1000 || 0); 
  stats.frames++; if (t - stats.since > 1000) { stats.fps = stats.frames * 1000 / (t - stats.since); stats.frames = 0; stats.since = t;
    if (mode === 'walk' && !query.has('shot')) { slow = stats.fps < 40 ? slow + 1 : 0; if (slow > 2 && ratio > .75) { ratio -= .25; renderer.setPixelRatio(ratio); slow = 0; } } }
  last = t;
  if (mode === 'walk') { step(dt); eye(); moveShadow(); }
  if (crowd.on) { const at = { x: camera.position.x, y: -camera.position.z }; if (mode === 'walk') crowd.step(dt, pos); else if (mode === 'intro') crowd.step(dt, null); crowd.draw(at); crowd.shadows(renderer, at); }
  if (++tick % 12 === 0) explain();
  renderer.render(scene, camera);
}
function wire() {
  addEventListener('resize', resize);
  const el = renderer.domElement, lock = () => { try { el.requestPointerLock()?.catch?.(() => {}); } catch {} };
  $('go').onclick = () => { setMode('walk'); el.focus(); lock(); };
  el.onclick = () => { if (mode === 'walk' && !document.pointerLockElement) lock(); };
  let locked = false;
  document.addEventListener('pointerlockchange', () => { const now = !!document.pointerLockElement; if (locked && !now && mode === 'walk') { keys.clear(); setMode('intro'); $('go').textContent = 'Keep walking'; $('go').focus(); } locked = now; });
  addEventListener('mousemove', m => { if (!locked || mode !== 'walk') return; look.yaw -= m.movementX * .0021; look.pitch = Math.max(-1.45, Math.min(1.5, look.pitch - m.movementY * .0021)); });
  addEventListener('keydown', k => {
    if (k.metaKey || k.ctrlKey || k.altKey) return;
    if (k.code === 'KeyE' && !k.repeat && mode !== 'intro') { inspect = !inspect; shared.uEvidence.value = inspect ? .82 : 0; $('evidence').hidden = !inspect; }
    else if (k.code === 'KeyP' && !k.repeat && mode !== 'intro') crowd.on = wanted = !crowd.on;
    else if (k.code === 'KeyC' && !k.repeat && mode !== 'intro' && views.compare.length) { if (mode === 'compare') { setMode('walk'); lock(); } else setMode('compare'); }
    else if (mode === 'compare' && /Arrow(Left|Right)/.test(k.code) && k.target !== $('mix')) { viewIndex = (viewIndex + (k.code === 'ArrowRight' ? 1 : views.compare.length - 1)) % views.compare.length; stand(views.compare[viewIndex]); }
    else if (mode === 'compare' && k.code === 'Escape') setMode('walk');
    else if (mode === 'walk') { keys.add(k.code); if (/Arrow|Space/.test(k.code)) k.preventDefault(); }
  });
  addEventListener('keyup', k => keys.delete(k.code));
  addEventListener('blur', () => keys.clear());
  $('mix').oninput = () => { $('then').style.opacity = $('mix').value / 100; };
}
/* Fixed views for checking the result: ?shot&view=NAME[&evidence][&bare][&hide=ID,ID]. 'bare' hides the invented people and vehicles, 'hide' any building. */
function fromQuery() {
  const n = query.get('view'); if (!n) return;
  const v = [...views.compare, ...views.eye, ...views.check].find(q => q.name === n); if (!v) return;
  setMode('walk'); mode = 'still'; for (const id of ['hint', 'dot']) $(id).hidden = true;
  stand({ ...v, image: null });
  const gone = (query.get('hide') || '').split(',');
  for (const o of things) if (gone.includes(o.userData.key[0])) o.visible = false;
  if (query.has('bare')) crowd.on = false;
  if (query.has('evidence')) shared.uEvidence.value = .82;
}
window.chronos = { THREE, world, eye, moveShadow, pos, look, keys, stats, groundAt, pushOut, renderer, camera, setMode, get mode() { return mode; }, get walk() { return walk; }, get crowd() { return crowd; }, explain, step, scene };
start().then(() => { document.body.dataset.ready = '1'; }).catch(err => { $('go').textContent = 'Could not load'; console.error(err); $('go').insertAdjacentHTML('afterend', '<p class="dim" id="err"></p>'); $('err').textContent = err.message; document.body.dataset.ready = 'error'; });
