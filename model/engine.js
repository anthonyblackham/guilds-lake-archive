// The model engine: loads the common base's tiles (data/manifest.json, written by portland-base/scripts/
// export_engine.py) and shows a scene state (scenes/*.json, scene.schema.json). Used by the explorer page
// (index.html) and the airship loop (loop.html). Frame: data are EPSG:2913 ft / NAVD88 ft; the engine works in
// model feet: x = X - origin.x (east), y = height (up), z = -(Y - origin.y) (south).
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { Line2 } from "three/addons/lines/Line2.js";
import { LineMaterial } from "three/addons/lines/LineMaterial.js";
import { LineGeometry } from "three/addons/lines/LineGeometry.js";
import { LineSegments2 } from "three/addons/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/addons/lines/LineSegmentsGeometry.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { clockToS } from "./flight.js?v=2026-12-23a";
import { unpackGlb } from "./unpack_glb.js?v=2026-12-23a";

const COLOUR = { frame: [222, 205, 168], brick: [168, 92, 70], stone: [160, 160, 152], green: [150, 165, 130], iron: [140, 145, 150] };
const FAIR = [240, 236, 224], CITY_OF_FAIR_MAP = [205, 196, 178], ROOF = [120, 104, 92], HIGHLIGHT = [214, 96, 48];
const STOREY_DEFAULT = 12, FINE_RADIUS = 4500, STRUCT_RADIUS = 4500, ROUTE_ABOVE = 300;
const SANBORN_YEARS = 15;   // how long an undated-end Sanborn footprint is assumed to stand after its edition

export async function inflateText(url) {   // a deflated data file: .bin as it is, .txt as base64 text
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  let b;
  if (url.endsWith(".bin")) b = await r.arrayBuffer();
  else {
    const s = atob((await r.text()).trim()); b = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i);
  }
  return await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer();
}
const glbScene = async url => (await new GLTFLoader().parseAsync(unpackGlb(new Uint8Array(await inflateText(url))).buffer, "")).scene;
const PARALLEL = 6;   // detailed models fetched at a time
const getJSON = async url => (await fetch(url)).json();

// Ground maps streamed from a web tile service instead of a fixed exported image: each terrain piece gets its own
// mosaic at a zoom suited to its cell size, so the photo covers everything the service covers, not just one box.
// Tiles that are missing or not loaded yet leave the terrain's own colours showing (user, 2026-11-28).
const TILE_MAPS = {
  aerial_2025: { url: "https://www.portlandmaps.com/arcgis/rest/services/Public/Aerial_Photos_Summer_2025/MapServer/tile/{z}/{y}/{x}",
    lon: [-123.18, -122.33], lat: [45.27, 45.66], zMax: 19,
    credit: "Aerial photos summer 2025, City of Portland (Portland Maps)" },
  aerial_1948: { url: "https://www.portlandmaps.com/arcgis/rest/services/Public/Aerial_Photos_1948/MapServer/tile/{z}/{y}/{x}",
    lon: [-122.816, -122.646], lat: [45.443, 45.641], zMax: 19,
    credit: "Aerial photos 1948, City of Portland (Portland Maps)" },
  // the 1925 scans have full-resolution gaps (around Guild's Lake the tiles past zoom 14 are blank): blank tiles fall
  // back to the zoom below, so those places show the coarser overview the service does have
  aerial_1925: { url: "https://www.portlandmaps.com/arcgis/rest/services/Public/Aerial_Scans_1925/MapServer/tile/{z}/{y}/{x}",
    lon: [-122.826, -122.508], lat: [45.419, 45.66], zMax: 19,
    credit: "Aerial scans 1925, City of Portland (Portland Maps)" },
  // today's street map: OpenStreetMap's standard tiles (worldwide; attribution required, light use only under the
  // OSM tile policy: https://operations.osmfoundation.org/policies/tiles/)
  streets: { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    lon: [-180, 180], lat: [-85, 85], zMax: 19,
    credit: "Streets © OpenStreetMap contributors (openstreetmap.org/copyright)" },
  // DOGAMI's bare-earth lidar hillshade: an image service, not a tile cache, so each terrain piece asks for one image
  // of its own extent (exportImage, web mercator, PNG with transparency where there is no lidar); 3 ft pixels at best
  lidar_hs: { image: "https://gis.dogami.oregon.gov/arcgis/rest/services/lidar/DIGITAL_TERRAIN_MODEL_MOSAIC_HS/ImageServer/exportImage",
    lon: [-124.8, -116.4], lat: [41.9, 46.4], ftMin: 3,
    credit: "Bare-earth lidar hillshade, DOGAMI (Oregon Lidar Consortium)" },
};
const BLANK_TILE_BYTES = 1500;   // the services answer an empty tile with a small transparent PNG (872 bytes)
const tileBlobs = new Map();     // url -> Promise<ImageBitmap | null>, shared by every mosaic
const tileBitmap = url => {
  if (!tileBlobs.has(url)) tileBlobs.set(url, fetch(url).then(r => r.ok ? r.blob() : null)
    .then(b => b && b.size > BLANK_TILE_BYTES ? createImageBitmap(b) : null).catch(() => null));
  return tileBlobs.get(url);
};
const MOSAIC_MAX_PX = 4096;

// EPSG:2913 (NAD83(HARN) / Oregon North, international feet) to longitude / latitude: Lambert conformal conic inverse
const LCC = (() => {
  const a = 6378137, f = 1 / 298.257222101, e = Math.sqrt(2 * f - f * f), D = Math.PI / 180;
  const mf = q => Math.cos(q) / Math.sqrt(1 - e * e * Math.sin(q) ** 2);
  const tf = q => Math.tan(Math.PI / 4 - q / 2) / ((1 - e * Math.sin(q)) / (1 + e * Math.sin(q))) ** (e / 2);
  const p1 = 46 * D, p2 = (44 + 20 / 60) * D, p0 = (43 + 40 / 60) * D, l0 = -120.5 * D;
  const n = (Math.log(mf(p1)) - Math.log(mf(p2))) / (Math.log(tf(p1)) - Math.log(tf(p2))), F = mf(p1) / (n * tf(p1) ** n), r0 = a * F * tf(p0) ** n;
  return (X, Y) => {
    const x = X * 0.3048 - 2500000, y = r0 - Y * 0.3048, r = Math.hypot(x, y), t = (r / (a * F)) ** (1 / n);
    let q = Math.PI / 2 - 2 * Math.atan(t);
    for (let k = 0; k < 6; k++) q = Math.PI / 2 - 2 * Math.atan(t * ((1 - e * Math.sin(q)) / (1 + e * Math.sin(q))) ** (e / 2));
    return [(Math.atan2(x, y) / n + l0) / D - 1.444e-5, q / D + 5.5e-6];   // + the HARN-to-WGS84 shift here (about 1 m, as pyproj)
  };
})();
// longitude / latitude to the web map's unit square (0..1 across, 0 at the top)
const mercUnit = (lon, lat) => { const q = lat * Math.PI / 180; return [(lon + 180) / 360, (1 - Math.log(Math.tan(q) + 1 / Math.cos(q)) / Math.PI) / 2]; };
const year = d => parseInt(String(d).slice(0, 4), 10);

