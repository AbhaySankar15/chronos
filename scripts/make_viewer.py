"""Write results/viewer.html: one file with the model, film points, camera path and evidence."""
import base64
import json
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[1] / "results"
d = np.load(R / "street_points.npz", allow_pickle=True)
P = d["P"].astype(np.float32)
xyz = np.c_[P[:, 0], P[:, 2], -P[:, 1]].astype(np.float32)          # z-up to glTF y-up
b64 = lambda b: base64.b64encode(b).decode()
data = {"glb": b64((R / "third_market_1906.glb").read_bytes()), "pts": b64(xyz.tobytes()),
        "path": [round(float(s), 2) for s in d["cams"][:, 1]],
        "prov": json.loads((R / "third_market_1906.provenance.json").read_text()),
        "metric": json.loads((R / "metric_model.json").read_text())}
HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>CHRONOS: Market at Third, 1906</title>
<style>
 body{margin:0;font:14px/1.45 system-ui;color:#1d2420;background:#dfe4e2;overflow:hidden}
 #panel{position:fixed;top:12px;left:12px;width:310px;max-height:calc(100vh - 24px);overflow:auto;background:#fffffff2;border-radius:8px;padding:14px;box-sizing:border-box}
 h1{font-size:16px;margin:0 0 4px} h2{font-size:14px;margin:12px 0 4px} p{margin:4px 0} .k{display:flex;gap:8px;align-items:center;margin:2px 0}
 .k i{width:12px;height:12px;border-radius:2px;display:inline-block} button,label{font:inherit;margin:8px 8px 0 0} .c{border-top:1px solid #d5dbd8;padding:6px 0} .m{color:#5a655f;font-size:12px}
</style><div id="panel"><h1>Market Street at Third, April 1906</h1>
<p class="m">Blocks come from the 1905 insurance map. Dots were recovered from the film. Colour shows the weaker of each block's position and height evidence.</p>
<div id="key"></div><button id="ride">Ride the cable car</button><button id="orbit">Look from above</button><br>
<label><input type="checkbox" id="b" checked> blocks</label><label><input type="checkbox" id="p" checked> film points</label>
<div id="info"><p class="m">Click a building for its evidence.</p></div></div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="application/json" id="data">__DATA__</script>
<script type="module">
import * as T from 'three'; import {OrbitControls} from 'three/addons/controls/OrbitControls.js'; import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const D=JSON.parse(document.getElementById('data').textContent), $=i=>document.getElementById(i), raw=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer;
const r=new T.WebGLRenderer({antialias:true}); r.setPixelRatio(devicePixelRatio); document.body.append(r.domElement);
const sc=new T.Scene(); sc.background=new T.Color(0xdfe4e2); sc.add(new T.HemisphereLight(0xffffff,0x8a8f8c,2.2)); const sun=new T.DirectionalLight(0xffffff,1.6); sun.position.set(-80,160,120); sc.add(sun);
const cam=new T.PerspectiveCamera(45,1,.5,3000), oc=new OrbitControls(cam,r.domElement); let blocks=null, riding=null;
const above=()=>{riding=null; cam.fov=45; cam.updateProjectionMatrix(); cam.position.set(-150,190,190); oc.target.set(0,10,-40); oc.enabled=true;}; above();
new GLTFLoader().parse(raw(D.glb),'',g=>{blocks=g.scene; blocks.traverse(o=>{if(o.isMesh){if(!o.geometry.attributes.normal) o.geometry.computeVertexNormals(); o.material=new T.MeshLambertMaterial({vertexColors:true,side:T.DoubleSide}); o.add(new T.LineSegments(new T.EdgesGeometry(o.geometry,20),new T.LineBasicMaterial({color:0x2b332f})));}}); sc.add(blocks);});
const geo=new T.BufferGeometry(); geo.setAttribute('position',new T.BufferAttribute(new Float32Array(raw(D.pts)),3)); const pts=new T.Points(geo,new T.PointsMaterial({color:0x14181a,size:.45})); sc.add(pts);
$('key').innerHTML=Object.entries(D.prov.levels).filter(([k])=>D.prov.buildings.some(b=>b.display_level===k)).map(([k,c])=>`<div class="k"><i style="background:rgb(${c})"></i>${k}</div>`).join('');
const show=id=>{const b=D.prov.buildings.find(x=>x.id===id); if(!b) return; $('info').innerHTML=`<h2>${b.name}</h2><p class="m">${b.material}. ${b.note}</p>`+b.claims.map(c=>`<div class="c"><b>${c.attribute.replaceAll('_',' ')}</b>: ${c.value??'unknown'}${c.sigma?' ± '+c.sigma:''}${typeof c.value==='number'?' m':''}<br><span class="m">${c.level}${c.sources?.length?' from '+c.sources.join(', '):''}${c.note?'. '+c.note:''}</span></div>`).join('');};
let dn; r.domElement.addEventListener('pointerdown',e=>dn=[e.clientX,e.clientY]);
r.domElement.addEventListener('pointerup',e=>{if(!blocks||Math.hypot(e.clientX-dn[0],e.clientY-dn[1])>4) return; const q=new T.Raycaster(); q.setFromCamera(new T.Vector2(e.clientX/innerWidth*2-1,1-e.clientY/innerHeight*2),cam); let o=q.intersectObject(blocks,true).find(h=>h.object.isMesh)?.object; while(o&&!D.prov.buildings.some(b=>b.id===o.name)) o=o.parent; if(o) show(o.name);});
$('ride').onclick=()=>{riding=performance.now(); oc.enabled=false; cam.fov=2*Math.atan(540/D.metric.focal_from_walls_px[0])*180/Math.PI; cam.updateProjectionMatrix();}; $('orbit').onclick=above; if(location.hash==='#ride') $('ride').click();
$('b').onchange=e=>{if(blocks) blocks.visible=e.target.checked}; $('p').onchange=e=>pts.visible=e.target.checked;
const fit=()=>{cam.aspect=innerWidth/innerHeight; cam.updateProjectionMatrix(); r.setSize(innerWidth,innerHeight);}; addEventListener('resize',fit); fit();
r.setAnimationLoop(t=>{if(riding!==null){const n=D.path.length, u=((t-riding)/45000)%1*(n-1), i=Math.floor(u), s=D.path[i]+(D.path[Math.min(i+1,n-1)]-D.path[i])*(u-i); cam.position.set(0,D.metric.camera_height_m,-s); cam.lookAt(0,D.metric.camera_height_m+5.5,-s-100);} else oc.update(); r.render(sc,cam);});
</script></html>"""
(R / "viewer.html").write_text(HTML.replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
print("viewer.html", round((R / "viewer.html").stat().st_size / 1e6, 2), "MB")
