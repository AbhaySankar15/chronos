/* Runs inside the walk-through: one continuous ten-second walk, drawn frame by frame (see browser.mjs video).
   Traffic is placed so that something passes; like all people and vehicles in the model it is invented. */
(() => {
  const c = chronos, T = c.THREE, W = 1920, H = 1080, SUB = 8, cam = c.camera, crowd = c.crowd;             // SUB drawings are averaged into each frame, as a shutter would
  const ANCHORS = { wood: [-60.7, 17.6, 12], pianos: [-99.2, -17.2, 15.5], mutual: [-27.6, 27, 31], kamm: [-82.5, -18, 22.5], blinds: [-85.8, -18.9, 17.3], ferguson: [-92, -18.4, 4.3], call: [-57, -18.9, 40], dome: [-52, -23, 80] };
  c.renderer.setAnimationLoop(null); for (const e of document.querySelectorAll('.card,#hint,#dot')) e.hidden = true;
  c.renderer.setPixelRatio(1.5); c.renderer.setSize(W, H, false);
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const g = cv.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high';
  const mix = (a, b, t) => a + (b - a) * t, ease = t => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
  function place(f) {                                                    // f may lie between two frames
    const t = f / 30, k = ease((t - .8) / 8.2), x = -128 + 2.75 * t, y = mix(7.9, 7.5, k) + .95 * Math.exp(-(((t - 5.7) / 1.35) ** 2));      // steps aside for the wagon
    Object.assign(c.pos, { x, y, z: c.groundAt(x, y) + .016 * Math.sin(t * 2 * Math.PI * 1.85) });
    c.look.yaw = mix(-.17, -.5, k) + .003 * Math.sin(t * Math.PI * 1.85); c.look.pitch = mix(.13, .44, ease((t - 1.5) / 7.5));
    cam.clearViewOffset(); cam.fov = mix(60, 68, k); cam.aspect = W / H; cam.updateProjectionMatrix(); c.eye(); cam.updateMatrixWorld(true);
    return { x, y };
  }
  for (let i = 0; i < 240; i++) crowd.step(.05, null);
  const lane = (n, d) => crowd.movers.filter(v => v.lane === n && v.dir === d), put = (l, x0, gap, last) => l.forEach((v, i) => { v.x = x0 + i * gap; v.v = v.want; if (last) v.last = last; });
  put(lane(0, -1), -46, 48, -128); put(lane(0, 1), -115, 60, -41);
  put(lane(1, -1).sort((a, b) => (a.kind !== 'go-dray') - (b.kind !== 'go-dray')), -98, 26);
  const sum = new Uint16Array(W * H * 4), one = g.createImageData(W, H); let next = 0, begun = false;
  const skip = f => { place(f); c.moveShadow(f === 0); for (let s = 0; s < SUB; s++) { if (s) place(f + s / SUB * .5); crowd.step(.5 / SUB / 30, c.pos); } crowd.step(.5 / 30, c.pos); };     // the same small steps as a drawn frame, so parts drawn separately join up
  window.film = { points: {}, frame(f) {
    while (next < f) skip(next++);
    place(f); c.moveShadow(f === 0 || !begun); begun = true;
    film.points[f] = Object.fromEntries(Object.entries(ANCHORS).map(([k, p]) => { const v = c.world(...p).project(cam); return [k, [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]]; }));
    for (let s = 0; s < SUB; s++) {
      const at = place(f + s / SUB * .5); crowd.draw(at); crowd.shadows(c.renderer, at); c.renderer.render(c.scene, cam);
      g.drawImage(c.renderer.domElement, 0, 0, W, H); const d = g.getImageData(0, 0, W, H).data; for (let i = 0; i < d.length; i++) sum[i] += d[i];
      crowd.step(.5 / SUB / 30, c.pos);
    }
    crowd.step(.5 / 30, c.pos); next = f + 1;
    for (let i = 0; i < sum.length; i++) one.data[i] = sum[i] / SUB + .5;
    sum.fill(0); g.putImageData(one, 0, 0); return cv.toDataURL('image/jpeg', .97).split(',')[1];
  } };
})()
