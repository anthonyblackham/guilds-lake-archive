// The airship flight of 26 September 1905 on the engine: the route smoothed and given its heights, the timing
// from the 1905 newspaper sketch, the airship, and the Follow / Gondola cameras. Ported from the flythrough
// (sanborn-modeling/viewer/airship/index.html, 2026-11-27) so both tell the same flight; the route comes from the
// base (data/route, EPSG:2913) instead of the flythrough's own model frame.
import * as THREE from "three";

const CRUISE = 300, ROOF = 147, LOW = 165, TURN_FT = 90, T0 = 11 * 3600 + 18 * 60, TOTAL_S = 3300;

function chaikin(pts, passes) {
  for (let n = 0; n < passes; n++) {
    const out = [pts[0]];
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1];
      out.push([0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1], b[2]], [0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1], b[2]]);
    }
    out.push(pts[pts.length - 1]); pts = out;
  }
  return pts;
}
function comeAbout(pts) {  // a drawn hairpin: carry on, swing out to the side the next leg lies on, rejoin
  const out = [pts[0]];
  for (let i = 1; i < pts.length - 1; i++) {
    const a = pts[i - 1], v = pts[i], b = pts[i + 1];
    let ux = v[0] - a[0], uz = v[1] - a[1], wx = b[0] - v[0], wz = b[1] - v[1];
    const lu = Math.hypot(ux, uz), lw = Math.hypot(wx, wz);
    out.push(v);
    if (!lu || !lw) continue;
    ux /= lu; uz /= lu; wx /= lw; wz /= lw;
    if (ux * wx + uz * wz > -0.5) continue;
    const c = pts[i + 2] || b, cr = ux * (c[1] - v[1]) - uz * (c[0] - v[0]);
    const s = cr >= 0 ? 1 : -1, nx = -uz * s, nz = ux * s, R = TURN_FT;
    out.push([v[0] + ux * R + nx * 0.7 * R, v[1] + uz * R + nz * 0.7 * R, b[2]], [v[0] + nx * 1.8 * R, v[1] + nz * 1.8 * R, b[2]]);
  }
  out.push(pts[pts.length - 1]);
  return out;
}
const smooth = t => { t = Math.min(Math.max(t, 0), 1); return t * t * (3 - 2 * t); };
export const clockToS = s => { const [h, m] = s.split(":").map(Number); return h * 3600 + m * 60 - T0; };
export const sToClock = s => { const a = T0 + s, h = Math.floor(a / 3600), m = Math.floor(a % 3600 / 60); return `${h > 12 ? h - 12 : h}:${String(m).padStart(2, "0")}`; };

export const LEG_TEXT = [
  ["Outbound from the Exposition", "almost straight to the Chamber of Commerce, at 300 ft"],
  ["Chamber of Commerce to the Post Office", "out over 4th, then south to Morrison, at rooftop height"],
  ["Along Morrison past the Post Office", "to 6th, at rooftop height"],
  ["Turning up 6th toward the Oregonian", "at rooftop height"],
  ["Over the Oregonian roof, by the tower", "message dropped at 11:48"],
  ["Return to the Exposition", "up Washington St to 23rd, then on a diagonal; arrived 12:13"],
];

export class Flight {
  constructor(engine) {
    this.e = engine; this.t = 0; this.mode = "orbit"; this.group = new THREE.Group(); engine.scene.add(this.group);
    this.run = null; this.look = new THREE.Vector3();
  }

  // model x/z <-> EPSG
  X(x) { return x + this.e.ox; } Y(z) { return this.e.oy - z; }
  g(x, z) { return this.e.ground.h(this.X(x), this.Y(z)); }

