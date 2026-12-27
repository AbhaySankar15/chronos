// Passers-by, horses and vehicles. Everything here is invented life for a measured street: hide it with P, or with &bare in a picture address.
// Figures come as meshes with their steps worked out beforehand (scripts/scene/people.py); the graphics card blends between steps.
import * as THREE from 'three';

const world = (x, y, z) => new THREE.Vector3(x, z, -y);
const FAR = 250, NEAR = 11, MID = 42, SHADE = 44;                        // metres: draw people, draw them finely, draw them fairly finely, give them sharp shadows
const LOOP = [-425, 425], WALK = [-262, 214];

/* ---- sharp moving shadows: how near the sun the topmost figure is, seen from the sun, redrawn every frame ---- */
export const SHADE_GLSL = `
  uniform sampler2D uCrowd; uniform mat4 uCrowdMatrix; uniform vec3 uCrowdSun; uniform float uCrowdOn;
  float crowdShade(vec3 at, vec3 n) {
    if (uCrowdOn < .5) return 1.;
    at += n * .035;
    vec3 q = (uCrowdMatrix * vec4(at, 1.)).xyz * .5 + .5;
    if (min(q.x, q.y) < .002 || max(q.x, q.y) > .998) return 1.;
    float d = dot(at, uCrowdSun) + 500.045; vec2 t = q.xy * 2048. - .5, f = fract(t), c = (floor(t) + .5) / 2048., e = vec2(1. / 2048., 0.);
    float s = mix(mix(step(d, texture2D(uCrowd, c).r), step(d, texture2D(uCrowd, c + e.xy).r), f.x), mix(step(d, texture2D(uCrowd, c + e.yx).r), step(d, texture2D(uCrowd, c + e.xx).r), f.x), f.y);
    return 1. - s;
  }`;
const flat = new THREE.DataTexture(new Float32Array(4), 1, 1, THREE.RGBAFormat, THREE.FloatType); flat.needsUpdate = true;
export const crowdUniforms = { uCrowd: { value: flat }, uCrowdMatrix: { value: new THREE.Matrix4() }, uCrowdSun: { value: new THREE.Vector3(0, 1, 0) }, uCrowdOn: { value: 0 } };

/* ---- clothes: dark suits and skirts are what the film and the 1905 photograph show; exact colours are guesses ---- */
const hex = h => new THREE.Color(h);
const SKIN = ['#c99a7c', '#d2a385', '#bd8a6b', '#c8967a', '#a87555', '#8a5a3e', '#d6ac90', '#b88a63'], HAIR = ['#2a1d15', '#3b281a', '#17120f', '#5a3f28', '#6e5136', '#8d8880', '#241a14'];
const SUIT = ['#1d1d21', '#23252b', '#2a2a2c', '#1a1e28', '#33302c', '#3d352c', '#2b241d', '#45443f', '#54504a', '#6a5f4d', '#16161a', '#24262a'], HAT = ['#111113', '#16151a', '#1a1713', '#2c241b', '#4a4237', '#141416'];
const SKIRT = ['#17171b', '#1f2430', '#2c2621', '#2f3032', '#1f2a24', '#35211f', '#4a463f', '#1b1b20'], BLOUSE = ['#e2ddcf', '#d9d2c0', '#e6e4dc', '#c9c6c2'], TIE = ['#4a1a1a', '#1c2a40', '#2f2f2f', '#3a4a2f', '#6a5a2a', '#1a1a1a'];
const TRIM = ['#6d2430', '#2c4a5a', '#d8cfb8', '#3a5a3a', '#8a7a3a', '#5a3a5a', '#c0b0a0'], HORSE = [['#3f2314', '#14100d'], ['#2a1a10', '#0f0c0a'], ['#5a2f17', '#4a2a16'], ['#1b1714', '#0e0c0b'], ['#8f8a82', '#6a665f'], ['#6a4a2c', '#2a1f16'], ['#4a2a18', '#14100d']];
// one woman in eight among the people clear enough to judge in the 1905 photograph; a few more here, as the film shows more on the pavements
const MIX = [['clerk', 23], ['suit', 22], ['worker', 17], ['driver', 5], ['overcoat', 9], ['elder', 4], ['lady', 8], ['blouse', 4], ['matron', 5], ['boy', 4]], RIDERS = ['clerk', 'suit', 'driver', 'suit', 'clerk'];