// ---------- what lights under the pointer inside a detailed model (manifest fair_detail.pieces)
const NEAR = 10;                 // ft: eaves, steps and awnings this close to a Sanborn outline belong to it
function pieceOf(ps, x, y, z) {  // the piece of a model a point belongs to: the smallest shape round it, else the nearest outline, else the rest (-1: none)
  let best = -1, dist = NEAR * NEAR, rest = -1;
  for (let i = 0; i < ps.length; i++) {
    const p = ps[i];
    if (y < p.low || y > p.high) continue;
    if (!p.rings) { rest = i; continue; }
    for (let k = 0; k < p.rings.length; k++) {
      const q = p.box[k], r = p.rings[k]; let inside = false;
      if (x < q[0] || x > q[1] || z < q[2] || z > q[3]) continue;
      for (let a = 0, b = r.length - 1; a < r.length; b = a++) if ((r[a][1] > z) !== (r[b][1] > z) && x < (r[b][0] - r[a][0]) * (z - r[a][1]) / (r[b][1] - r[a][1]) + r[a][0]) inside = !inside;
      if (inside) return i;
    }
  }
  for (let i = 0; i < ps.length; i++) {
    const p = ps[i];
    if (!p.near || y < p.low || y > p.high) continue;
    for (let k = 0; k < p.rings.length; k++) {
      const q = p.box[k], r = p.rings[k];
      if (x < q[0] - NEAR || x > q[1] + NEAR || z < q[2] - NEAR || z > q[3] + NEAR) continue;
      for (let a = 0, b = r.length - 1; a < r.length; b = a++) {
        const x1 = r[a][0], z1 = r[a][1], dx = r[b][0] - x1, dz = r[b][1] - z1, t = Math.max(0, Math.min(1, ((x - x1) * dx + (z - z1) * dz) / (dx * dx + dz * dz || 1)));
        const u = x - x1 - t * dx, w = z - z1 - t * dz, d = u * u + w * w;
        if (d < dist) { dist = d; best = i; }
      }
    }
  }
  return best >= 0 ? best : rest;
}
function pieceMap(o, all) {      // which piece each triangle of a mesh belongs to (-1: none), worked out once; the mesh's matrix is its place in the engine's frame
  if (o.userData.map) return o.userData.map;
  const mat = o.material.name, use = all.map((p, i) => i).filter(i => !(all[i].not || []).includes(mat) && (!all[i].mat || all[i].mat.includes(mat)));
  const ps = use.map(i => all[i]), P = o.geometry.attributes.position, ix = o.geometry.index, n = (ix ? ix.count : P.count) / 3, map = new Int16Array(n).fill(-1);
  if (ps.length === 1 && !ps[0].rings && ps[0].low === undefined && ps[0].high === undefined) return o.userData.map = map.fill(use[0]);
  const c = new THREE.Vector3(), v = new THREE.Vector3();
  for (let t = 0; t < n; t++) {
    c.set(0, 0, 0); for (let k = 3 * t; k < 3 * t + 3; k++) c.add(v.fromBufferAttribute(P, ix ? ix.getX(k) : k));
    c.divideScalar(3).applyMatrix4(o.matrix); const i = pieceOf(ps, c.x, c.y, c.z); if (i >= 0) map[t] = use[i];
  }
  return o.userData.map = map;
}
const SKIN = {};
function skin(o, map, id, colour) {   // [mesh, the piece's own triangles over it], or null where the mesh has none
  const ix = o.geometry.index, side = o.material.side; let n = 0;
  for (let t = 0; t < map.length; t++) if (map[t] === id) n++;
  if (!n) return null;
  const a = new (o.geometry.attributes.position.count > 65535 ? Uint32Array : Uint16Array)(3 * n);
  for (let t = 0, k = 0; t < map.length; t++) if (map[t] === id) for (let q = 3 * t; q < 3 * t + 3; q++) a[k++] = ix ? ix.getX(q) : q;
  const g = new THREE.BufferGeometry(); g.setAttribute("position", o.geometry.attributes.position); g.setIndex(new THREE.BufferAttribute(a, 1));
  const m = new THREE.Mesh(g, SKIN[side] ||= new THREE.MeshBasicMaterial({ color: colour, transparent: true, opacity: .42, depthWrite: false, side, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
  m.frustumCulled = false; return [o, m];
}
// the pointer's ray tests only the runs of 512 triangles whose box it passes through (neighbours sit together in the files), not every triangle
const RUN = 512, inv = new THREE.Matrix4(), lray = new THREE.Ray(), runHit = new THREE.Vector3();
function runs(o) {
  if (o.userData.runs) return o.userData.runs;
  const P = o.geometry.attributes.position, ix = o.geometry.index, n = ix ? ix.count : P.count, v = new THREE.Vector3(), out = [];
  for (let a = 0; a < n; a += 3 * RUN) {
    const b = new THREE.Box3(); for (let k = a; k < Math.min(n, a + 3 * RUN); k++) b.expandByPoint(v.fromBufferAttribute(P, ix ? ix.getX(k) : k));
    out.push(b.expandByScalar(b.getSize(v).length() * 1e-4 + 1e-6));
  }
  return o.userData.runs = out;
}
function raycastRuns(rc, hits) {
  const g = this.geometry, s0 = g.drawRange.start, c0 = g.drawRange.count;
  if (!g.boundingSphere) g.computeBoundingSphere();
  if (!g.boundingBox) g.computeBoundingBox();
  lray.copy(rc.ray).applyMatrix4(inv.copy(this.matrixWorld).invert());
  if (!lray.intersectsBox(g.boundingBox)) return;
  runs(this).forEach((b, i) => { if (lray.intersectBox(b, runHit)) { g.setDrawRange(3 * RUN * i, 3 * RUN); THREE.Mesh.prototype.raycast.call(this, rc, hits); } });
  g.setDrawRange(s0, c0);
}

export class Engine {
  static TILE_MAPS = TILE_MAPS;
  constructor(canvas, base = "data/") {
    this.base = base;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, logarithmicDepthBuffer: true });
    // phones and tablets (a coarse pointer): draw at 1x pixel density and keep only the building tiles near the
    // camera (STRUCT_RADIUS), refreshed as the view moves; desktops draw at up to 2x and load the whole city (user, 2026-12-07)
    this.lite = matchMedia("(pointer: coarse)").matches;
    this.renderer.setPixelRatio(this.lite ? 1 : Math.min(devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0xc9d8df);
    this.scene.fog = new THREE.Fog(0xc9d8df, 25000, 900000);
    this.camera = new THREE.PerspectiveCamera(45, 1, 3, 900000);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.scene.add(new THREE.HemisphereLight(0xeef3f6, 0x6d6450, 1.15));
    const sun = new THREE.DirectionalLight(0xfff2dc, 1.6);
    sun.position.set(-0.35, 0.8, 0.45).multiplyScalar(10000);
    this.scene.add(sun);
    this.groups = {};
    for (const k of ["terrain", "hills_1906", "works", "surveys", "city", "fair", "water", "rivers", "rails", "streets", "route", "grounds", "fair_ways", "backdrop"]) {
      this.groups[k] = new THREE.Group(); this.groups[k].name = k; this.scene.add(this.groups[k]);
    }
    this.overlayU = { value: 1 }; this.overlay = null; this.groundMode = "elevation";
    this.pinGroup = new THREE.Group(); this.pinGroup.name = "pins"; this.scene.add(this.pinGroup); this.pins = [];
    this.tagsEl = null; this.tags = [];
    this.picks = [];  // [{start, count, info}] over the structures meshes
    this.fly = null;
    addEventListener("resize", () => this.resize());
    this.resize();
    this.renderer.setAnimationLoop(t => this.frame(t));
  }

  resize() {
    const c = this.renderer.domElement, w = c.clientWidth || innerWidth, h = c.clientHeight || innerHeight;
    this.renderer.setSize(w, h, false); this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    for (const m of [...(this.lineMats || []), ...(this.parkMats || []), ...(this.surveyMats || []), ...(this.railMats || [])]) m.resolution.set(w, h);   // fat lines keep their pixel width
  }

  async load() {
    this.man = await (await fetch(this.base + "manifest.json", { cache: "no-cache" })).json();   // always the current data (file names are content-hashed)
    [this.ox, this.oy] = this.man.origin;
    this.structTiles = {}; this.items = [];
    // everything the first view needs, asked for together; the detailed models follow once it stands (loadDetail)
    const L = this.man.layers, F = L.fair_lod1, T = L["terrain.c1902_05"];
    this.early = {};
    for (const f of [F.file, L.backdrop.file, T?.overview.file, T?.dip?.overview?.file, L.hills_1906?.file]) if (f) (this.early[f] = inflateText(this.base + f)).catch(() => {});
    const lines = Promise.all(["water", "water_lines", "transport", "grounds", "fair_ways", "route", "surveys"].map(k => L[k] ? getJSON(this.base + L[k].file) : null));
    lines.catch(() => {});
    if (!this.lite) await this.structuresNear(0, 0);
    const b = await this.data(F.file);
    this.fairMesh = { pos: new Float32Array(b, 0, F.vertices * 3), idx: new Uint32Array(b, F.pos_bytes, F.triangles * 3), ranges: F.buildings };
    this.fairMeshIds = new Set(F.buildings.map(r => r[0]));
    this.detail = []; this.detailIds = new Set();
    this.detailWanted = new Set((L.fair_detail?.models || []).flatMap(d => [d.id, ...(d.also || [])]));
    [this.water, this.waterLines, this.transport, this.grounds, this.fairWays, this.route, this.surveys] = await lines;
    this.terrainCache = {};
    await this.buildBackdrop();
  }
  data(file) { const p = this.early?.[file]; if (p) delete this.early[file]; return p || inflateText(this.base + file); }   // asked for early in load(), or now

  // ---------- detailed fair building models (manifest fair_detail): a GLB in metres placed at origin + at (ft, NAVD88),
  // turned counter-clockwise; each mesh is baked into the engine frame so picking treats it like the other structures
  // Started by the first apply(), several at a time, the walks and lawns first; a building's plain block stands until its
  // model is here, and stays if the model cannot be had. onDetail(done, of, lost) tells the page.
  async loadDetail() {
    const queue = (this.man.layers.fair_detail?.models || []).map((d, order) => ({ d, order })), of = queue.length;
    let done = 0, lost = 0;
    queue.sort((a, b) => (b.d.id === "walkways") - (a.d.id === "walkways"));
    this.onDetail?.(0, of, 0);
    const list = this.man.layers.fair_detail?.pieces;            // which parts of a model light by themselves; without it every model lights whole
    this.pieces = list ? await fetch(this.base + list).then(r => r.ok ? r.json() : {}).catch(() => ({})) : {};
    await Promise.all(Array.from({ length: PARALLEL }, async () => {
      for (let q; (q = queue.shift());) {
        const { d, order } = q;
        try { this.addDetail(d, order, await glbScene(this.base + d.file).catch(() => glbScene(this.base + d.file))); done++; }   // once more before giving up
        catch (err) { lost++; console.warn(d.name, err); for (const id of [d.id, ...(d.also || [])]) this.detailWanted.delete(id); }
        this.onDetail?.(done, of, lost);
        await new Promise(ok => setTimeout(ok));                 // let the page draw and answer the mouse in between
      }
    }));
    if (lost && this.state) this.buildStructures(year(this.state.date), this.state.detail);   // draw the blocks that were waiting for a lost model
    let t = performance.now();                                   // what the pointer needs, worked out ahead a few ms at a time
    for (const e of this.detail.slice()) for (const o of e.meshes) { runs(o); pieceMap(o, e.pieces); if (performance.now() - t > 12) { await new Promise(ok => setTimeout(ok)); t = performance.now(); } }
  }
  addDetail(d, order, root) {
    root.scale.setScalar(1 / 0.3048);
    root.rotation.y = THREE.MathUtils.degToRad(d.rot_ccw_deg);
    root.position.set(d.at[0], d.at[2], -d.at[1]);
    root.updateMatrixWorld(true);
    const meshes = [];
    root.traverse(o => { if (o.isMesh && !o.material.name.startsWith("ground")) meshes.push(o); });   // its own pad (and ground_* review-only parts): the terrain is here
    for (const o of meshes) { o.matrixAutoUpdate = false; o.matrix.copy(o.matrixWorld); }
    const pieces = (this.pieces?.[d.id] || [{ b: d.id, n: d.name, whole: true }]).map((p, i) => {
      const it = p.b && this.items.find(q => q.id === p.b), n = p.n === "-" ? "" : p.whole ? it?.name || p.n : p.n || it?.name || "";
      return { ...p, info: n || (it && p.n !== "-") ? { ...(it || { id: p.statue ? "statue-" + p.statue : d.id + "-" + i, role: "piece" }), name: n, note: p.note, statue: p.statue } : null,
        rings: p.rings?.map(r => r.map(([x, y]) => [x, -y])), box: p.rings?.map(r => [Math.min(...r.map(q => q[0])), Math.max(...r.map(q => q[0])), Math.min(...r.map(q => -q[1])), Math.max(...r.map(q => -q[1]))]) };
    });
    for (const o of meshes) o.raycast = raycastRuns;
    const e = { id: d.id, name: d.name, meshes, pieces, also: d.also || [], order }, ids = [d.id, ...e.also];   // also: other blocks one model stands for
    this.detail.push(e); this.detail.sort((a, b) => a.order - b.order);
    for (const id of ids) this.detailIds.add(id);
    const mesh = this.fairShown;                                 // 1905 is on show: swap the block for the model
    if (!mesh?.parent) return;
    this.setHot(null);
    this.collapse(mesh.geometry.index, ids); this.showDetail(e);
  }
  collapse(index, ids) {      // take blocks out of the fair mesh, keeping the triangle count (picking ranges stay valid)
    const F = this.fairMesh, want = new Set(ids);
    for (const [id, s0, c0] of F.ranges) if (want.has(id)) index.array.fill(index.array[s0 * 3], s0 * 3, (s0 + c0) * 3);
    index.needsUpdate = true;
  }
  showDetail(d) {
    for (const o of d.meshes) { o.userData.detail = d; this.groups.fair.add(o); }
  }

  // Baldwin's airships and captive balloon (manifest fair_craft), in ft about their own origins; flight.js moves them.
  // Returns { group, screw }: the airship's screw turns on its own shaft. null where the data has none.
  async craft(id) {
    const d = this.man.layers.fair_craft?.models.find(m => m.id === id);
    if (!d) return null;
    const root = await glbScene(this.base + d.file);
    const group = new THREE.Group(); let screw = null;
    root.scale.setScalar(1 / 0.3048); group.add(root); root.updateMatrixWorld(true);
    root.traverse(o => { if (o.isMesh && o.material.name === "screw") screw = o; });
    if (screw) {
      screw.geometry.computeBoundingBox();
      const c = screw.geometry.boundingBox.getCenter(new THREE.Vector3());
      screw.geometry.translate(-c.x, -c.y, -c.z); screw.position.add(c);
    }
    return { group, screw };
  }

  // ---------- coordinates
  m(X, Y, Z = 0) { return new THREE.Vector3(X - this.ox, Z, -(Y - this.oy)); }

  // the ground period a year shows (manifest period_years: the 1902-05 ground to 1911, the Port's 1922 survey for
  // 1912-25, today's lidar after; user, 2026-12-06)
  periodFor(yr) {
    const P = this.man.period_years || { c1902_05: [null, 1989], today: [1990, null] };
    for (const [name, [a, b]] of Object.entries(P)) if ((a == null || yr >= a) && (b == null || yr <= b)) return name;
    return "today";
  }
  // ---------- terrain: the 36 ft overview everywhere, 12 ft tiles near the camera target
  async period(name) {
    if (this.terrainCache[name]) return this.terrainCache[name];
    const T = this.man.layers["terrain." + name], O = T.overview;
    const hts = new Int16Array(await this.data(O.file));
    const p = { name, T, O, hts, x0: T.x0 + O.cell / 2, y1: T.y1 - O.cell / 2, fine: {} };
    p.h = (X, Y) => {  // bilinear on the overview, NAVD88 ft
      const u = Math.min(Math.max((X - p.x0) / O.cell, 0), O.w - 1.001), v = Math.min(Math.max((p.y1 - Y) / O.cell, 0), O.h - 1.001);
      const j = Math.floor(u), i = Math.floor(v), fu = u - j, fv = v - i, H = k => hts[k] * T.scale;
      return H(i * O.w + j) * (1 - fu) * (1 - fv) + H(i * O.w + j + 1) * fu * (1 - fv) + H((i + 1) * O.w + j) * (1 - fu) * fv + H((i + 1) * O.w + j + 1) * fu * fv;
    };
    p.mesh = this.gridMesh(hts, O.w, O.h, p.x0, p.y1, O.cell, T.scale, true, await this.dipOf(T));
    this.terrainCache[name] = p;
    return p;
  }

  // dip: how far each vertex is drawn below its height (terrain layer's "dip"), so the ground stays under the fair's grass
  async dipOf(T, key) {
    const d = key ? T.dip?.tiles[key] : T.dip?.overview;
    return d ? new Int16Array(await this.data(d.file)) : null;
  }
  gridMesh(hts, w, h, x0c, y1c, cell, scale, back, dip = null) {
    const g = new THREE.PlaneGeometry((w - 1) * cell, (h - 1) * cell, w - 1, h - 1);
    g.rotateX(-Math.PI / 2);
    const pos = g.attributes.position, col = new Float32Array(pos.count * 3), c = new THREE.Color();
    const water = new THREE.Color(0x6f8d99), low = new THREE.Color(0xa7ad86), mid = new THREE.Color(0x8e9a6c), high = new THREE.Color(0x5f6f4c);
    for (let i = 0; i < pos.count; i++) {
      const r = Math.floor(i / w), q = i % w, y = hts[i] * scale;
      pos.setXYZ(i, x0c + q * cell - this.ox, dip ? y - dip[i] * scale : y, -(y1c - r * cell - this.oy));
      if (y < 7) c.copy(water); else if (y < 250) c.copy(low).lerp(mid, (y - 7) / 243); else c.copy(mid).lerp(high, Math.min(1, (y - 250) / 700));
      col.set([c.r, c.g, c.b], i * 3);
    }
    g.setAttribute("color", new THREE.BufferAttribute(col, 3));
    g.computeVertexNormals();
    const mat = new THREE.MeshLambertMaterial({ vertexColors: true, polygonOffset: back, polygonOffsetFactor: back ? 2 : 0, polygonOffsetUnits: back ? 2 : 0 });
    const mesh = new THREE.Mesh(g, mat);
    mesh.userData.grid = { hts, w, h, x0c, y1c, cell, scale, elev: col.slice(), back };
    mesh.userData.plain = mat;
    return mesh;
  }

  // ---------- the ground, in three layers, all in one material per terrain mesh:
  //   base  the grey hillshade (vertex colour 0.86 lit by the sun); on today's surface, DOGAMI's lidar hillshade image
  //   data  an optional colouring of the ground itself, carried in the vertex colours: elevation tint or cut & fill,
  //         multiplied by the base's shading
  //   map   an optional image over it all (Sanborn 1905, an aerial, the street map) at overlayU.value opacity
  groundMat(mesh) {
    if (mesh.userData.gmat) return mesh.userData.gmat;
    const p = mesh.userData.plain, off = p.polygonOffset ? p.polygonOffsetFactor : 0;
    Engine.BLANK ??= new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1);
    Engine.BLANK.needsUpdate = true;
    const u = { uBase: { value: Engine.BLANK }, uBaseOn: { value: 0 }, uOver: { value: Engine.BLANK }, uOverOn: { value: 0 },
      uOverAlpha: { value: 1 }, uOpacity: this.overlayU };
    const m = new THREE.MeshLambertMaterial({ vertexColors: true, polygonOffset: !!off, polygonOffsetFactor: off, polygonOffsetUnits: off });
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, u);
      sh.vertexShader = "attribute vec2 uvb;\nattribute vec2 uvo;\nvarying vec2 vUvb;\nvarying vec2 vUvo;\n" +
        sh.vertexShader.replace("#include <uv_vertex>", "#include <uv_vertex>\n vUvb = uvb; vUvo = uvo;");
      sh.fragmentShader = "uniform sampler2D uBase;\nuniform sampler2D uOver;\nuniform float uBaseOn;\nuniform float uOverOn;\nuniform float uOverAlpha;\nuniform float uOpacity;\n" +
        "varying vec2 vUvb;\nvarying vec2 vUvo;\nfloat insideUV(vec2 t) { return step(0.0, t.x) * step(t.x, 1.0) * step(0.0, t.y) * step(t.y, 1.0); }\n" +
        sh.fragmentShader.replace("#include <color_fragment>", [
          "vec3 gc = vColor;",
          "if (uBaseOn > 0.5) { vec4 b = texture2D(uBase, vUvb); gc *= mix(vec3(1.0), b.rgb / 0.86, insideUV(vUvb) * b.a); }",
          "if (uOverOn > 0.5) { vec4 o = texture2D(uOver, vUvo); gc = mix(gc, o.rgb, insideUV(vUvo) * mix(1.0, o.a, uOverAlpha) * uOpacity); }",
          "diffuseColor.rgb *= gc;"].join("\n"));
    };
    m.userData.u = u;
    return mesh.userData.gmat = m;
  }
  setUV(mesh, name, arr) {
    if (mesh.userData[name] === arr) return;
    mesh.geometry.setAttribute(name, new THREE.BufferAttribute(arr, 2)); mesh.userData[name] = arr;
  }
  mapsUV(mesh) {
    if (mesh.userData.mapsUV) return mesh.userData.mapsUV;
    const [x0, y0, x1, y1] = this.man.layers.ground_maps.extent, pos = mesh.geometry.attributes.position, uv = new Float32Array(pos.count * 2);
    for (let i = 0; i < pos.count; i++) { const X = pos.getX(i) + this.ox, Y = this.oy - pos.getZ(i); uv[2 * i] = (X - x0) / (x1 - x0); uv[2 * i + 1] = (Y - y0) / (y1 - y0); }
    return mesh.userData.mapsUV = uv;
  }
  async texture(key) {
    this.tex ??= {};
    if (!this.tex[key]) {
      const t = await new THREE.TextureLoader().loadAsync(this.base + this.man.layers.ground_maps.maps[key].file);
      t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = this.renderer.capabilities.getMaxAnisotropy(); this.tex[key] = t;
    }
    return this.tex[key];
  }
  terrainMeshes() { return [...this.groups.terrain.children, ...this.groups.hills_1906.children].filter(m => m.userData.grid); }

  // ---------- streamed ground maps (TILE_MAPS)
  mercOf(mesh) {   // each vertex on the web map's unit square, kept with the mesh
    if (mesh.userData.merc) return mesh.userData.merc;
    const pos = mesh.geometry.attributes.position, uv = new Float64Array(pos.count * 2);
    let u0 = 1, u1 = 0, v0 = 1, v1 = 0;
    for (let i = 0; i < pos.count; i++) {
      const [u, v] = mercUnit(...LCC(pos.getX(i) + this.ox, this.oy - pos.getZ(i)));
      uv[2 * i] = u; uv[2 * i + 1] = v;
      u0 = Math.min(u0, u); u1 = Math.max(u1, u); v0 = Math.min(v0, v); v1 = Math.max(v1, v);
    }
    return mesh.userData.merc = { uv, box: [u0, v0, u1, v1] };
  }
  mosaic(key, mesh, cellFt) {
    const S = TILE_MAPS[key], { uv, box } = this.mercOf(mesh);
    const [su0, sv1] = mercUnit(S.lon[0], S.lat[0]), [su1, sv0] = mercUnit(S.lon[1], S.lat[1]);
    const u0 = Math.max(box[0], su0), u1 = Math.min(box[2], su1), v0 = Math.max(box[1], sv0), v1 = Math.min(box[3], sv1);
    if (u0 >= u1 || v0 >= v1) return null;                      // the service has nothing here
    if (S.image) return this.imageMosaic(S, uv, [u0, v0, u1, v1], cellFt);
    const ftPerPx0 = 2 * Math.PI * 6378137 / 256 * Math.cos(45.5 * Math.PI / 180) / 0.3048;   // at zoom 0
    let z = Math.min(S.zMax, Math.ceil(Math.log2(ftPerPx0 / (cellFt / 4))));   // about four pixels to a terrain cell
    let tx0, tx1, ty0, ty1;
    for (; z > 0; z--) {
      const N = 2 ** z; tx0 = Math.floor(u0 * N); tx1 = Math.floor(u1 * N); ty0 = Math.floor(v0 * N); ty1 = Math.floor(v1 * N);
      if (Math.max(tx1 - tx0 + 1, ty1 - ty0 + 1) * 256 <= MOSAIC_MAX_PX) break;
    }
    const W = tx1 - tx0 + 1, H = ty1 - ty0 + 1, N = 2 ** z;
    const canvas = document.createElement("canvas"); canvas.width = W * 256; canvas.height = H * 256;
    const ctx = canvas.getContext("2d"), tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
    tex.generateMipmaps = true; tex.minFilter = THREE.LinearMipmapLinearFilter;
    let pending = 0;
    const tileUrl = (zz, x, y) => S.url.replace("{z}", zz).replace("{x}", x).replace("{y}", y);
    // draw the matching part of a coarser tile first (three to six zooms down, the first that has data), then the
    // tile itself on top, or failing that its nearest parent: a blank or half-blank tile shows the coarser photo
    const part = async (tx, ty, up) => {
      const k = 2 ** up, bm = await tileBitmap(tileUrl(z - up, Math.floor(tx / k), Math.floor(ty / k)));
      if (!bm) return false;
      const sz = 256 / k;
      ctx.drawImage(bm, (tx % k) * sz, (ty % k) * sz, sz, sz, (tx - tx0) * 256, (ty - ty0) * 256, 256, 256); tex.needsUpdate = true;
      return true;
    };
    const draw = async (tx, ty) => {
      for (let up = 3; up <= 6 && z - up > 0; up++) if (await part(tx, ty, up)) break;
      for (let up = 0; up <= 2; up++) if (await part(tx, ty, up)) break;
    };
    for (let ty = ty0; ty <= ty1; ty++) for (let tx = tx0; tx <= tx1; tx++) { pending++; draw(tx, ty); }
    // this mosaic's texture coordinates (the texture's v runs up from the bottom)
    const t = new Float32Array(uv.length);
    for (let i = 0; i < uv.length; i += 2) { t[i] = (uv[i] * N - tx0) / W; t[i + 1] = 1 - (uv[i + 1] * N - ty0) / H; }
    return { tex, uv: t, z, tiles: pending };
  }
  imageMosaic(S, uv, [u0, v0, u1, v1], cellFt) {   // one exportImage for this piece's extent
    const C = 2 * Math.PI * 6378137, wFt = (u1 - u0) * C * Math.cos(45.5 * Math.PI / 180) / 0.3048, hFt = (v1 - v0) * C * Math.cos(45.5 * Math.PI / 180) / 0.3048;
    const px = Math.max(S.ftMin || 1, cellFt / 4), k = Math.min(1, MOSAIC_MAX_PX / Math.max(wFt / px, hFt / px));
    const W = Math.max(16, Math.round(wFt / px * k)), H = Math.max(16, Math.round(hFt / px * k));
    const bbox = [(u0 - 0.5) * C, (0.5 - v1) * C, (u1 - 0.5) * C, (0.5 - v0) * C].map(n => n.toFixed(1)).join(",");
    const url = `${S.image}?bbox=${bbox}&bboxSR=3857&imageSR=3857&size=${W},${H}&format=png32&transparent=true&f=image`;
    const canvas = document.createElement("canvas"); canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext("2d"), tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
    fetch(url).then(r => r.ok ? r.blob() : null).then(b => b && createImageBitmap(b))
      .then(bm => { if (bm) { ctx.drawImage(bm, 0, 0, W, H); tex.needsUpdate = true; } }).catch(() => {});
    const t = new Float32Array(uv.length);
    for (let i = 0; i < uv.length; i += 2) { t[i] = (uv[i] - u0) / (u1 - u0); t[i + 1] = 1 - (uv[i + 1] - v0) / (v1 - v0); }
    return { tex, uv: t, z: null, tiles: 1 };
  }
  streamed(mesh, key, cellFt) {
    mesh.userData.tiles ??= {};
    if (!(key in mesh.userData.tiles)) mesh.userData.tiles[key] = this.mosaic(key, mesh, cellFt);
    return mesh.userData.tiles[key];
  }

  // Cut & fill: today minus the historic ground, blue where ground was removed, orange where it was added (+-40 ft)
  static rampChange(d) {
    const S = [[-40, 8, 48, 107], [-20, 33, 113, 181], [-5, 107, 174, 214], [-1, 222, 235, 247], [0, 250, 250, 248], [1, 254, 237, 222], [5, 253, 174, 107], [20, 230, 85, 13], [40, 127, 39, 4]];
    d = Math.max(-40, Math.min(40, d));
    for (let k = 1; k < S.length; k++) if (d <= S[k][0]) { const a = S[k - 1], b = S[k], u = (d - a[0]) / (b[0] - a[0]); return [0, 1, 2].map(c => (a[c + 1] + (b[c + 1] - a[c + 1]) * u) / 255); }
    return [S[8][1] / 255, S[8][2] / 255, S[8][3] / 255];
  }
  async fineFor(p, key) {
    p.fineHts ??= {};
    return p.fineHts[key] ??= new Int16Array(await inflateText(this.base + p.T.tiles[key].file));
  }
  async changeColours(mesh) {
    const G = mesh.userData.grid, col = mesh.geometry.attributes.color, pos = mesh.geometry.attributes.position;
    const today = await this.period("today");
    if (mesh.userData.hills) {          // the hills piece against today's ground
      for (let i = 0; i < pos.count; i++) { const X = pos.getX(i) + this.ox, Y = this.oy - pos.getZ(i); col.setXYZ(i, ...Engine.rampChange(today.h(X, Y) - pos.getY(i))); }
    } else {
      const histo = this.ground.name === "today" ? await this.period("c1902_05") : this.ground;
      const key = Object.entries(this.ground.fine).find(([, m]) => m === mesh)?.[0];   // a fine tile, or the overview
      const A = key ? await this.fineFor(today, key) : today.hts, B = key ? await this.fineFor(histo, key) : histo.hts;
      for (let i = 0; i < pos.count; i++) col.setXYZ(i, ...Engine.rampChange((A[i] - B[i]) * G.scale));
    }
    col.needsUpdate = true;
  }
  // groundMode is the data layer ("none", "elevation" tint, "change" cut & fill); overlay is the map layer (a key or null)
  static GROUNDS = { none: "none", hillshade: "none", elevation: "elevation", relief: "elevation", change: "change" };
  async setGround(mode) {   // a data mode or a map key (scenes give either in "ground")
    if (Engine.GROUNDS[mode]) this.groundMode = Engine.GROUNDS[mode];
    else if (mode) this.overlay = mode === "none" ? null : mode;
    await this.paint();
  }
  async setOverlay(key) { this.overlay = key && key !== "none" ? key : null; await this.paint(); }
  setOverlayOpacity(v) { this.overlayU.value = v; }
  baseMap() { return this.ground?.name === "today" ? "lidar_hs" : null; }   // today's surface is drawn with the lidar hillshade
  async paint() {
    const data = this.groundMode ||= "elevation", over = this.overlay, base = this.baseMap();
    for (const m of [...this.terrainMeshes(), ...this.groups.backdrop.children]) {
      const G = m.userData.grid, back = !G, col = m.geometry.attributes.color;
      if (data === "change" && !back) await this.changeColours(m);
      else { if (data === "elevation") col.array.set(back ? m.userData.elev : G.elev); else col.array.fill(0.86); col.needsUpdate = true; }
      const cell = back ? this.man.layers.backdrop.cell / 2 : (G.cell || this.man.layers.hills_1906.cell);
      const mat = this.groundMat(m), u = mat.userData.u;
      const B = base && !back ? this.streamed(m, base, cell) : null;   // (the lidar is the city's; the far mountains keep the sun's shading)
      u.uBaseOn.value = B ? 1 : 0;
      if (B) { u.uBase.value = B.tex; this.setUV(m, "uvb", B.uv); }
      let O = null, alpha = 1;
      if (over && TILE_MAPS[over]) O = this.streamed(m, over, cell);
      else if (over && !back && this.man.layers.ground_maps.maps[over]) { O = { tex: await this.texture(over), uv: this.mapsUV(m) }; alpha = 0; }
      u.uOverOn.value = O ? 1 : 0;
      if (O) { u.uOver.value = O.tex; u.uOverAlpha.value = alpha; this.setUV(m, "uvo", O.uv); }
      m.material = mat;
    }
  }

  // ---------- the hills before the cuts (1906 sheets), drawn over the terrain where they have data
  async buildHills() {
    if (this.groups.hills_1906.children.length) return;
    const L = this.man.layers.hills_1906, hts = new Int16Array(await this.data(L.file));
    this.hillsGrid = { L, hts };
    const pos = [], col = [], idx = [], id = new Int32Array(L.w * L.h).fill(-1), c = new THREE.Color();
    const low = new THREE.Color(0xa7ad86), mid = new THREE.Color(0x8e9a6c), high = new THREE.Color(0x5f6f4c);
    let n = 0;
    for (let r = 0; r < L.h; r++) for (let q = 0; q < L.w; q++) {
      const v = hts[r * L.w + q]; if (v === L.nodata) continue;
      const y = v * L.scale, X = L.x0 + (q + 0.5) * L.cell, Y = L.y1 - (r + 0.5) * L.cell;
      pos.push(X - this.ox, y, -(Y - this.oy));
      if (y < 250) c.copy(low).lerp(mid, (y - 7) / 243); else c.copy(mid).lerp(high, Math.min(1, (y - 250) / 700));
      col.push(c.r, c.g, c.b); id[r * L.w + q] = n++;
    }
    for (let r = 0; r < L.h - 1; r++) for (let q = 0; q < L.w - 1; q++) {
      const a = id[r * L.w + q], b = id[r * L.w + q + 1], d = id[(r + 1) * L.w + q], e = id[(r + 1) * L.w + q + 1];
      if (a < 0 || b < 0 || d < 0 || e < 0) continue;
      idx.push(a, d, b, b, d, e);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    g.setIndex(idx); g.computeVertexNormals();
    const mat = new THREE.MeshLambertMaterial({ vertexColors: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    const m = new THREE.Mesh(g, mat);
    m.userData.grid = { scale: L.scale, elev: new Float32Array(col), back: false }; m.userData.plain = mat; m.userData.hills = true;
    this.groups.hills_1906.add(m);
  }

  async fineTiles(p, X, Y) {
    const T = p.T, span = T.tile * T.cell;
    const want = [];
    for (const [key, t] of Object.entries(T.tiles)) {
      const [tx, ty] = key.split("_").map(Number);
      const cx = T.x0 + (tx + 0.5) * span, cy = T.y1 - (ty + 0.5) * span;
      if (Math.hypot(cx - X, cy - Y) < FINE_RADIUS + span) want.push([key, t, tx, ty]);
    }
    await Promise.all(want.map(async ([key, t, tx, ty]) => {
      if (p.fine[key]) return;
      const hts = new Int16Array(await inflateText(this.base + t.file));
      p.fine[key] = this.gridMesh(hts, t.w, t.h, T.x0 + (tx * T.tile + 0.5) * T.cell, T.y1 - (ty * T.tile + 0.5) * T.cell, T.cell, T.scale, false, await this.dipOf(T, key));
    }));
    return want.map(([key]) => p.fine[key]);
  }

  // ---------- building tiles: all of them on a desktop; on a phone those within STRUCT_RADIUS of (X, Y), the rest dropped.
  // True when the set changed.
  async structuresNear(X, Y) {
    const S = this.man.layers.structures, span = S.tile_ft;
    const want = Object.keys(S.tiles).filter(key => {
      if (!this.lite) return true;
      const [tx, ty] = key.split("_").map(Number);
      return Math.hypot(S.x0 + (tx + 0.5) * span - X, S.y1 - (ty + 0.5) * span - Y) < STRUCT_RADIUS;
    });
    this.structCentre = [X, Y];
    const had = Object.keys(this.structTiles);
    if (want.length === had.length && want.every(k => k in this.structTiles)) return false;
    await Promise.all(want.filter(k => !(k in this.structTiles)).map(async key => {
      const t = await getJSON(this.base + S.tiles[key]);
      for (const it of t.items) { it.xy = it.rings.map(r => r.map(([i, j]) => [t.origin[0] + i * t.q, t.origin[1] - j * t.q])); delete it.rings; }
      this.structTiles[key] = t.items;
    }));
    for (const k of had) if (!want.includes(k)) delete this.structTiles[k];
    this.items = want.flatMap(k => this.structTiles[k]);
    return true;
  }
  // phone only: once the view has settled more than a tile from the last centre, swap in the tiles around it
  async followStructures() {
    if (!this.lite || !this.state || this.structBusy || this.fly) return;
    const X = this.controls.target.x + this.ox, Y = this.oy - this.controls.target.z, [cx, cy] = this.structCentre || [X, Y];
    if (Math.hypot(X - cx, Y - cy) < this.man.layers.structures.tile_ft) return;
    this.structBusy = true;
    try { if (await this.structuresNear(X, Y)) this.buildStructures(year(this.state.date), this.state.detail); }
    finally { this.structBusy = false; }
  }

  async showTerrain(name, X, Y) {
    const p = await this.period(name);
    this.ground = p;
    const G = this.groups.terrain;
    G.clear(); G.add(p.mesh);
    for (const m of await this.fineTiles(p, X, Y)) G.add(m);
  }

  // ---------- structures for a year: footprints extruded on the terrain; the fair's detailed mesh where asked
  buildStructures(yr, detail) {
    this.setHot?.(null);
    for (const k of ["city", "fair"]) { this.groups[k].clear(); }
    this.picks = [];
    const useFairMesh = (detail?.fair ?? "best") !== "lod0" && yr === 1905;
    const acc = { city: { pos: [], col: [], picks: [] }, fair: { pos: [], col: [], picks: [] } };
    const h = (X, Y) => this.ground.h(X, Y);
    const hi = new Set(this.state?.highlight || []);
    for (const it of this.items) {
      if (it.sup) continue;                                    // the partial Sanborn redraw: plans only, for now
      if (it.y0 != null && it.y0 > yr) continue;
      // no end date = end unknown, not "still standing": a Sanborn record is shown for SANBORN_YEARS after its edition
      const end = it.y1 ?? (it.y0 != null ? it.y0 + SANBORN_YEARS : null);
      if (end != null && end < yr) continue;
      const fairRow = it.id.startsWith("f");
      if (fairRow && yr !== 1905) continue;                    // the exposition stood one summer
      if (fairRow && useFairMesh && (this.fairMeshIds.has(it.id) || this.detailWanted?.has(it.id))) continue;
      const A = fairRow && it.role === "fair" ? acc.fair : acc.city;
      const ring = it.xy[0];
      const gz = ring.map(([x, y]) => h(x, y));
      const base = Math.min(...gz) - 2, med = gz.slice().sort((a, b) => a - b)[gz.length >> 1];
      const top = med + (it.top ?? (it.st ? it.st * STOREY_DEFAULT : STOREY_DEFAULT));
      const colour = hi.has(it.id) ? HIGHLIGHT : fairRow ? (it.role === "fair" ? FAIR : CITY_OF_FAIR_MAP) : (COLOUR[it.con] || COLOUR.frame);
      const start = A.pos.length / 9;
      this.extrude(A, it.xy, base, top, colour, it.con === "frame" && !fairRow && ring.length === 4 && (it.st ?? 1) <= 3);
      A.picks.push({ start, count: A.pos.length / 9 - start, info: it });
    }
    for (const k of ["city", "fair"]) {
      const A = acc[k]; if (!A.pos.length) continue;
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(A.pos, 3));
      g.setAttribute("color", new THREE.Uint8BufferAttribute(A.col, 3, true));
      g.computeVertexNormals();
      const mesh = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }));
      mesh.userData.picks = A.picks; mesh.raycast = raycastRuns;
      this.groups[k].add(mesh);
    }
    if (useFairMesh) {
      const F = this.fairMesh, n = F.pos.length / 3, pos = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) { pos[3 * i] = F.pos[3 * i]; pos[3 * i + 1] = F.pos[3 * i + 2]; pos[3 * i + 2] = -F.pos[3 * i + 1]; }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      g.setIndex(new THREE.BufferAttribute(F.idx.slice(), 1));
      this.collapse(g.index, this.detailIds || []);
      g.computeVertexNormals();
      const col = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) col.set(FAIR.map(v => v / 255), 3 * i);
      for (const [id, s0, c0] of F.ranges) if (hi.has(id))
        for (let t = s0 * 3; t < (s0 + c0) * 3; t++) col.set(HIGHLIGHT.map(v => v / 255), 3 * F.idx[t]);
      g.setAttribute("color", new THREE.BufferAttribute(col, 3));
      const mesh = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }));
      const byId = Object.fromEntries(this.items.filter(i => i.id.startsWith("f")).map(i => [i.id, i]));
      mesh.userData.picks = F.ranges.map(([id, s, c]) => ({ start: s, count: c, info: byId[id] || { id } }));
      mesh.raycast = raycastRuns; this.groups.fair.add(mesh); this.fairShown = mesh;
      for (const d of this.detail || []) this.showDetail(d);
    }
  }

  extrude(A, rings, base, top, colour, gable) {
    const P = (x, y, z) => { A.pos.push(x - this.ox, z, -(y - this.oy)); A.col.push(...colour); };
    const tri = (a, b, c) => { P(...a); P(...b); P(...c); };
    let roofTop = top, ridge = null;
    const R = rings[0];
    if (gable) {   // a gable along the long side, rise 0.3 x the short side (the airship's rule)
      const L = [0, 1, 2, 3].map(k => Math.hypot(R[(k + 1) % 4][0] - R[k][0], R[(k + 1) % 4][1] - R[k][1]));
      const a = L[0] + L[2] < L[1] + L[3] ? 0 : 1, rise = 0.3 * Math.min(L[a], L[a + 2]);
      const mid = k => [(R[k][0] + R[(k + 1) % 4][0]) / 2, (R[k][1] + R[(k + 1) % 4][1]) / 2];
      ridge = [mid(a), mid(a + 2), top + rise, a];
    }
    for (const r of rings) for (let k = 0; k < r.length; k++) {
      const [x1, y1] = r[k], [x2, y2] = r[(k + 1) % r.length];
      tri([x1, y1, base], [x2, y2, base], [x2, y2, top]); tri([x1, y1, base], [x2, y2, top], [x1, y1, top]);
    }
    if (ridge) {
      const [m1, m2, zr, a] = ridge, c = k => R[k % 4];
      tri([...c(a), top], [...c(a + 1), top], [...m1, zr]);          // gable ends
      tri([...c(a + 2), top], [...c(a + 3), top], [...m2, zr]);
      tri([...c(a + 1), top], [...c(a + 2), top], [...m2, zr]); tri([...c(a + 1), top], [...m2, zr], [...m1, zr]);  // slopes
      tri([...c(a + 3), top], [...c(a), top], [...m1, zr]); tri([...c(a + 3), top], [...m1, zr], [...m2, zr]);
      return;
    }
    const contour = R.map(([x, y]) => new THREE.Vector2(x, y)), holes = rings.slice(1).map(r => r.map(([x, y]) => new THREE.Vector2(x, y)));
    const faces = THREE.ShapeUtils.triangulateShape(contour, holes), all = [...contour, ...holes.flat()];
    const roof = [Math.round(colour[0] * 0.8), Math.round(colour[1] * 0.8), Math.round(colour[2] * 0.8)];
    for (const [a, b, c] of faces) for (const v of [a, b, c]) { A.pos.push(all[v].x - this.ox, top, -(all[v].y - this.oy)); A.col.push(...roof); }
  }

  // ---------- water, lines, grounds, route
  flatPolys(group, polys, level, colour, offset = -2) {
    const mat = new THREE.MeshLambertMaterial({ color: colour, polygonOffset: true, polygonOffsetFactor: offset, polygonOffsetUnits: offset });
    for (const rings of polys) {
      const shape = new THREE.Shape(rings[0].map(([x, y]) => new THREE.Vector2(x - this.ox, y - this.oy)));
      for (const hr of rings.slice(1)) shape.holes.push(new THREE.Path(hr.map(([x, y]) => new THREE.Vector2(x - this.ox, y - this.oy))));
      const g = new THREE.ShapeGeometry(shape); g.rotateX(-Math.PI / 2);
      const m = new THREE.Mesh(g, mat); m.position.y = level; group.add(m);
    }
  }
  polysOf(f) { return f.type === "Polygon" ? [f.coordinates] : f.coordinates; }

  buildWater(yr) {
    this.groups.water.clear(); this.groups.rivers.clear();
    for (const f of this.water.features) {
      const p = f.properties, gp = this.ground?.name;
      // water that belongs to a ground period (the 1922 lakes and river, the 1902-05 river) shows with that ground,
      // and its river replaces today's; everything else as before
      const own = this.water.features.some(q => q.properties.kind === "river" && q.properties.period === gp);
      if (p.kind === "river" && (p.period || "") !== (own ? gp : "")) continue;
      if (p.period && p.kind !== "river") {
        if (p.period === gp && p.level_navd88 != null) this.flatPolys(this.groups.water, this.polysOf(f), p.level_navd88, 0x6f8d99);
        continue;
      }
      if (p.kind === "river") {   // flat at 4 ft over the city terrain; beyond it, at 2 ft on the earth's curve like the backdrop
        this.flatPolys(this.groups.rivers, this.polysOf(f), 4, 0x6f8d99, -1);
        const T = this.man.layers["terrain.today"];
        for (const m of this.groups.rivers.children) {
          const pos = m.geometry.attributes.position;
          for (let i = 0; i < pos.count; i++) {
            const x = pos.getX(i), z = pos.getZ(i), X = x + this.ox, Y = this.oy - z;
            const inCity = X > T.x0 && X < T.x0 + T.w * T.cell && Y < T.y1 && Y > T.y1 - T.h * T.cell;
            if (!inCity) pos.setY(i, 2 - 4 - (x * x + z * z) * (1 - 0.13) / (2 * 20.9e6));   // mesh sits at y = 4
          }
          pos.needsUpdate = true;
        }
        continue;
      }
      const guild = String(p.name).startsWith("Guild");
      // Guild's Lake: the fair's raised lake in 1905; before the fair, the Huber & Maxwell 1902 survey outline (the
      // nearest survey to any earlier year: the 1852 meander is the high-water ring); after 1905, drained, then filled
      if (guild) {
        const fair = p.in_1905 === 1, pre = !fair && p.year_from === 1902 && p.preferred === 1;
        if ((fair && yr === 1905) || (pre && yr < 1905)) this.flatPolys(this.groups.water, this.polysOf(f), p.level_navd88 ?? this.shoreLevel(f), 0x6f8d99);
        continue;
      }
      const shown = p.in_1905 === 1 ? yr >= 1900 && yr <= 1925 && gp !== "c1922"
        : (p.preferred === 1 && p.year_from != null && p.year_from <= yr && (p.year_to == null || p.year_to >= yr) && yr < 1990);
      if (shown && p.level_navd88 != null) this.flatPolys(this.groups.water, this.polysOf(f), p.level_navd88, 0x6f8d99);
    }
  }

  // a lake with no recorded level: water at the median ground height along its own outline (the shore the survey drew)
  shoreLevel(f) {
    if (f._shore != null) return f._shore;
    const hs = [];
    for (const rings of this.polysOf(f)) {
      const L = rings[0];
      for (let i = 0; i < L.length - 1; i++) {
        const [x1, y1] = L[i], [x2, y2] = L[i + 1], n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 40));
        for (let k = 0; k < n; k++) hs.push(this.ground.h(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n));
      }
    }
    hs.sort((a, b) => a - b);
    return (f._shore = hs[Math.floor(hs.length / 2)] ?? 10);
  }

  drape(group, lines, colour, lift = 3) {
    const pos = [];
    for (const L of lines) for (let k = 0; k < L.length - 1; k++) {
      for (const [x, y] of [L[k], L[k + 1]]) { const v = this.m(x, y, this.ground.h(x, y) + lift); pos.push(v.x, v.y, v.z); }
    }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    group.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: colour })));
  }
  // railways as the map symbol: a line with cross ties, steam railroads black, streetcars and interurbans rust
  // (sanborn-modeling build_city_model.py: ties 18 / 14 ft long, 3 ft thick, every 60 ft; user, 2026-11-27). The line
  // keeps a pixel width so it reads from the overview; the ties are on the ground at their size and show nearer in.
  static RAIL = { rail: { colour: 0x181614, tie: 18 }, electric: { colour: 0x964a2c, tie: 14 } };
  buildRails(rails) {
    const G = this.groups.rails, hills = !!(this.state?.layers || {}).hills_1906, c = this.renderer.domElement;
    this.railMats = [];
    const H = (x, y) => this.drawnHeight(x, y, hills) + 2.5;
    for (const [kind, lines] of Object.entries(rails)) {
      const R = Engine.RAIL[kind], seg = [], tp = [], ti = [];
      for (const L of lines) {
        let carry = 30;   // distance to the next tie (the first half a spacing in)
        for (let k = 0; k < L.length - 1; k++) {
          const [x1, y1] = L[k], [x2, y2] = L[k + 1], len = Math.hypot(x2 - x1, y2 - y1);
          if (!len) continue;
          const n = Math.max(1, Math.ceil(len / 30)), ux = (x2 - x1) / len, uy = (y2 - y1) / len;
          for (let j = 0; j < n; j++) {   // short steps, so the line follows the ground
            const a = this.m(x1 + (x2 - x1) * j / n, y1 + (y2 - y1) * j / n), b = this.m(x1 + (x2 - x1) * (j + 1) / n, y1 + (y2 - y1) * (j + 1) / n);
            seg.push(a.x, H(a.x + this.ox, this.oy - a.z), a.z, b.x, H(b.x + this.ox, this.oy - b.z), b.z);
          }
          let t = carry;
          for (; t < len; t += 60) {
            const cx = x1 + ux * t, cy = y1 + uy * t, hl = R.tie / 2, ht = 1.5, base = tp.length / 3;
            for (const [s1, s2] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {   // across the line by hl, along it by ht
              const X = cx - uy * hl * s1 + ux * ht * s2, Y = cy + ux * hl * s1 + uy * ht * s2, v = this.m(X, Y, H(X, Y) + 0.5);
              tp.push(v.x, v.y, v.z);
            }
            ti.push(base, base + 1, base + 2, base, base + 2, base + 3);
          }
          carry = t - len;   // the next tie's distance into the next segment
        }
      }
      if (seg.length) {
        const geo = new LineSegmentsGeometry(); geo.setPositions(seg);
        const mat = new LineMaterial({ color: R.colour, linewidth: kind === "rail" ? 2.2 : 1.8, worldUnits: false,
          polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 });
        mat.resolution.set(c.clientWidth || innerWidth, c.clientHeight || innerHeight); this.railMats.push(mat);
        const line = new LineSegments2(geo, mat); line.renderOrder = 3; G.add(line);
      }
      if (ti.length) {
        const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(tp, 3)); g.setIndex(ti);
        const ties = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: R.colour, side: THREE.DoubleSide,
          polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 }));
        ties.renderOrder = 3; G.add(ties);
      }
    }
  }
  linesOf(f) { return f.type === "LineString" ? [f.coordinates] : f.type === "MultiLineString" ? f.coordinates : f.type === "Polygon" ? f.coordinates : f.coordinates.flat(); }

  buildLines(yr) {
    for (const k of ["rails", "streets", "grounds", "fair_ways"]) this.groups[k].clear();
    const rails = { rail: [], electric: [] }, streets = [];
    for (const f of this.transport.features) {
      const p = f.properties;
      if (p.kind.startsWith("railway")) {   // steam railroads (railway=rail) apart from streetcars and interurbans (tram, light_rail, Booth's lines)
        if ((p.year_from == null || p.year_from <= yr) && (p.year_to == null || p.year_to >= yr)) rails[p.kind === "railway (rail)" ? "rail" : "electric"].push(...this.linesOf(f));
      } else streets.push(...this.linesOf(f));
    }
    this.buildRails(rails);
    this.drape(this.groups.streets, streets, 0xb8a888, 2);
    // parks (Macleay Park, from 1897): a green edge and a light tint on the ground, and a label
    const parks = this.grounds.features.filter(f => f.properties.kind === "park" && (f.properties.year_from ?? 0) <= yr && (f.properties.year_to == null || f.properties.year_to >= yr));
    this.parkTags = [];
    this.parkMats = [];
    const hills = !!(this.state?.layers || {}).hills_1906, c = this.renderer.domElement;
    for (const f of parks) {
      const polys = this.polysOf(f);
      for (const rings of polys) for (const L of rings) {   // the edge: a fat line in short steps, so it follows the canyon
        const dense = [];
        for (let i = 0; i < L.length - 1; i++) {
          const [x1, y1] = L[i], [x2, y2] = L[i + 1], n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 24));
          for (let k = 0; k < n; k++) dense.push([x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n]);
        }
        dense.push(L[L.length - 1]);
        const geo = new LineGeometry(); geo.setPositions(dense.flatMap(([x, y]) => { const v = this.m(x, y, this.drawnHeight(x, y, hills) + 4); return [v.x, v.y, v.z]; }));
        const mat = new LineMaterial({ color: 0x3f6b2e, linewidth: 3, worldUnits: false, polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 });
        mat.resolution.set(c.clientWidth || innerWidth, c.clientHeight || innerHeight); this.parkMats.push(mat);
        const line = new Line2(geo, mat); line.computeLineDistances(); line.renderOrder = 3; this.groups.grounds.add(line);
      }
      // the tint: a 30 ft grid laid on the ground over the park's bounds, cut to the outline by a mask
      const xs = polys.flat(2).map(q => q[0]), ys = polys.flat(2).map(q => q[1]);
      const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), CELL = 30;
      const nx = Math.ceil((x1 - x0) / CELL), ny = Math.ceil((y1 - y0) / CELL);
      const geo = new THREE.PlaneGeometry(1, 1, nx, ny), pos = geo.attributes.position, uv = geo.attributes.uv;
      for (let i = 0; i < pos.count; i++) {
        const X = x0 + uv.getX(i) * (x1 - x0), Y = y0 + uv.getY(i) * (y1 - y0), v = this.m(X, Y, this.drawnHeight(X, Y, hills) + 3);
        pos.setXYZ(i, v.x, v.y, v.z);
      }
      geo.computeVertexNormals();
      const cv = document.createElement("canvas"), W = 1024, H = Math.max(8, Math.round(W * (y1 - y0) / (x1 - x0)));
      cv.width = W; cv.height = H; const ctx = cv.getContext("2d"); ctx.fillStyle = "#fff"; ctx.beginPath();
      for (const rings of polys) for (const L of rings) L.forEach(([X, Y], i) => ctx[i ? "lineTo" : "moveTo"]((X - x0) / (x1 - x0) * W, (y1 - Y) / (y1 - y0) * H));
      ctx.fill("evenodd");
      const tex = new THREE.CanvasTexture(cv); tex.flipY = true;
      const tint = new THREE.MeshBasicMaterial({ color: 0x7fae52, alphaMap: tex, transparent: true, opacity: 0.32, depthWrite: false,
        polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
      const mesh = new THREE.Mesh(geo, tint); mesh.renderOrder = 2; this.groups.grounds.add(mesh);
      const p = f.properties, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
      this.parkTags.push({ text: p.name, v: this.m(cx, cy, this.drawnHeight(cx, cy, hills) + 80) });
    }
    if (yr === 1905) {
      this.drape(this.groups.grounds, this.grounds.features.filter(f => f.properties.kind === "fence").flatMap(f => this.linesOf(f)), 0x111111, 6);
      for (const f of this.fairWays.features) this.flatPolys(this.groups.fair_ways, this.polysOf(f), 0, 0xcdbf9f, -3);
      this.groups.fair_ways.children.forEach(m => { m.position.y = 0; this.dropOnGround(m); });
    }
  }
  dropOnGround(mesh) {  // lay a flat shape onto the terrain, 1.5 ft up
    const pos = mesh.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) { const X = pos.getX(i) + this.ox, Y = this.oy - pos.getZ(i); pos.setY(i, this.ground.h(X, Y) + 1.5); }
    pos.needsUpdate = true; mesh.geometry.computeVertexNormals();
  }

  buildRoute() {
    const G = this.groups.route; G.clear();
    if (this.flight) { this.routeTags = this.route.landmarks.map(L => ({ text: L.name, v: this.m(...L.xy, this.ground.h(...L.xy) + 180) })); return; }  // the flight draws its own course
    const pts = this.route.legs.flatMap(l => l.points).map(([x, y]) => this.m(x, y, this.ground.h(x, y) + ROUTE_ABOVE));
    const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
    G.add(new THREE.Mesh(new THREE.TubeGeometry(curve, pts.length * 4, 4, 6, false), new THREE.MeshBasicMaterial({ color: 0xf2c014 })));
    this.routeTags = this.route.landmarks.map(L => ({ text: L.name, v: this.m(...L.xy, this.ground.h(...L.xy) + 180) }));
  }

  heightAny(X, Y) {   // the city terrain where it reaches, the (bent) backdrop beyond
    const T = this.man.layers["terrain.today"];
    if (X > T.x0 && X < T.x0 + T.w * T.cell && Y < T.y1 && Y > T.y1 - T.h * T.cell) return this.ground.h(X, Y);
    const B = this.man.layers.backdrop, bh = this.backdropHts;
    const u = Math.min(Math.max((X - B.x0_centre) / B.cell, 0), B.w - 1.001), v = Math.min(Math.max((B.y0_centre - Y) / B.cell, 0), B.h - 1.001);
    const j = Math.floor(u), i = Math.floor(v), fu = u - j, fv = v - i;
    const z = bh[i * B.w + j] * (1 - fu) * (1 - fv) + bh[i * B.w + j + 1] * fu * (1 - fv) + bh[(i + 1) * B.w + j] * (1 - fu) * fv + bh[(i + 1) * B.w + j + 1] * fu * fv;
    const x = X - this.ox, zz = -(Y - this.oy);
    return z - (x * x + zz * zz) * (1 - 0.13) / (2 * 20.9e6);
  }
  // the height of what is drawn at a point: the 12 ft tile if loaded (else the overview), the 1906 hills piece where it
  // is shown and has data, the backdrop beyond the city terrain; the highest of them
  drawnHeight(X, Y, hills) {
    const T = this.man.layers["terrain.today"];
    if (!(X > T.x0 && X < T.x0 + T.w * T.cell && Y < T.y1 && Y > T.y1 - T.h * T.cell)) return this.heightAny(X, Y);
    let z = this.ground.h(X, Y);
    const P = this.ground.T, span = P.tile * P.cell, tx = Math.floor((X - P.x0) / span), ty = Math.floor((P.y1 - Y) / span);
    const fm = this.ground.fine[`${tx}_${ty}`];
    if (fm) {
      const G = fm.userData.grid, u = (X - G.x0c) / G.cell, v = (G.y1c - Y) / G.cell;
      if (u >= 0 && v >= 0 && u < G.w - 1 && v < G.h - 1) {
        const j = Math.floor(u), i = Math.floor(v), fu = u - j, fv = v - i, H = k => G.hts[k] * G.scale;
        z = H(i * G.w + j) * (1 - fu) * (1 - fv) + H(i * G.w + j + 1) * fu * (1 - fv) + H((i + 1) * G.w + j) * (1 - fu) * fv + H((i + 1) * G.w + j + 1) * fu * fv;
      }
    }
    if (hills && this.hillsGrid) {
      const { L, hts } = this.hillsGrid, q = Math.floor((X - L.x0) / L.cell), r = Math.floor((L.y1 - Y) / L.cell);
      if (q >= 0 && r >= 0 && q < L.w && r < L.h) {
        let best = -Infinity;   // the highest valid corner nearby (the piece is drawn between cell centres)
        for (const [dq, dr] of [[0, 0], [1, 0], [0, 1], [1, 1], [-1, 0], [0, -1]]) {
          const v = hts[(r + dr) * L.w + q + dq];
          if (v !== undefined && v !== L.nodata) best = Math.max(best, v * L.scale);
        }
        if (best > -Infinity) z = Math.max(z, best);
      }
    }
    return z;
  }

  buildWorks(yr) {
    const G = this.groups.works; G.clear();
    // drawn as screen-space lines (a fixed width in pixels), so a 20-mile canal reads from a regional view and a
    // gulch flume still reads close up: [colour, height above ground ft, width px]
    const KIND = { "flume": [0x8a4a1a, 14, 4], "spoil flume": [0xb0381a, 14, 4.5], "canal": [0x1f6f96, 6, 5], "ditch": [0x1f6f96, 6, 3] };
    const c = this.renderer.domElement;
    this.lineMats = [];
    for (const f of this.waterLines.features) {
      const p = f.properties, k = KIND[p.kind], yto = typeof p.year_to === "number" && p.year_to >= 0 ? p.year_to : null;
      if (!k || p.year_from == null || p.year_from > yr || (yto ?? p.year_from + 3) < yr) continue;
      for (const L of this.linesOf(f)) {
        if (L.length < 2) continue;
        const hills = !!(this.state?.layers || {}).hills_1906, dense = [];
        for (let i = 0; i < L.length - 1; i++) {   // short steps, so a straight run does not cut through a ridge
          const [x1, y1] = L[i], [x2, y2] = L[i + 1], n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 24));
          for (let s = 0; s < n; s++) dense.push([x1 + (x2 - x1) * s / n, y1 + (y2 - y1) * s / n]);
        }
        dense.push(L[L.length - 1]);
        const flat = dense.flatMap(([x, y]) => { const v = this.m(x, y, this.drawnHeight(x, y, hills) + k[1]); return [v.x, v.y, v.z]; });
        const geo = new LineGeometry(); geo.setPositions(flat);
        // the hills piece is drawn with a forward depth offset (-2) to win over the terrain; the works need a stronger one
        const mat = new LineMaterial({ color: k[0], linewidth: k[2], worldUnits: false, depthTest: true,
          polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 });
        mat.resolution.set(c.clientWidth || innerWidth, c.clientHeight || innerHeight);
        this.lineMats.push(mat);
        const line = new Line2(geo, mat); line.computeLineDistances(); line.renderOrder = 3;
        G.add(line);
      }
    }
  }

  // ---------- Cascades backdrop, bent for the earth's curve, sunk under the city terrain
  async buildBackdrop() {
    const B = this.man.layers.backdrop, h = new Int16Array(await this.data(B.file));
    this.backdropHts = h;
    const g = new THREE.PlaneGeometry(1, 1, B.w - 1, B.h - 1); g.rotateX(-Math.PI / 2);
    const T = this.man.layers["terrain.today"], pos = g.attributes.position, col = new Float32Array(pos.count * 3), c = new THREE.Color();
    const low = new THREE.Color(0xa7ad86), forest = new THREE.Color(0x4d5a45), rock = new THREE.Color(0x7d7468), snow = new THREE.Color(0xf4f6f7);
    const bend = (x, z, y) => y - (x * x + z * z) * (1 - 0.13) / (2 * 20.9e6);
    for (let i = 0; i < pos.count; i++) {
      const r = Math.floor(i / B.w), q = i % B.w, X = B.x0_centre + q * B.cell, Y = B.y0_centre - r * B.cell, v = h[i];
      const inCity = X > T.x0 + T.cell && X < T.x0 + (T.w - 1) * T.cell && Y < T.y1 - T.cell && Y > T.y1 - (T.h - 1) * T.cell;
      const x = X - this.ox, z = -(Y - this.oy);
      pos.setXYZ(i, x, inCity ? -400 : bend(x, z, v), z);
      if (v < 4500) c.copy(low).lerp(forest, Math.min(1, Math.max(0, v) / 1500)); else if (v < 7000) c.copy(forest).lerp(rock, (v - 4500) / 2500); else c.copy(rock).lerp(snow, Math.min(1, (v - 7000) / 900));
      col.set([c.r, c.g, c.b], i * 3);
    }
    g.setAttribute("color", new THREE.BufferAttribute(col, 3)); g.computeVertexNormals();
    const bm = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true })); bm.userData.plain = bm.material; bm.userData.elev = col.slice();
    this.groups.backdrop.add(bm);
    // Rainier is below the horizon from Portland at this scale and its label sat on St. Helens's (user, 2026-11-28)
    this.peakTags = B.peaks.filter(p => p.name !== "Mt. Rainier").map(p => { const x = p.xy[0] - this.ox, z = -(p.xy[1] - this.oy); return { text: `${p.name} ${p.ft.toLocaleString()} ft`, v: new THREE.Vector3(x, bend(x, z, p.ft) + 1500, z), far: true }; });
  }

  // ---------- applying a scene state
  async apply(state, { flySeconds = 1.6 } = {}) {
    this.state = state;
    const yr = year(state.date);
    const [tx, ty] = state.camera.target;
    await this.showTerrain(this.surface || state.terrain || this.periodFor(yr), tx, ty);
    if (this.lite) await this.structuresNear(tx, ty);
    this.buildStructures(yr, state.detail);
    this.buildWater(yr);
    this.buildLines(yr);
    this.buildRoute();
    await this.buildHills(); this.buildWorks(yr); this.buildSurveys();
    const on = state.layers || {};
    for (const [k, g] of Object.entries(this.groups)) g.visible = k === "terrain" || on[k] === true;
    this.groups.fair_ways.visible = !!(on.fair_ways || on.grounds);
    if (state.ground) await this.setGround(state.ground); else { this.groundMode = on.change ? "change" : "elevation"; await this.paint(); }
    this.camera.fov = state.camera.fov || 45; this.camera.updateProjectionMatrix();
    const to = { pos: this.m(...state.camera.position), tgt: this.m(...state.camera.target) };
    if (flySeconds > 0 && this.started) this.fly = { from: { pos: this.camera.position.clone(), tgt: this.controls.target.clone() }, to, t0: performance.now(), dur: flySeconds * 1000 };
    else { this.camera.position.copy(to.pos); this.controls.target.copy(to.tgt); }
    this.started = true; this.placePins();
    this.details ??= this.loadDetail();                          // the first view stands: now the detailed models
    this.labelsOn = state.labels ?? "landmarks";
    if (this.flight) { this.flight.stop(); this.flight.mode = state.camera.mode === "orbit" || !state.camera.mode ? "orbit" : state.camera.mode;
      this.controls.enabled = this.flight.mode === "orbit"; this.flight.group.visible = !!(state.layers || {}).route;
      if (state.clock && state.clock[0]) this.flight.setTime(clockToS(state.clock[0]), true); }
  }

  // ---------- the historic surveys' coverage: a dashed outline on the ground for each; the page draws the labels
  buildSurveys() {
    const G = this.groups.surveys; G.clear(); this.surveyMats = []; this.surveyLabels = [];
    if (!this.surveys) return;
    const hills = !!(this.state?.layers || {}).hills_1906, c = this.renderer.domElement;
    for (const f of this.surveys.features) {
      const ring = this.polysOf(f)[0][0], dense = [];
      for (let i = 0; i < ring.length - 1; i++) {
        const [x1, y1] = ring[i], [x2, y2] = ring[i + 1], n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 30));
        for (let k = 0; k < n; k++) dense.push([x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n]);
      }
      dense.push(ring[ring.length - 1]);
      const geo = new LineGeometry(); geo.setPositions(dense.flatMap(([x, y]) => { const v = this.m(x, y, this.drawnHeight(x, y, hills) + 6); return [v.x, v.y, v.z]; }));
      const mat = new LineMaterial({ color: 0x5b3f8c, linewidth: 2.5, worldUnits: false, dashed: true, dashSize: 60, gapSize: 35,
        polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -6 });
      mat.resolution.set(c.clientWidth || innerWidth, c.clientHeight || innerHeight); this.surveyMats.push(mat);
      const line = new Line2(geo, mat); line.computeLineDistances(); line.renderOrder = 3; G.add(line);
      // the label at the outline's northernmost point, so neighbouring surveys' labels do not share a spot
      const top = ring.reduce((a, q) => q[1] > a[1] ? q : a, ring[0]);
      this.surveyLabels.push({ id: f.properties.survey_id, v: this.m(top[0], top[1], this.drawnHeight(top[0], top[1], hills) + 40) });
    }
  }
  project(v) {
    const q = v.clone().project(this.camera), r = this.renderer.domElement.getBoundingClientRect();
    return q.z < 1 && Math.abs(q.x) < 1.05 && Math.abs(q.y) < 1.05 ? { x: (q.x + 1) / 2 * r.width, y: (1 - q.y) / 2 * r.height } : null;
  }

  // ---------- pins: the stories' index (pins.json); posts in the scene, labels drawn by the page (onPins)
  setPins(list) {
    this.pinGroup.clear();
    const mat = new THREE.MeshLambertMaterial({ color: 0xb5452a });
    this.pins = list.map(p => {
      const g = new THREE.Group();
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(2.2, 2.2, 150, 8), mat); stem.position.y = 75;
      const head = new THREE.Mesh(new THREE.SphereGeometry(13, 16, 10), mat); head.position.y = 160;
      g.add(stem, head); g.userData.pin = p; this.pinGroup.add(g);
      return { p, g };
    });
    this.placePins();
  }
  placePins() { for (const { p, g } of this.pins) g.position.copy(this.m(...p.xy, this.ground ? this.ground.h(...p.xy) : 0)); }
  projectPins() {   // screen position of each pin's head, null when behind the camera or off screen
    const v = new THREE.Vector3(), r = this.renderer.domElement.getBoundingClientRect();
    return this.pins.map(({ p, g }) => {
      v.set(0, 175, 0).multiply(g.scale).add(g.position).project(this.camera);
      if (!(v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.05)) return null;
      return { id: p.id, x: (v.x + 1) / 2 * r.width, y: (1 - v.y) / 2 * r.height };
    });
  }
  screenOf(obj) {   // screen position of a 3D object (the airship), or null
    const v = new THREE.Vector3(), r = this.renderer.domElement.getBoundingClientRect();
    obj.getWorldPosition(v).project(this.camera);
    return v.z < 1 && Math.abs(v.x) < 1 && Math.abs(v.y) < 1 ? { x: (v.x + 1) / 2 * r.width, y: (1 - v.y) / 2 * r.height } : null;
  }

  // compass: the view's heading in degrees clockwise from north (model north is -z), and a turn to face north
  heading() {
    const d = this.controls.target.clone().sub(this.camera.position);
    return (Math.atan2(d.x, -d.z) * 180 / Math.PI + 360) % 360;
  }
  faceNorth(seconds = 1.2) {
    const tgt = this.controls.target.clone(), off = this.camera.position.clone().sub(tgt), r = Math.hypot(off.x, off.z);
    const to = { pos: new THREE.Vector3(tgt.x, this.camera.position.y, tgt.z + r), tgt };
    this.fly = { from: { pos: this.camera.position.clone(), tgt: tgt.clone() }, to, t0: performance.now(), dur: seconds * 1000 };
  }

  setLayer(k, v) { if (this.groups[k]) this.groups[k].visible = v; if (k === "grounds") this.groups.fair_ways.visible = v; }

  async setYear(yr) {
    const s = { ...this.state, date: String(yr), terrain: this.surface || this.periodFor(yr) };
    const [tx, ty] = this.ox ? [this.controls.target.x + this.ox, this.oy - this.controls.target.z] : s.camera.target;
    await this.showTerrain(s.terrain, tx, ty);
    if (this.lite) await this.structuresNear(tx, ty);
    this.state = s;
    this.buildStructures(yr, s.detail); this.buildWater(yr); this.buildLines(yr); this.buildRoute(); this.buildWorks(yr); this.buildSurveys();
    await this.paint(); this.placePins();
    for (const k of ["city", "fair", "water", "rivers", "rails", "streets", "route", "grounds", "fair_ways", "backdrop", "hills_1906", "works", "surveys"]) this.groups[k].visible = this.visibleWanted?.[k] ?? this.groups[k].visible;
  }

  hitAt(clientX, clientY) {      // the building under a screen point: { mesh, pick } or null
    const r = this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2((clientX - r.left) / r.width * 2 - 1, -((clientY - r.top) / r.height) * 2 + 1);
    const ray = this.ray ??= new THREE.Raycaster(); ray.setFromCamera(ndc, this.camera);
    const meshes = [...this.groups.city.children, ...this.groups.fair.children].filter(m => m.visible && m.parent.visible);
    const hit = ray.intersectObjects(meshes, false)[0];
    if (!hit) return null;
    const d = hit.object.userData.detail;
    if (d) {                                 // a detailed model: the piece under the pointer; lawns, walks and lamps are nobody's
      const i = pieceMap(hit.object, d.pieces)[hit.faceIndex], info = d.pieces[i]?.info;
      return info ? { mesh: hit.object, detail: d, pick: { start: i, count: Infinity, info } } : null;
    }
    const picks = hit.object.userData.picks || [];
    let lo = 0, hi = picks.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (picks[mid].start <= hit.faceIndex) lo = mid; else hi = mid - 1; }
    return picks[lo] ? { mesh: hit.object, pick: picks[lo] } : null;
  }

  pick(clientX, clientY) { return this.hitAt(clientX, clientY)?.pick.info || null; }

  // hovering: light the building under the pointer (a block's triangles, or a piece of a detailed model); returns its info
  hover(clientX, clientY) {
    const h = clientX == null ? null : this.hitAt(clientX, clientY);
    this.setHot(h);
    return h?.pick.info || null;
  }

  setHot(h) {
    const id = h ? (h.detail ? h.detail.id + "#" : h.pick.info.id + "@") + h.pick.start : null;
    if (id && this.hot?.id === id && this.hot.mesh.parent) return;
    this.hot?.undo(); this.hot = null;
    if (!h) return;
    const HOT = new THREE.Color(0xff6b3d);
    if (h.detail) {                            // a piece of a detailed model: its triangles drawn once more, tinted, over themselves
      const p = h.detail.pieces[h.pick.start];
      p.skins ??= h.detail.meshes.map(o => skin(o, pieceMap(o, h.detail.pieces), h.pick.start, HOT)).filter(Boolean);
      for (const [o, m] of p.skins) o.add(m);
      this.hot = { id, mesh: h.mesh, undo: () => { for (const [o, m] of p.skins) o.remove(m); } };
      return;
    }
    const g = h.mesh.geometry, c = g.attributes.color, ix = g.index?.array, vs = new Set();
    for (let k = 3 * h.pick.start; k < 3 * (h.pick.start + h.pick.count); k++) vs.add(ix ? ix[k] : k);
    const saved = [...vs].map(v => [v, c.getX(v), c.getY(v), c.getZ(v)]), t = new THREE.Color();
    for (const [v, r, gg, b] of saved) { t.setRGB(r, gg, b).lerp(HOT, .6); c.setXYZ(v, t.r, t.g, t.b); }
    c.needsUpdate = true;
    this.hot = { id, mesh: h.mesh, undo: () => { for (const [v, r, gg, b] of saved) c.setXYZ(v, r, gg, b); c.needsUpdate = true; } };
  }

  frame(now) {
    const dt = Math.min(0.1, (now - (this.lastT ?? now)) / 1000); this.lastT = now;
    if (this.fly) {
      const f = this.fly, u = Math.min(1, (now - f.t0) / f.dur), e = u * u * (3 - 2 * u);
      this.camera.position.lerpVectors(f.from.pos, f.to.pos, e); this.controls.target.lerpVectors(f.from.tgt, f.to.tgt, e);
      if (u >= 1) this.fly = null;
    }
    if (this.flight) this.flight.update(dt, now);           // a timed flight drives the camera in Follow / Gondola
    if (!this.flight || this.flight.mode === "orbit") this.controls.update();
    if (this.lite && now - (this.structCheck ?? 0) > 1000) { this.structCheck = now; this.followStructures(); }
    for (const { g } of this.pins) g.scale.setScalar(Math.max(1, this.camera.position.distanceTo(g.position) / 2500));
    this.renderer.render(this.scene, this.camera);
    this.drawTags();
    this.onPins?.(this.projectPins());
    this.onFrame?.();
  }

  drawTags() {
    if (!this.tagsEl) return;
    const want = [];
    if (this.groups.route.visible && this.labelsOn !== "none") want.push(...(this.routeTags || []));
    if (this.groups.backdrop.visible) want.push(...(this.peakTags || []));   // the mountains are always named
    if (this.groups.grounds.visible) want.push(...(this.parkTags || []));
    while (this.tags.length < want.length) { const el = document.createElement("div"); el.className = "tag"; this.tagsEl.append(el); this.tags.push(el); }
    const v = new THREE.Vector3(), r = this.renderer.domElement.getBoundingClientRect();
    this.tags.forEach((el, i) => {
      const t = want[i];
      if (!t) { el.hidden = true; return; }
      v.copy(t.v).project(this.camera);
      const vis = v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.05 && (t.far || this.camera.position.distanceTo(t.v) < 12000);
      el.hidden = !vis;
      if (vis) { el.textContent = t.text; el.style.transform = `translate(${(v.x + 1) / 2 * r.width}px, ${(1 - v.y) / 2 * r.height}px) translate(-50%, -110%)`; }
    });
  }
}