  build() {
    const legs = this.e.route.legs;
    const runs = [[], []];
    legs.forEach((L, k) => L.points.forEach(([X, Y], i) => {
      const run = runs[k ? 1 : 0];
      if (i === 0 && run.length) return;
      run.push([X - this.e.ox, -(Y - this.e.oy), k]);
    }));
    const flat = [];
    runs.forEach((run, r) => chaikin(comeAbout(run), 4).forEach((p, i) => { if (r && !i) return; flat.push({ x: p[0], z: p[1], leg: p[2] }); }));
    const dense = [];
    for (let i = 0; i < flat.length - 1; i++) {
      const a = flat[i], b = flat[i + 1], n = Math.max(1, Math.ceil(Math.hypot(b.x - a.x, b.z - a.z) / 20));
      for (let s = 0; s < n; s++) dense.push({ x: a.x + (b.x - a.x) * s / n, z: a.z + (b.z - a.z) * s / n, leg: b.leg });
    }
    dense.push({ ...flat[flat.length - 1] });
    let d = 0;
    dense.forEach((p, i) => { if (i) d += Math.hypot(p.x - dense[i - 1].x, p.z - dense[i - 1].z); p.d = d; p.g = this.g(p.x, p.z); });
    const total = d;
    dense.forEach((p, i) => { let s = 0, n = 0; for (let k = Math.max(0, i - 30); k < Math.min(dense.length, i + 31); k++) { s += dense[k].g; n++; } p.gs = s / n; });
    const legEnd = legs.map((_, k) => Math.max(...dense.filter(p => p.leg === k).map(p => p.d)));
    const chamberD = legEnd[0], gStart = dense[0].g, gEnd = dense[dense.length - 1].g;
    const gRoof = dense.reduce((b, p) => Math.abs(p.d - chamberD) < Math.abs(b.d - chamberD) ? p : b).g;
    const altAt = p => {
      const climb = 1500, lowEnd = legEnd[4];
      let a = p.gs + CRUISE;
      if (p.d < climb) a = gStart + 10 + (a - gStart - 10) * smooth(p.d / climb);
      if (p.d > chamberD - climb && p.d < chamberD) a = gRoof + ROOF + (a - gRoof - ROOF) * smooth((chamberD - p.d) / climb);
      if (p.d >= chamberD) {
        const low = p.gs + LOW, fromRoof = gRoof + ROOF + (low - gRoof - ROOF) * smooth((p.d - chamberD) / 400);
        a = p.d <= lowEnd ? fromRoof : low + (a - low) * smooth((p.d - lowEnd) / 2500);
      }
      if (total - p.d < climb) a = gEnd + 10 + (a - gEnd - 10) * smooth((total - p.d) / climb);
      return a;
    };
    dense.forEach(p => p.y = altAt(p));
    Object.assign(this, { dense, total, legEnd, chamberD });
    // clock -> distance (monotone cubic through the times on the drawing: down 11:22, as the Morning Oregonian of
    // 27 Sep 1905 confirms: 33 minutes in the air, 22 on the roof)
    this.keys = [[0, 0], [4 * 60, chamberD], [26 * 60, chamberD], [30 * 60, legEnd[3] + (legEnd[4] - legEnd[3]) * 0.45], [55 * 60, total]];
    const n = this.keys.length, del = [], m = new Array(n).fill(0);
    for (let k = 0; k < n - 1; k++) del.push((this.keys[k + 1][1] - this.keys[k][1]) / (this.keys[k + 1][0] - this.keys[k][0]));
    for (let k = 1; k < n - 1; k++) m[k] = del[k - 1] * del[k] <= 0 ? 0 : 2 / (1 / del[k - 1] + 1 / del[k]);
    this.slopes = m;
    // the dashed yellow course and the ship
    this.group.clear();
    const pts = dense.filter((_, i) => i % 3 === 0 || i === dense.length - 1).map(p => new THREE.Vector3(p.x, p.y, p.z));
    const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
    const dashes = curve.getLength() / 70;
    const mat = new THREE.MeshBasicMaterial({ color: 0xf2c014, transparent: true, opacity: 0.92 });
    mat.onBeforeCompile = sh => {
      sh.uniforms.dashN = { value: dashes };
      sh.vertexShader = `varying float vDash;\n` + sh.vertexShader.replace("#include <begin_vertex>", `#include <begin_vertex>\nvDash = uv.x;`);
      sh.fragmentShader = `uniform float dashN;\nvarying float vDash;\n` + sh.fragmentShader.replace("void main() {", `void main() {\n  if (fract(vDash * dashN) > 0.6) discard;`);
    };
    this.course = new THREE.Mesh(new THREE.TubeGeometry(curve, pts.length * 2, 2.5, 6, false), mat); this.group.add(this.course);
    const ship = new THREE.Group();
    const env = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), new THREE.MeshLambertMaterial({ color: 0xe8dcc0 }));
    env.scale.set(32, 8.5, 8.5); ship.add(env);
    const frameMat = new THREE.MeshLambertMaterial({ color: 0x4a3f33 });
    const keel = new THREE.Mesh(new THREE.BoxGeometry(40, 0.6, 1.6), frameMat); keel.position.y = -15; ship.add(keel);
    for (const x of [-16, -6, 6, 16]) { const s = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 8, 4), frameMat); s.position.set(x, -11, 0); ship.add(s); }
    this.prop = new THREE.Mesh(new THREE.BoxGeometry(0.4, 7, 0.8), frameMat); this.prop.position.set(22, -15, 0); ship.add(this.prop);
    this.ship = ship; this.group.add(ship);
    // the City of Portland modelled from photos takes the plain ship's place once loaded (its origin is the car's keel)
    this.e.craft("city_of_portland").then(c => {
      if (!c) return;
      ship.clear(); c.group.position.set(-1.5, -15.8, 0); ship.add(c.group); this.prop = c.screw || this.prop;
    }).catch(err => console.warn("airship model", err));
    this.setTime(0, true);
  }

  distAt(t) {
    const K = this.keys, S = this.slopes;
    for (let k = 1; k < K.length; k++) if (t <= K[k][0]) {
      const [t0, d0] = K[k - 1], [t1, d1] = K[k], h = t1 - t0;
      if (h <= 0 || d1 === d0) return d1;
      const u = (t - t0) / h, u2 = u * u, u3 = u2 * u;
      return (2 * u3 - 3 * u2 + 1) * d0 + (u3 - 2 * u2 + u) * h * S[k - 1] + (-2 * u3 + 3 * u2) * d1 + (u3 - u2) * h * S[k];
    }
    return this.total;
  }
  pointAt(dd) {
    const D = this.dense; let lo = 0, hi = D.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (D[m].d < dd) lo = m; else hi = m; }
    const a = D[lo], b = D[hi], f = b.d > a.d ? (dd - a.d) / (b.d - a.d) : 0;
    return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, z: a.z + (b.z - a.z) * f, leg: b.leg };
  }
  onRoof() { return this.t > 4 * 60 && this.t < 26 * 60; }
  leg() { return this.onRoof() ? null : this.pointAt(this.distAt(this.t)).leg; }

  setTime(t, snap = false) {
    this.t = Math.min(Math.max(t, 0), TOTAL_S);
    const dd = this.distAt(this.t), p = this.pointAt(dd), q = this.pointAt(Math.min(this.total, dd + 60)), r = this.pointAt(Math.max(0, dd - 20));
    this.ship.position.set(p.x, p.y, p.z);
    if (Math.hypot(q.x - r.x, q.z - r.z) > 1) {
      const want = Math.atan2(-(q.z - r.z), q.x - r.x);
      let dy = want - this.ship.rotation.y; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
      this.ship.rotation.y += snap ? dy : dy * 0.12;
    }
    this.p = p; this.snap = snap;
  }

  // run the clock from one time to another over `seconds` of real time (a narrative step)
  play(fromClock, toClock, seconds, mode = "follow") {
    const a = clockToS(fromClock), b = clockToS(toClock);
    this.setTime(a, true); this.mode = mode; this.e.controls.enabled = mode === "orbit";
    this.run = { a, b, t0: performance.now(), dur: Math.max(0.5, seconds) * 1000 };
  }
  stop() { this.run = null; }

  update(dt, now) {
    if (!this.ship) return;
    if (this.run) {
      const u = Math.min(1, Math.max(0, (now - this.run.t0) / this.run.dur));
      this.setTime(this.run.a + (this.run.b - this.run.a) * u);
      if (u >= 1) this.run = null;
    }
    this.prop.rotation.x += (this.onRoof() ? 0 : 1) * dt * 40;
    const p = this.p, cam = this.e.camera, fx = Math.cos(this.ship.rotation.y), fz = -Math.sin(this.ship.rotation.y);
    this.ship.visible = this.mode !== "gondola";
    if (this.mode === "follow") {
      const want = new THREE.Vector3(p.x - fx * 230 + fz * 120, p.y + 90, p.z - fz * 230 - fx * 120);
      if (cam.position.distanceTo(want) > 700) this.snap = true;   // slow frames (a hidden tab, a weak phone): catch up, never lose the ship
      cam.position.lerp(want, this.snap ? 1 : 1 - Math.pow(0.02, dt));
      this.look.lerp(new THREE.Vector3(p.x + fx * 50, p.y - 20, p.z + fz * 50), this.snap ? 1 : 1 - Math.pow(0.01, dt));
      cam.lookAt(this.look); this.e.controls.target.copy(this.look); this.snap = false;
    } else if (this.mode === "gondola") {
      cam.position.set(p.x - fx * 4, p.y - 14, p.z - fz * 4);
      cam.lookAt(p.x + fx * 400, p.y - 140, p.z + fz * 400);
    }
  }
}