export async function makeCrowd({ S, json, walk, groundAt, scene, things, shared, sun, soften, level, grime }) {
  const [doc, bin] = await Promise.all([json('people.json'), fetch(S + 'people.bin').then(r => r.arrayBuffer())]);
  let seed = 1906; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, pick = a => a[Math.floor(rnd() * a.length)], span = (a, b) => a + (b - a) * rnd();

  /* the light that reaches the ground at each place, taken from the street's own baked light */
  const G = { x0: -266, y0: -116, w: 242, h: 116, c: 2 }, sums = new Float32Array(G.w * G.h * 5);
  for (const o of things) if (o.userData.key[0] === 'street') {
    const p = o.geometry.attributes.position, b = o.geometry.attributes._bake, n = o.geometry.attributes.normal;
    for (let i = 0; i < p.count; i++) if (n.getY(i) > .9 && p.getY(i) < 1.2) {
      const u = Math.floor((p.getX(i) - G.x0) / G.c), v = Math.floor((-p.getZ(i) - G.y0) / G.c);
      if (u < 0 || v < 0 || u >= G.w || v >= G.h) continue;
      const k = (v * G.w + u) * 5; sums[k] += b.getX(i) ** 2; sums[k + 1] += b.getY(i) ** 2; sums[k + 2] += b.getZ(i) ** 2; sums[k + 3] += b.getW(i); sums[k + 4]++;
    }
  }
  const mean = [0, 0, 0, 0, 0]; for (let i = 0; i < sums.length; i++) mean[i % 5] += sums[i];
  const LIGHT = [0, 0, 0, 0];
  function lightAt(x, y) {
    const u = Math.floor((x - G.x0) / G.c), v = Math.floor((y - G.y0) / G.c); let n = 0; LIGHT.fill(0);
    for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) { const p = u + a, q = v + b; if (p < 0 || q < 0 || p >= G.w || q >= G.h) continue; const k = (q * G.w + p) * 5; for (let i = 0; i < 4; i++) LIGHT[i] += sums[k + i]; n += sums[k + 4]; }
    for (let i = 0; i < 4; i++) LIGHT[i] = n ? LIGHT[i] / n : mean[i] / mean[4];
    return LIGHT;
  }

  /* one row of colours for each figure */
  const ROWS = 720, colours = new Float32Array(ROWS * 8 * 4); let rows = 0;
  const palette = c => { const r = rows++ % ROWS; c.forEach((q, i) => colours.set([q.r, q.g, q.b, 1], (r * 8 + i) * 4)); return r; };
  function dressUp(kind) {
    const tone = c => { const q = hex(c), k = span(.8, 1.2); return q.multiplyScalar(k); };
    if (kind === 'horse') { const [a, b] = pick(HORSE); return palette([tone(a), hex(b), hex(b), hex(b), hex('#d8d0c0'), hex('#1a1410'), hex('#1c1510'), hex('#8a6a2a')]); }
    const skin = tone(pick(SKIN)), hair = hex(kind === 'elder' || (kind === 'matron' && rnd() < .5) ? '#9a958c' : pick(HAIR)), shoes = hex('#120f0d');
    if (['lady', 'blouse', 'matron'].includes(kind)) { const s = tone(pick(SKIRT)); return palette([skin, hair, kind === 'blouse' ? hex(pick(BLOUSE)) : rnd() < .6 ? s.clone() : tone(pick(SKIRT)), s, hex('#ddd6c6'), rnd() < .3 ? hex('#b8a888') : tone(pick(HAT)), shoes, hex(pick(TRIM))]); }
    if (kind === 'carman' || kind === 'police') { const c = tone('#161a26'); return palette([skin, hair, c, c.clone(), hex('#d6d1c4'), hex('#12151e'), shoes, hex('#a08748')]); }
    const c = tone(pick(SUIT)); return palette([skin, hair, c, rnd() < .6 ? c.clone() : tone(pick(SUIT)), hex(['worker', 'driver'].includes(kind) ? '#a8a298' : '#d6d1c4'), tone(pick(HAT)), shoes, kind === 'worker' ? hex('#5a4630') : hex(pick(TIE))]);
  }
  const paletteT = new THREE.DataTexture(colours, 8, ROWS, THREE.RGBAFormat, THREE.FloatType);

  /* ---- drawing ---- */
  const holder = new THREE.Group(); scene.add(holder);
  const casters = [], packs = {};
  const depthPlain = depthMaterial(''), CAP = 330;
  function depthMaterial(moving) {
    return new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { uSun: crowdUniforms.uCrowdSun, ...(moving || {}) },
      vertexShader: (moving ? 'attribute vec4 aClip; uniform sampler2D uPlace;' : '') + `uniform vec3 uSun; varying float vD;
        void main() { ${moving ? `vec3 p = mix(texelFetch(uPlace, ivec2(gl_VertexID, int(aClip.x)), 0).xyz, texelFetch(uPlace, ivec2(gl_VertexID, int(aClip.y)), 0).xyz, aClip.z); vec4 w = modelMatrix * instanceMatrix * vec4(p, 1.);` : 'vec4 w = modelMatrix * vec4(position, 1.);'}
          vD = dot(w.xyz, uSun) + 500.; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: 'varying float vD; void main() { gl_FragColor = vec4(vD, 0., 0., 1.); }' });
  }
  for (const [name, both] of Object.entries(doc.kinds)) for (const [lod, m] of Object.entries(both)) {
    const n = m.corners, f = m.frames, P = new Int16Array(bin, m.place[0], m.place[1]), N = new Int8Array(bin, m.normal[0], m.normal[1]), L = new Uint8Array(bin, m.look[0], m.look[1]);
    const place = new Float32Array(n * f * 4), turn = new Float32Array(n * f * 4), rest = new Float32Array(n * 3), look = new Uint8Array(n * 4), s0 = m.clips.stand[0] * n * 3;
    for (let i = 0; i < n * f; i++) {                                    // street axes to screen axes
      place[i * 4] = P[i * 3] * doc.scale; place[i * 4 + 1] = P[i * 3 + 2] * doc.scale; place[i * 4 + 2] = -P[i * 3 + 1] * doc.scale; place[i * 4 + 3] = 1;
      turn[i * 4] = N[i * 3] / 127; turn[i * 4 + 1] = N[i * 3 + 2] / 127; turn[i * 4 + 2] = -N[i * 3 + 1] / 127;
    }
    for (let i = 0; i < n; i++) { rest[i * 3] = P[s0 + i * 3] * doc.scale; rest[i * 3 + 1] = P[s0 + i * 3 + 2] * doc.scale; rest[i * 3 + 2] = -P[s0 + i * 3 + 1] * doc.scale; look.set(L.subarray(i * 3, i * 3 + 3), i * 4); }
    const tex = a => { const t = new THREE.DataTexture(a, n, f, THREE.RGBAFormat, THREE.FloatType); t.needsUpdate = true; return t; };
    const g = new THREE.BufferGeometry();
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(bin.slice(m.index[0], m.index[0] + m.index[1] * 2)), 1));
    g.setAttribute('position', new THREE.BufferAttribute(rest, 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('aLook', new THREE.BufferAttribute(look, 4));
    const clip = new THREE.InstancedBufferAttribute(new Float32Array(CAP * 4), 4).setUsage(THREE.DynamicDrawUsage), light = new THREE.InstancedBufferAttribute(new Float32Array(CAP * 4), 4).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('aClip', clip); g.setAttribute('aLight', light);
    const own = { uPlace: { value: tex(place) }, uTurn: { value: tex(turn) }, uPalette: { value: paletteT }, uLevel: { value: new THREE.Color(level) }, uStep: { value: n > 3000 ? 1 : 0 } };
    const mat = new THREE.MeshStandardMaterial({ roughness: .85, side: THREE.DoubleSide });
    mat.onBeforeCompile = s => {
      Object.assign(s.uniforms, shared, crowdUniforms, own);
      s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
        attribute vec4 aClip, aLight, aLook; uniform sampler2D uPlace, uTurn, uPalette;
        varying vec3 vTint, vSoft, vAt, vRest, vFace; varying float vSun, vZone;`)
        .replace('#include <beginnormal_vertex>', `ivec2 fa = ivec2(gl_VertexID, int(aClip.x)), fb = ivec2(gl_VertexID, int(aClip.y));
          vec3 objectNormal = normalize(mix(texelFetch(uTurn, fa, 0).xyz, texelFetch(uTurn, fb, 0).xyz, aClip.z) + vec3(0., 1e-5, 0.));`)
        .replace('#include <begin_vertex>', `vec3 transformed = mix(texelFetch(uPlace, fa, 0).xyz, texelFetch(uPlace, fb, 0).xyz, aClip.z);
          vAt = (modelMatrix * instanceMatrix * vec4(transformed, 1.)).xyz; vFace = normalize(mat3(instanceMatrix) * objectNormal); vRest = position; vZone = aLook.x; vSun = aLight.a;
          vTint = texelFetch(uPalette, ivec2(int(aLook.x + .5), int(aClip.w)), 0).rgb * aLook.y / 200.;
          vSoft = aLight.rgb * (.62 + .38 * vFace.y) * aLook.z / 255.;`);
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        varying vec3 vTint, vSoft, vAt, vRest, vFace; varying float vSun, vZone; uniform float uEvidence, uBake, uOpen; uniform vec3 uLevel; uniform sampler2D uGrime; ${SHADE_GLSL}`)
        .replace('#include <map_fragment>', `
          vec2 q = vRest.xy + vRest.zy * vec2(.7, .3);
          vec3 a = texture2D(uGrime, q * vec2(2.1, .8)).rgb, b = texture2D(uGrime, q * 7.).rgb;                 // cloth is never perfectly even
          float cloth = step(1.5, vZone);
          diffuseColor.rgb = vTint * (1. + ((a.r - .5) * .55 + (b.g - .5) * .35) * mix(.25, 1., cloth));
          diffuseColor.rgb = mix(diffuseColor.rgb, uLevel * uLevel * (.35 + .65 * dot(diffuseColor.rgb, vec3(.6))), uEvidence);`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vZone > 5.5 && vZone < 6.5 ? .42 : vZone < .5 ? .62 : .92;');
      soften(s, 'vSoft * uBake', 'vSun');
    };
    mat.customProgramCacheKey = () => 'crowd';
    const mesh = new THREE.InstancedMesh(g, mat, CAP);
    mesh.frustumCulled = false; mesh.receiveShadow = true; mesh.count = 0; mesh.layers.enable(1); mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    holder.add(mesh); casters.push([mesh, depthMaterial({ uPlace: own.uPlace })]);
    (packs[name] ??= {})[lod] = { mesh, clip, light, m, near: 0 };
  }
  /* a soft dark patch where feet, hooves and wheels meet the ground */
  const cv = document.createElement('canvas'); cv.width = cv.height = 64; const cx = cv.getContext('2d'), gr = cx.createRadialGradient(32, 32, 2, 32, 32, 32);
  for (const [t, a] of [[0, .85], [.35, .55], [.7, .16], [1, 0]]) gr.addColorStop(t, `rgba(0,0,0,${a})`); cx.fillStyle = gr; cx.fillRect(0, 0, 64, 64);
  const patches = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false, opacity: .62, toneMapped: false }), 500);
  patches.frustumCulled = false; patches.renderOrder = 2; holder.add(patches);

  /* ---- vehicles: move the pieces of each kind into a group whose origin is the middle of the vehicle on the ground ---- */
  const kinds = {};
  for (const [name, v] of Object.entries(walk.traffic)) {
    const g = new THREE.Group(), home = world(...v.home), pivots = v.axles.map(([u, r]) => { const p = new THREE.Group(); p.position.set(u, r, 0); p.name = 'axle'; g.add(p); return p; });
    for (let i = things.length - 1; i >= 0; i--) if (things[i].userData.key[0] === name) {
      const o = things[i], a = /^axle(\d)$/.exec(o.userData.key[2]); things.splice(i, 1);
      o.position.copy(home).negate(); o.castShadow = false; o.layers.enable(1);
      if (a) { o.position.sub(pivots[+a[1]].position); pivots[+a[1]].add(o); } else g.add(o);
    }
    kinds[name] = { ...v, g };
  }
  const movers = [], people = [];
  function addVehicle(kind, x, dir, speed, lane) {
    const k = kinds[kind], g = k.g.clone(true), v = { kind, k, g, x, dir, lane, y: 0, h: dir > 0 ? 0 : Math.PI, v: speed, want: speed, gone: rnd() * 9, dwell: 0, last: null, pivots: g.children.filter(c => c.name === 'axle'), phase: rnd(), team: k.horses.map(() => ({ pal: dressUp('horse'), off: rnd() * .3 })), riders: [] };
    for (const [u, w, z, a, who] of k.riders) if (who !== 'any' || rnd() < .72) { const n = who === 'driver' ? pick(['driver', 'driver', 'suit']) : who === 'stand' ? 'carman' : pick(RIDERS); v.riders.push({ u, w, z, a: a * Math.PI / 180, kind: n, pal: dressUp(n), clip: who === 'stand' ? 'stand' : 'sit', size: span(.96, 1.04) }); }
    g.traverse(o => { if (o.isMesh) { things.push(o); casters.push([o, depthPlain]); } });
    holder.add(g); movers.push(v);
  }
  const len = LOOP[1] - LOOP[0];
  for (let i = 0; i < 5; i++) { addVehicle(i % 2 ? 'go-car34' : 'go-car61', LOOP[0] + len * (i + .32 + rnd() * .25) / 5, -1, 3.7, 0); addVehicle('go-car117', LOOP[0] + len * (i + .5 + rnd() * .25) / 5, 1, 3.7, 0); }
  const road = ['go-van', 'go-dray', 'go-express', 'go-buggy', 'go-motor', 'go-van', 'go-express', 'go-buggy', 'go-dray'], pace = { 'go-van': 2.7, 'go-dray': 1.7, 'go-express': 2.6, 'go-buggy': 3, 'go-motor': 4.2 };
  road.forEach((k, i) => { addVehicle(k, LOOP[0] + len * (i + rnd() * .5) / road.length, 1, pace[k], 1); addVehicle(road[(i + 4) % road.length], LOOP[0] + len * (i + rnd() * .5) / road.length, -1, pace[road[(i + 4) % road.length]], 1); });
  for (const [k, x, d] of [['go-express', -118, 1], ['go-van', -84, 1], ['go-dray', 74, 1], ['go-buggy', -58, -1], ['go-express', 58, -1], ['go-van', 124, -1], ['go-motor', -101, -1], ['go-buggy', -129, 1], ['go-van', -143, 1], ['go-dray', -153, 1], ['go-express', -171, 1]]) addVehicle(k, x, d, 0, 2);
  const sideways = v => {                                                // cable cars keep to their tracks; the rest pass the traffic island on its kerb side
    if (v.lane === 0) return v.dir > 0 ? -1.9 : 1.9;
    if (v.lane === 2) return v.dir > 0 ? -9.15 : 9.15;
    if (v.dir > 0) return -5.4;
    const t = Math.min(Math.max((v.x + 212) / 14, 0), Math.max(0, Math.min(1, (-143 - v.x) / 14))), s = Math.min(1, Math.max(0, t)); return 5.4 + 2.75 * s * s * (3 - 2 * s);
  };
  const STOPS = { 1: [-41, 128, -152], [-1]: [-8, 152, -128] };

  /* ---- people ---- */
  const SIDES = { 1: [11.9, 18.2], [-1]: [-17.5, -11.7] };
  function addPerson(o) {
    const kind = o.kind ?? (() => { let r = rnd() * MIX.reduce((a, b) => a + b[1], 0); for (const [k, w] of MIX) if ((r -= w) < 0) return k; return 'suit'; })();
    const p = { x: 0, y: 0, z: null, h: 0, v: 0, side: 1, dir: 1, want: span(1.12, 1.55) * (kind === 'elder' ? .7 : kind === 'matron' ? .8 : ['lady', 'blouse'].includes(kind) ? .87 : 1), phase: rnd(), idle: rnd() * 6.28, mode: 'along', lane: 0, size: span(.95, 1.05), next: span(20, 160), ...o, kind };
    p.pal = dressUp(kind); people.push(p); return p;
  }
  /* how far from the kerb the pavement is free, metre by metre, so that people walk round porches and columns */
  const inside = (g, x, y) => { let k = false; for (let i = 0, j = g.length - 1; i < g.length; j = i++) { const [a, b] = g[i], [d, e] = g[j]; if ((b > y) !== (e > y) && x < (d - a) * (y - b) / (e - b) + a) k = !k; } return k; };
  const room = {}; for (const s of [1, -1]) {
    const free = []; for (let x = WALK[0]; x <= WALK[1]; x++) { let y = 11.6; while (y < 18.4 && !walk.solid.some(o => inside(o.outer, x, s * (y + .45)))) y += .1; free.push(y); }
    room[s] = free.map((_, i) => Math.min(...free.slice(Math.max(0, i - 2), i + 3)));
  }
  const edge = p => (room[p.side][Math.min(room[p.side].length - 1, Math.max(0, Math.round(p.x - WALK[0])))]);
  const lane = s => { const [a, b] = SIDES[s]; return a + (b - a) * (.12 + .76 * rnd()); };
  const N = 230;                                                         // a third of them near Third Street and the shops west of it, where the 1905 photograph is busiest
  for (let i = 0; i < N; i++) { const side = i % 2 ? 1 : -1; addPerson({ x: i % 3 ? WALK[0] + (WALK[1] - WALK[0]) * ((i + rnd()) / N) : span(-190, 20), side, dir: rnd() < .5 ? 1 : -1, lane: lane(side) }); }
  for (const p of people) p.y = p.lane;
  for (let i = 0; i < 12; i++) { const p = addPerson({ x: span(-200, 200), y: span(-8, 8), mode: 'cross', side: rnd() < .5 ? 1 : -1 }); p.lane = lane(p.side); }
  const still = (x, y, h, o = {}) => addPerson({ x, y, h, mode: 'still', ...o });
  for (const [x, y] of [[-189, 5.2], [-185, 4.3], [-182, 5.7], [-179.5, 4.5], [-178.8, 5.4], [-175, 4.6], [-173, 5.6], [-167.5, 5.0]]) still(x, y, span(2.4, 4.2));   // waiting for a car on the traffic island, as in the film
  for (const [x, y, h] of [[-36.4, -12.2, .8], [-35.6, -11.6, 3.6], [-9.5, -12.6, 2.2], [-8.7, -12.0, 4.6], [-52, -12.1, 1.4], [2.6, 12.1, -1.9], [3.5, 12.6, -2.6], [44, 13.2, -2.2], [45, 12.5, 1.6], [-70, 17.6, 1.57], [-78, 12.3, -1.2], [-79, 12.7, -.3], [-109, -17.2, -1.57], [-96, -17.1, -1.5], [22, -16.6, -1.57], [84, 17.8, 1.5], [96, 12.2, -1.7], [97, 12.8, -2.4], [-126, 12.4, -1.4], [-131, -12.3, 1.2], [-130.1, -12.8, 2.6], [-150, -17.0, -1.6]]) still(x, y, h);
  for (const [x, y, h] of [[-62, 17.9, -1.5], [-41, -13, 1.2], [-119, 17.4, -1.6], [-88.5, -17.2, 1.55], [52, 17.6, -1.4], [12, -17.2, 1.5]]) still(x, y, h, { kind: 'reader' });
  for (const [x, y, h] of [[-34.6, -12.9, 1.3], [20.4, 10.4, -2.4], [-138.6, 13, -2]]) still(x, y, h, { kind: 'boy' });
  still(-34.2, -9.6, .9, { kind: 'police' });                          // helmet, buttons and star as in a film of 1903; that one stood here is a guess
  const posts = walk.round.map(([x, y, r]) => [x, y, r > 1 ? 3.1 : r]);

  function rect(v, x, y) { const c = Math.cos(v.h), s = Math.sin(v.h), dx = x - v.x, dy = y - v.y; return [dx * c + dy * s, dy * c - dx * s]; }
  /* keep the walker out of vehicles */
  function block(pos, r = .32) {
    for (const v of movers) {
      if (Math.abs(v.x - pos.x) > 8 || Math.abs(v.y - pos.y) > 3.5) continue;
      const [u, w] = rect(v, pos.x, pos.y), a = v.k.back - r, b = v.k.front + r, e = v.k.half + r;
      if (u <= a || u >= b || Math.abs(w) >= e) continue;
      const out = [[u - a, -1, 0], [b - u, 1, 0], [e - w, 0, 1], [e + w, 0, -1]].sort((p, q) => p[0] - q[0])[0], c = Math.cos(v.h), s = Math.sin(v.h), du = out[0] * out[1], dw = out[0] * out[2];
      pos.x += du * c - dw * s; pos.y += du * s + dw * c;
    }
  }
  const clearFor = p => !movers.some(v => { if (v.lane === 2) return false; const d = (p.x - v.x) * v.dir - v.k.front; return d > -v.k.front + v.k.back - .8 && d < 1.5 + v.v * 4.2 && Math.abs(v.y) < 10; });

  let clock = 0;
  function step(dt, me) {
    clock += dt;
    for (const v of movers) {
      if (v.lane === 2) { v.y = sideways(v); continue; }
      let gap = 60;                                                      // room ahead: other vehicles in the lane, people in the way, and the visitor
      for (const o of movers) if (o !== v && o.dir === v.dir && o.lane === v.lane) { let d = (o.x - v.x) * v.dir; if (d < 0) d += len; gap = Math.min(gap, d - v.k.front + o.k.back - 2.5); }
      const ahead = (x, y) => { const [u, w] = rect(v, x, y); if (u > 0 && u < v.k.front + 9 && Math.abs(w) < v.k.half + .45) gap = Math.min(gap, u - v.k.front - 1.4); };
      for (const p of people) if (p.mode === 'cross' && Math.abs(p.x - v.x) < 16) ahead(p.x, p.y);
      if (me) ahead(me.x, me.y);
      if (v.lane === 0) for (const s of STOPS[v.dir]) { const d = (s - v.x) * v.dir; if (d > -.3 && d < 14 && v.last !== s) { gap = Math.min(gap, d); if (d < .35 && v.v < .3) { v.dwell += dt; if (v.dwell > 6) { v.last = s; v.dwell = 0; } } } }
      const goal = Math.min(v.want, Math.max(0, gap) * .7);
      v.v += Math.max(-2.6 * dt, Math.min(.8 * dt, goal - v.v)); if (v.v < .02 && goal < .05) v.v = 0;
      v.x += v.dir * v.v * dt; v.gone += v.v * dt;
      if (v.x > LOOP[1]) { v.x -= len; v.last = null; } else if (v.x < LOOP[0]) { v.x += len; v.last = null; }
      const y0 = v.y = sideways(v); v.x += v.dir * .5; const y1 = sideways(v); v.x -= v.dir * .5;
      v.h = Math.atan2(y1 - y0, v.dir * .5);
    }
    for (const p of people) {
      const near = me ? Math.hypot(p.x - me.x, p.y - me.y) : 99;
      if (p.mode === 'still') { p.idle += dt; if (near < .62) { p.x += (p.x - me.x) / near * (.62 - near); p.y += (p.y - me.y) / near * (.62 - near); } continue; }
      const far = edge(p), lo = p.side > 0 ? SIDES[1][0] : Math.max(SIDES[-1][0], -far), hi = p.side > 0 ? Math.min(SIDES[1][1], far) : SIDES[-1][1];
      let gx = p.dir, gy = Math.max(-.55, Math.min(.55, (Math.min(hi, Math.max(lo, p.lane)) - p.y) * .5)), pace_ = p.want;
      if (p.mode === 'cross') { const d = p.lane - p.y; gx = p.dir * .22; gy = Math.sign(d); if (Math.abs(p.y) > 9.4 && Math.abs(p.y) < 11.6 && Math.abs(d) > 5 && !clearFor(p)) pace_ = 0; else pace_ = p.want * 1.12; if (Math.abs(d) < .5) { p.mode = 'along'; p.next = span(40, 220); } }
      else if ((p.next -= p.v * dt) < 0) { p.next = span(60, 240); if (rnd() < .45 && Math.abs(p.x) < 200 && !(p.x > -46 && p.x < -10 && false)) { p.mode = 'cross'; p.side = -p.side; p.lane = lane(p.side); } else p.lane = lane(p.side); }
      const l = Math.hypot(gx, gy) || 1; gx /= l; gy /= l;
      let sx = 0, sy = 0, slow = 1;                                      // step round whoever or whatever is ahead
      const dodge = (x, y, r, w) => {
        const dx = x - p.x, dy = y - p.y, d = Math.hypot(dx, dy); if (d > 2.6 + r || d < 1e-4) return;
        const f = dx * gx + dy * gy, s = dy * gx - dx * gy, room = r + .34;
        if (f > 0 && Math.abs(s) < room + .25) { const k = (s > 0 ? -1 : 1) * (1 - (d - r) / 2.6) * w; sx -= gy * k; sy += gx * k; if (f < room + .35 && Math.abs(s) < room * .7) slow = Math.min(slow, .35); }
        if (d < room) { p.x -= dx / d * (room - d) * Math.min(1, 8 * dt); p.y -= dy / d * (room - d) * Math.min(1, 8 * dt); }
      };
      for (const q of people) if (q !== p && Math.abs(q.x - p.x) < 2.9 && Math.abs(q.y - p.y) < 2.9) dodge(q.x, q.y, .24, .9);
      for (const [x, y, r] of posts) if (Math.abs(x - p.x) < 6) dodge(x, y, r, 1.4);
      if (me && near < 3.2) dodge(me.x, me.y, .34, 1.3);
      if (p.mode === 'cross') for (const v of movers) { const [u, w] = rect(v, p.x + gx * 1.1, p.y + gy * 1.1); if (u > v.k.back - .3 && u < v.k.front + .5 + v.v && Math.abs(w) < v.k.half + .3) { const [u0, w0] = rect(v, p.x, p.y); if (Math.abs(w0) > v.k.half + .1 || u0 < v.k.back || u0 > v.k.front) slow = 0; } }
      const vx = gx + sx, vy = gy + sy, n = Math.hypot(vx, vy) || 1, goal = pace_ * slow;
      p.v += Math.max(-3.5 * dt, Math.min(2 * dt, goal - p.v));
      p.x += vx / n * p.v * dt; p.y += vy / n * p.v * dt;
      if (p.mode === 'along') { p.y = Math.min(hi, Math.max(lo, p.y)); if (p.x > WALK[1]) p.x = WALK[0]; else if (p.x < WALK[0]) p.x = WALK[1]; }
      if (p.mode === 'cross') block(p, .25);
      if (p.v > .05) { let d = Math.atan2(vy, vx) - p.h; d = Math.atan2(Math.sin(d), Math.cos(d)); p.h += d * Math.min(1, 5 * dt); }
      p.phase += p.v * dt / (doc.kinds[p.kind].high.stride.walk * p.size); p.idle += dt;
      const g = groundAt(p.x, p.y); p.z = p.z === null ? g : p.z + (g - p.z) * Math.min(1, dt * 10);
    }
  }

  /* ---- fill the graphics card's lists ---- */
  const M = new THREE.Matrix4(), T = new THREE.Vector3(), all = Object.values(packs).flatMap(o => Object.values(o)); let shown = [];
  const queue = [];
  function show(kind, pal, x, y, z, h, size, clip, phase, eyeD) { queue.push({ kind, pal, x, y, z, h, size, clip, phase, d: eyeD }); }
  function draw(eye) {
    queue.length = 0; let np = 0;
    const D = (x, y) => Math.hypot(x - eye.x, y - eye.y);
    const patch = (x, y, z, h, a, b) => { if (np >= 500) return; M.makeRotationY(h); M.scale(T.set(a, 1, b)); M.setPosition(x, z + .014, -y); patches.setMatrixAt(np++, M); };
    for (const p of people) { const d = D(p.x, p.y); if (d > FAR) continue; const z = p.z ?? (p.z = groundAt(p.x, p.y)); const moving = p.v > .12; show(p.kind, p.pal, p.x, p.y, z, p.h, p.size, moving ? 'walk' : 'idle', moving ? p.phase : p.idle, d); if (d < 70) patch(p.x, p.y, z, p.h, .74, .62); }
    for (const v of movers) {
      const d = D(v.x, v.y); v.g.visible = d < 360; if (!v.g.visible) continue;
      const a = groundAt(v.x + 2 * v.dir, 0), b = groundAt(v.x - 2 * v.dir, 0), z = (a + b) / 2;
      v.g.position.copy(world(v.x, v.y, z)); v.g.rotation.set(0, v.h, Math.atan2(a - b, 4), 'YXZ');
      v.pivots.forEach((q, i) => { q.rotation.z = -v.gone / v.k.axles[i][1]; });
      const c = Math.cos(v.h), s = Math.sin(v.h), put = (u, w) => [v.x + u * c - w * s, v.y + u * s + w * c];
      const [px, py] = put((v.k.kind === 'cable' ? 0 : v.k.kind === 'motor' ? 0 : -.1), 0); if (d < 120) patch(px, py, z, v.h, v.k.kind === 'cable' ? 10.4 : 4.6, v.k.half * 2.3);
      if (d > FAR) continue;
      v.k.horses.forEach(([u, w], i) => { const [x, y] = put(u, w), t = v.team[i]; const clip = v.v > 2.1 ? 'trot' : v.v > .08 ? 'walk' : 'idle'; show('horse', t.pal, x, y, z, v.h, 1, clip, clip === 'idle' ? clock * .25 + t.off * 9 : v.gone / doc.kinds.horse.high.stride[clip] + t.off, d); if (d < 90) patch(x, y, z, v.h, 2.5, .95); });
      if (d < 130) for (const r of v.riders) { const [x, y] = put(r.u, r.w); show(r.kind, r.pal, x, y, z + r.z, v.h + r.a, r.size, r.clip, 0, d); }
    }
    queue.sort((a, b) => a.d - b.d);
    for (const p of all) { p.mesh.count = 0; p.near = 0; }
    for (const q of queue) {
      const k = packs[q.kind][q.d < NEAR * (q.kind === 'horse' ? 1.6 : 1) ? 'high' : q.d < MID ? 'low' : 'tiny'], i = k.mesh.count; if (i >= CAP) continue;
      const C = k.m.clips; let a, b, t;
      if (q.clip === 'idle') { a = C.stand[0]; b = C.rest[0]; const s = Math.sin(q.phase * .45); t = Math.min(1, Math.max(0, s * 1.6 + .5)); t = t * t * (3 - 2 * t); }
      else { const [s, n] = C[q.clip] ?? C.stand, f = ((q.phase % 1 + 1) % 1) * n; a = s + Math.floor(f) % n; b = s + (Math.floor(f) + 1) % n; t = n > 1 ? f % 1 : 0; }
      k.clip.array.set([a, b, t, q.pal], i * 4);
      const l = lightAt(q.x, q.y); k.light.array.set(l, i * 4);
      M.makeRotationY(q.h); M.scale(T.set(q.size, q.size, q.size)); M.setPosition(q.x, q.z, -q.y); k.mesh.setMatrixAt(i, M);
      k.mesh.count = i + 1; if (q.d < SHADE + 6) k.near = i + 1;
    }
    for (const p of all) { p.mesh.visible = p.mesh.count > 0; for (const a of [p.mesh.instanceMatrix, p.clip, p.light]) { a.clearUpdateRanges(); if (p.mesh.count) { a.addUpdateRange(0, p.mesh.count * a.itemSize); a.needsUpdate = true; } } }
    patches.count = np; patches.instanceMatrix.needsUpdate = true;
    shown = queue;
  }
  paletteT.needsUpdate = true;

  /* ---- moving shadows ---- */
  const target = new THREE.WebGLRenderTarget(2048, 2048, { type: THREE.FloatType, format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false });
  const eyeS = new THREE.OrthographicCamera(-SHADE, SHADE, SHADE, -SHADE, 1, 460); eyeS.layers.set(1);
  crowdUniforms.uCrowd.value = target.texture; crowdUniforms.uCrowdSun.value.copy(sun);
  const black = new THREE.Color(0), was = new THREE.Color();
  function shadows(renderer, eye) {
    const c = new THREE.Vector3(eye.x, 0, -eye.y), texel = 2 * SHADE / 2048;
    eyeS.position.copy(c).addScaledVector(sun, 230); eyeS.up.set(0, 1, 0); eyeS.lookAt(c); eyeS.updateMatrixWorld();
    const v = c.clone().applyMatrix4(eyeS.matrixWorld.clone().invert()), fix = new THREE.Vector3(1, 0, 0).applyQuaternion(eyeS.quaternion).multiplyScalar(-(v.x % texel));
    eyeS.position.add(fix); eyeS.updateMatrixWorld();                    // hold the picture steady while the visitor moves
    const bg = scene.background, fog = scene.fog, kept = [], counts = [];
    for (const [o, m] of casters) { kept.push(o.material); o.material = m; }
    for (const p of all) { counts.push(p.mesh.count); p.mesh.count = p.near; }
    scene.background = null; scene.fog = null; renderer.getClearColor(was); const alpha = renderer.getClearAlpha(); renderer.setClearColor(black, 0); patches.visible = false;
    renderer.setRenderTarget(target); renderer.clear(); renderer.render(scene, eyeS); renderer.setRenderTarget(null);
    renderer.setClearColor(was, alpha); scene.background = bg; scene.fog = fog; patches.visible = true;
    casters.forEach(([o], i) => { o.material = kept[i]; }); all.forEach((p, i) => { p.mesh.count = counts[i]; });
    crowdUniforms.uCrowdMatrix.value.multiplyMatrices(eyeS.projectionMatrix, eyeS.matrixWorldInverse); crowdUniforms.uCrowdOn.value = 1;
  }

  /* ---- what the dot points at ---- */
  function hit(o, d) {                                                   // nearest figure along a ray, in screen axes: [distance, 'people' or 'horses']
    let best = null;
    for (const q of shown) {
      if (q.d > 60) break;
      const horse = q.kind === 'horse', dx = q.x - o.x, dz = -q.y - o.z, l = d.x * d.x + d.z * d.z || 1e-9, t = (dx * d.x + dz * d.z) / l; if (t <= 0) continue;
      const off = Math.hypot(o.x + d.x * t - q.x, o.z + d.z * t + q.y), up = o.y + d.y * t - q.z;
      if (off < (horse ? .7 : .27) && up > 0 && up < (horse ? 2 : 1.8) && (!best || t < best[0])) best = [t, horse ? 'horses' : 'people'];
    }
    return best;
  }
  return { step, draw, shadows, block, hit, people, movers, holder, get on() { return holder.visible; }, set on(v) { holder.visible = v; crowdUniforms.uCrowdOn.value = v ? 1 : 0; for (const o of things) if (o.userData.key[0].startsWith('go-')) o.visible = v; }, settle(me, t = 24) { for (let i = 0; i < t * 10; i++) step(.1, me); } };
}