// Captain Thomas S. Baldwin's captive balloon at the Aeronautic Concourse (Sunday Oregonian, 10 Sep 1905, part 2
// p 18): 16,000 cu ft of gas (a sphere about 31 ft across) in a net, a basket for two, held by a wire cable let out
// and wound in by a gasoline engine, "nearly 1600 feet" up. Launched from a plank platform on the open shore by the
// airship house (UO PH037 b216 00473). Here it goes up and comes down on a loop, like the airship.
export const BALLOON_XY = [7634932.65, 690237.46];    // EPSG:2913: solved from two photos (LoC 2002722167, MCL JWpic-000168)
export class Balloon {
  constructor(engine, parent) {
    this.e = engine; this.group = new THREE.Group(); parent.add(this.group);
    const [X, Y] = BALLOON_XY;
    this.x = X - engine.ox; this.z = -(Y - engine.oy); this.g = engine.ground.h(X, Y);
    const at = engine.man.layers.fair_craft?.balloon_at;   // the platform's top, where the concourse model has its platform
    if (at) this.g = at[2] - 2;
    const R = 15.6;
    const ride = new THREE.Group();                     // origin at the basket floor
    const env = new THREE.Mesh(new THREE.SphereGeometry(R, 32, 20), new THREE.MeshLambertMaterial({ color: 0xf3e9cf, emissive: 0x2a2418 }));
    env.scale.y = 1.06; env.position.y = 22 + R; ride.add(env);
    const net = new THREE.Mesh(new THREE.SphereGeometry(R * 1.01, 16, 10),
      new THREE.MeshBasicMaterial({ color: 0x5b4a36, wireframe: true, transparent: true, opacity: 0.55 }));
    net.scale.y = 1.06; net.position.copy(env.position); ride.add(net);
    const cord = new THREE.LineBasicMaterial({ color: 0x4a3f33 });
    const pts = [];
    for (let k = 0; k < 8; k++) {                       // the net's cords gathered to the load ring, then to the basket
      const a = k / 8 * Math.PI * 2;
      pts.push(new THREE.Vector3(Math.cos(a) * R * 0.75, 22 + R * 0.35, Math.sin(a) * R * 0.75), new THREE.Vector3(0, 12, 0));
      pts.push(new THREE.Vector3(0, 12, 0), new THREE.Vector3(Math.cos(a) * 1.8, 3.5, Math.sin(a) * 1.8));
    }
    ride.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), cord));
    const basket = new THREE.Mesh(new THREE.BoxGeometry(4, 3.5, 4), new THREE.MeshLambertMaterial({ color: 0x8a6a3e }));
    basket.position.y = 1.75; ride.add(basket);
    this.ride = ride; this.group.add(ride);
    const deck = new THREE.Mesh(new THREE.BoxGeometry(30, 2, 30), new THREE.MeshLambertMaterial({ color: 0xa08460 }));
    deck.position.set(this.x, this.g + 1, this.z); if (!at) this.group.add(deck);
    engine.craft("captive_balloon").then(c => { if (c) { ride.clear(); c.group.position.y = 1.6; ride.add(c.group); } })
      .catch(err => console.warn("balloon model", err));
    this.cableGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
    this.group.add(new THREE.Line(this.cableGeo, new THREE.LineBasicMaterial({ color: 0x2a241c })));
    this.place(0);
  }
  // one round in CYCLE seconds: on the platform, wound out to TOP ft, a look round, wound back in
  static CYCLE = 150; static TOP = 1500;
  heightAt(t) {
    const s = t % Balloon.CYCLE;
    if (s < 20) return 0;                               // passengers in
    if (s < 70) return Balloon.TOP * smooth((s - 20) / 50);
    if (s < 95) return Balloon.TOP;
    if (s < 145) return Balloon.TOP * (1 - smooth((s - 95) / 50));
    return 0;
  }
  place(t) {
    const h = this.heightAt(t), y = this.g + 2 + h;
    this.ride.position.set(this.x + Math.sin(t * 0.3) * h * 0.01, y, this.z + Math.cos(t * 0.23) * h * 0.01);   // a little drift on the cable
    const p = this.cableGeo.attributes.position;
    p.setXYZ(0, this.x, this.g + 2, this.z); p.setXYZ(1, this.ride.position.x, y, this.ride.position.z); p.needsUpdate = true;
    this.cableGeo.computeBoundingSphere();
  }
  update(now, cam, orbit) {
    this.place(now / 1000);
    // about 40 ft tall: drawn larger from far off (as the airship is), so it can be seen from the overview
    this.ride.scale.setScalar(orbit ? Math.max(1, cam.position.distanceTo(this.ride.position) / 2200) : 1);
  }
}

// George Tomlinson's Gelatine, the fair's other airship, on a round over the grounds. The circuit is made up: the fair's
// airships flew over the grounds, but no round is recorded. It passes low by the concourse exactly where the stereograph
// "Baldwin's latest airship returning from a flight" (LoC 2002722167) caught her, on the same heading.
// Feet from the engine's origin: east, north, and the car's height (NAVD88).
export const GELATINE_ROUND = [
  [-1599, -1135, 76], [-1480, -620, 115], [-1750, 150, 200], [-2050, 1200, 290], [-1500, 2150, 330], [-700, 1550, 320],
  [-250, 450, 290], [500, -250, 300], [1300, -900, 340], [950, -1800, 380], [0, -2300, 390], [-950, -2150, 350], [-1700, -1720, 200]];
export class Gelatine {
  static ROUND = 180;   // seconds
  constructor(engine, parent) {
    this.ship = new THREE.Group(); this.ship.visible = false; parent.add(this.ship);
    this.curve = new THREE.CatmullRomCurve3(GELATINE_ROUND.map(([x, y, z]) => new THREE.Vector3(x, z, -y)), true, "centripetal");
    this.curve.arcLengthDivisions = 800; this.ship.rotation.order = "YZX"; this.t = 0;
    engine.craft("gelatine").then(c => { if (c) { this.ship.add(c.group); this.screw = c.screw; this.ship.visible = true; } })
      .catch(err => console.warn("Gelatine model", err));
  }
  update(now, dt, cam, orbit) {
    if (!this.ship.visible) return;
    const u = (now / 1000 / Gelatine.ROUND) % 1, p = this.curve.getPointAt(u), d = this.curve.getTangentAt(u);
    this.ship.position.copy(p);
    this.ship.rotation.set(0, Math.atan2(-d.z, d.x), Math.asin(d.y));
    if (this.screw) this.screw.rotation.x += dt * 40;
    this.ship.scale.setScalar(orbit ? Math.max(1, cam.position.distanceTo(p) / 2200) : 1);   // larger from far off, as the others
  }
}
