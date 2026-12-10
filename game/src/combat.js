// Kiếm của Linh (dựng bằng code) + 4 kỹ năng kiếm + cọc gỗ luyện tập + hiệu ứng trúng đòn + âm thanh tự tổng hợp
import * as THREE from 'three';
import { toonGradient } from './world.js';

const GRAD = toonGradient();
const toon = (c) => new THREE.MeshToonMaterial({ color: c, gradientMap: GRAD });

// ---------------------------------------------------------- thanh kiếm
function makeSword() {
  const g = new THREE.Group();
  const s = new THREE.Shape();                     // lưỡi kiếm thon, mũi nhọn, dọc trục +Y
  s.moveTo(-0.021, 0); s.lineTo(-0.019, 0.66); s.lineTo(0, 0.80); s.lineTo(0.019, 0.66); s.lineTo(0.021, 0); s.closePath();
  const bg = new THREE.ExtrudeGeometry(s, { depth: 0.004, bevelEnabled: true, bevelThickness: 0.003, bevelSize: 0.004, bevelSegments: 1 });
  bg.translate(0, 0, -0.002);
  const steel = new THREE.MeshStandardMaterial({ color: 0xeef3f8, metalness: 0.95, roughness: 0.14, emissive: 0x1a2533, envMapIntensity: 3.2 });
  const gold = new THREE.MeshStandardMaterial({ color: 0xd2a74c, metalness: 0.9, roughness: 0.28, envMapIntensity: 2.6 });
  const blade = new THREE.Mesh(bg, steel);
  const guard = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.022, 0.034), gold);
  const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.016, 0.17, 10), toon(0x5a1c1a));
  grip.position.y = -0.095;
  const pommel = new THREE.Mesh(new THREE.SphereGeometry(0.022, 12, 8), gold); pommel.position.y = -0.19;
  for (const m of [blade, guard, grip, pommel]) { m.castShadow = true; g.add(m); }
  g.base = new THREE.Object3D(); g.base.position.y = 0.08; g.add(g.base);
  g.tip = new THREE.Object3D(); g.tip.position.y = 0.80; g.add(g.tip);
  return g;
}

// ---------------------------------------------------------- vệt kiếm (dải mờ dần nối gốc - mũi kiếm qua các khung)
function makeTrail(scene, N = 18) {
  const pos = new Float32Array(N * 2 * 3), alpha = new Float32Array(N * 2);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('alpha', new THREE.BufferAttribute(alpha, 1));
  const idx = [];
  for (let i = 0; i < N - 1; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  geo.setIndex(idx);
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color(0.55, 0.85, 1.0) }, uGain: { value: 0 } },
    vertexShader: 'attribute float alpha; varying float vA; void main(){ vA = alpha; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: 'uniform vec3 uColor; uniform float uGain; varying float vA; void main(){ gl_FragColor = vec4(uColor * vA * uGain, 1.0); }',
  });
  const mesh = new THREE.Mesh(geo, mat); mesh.frustumCulled = false; scene.add(mesh);
  const hist = [];
  return {
    push(b, t) {
      hist.unshift([b.clone(), t.clone()]); if (hist.length > N) hist.pop();
      for (let i = 0; i < N; i++) {
        const h = hist[Math.min(i, hist.length - 1)];
        pos.set([h[0].x, h[0].y, h[0].z], i * 6); pos.set([h[1].x, h[1].y, h[1].z], i * 6 + 3);
        const a = (1 - i / (N - 1)) ** 1.5; alpha[i * 2] = a * 0.25; alpha[i * 2 + 1] = a;
      }
      geo.attributes.position.needsUpdate = true; geo.attributes.alpha.needsUpdate = true;
    },
    set gain(v) { mat.uniforms.uGain.value = v; }, get gain() { return mat.uniforms.uGain.value; },
    setColor(c) { mat.uniforms.uColor.value.set(c); },
  };
}

// ---------------------------------------------------------- cọc gỗ luyện kiếm
function makeDummy() {
  const root = new THREE.Group(), pivot = new THREE.Group(); root.add(pivot);
  const wood = toon(0x7a5232), straw = toon(0xd8b25a), rope = toon(0x4a3422);
  const add = (geo, mat, x, y, z, rx = 0, rz = 0) => {
    const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.set(rx, 0, rz);
    m.castShadow = true; m.receiveShadow = true; pivot.add(m); return m;
  };
  add(new THREE.CylinderGeometry(0.065, 0.08, 1.75, 10), wood, 0, 0.8, 0);                       // cọc
  const body = add(new THREE.CylinderGeometry(0.19, 0.17, 0.62, 12), straw, 0, 1.02, 0);          // thân rơm
  add(new THREE.CylinderGeometry(0.035, 0.035, 0.95, 8), wood, 0, 1.18, 0, 0, Math.PI / 2);        // tay ngang
  const head = add(new THREE.SphereGeometry(0.15, 14, 10), straw, 0, 1.5, 0);                      // đầu rơm
  for (const y of [0.82, 1.02, 1.22]) add(new THREE.TorusGeometry(0.19, 0.014, 6, 18), rope, 0, y, 0, Math.PI / 2);
  add(new THREE.TorusGeometry(0.13, 0.012, 6, 16), rope, 0, 1.43, 0, Math.PI / 2);
  // cọc cắm trong ụ đất nhỏ
  const mound = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.32, 0.12, 12), toon(0x5c4128)); mound.position.y = 0.02;
  mound.receiveShadow = true; root.add(mound);
  const flashMats = [body.material, head.material];
  return { root, pivot, flashMats, tilt: new THREE.Vector2(), vel: new THREE.Vector2(), flash: 0, hits: 0 };
}

// ---------------------------------------------------------- âm thanh tổng hợp (không dùng file nhạc/âm thanh ngoài)
function makeSfx() {
  let ac = null;
  const ctx = () => (ac ||= new (window.AudioContext || window.webkitAudioContext)());
  function noise(dur, f0, f1, q, gain) {
    const a = ctx(); if (a.state !== 'running') return;
    const n = Math.floor(a.sampleRate * dur), b = a.createBuffer(1, n, a.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    const src = a.createBufferSource(); src.buffer = b;
    const f = a.createBiquadFilter(); f.type = 'bandpass'; f.Q.value = q;
    f.frequency.setValueAtTime(f0, a.currentTime); f.frequency.exponentialRampToValueAtTime(f1, a.currentTime + dur);
    const g = a.createGain(); g.gain.setValueAtTime(0.0001, a.currentTime);
    g.gain.exponentialRampToValueAtTime(gain, a.currentTime + dur * 0.25); g.gain.exponentialRampToValueAtTime(0.0001, a.currentTime + dur);
    src.connect(f).connect(g).connect(a.destination); src.start();
  }
  function thump(freq, dur, gain) {
    const a = ctx(); if (a.state !== 'running') return;
    const o = a.createOscillator(), g = a.createGain();
    o.frequency.setValueAtTime(freq, a.currentTime); o.frequency.exponentialRampToValueAtTime(freq * 0.45, a.currentTime + dur);
    g.gain.setValueAtTime(gain, a.currentTime); g.gain.exponentialRampToValueAtTime(0.0001, a.currentTime + dur);
    o.connect(g).connect(a.destination); o.start(); o.stop(a.currentTime + dur);
  }
  return {
    unlock: () => ctx().resume(),
    swing: () => noise(0.22, 2200, 500, 1.2, 0.35),
    spin: () => noise(0.5, 900, 3000, 0.9, 0.3),
    wave: () => { noise(0.45, 3000, 700, 2, 0.3); thump(220, 0.3, 0.15); },
    hit: (p = 1) => { thump(140, 0.16, 0.5 * p); noise(0.09, 1800, 900, 1.5, 0.35 * p); },
  };
}

// ---------------------------------------------------------- hệ thống chiến đấu
export function makeCombat({ scene, camera, linh, P, go, heightAt, colliders, keys, spawn }) {
  const sfx = makeSfx();
  const sword = makeSword();
  const hand = linh.vrm.humanoid.getNormalizedBoneNode('rightHand');
  // khung xương normalized của VRM0: nhân vật nhìn -Z, tay phải dọc +X, lòng bàn tay úp -Y
  // chuôi kiếm (tâm ở y = -0.095 của kiếm) nằm giữa nắm tay: dưới khớp gốc ngón, dọc trục Z (chắn kiếm về phía ngón trỏ)
  const GRIP = new THREE.Vector3(0.05, -0.027, 0.0);
  sword.rotation.set(-Math.PI / 2, 0, 0);                 // lưỡi kiếm hướng -Z (phía trước, bên ngón cái)
  sword.position.copy(GRIP).add(new THREE.Vector3(0, 0, -0.095));
  hand.add(sword);

  // tư thế nắm tay phải ôm chuôi (ghi đè ngón tay của động tác mỗi khung)
  const H = linh.vrm.humanoid, R = THREE.MathUtils.degToRad;
  const qz = (deg) => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), -R(deg));
  const FIST = [];
  for (const [f, spread] of [['Index', 4], ['Middle', 0], ['Ring', -4], ['Little', -9]]) {
    const sp = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), R(spread));
    FIST.push([`right${f}Proximal`, sp.multiply(qz(78))], [`right${f}Intermediate`, qz(95)], [`right${f}Distal`, qz(55)]);
  }
  const eul = (x, y, z) => new THREE.Quaternion().setFromEuler(new THREE.Euler(R(x), R(y), R(z), 'XYZ'));
  FIST.push(['rightThumbMetacarpal', eul(-38, 8, -18)], ['rightThumbProximal', eul(0, 0, -28)], ['rightThumbDistal', eul(0, 0, -35)]);
  const fistNodes = FIST.map(([n, q]) => [H.getNormalizedBoneNode(n), q]).filter(([n]) => n);
  const trail = makeTrail(scene);

  // cọc gỗ: một bãi tập nhỏ bên trái đường, gần điểm xuất phát
  const fwd0 = new THREE.Vector3(Math.sin(P.heading), 0, Math.cos(P.heading));
  const left0 = new THREE.Vector3(fwd0.z, 0, -fwd0.x);
  const center = P.pos.clone().addScaledVector(fwd0, 7).addScaledVector(left0, 5.5);
  const dummies = [];
  for (let i = 0; i < 5; i++) {
    const a = (i - 2) * 0.55, r = 2.6;
    const p = center.clone().addScaledVector(fwd0, Math.sin(a) * r).addScaledVector(left0, Math.cos(a) * r - 1.2);
    p.y = heightAt(p.x, p.z) - 0.04;
    const d = makeDummy(); d.root.position.copy(p);
    d.root.rotation.y = Math.atan2(P.pos.x - p.x, P.pos.z - p.z) + (Math.random() - 0.5) * 0.4;
    scene.add(d.root); dummies.push(d);
    colliders.push({ x: p.x, z: p.z, r: 0.5 });
  }

  // mảnh gỗ / rơm văng
  const CH = 90, chips = new THREE.InstancedMesh(new THREE.BoxGeometry(0.035, 0.012, 0.05), toon(0xe0c070), CH);
  chips.frustumCulled = false; scene.add(chips);
  const chipS = Array.from({ length: CH }, () => ({ p: new THREE.Vector3(), v: new THREE.Vector3(), life: 0, r: Math.random() * 6 }));
  let chipI = 0;
  const m4 = new THREE.Matrix4(), q4 = new THREE.Quaternion(), e4 = new THREE.Euler(), one = new THREE.Vector3(1, 1, 1), zero = new THREE.Vector3();

  // vòng sáng khi trúng
  const rings = [];
  function ring(p, color = 0xfff2b0, size = 0.5) {
    const m = new THREE.Mesh(new THREE.RingGeometry(0.6, 0.75, 32), new THREE.MeshBasicMaterial({
      color, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
    m.position.copy(p); m.lookAt(camera.position); m.scale.setScalar(size * 0.3); scene.add(m);
    rings.push({ m, t: 0, size });
  }

  // kiếm khí bay
  const waves = [];
  function spawnWave() {
    const dir = new THREE.Vector3(Math.sin(P.heading), 0, Math.cos(P.heading));
    const g = new THREE.TorusGeometry(1.0, 0.08, 6, 40, Math.PI);
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0x9fe6ff, transparent: true, opacity: 0.95,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
    const inner = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.03, 6, 40, Math.PI), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    m.add(inner);
    m.position.copy(P.pos).addScaledVector(dir, 0.8); m.position.y += 1.0;
    m.lookAt(m.position.clone().add(dir)); m.rotateZ(-0.45);   // vầng trăng chắn ngang hướng bay, nghiêng chéo
    scene.add(m);
    waves.push({ m, dir, d: 0, hit: new Set() });
  }

  // ---------------------------------------------------------- hiệu ứng chiêu đặc biệt
  const fx = [];                                            // các hiệu ứng có thời gian sống: { obj, t, life, tick }
  const addFx = (obj, life, tick) => { scene.add(obj); fx.push({ obj, t: 0, life, tick }); };
  const glow = (c, o = 0.9) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending,
    depthWrite: false, side: THREE.DoubleSide });

  function impact(c, R, power, label, color) {               // sát thương vùng + vòng sáng mặt đất
    for (const d of targets()) {
      const dd = Math.hypot(d.root.position.x - c.x, d.root.position.z - c.z);
      if (dd < R + (d.radius || 0)) hitDummy(d, c, power, label);
    }
    const g = new THREE.Mesh(new THREE.RingGeometry(0.2, 1, 48), glow(color));
    g.rotation.x = -Math.PI / 2; g.position.set(c.x, heightAt(c.x, c.z) + 0.12, c.z);
    addFx(g, 0.6, (o, t) => { o.scale.setScalar(0.5 + t * R * 2.2); o.material.opacity = 0.95 * (1 - t / 0.6); });
    const disc = new THREE.Mesh(new THREE.CircleGeometry(1, 40), glow(0xffffff, 0.8));
    disc.rotation.x = -Math.PI / 2; disc.position.copy(g.position); disc.position.y += 0.01;
    addFx(disc, 0.35, (o, t) => { o.scale.setScalar(R * (0.4 + t * 2)); o.material.opacity = 0.8 * (1 - t / 0.35); });
    sfx.hit(1.6); sfx.wave(); shake = Math.max(shake, 0.35); hitstop = Math.max(hitstop, 0.12);
    burstAt(c.clone().setY(heightAt(c.x, c.z) + 0.2), 24);
  }
  function burstAt(p, n) {
    for (let k = 0; k < n; k++) {
      const c = chipS[chipI++ % CH];
      c.p.copy(p); c.v.set((Math.random() - 0.5) * 7, 2 + Math.random() * 4, (Math.random() - 0.5) * 7); c.life = 1.2;
    }
  }
  function pillars(c, color) {                               // cột sáng dựng lên quanh điểm bổ
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2, r = 2.2;
      const m = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.25, 1, 8, 1, true), glow(color, 0.8));
      m.geometry.translate(0, 0.5, 0);
      const x = c.x + Math.cos(a) * r, z = c.z + Math.sin(a) * r;
      m.position.set(x, heightAt(x, z), z);
      addFx(m, 0.7, (o, t) => { o.scale.set(1, 0.2 + Math.min(1, t * 6) * 4, 1); o.material.opacity = 0.8 * (1 - t / 0.7); });
    }
  }

  // Vạn Kiếm Vũ: 10 thanh kiếm ánh sáng xoay trên đầu rồi lao xuống các mục tiêu
  const ghostMat = glow(0x3f9cff, 0.75);
  function ghostSword() {
    const g = makeSword(); g.traverse((o) => { if (o.isMesh) { o.material = ghostMat; o.castShadow = false; } });
    g.scale.setScalar(1.6); return g;
  }
  let rainSwords = [];
  function startRain() {
    rainSwords = [];
    for (let i = 0; i < 10; i++) {
      const g = ghostSword(); scene.add(g);
      rainSwords.push({ g, a: (i / 10) * Math.PI * 2, state: 'orbit', t: 0, target: null, delay: i * 0.08 });
    }
  }
  function launchRain() {
    const tg = targets().filter((d) => d.root.position.distanceTo(P.pos) < 13).sort((a, b) =>
      a.root.position.distanceTo(P.pos) - b.root.position.distanceTo(P.pos));
    rainSwords.forEach((r, i) => {
      r.state = 'wait'; r.t = -r.delay;
      if (tg.length) r.target = tg[i % tg.length];
      else { const a = Math.random() * 6.28, d = 2 + Math.random() * 5; r.point = P.pos.clone().add(new THREE.Vector3(Math.cos(a) * d, 0, Math.sin(a) * d)); }
    });
    sfx.spin();
  }
  function updateRain(dt) {
    for (let i = rainSwords.length - 1; i >= 0; i--) {
      const r = rainSwords[i]; r.t += dt; r.a += dt * 3;
      if (r.state === 'orbit' || r.state === 'wait') {
        const c = P.pos.clone().add(new THREE.Vector3(Math.cos(r.a) * 1.6, 3.2 + Math.sin(r.a * 2) * 0.15, Math.sin(r.a) * 1.6));
        r.g.position.lerp(c, r.g.position.lengthSq() ? Math.min(1, dt * 10) : 1);
        r.g.rotation.set(Math.PI, 0, 0); r.g.rotateY(r.a);
        if (r.state === 'wait' && r.t > 0) {
          r.state = 'fall'; r.from = r.g.position.clone();
          // mục tiêu đã chết trước khi kiếm rơi (bộ test bắt được): rơi xuống chỗ nó vừa đứng, không thì quanh người chơi
          r.to = r.target ? r.target.root.position.clone()
            : r.point ? r.point.clone() : P.pos.clone().add(new THREE.Vector3(Math.cos(r.a) * 3, 0, Math.sin(r.a) * 3));
          r.to.y = heightAt(r.to.x, r.to.z);
          r.t = 0;
        }
      } else if (r.state === 'fall') {
        const u = Math.min(1, r.t / 0.22);
        r.g.position.lerpVectors(r.from, r.to, u * u);
        r.g.lookAt(r.to); r.g.rotateX(-Math.PI / 2);
        if (u >= 1) {
          r.state = 'stuck'; r.t = 0;
          for (const d of targets()) if (Math.hypot(d.root.position.x - r.to.x, d.root.position.z - r.to.z) < 1.3 + (d.radius || 0)) hitDummy(d, r.to, 1.2, 'Vạn Kiếm!');
          ring(r.to.clone().setY(r.to.y + 0.3), 0x8fd8ff, 1.1);
        }
      } else if (r.state === 'stuck') {
        ghostMat.opacity = 0.75;
        r.g.scale.setScalar(1.6 * Math.max(0.01, 1 - r.t / 0.6));
        if (r.t > 0.6) { scene.remove(r.g); r.g.traverse((o) => o.geometry?.dispose()); rainSwords.splice(i, 1); }   // vật liệu ghostMat dùng chung: giữ
      }
    }
  }

  // Nhất Thiểm: lướt tức thì xuyên qua, để lại vệt sáng, các mục tiêu trên đường bị chém sau một nhịp
  let flash = null;
  function startFlash() {
    const f = new THREE.Vector3(Math.sin(P.heading), 0, Math.cos(P.heading));
    const a = P.pos.clone();
    let L = 8.5;
    for (const c of colliders) {                            // dừng trước cây/đá
      for (let k = 0.5; k < L; k += 0.5) {
        const q = a.clone().addScaledVector(f, k);
        if (Math.hypot(q.x - c.x, q.z - c.z) < c.r * 0.8 && !targets().some((d) => Math.hypot(d.root.position.x - c.x, d.root.position.z - c.z) < 0.6)) { L = Math.max(1, k - 0.6); break; }
      }
    }
    const b = a.clone().addScaledVector(f, L);
    const marked = targets().filter((d) => {
      const rel = d.root.position.clone().sub(a).setY(0), t = THREE.MathUtils.clamp(rel.dot(f), 0, L);
      return rel.sub(f.clone().multiplyScalar(t)).length() < 1.4 + (d.radius || 0);
    });
    P.pos.x = b.x; P.pos.z = b.z; P.pos.y = heightAt(b.x, b.z);
    // vệt sáng dài
    const len = a.distanceTo(b);
    const line = new THREE.Mesh(new THREE.PlaneGeometry(0.16, len), glow(0xffffff, 1));
    const mid = a.clone().lerp(b, 0.5); mid.y = heightAt(mid.x, mid.z) + 1.0;
    line.position.copy(mid); line.lookAt(b.x, mid.y, b.z); line.rotateX(Math.PI / 2);
    addFx(line, 0.7, (o, t) => { o.scale.x = 1 + t * 6; o.material.opacity = Math.max(0, 1 - t / 0.7); });
    for (let i = 0; i < 4; i++) {                           // bóng mờ Linh dọc đường lướt
      const g = new THREE.Mesh(new THREE.CapsuleGeometry(0.22, 0.9, 4, 8), glow(0xbfe8ff, 0.35));
      const q = a.clone().lerp(b, i / 4); q.y = heightAt(q.x, q.z) + 0.8; g.position.copy(q);
      addFx(g, 0.4 + i * 0.06, (o, t) => { o.material.opacity = 0.35 * (1 - t / 0.5); });
    }
    flash = { marked };
    hitstop = 0.18; shake = 0.1;
  }
  function detonateFlash() {
    if (!flash) return;
    for (const d of flash.marked) {
      if (d.alive === false) continue;
      hitDummy(d, P.pos, 2.4, 'Nhất Thiểm!');
      const p = d.root.position.clone(); p.y += d.hitY ?? 1.1;
      for (const r of [0.8, -0.8]) {                       // vết chém chữ X
        const m = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 0.07), glow(0xffffff, 1));
        m.position.copy(p); m.lookAt(camera.position); m.rotateZ(r);
        addFx(m, 0.45, (o, t) => { o.scale.y = 1 + t * 10; o.material.opacity = 1 - t / 0.45; });
      }
    }
    if (flash.marked.length) { shake = 0.3; sfx.hit(1.8); }
    flash = null;
  }

  // popup số đòn
  const pops = [];
  function popup(p, text, big) {
    const el = document.createElement('div');
    el.textContent = text;
    el.style.cssText = `position:fixed;pointer-events:none;font:700 ${big ? 26 : 19}px "Segoe UI",sans-serif;color:${big ? '#ffd86a' : '#fff'};
      text-shadow:0 2px 4px rgba(0,0,0,.6);transform:translate(-50%,-50%);z-index:3`;
    document.body.appendChild(el); pops.push({ el, p: p.clone(), t: 0 });
  }

  // HUD kỹ năng
  const SK = {
    // bố cục kiểu MOBA / ARPG: chuột trái đánh thường, Q W E R bốn chiêu (R là chiêu cuối), D F hai chiêu phụ
    slash: { key: 'Chuột', code: 'Mouse0', name: 'Chém', cd: 0 },
    dash: { key: 'Q', code: 'KeyQ', name: 'Lướt chém', cd: 2.5 },
    spin: { key: 'W', code: 'KeyW', name: 'Xoáy kiếm', cd: 3.0 },
    wave: { key: 'E', code: 'KeyE', name: 'Kiếm khí', cd: 2.0 },
    rain: { key: 'R', code: 'KeyR', name: 'Vạn Kiếm Vũ', cd: 12, special: true },
    leap: { key: 'D', code: 'KeyD', name: 'Thiên Kiếm Trảm', cd: 8, special: true },
    flash: { key: 'F', code: 'KeyF', name: 'Nhất Thiểm', cd: 6, special: true },
  };
  const BY_CODE = Object.fromEntries(Object.entries(SK).map(([id, s]) => [s.code, id]));
  const bar = document.createElement('div');
  bar.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);display:flex;gap:10px;z-index:2;user-select:none';
  for (const [id, s] of Object.entries(SK)) {
    const b = document.createElement('div');
    b.style.cssText = 'position:relative;width:74px;height:58px;border-radius:10px;background:rgba(20,30,45,.55);color:#fff;' +
      'font:12px "Segoe UI",sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;border:1px solid rgba(255,255,255,.25)';
    b.innerHTML = `<b style="font-size:18px;color:#ffe9b0">${s.key}</b><span>${s.name}</span><i style="position:absolute;left:0;right:0;bottom:0;background:rgba(0,0,0,.55);height:0"></i>`;
    if (s.special) { b.style.borderColor = '#ffd36a'; b.style.boxShadow = '0 0 10px rgba(255,200,90,.45)'; b.style.width = '92px'; }
    s.el = b; s.cover = b.querySelector('i'); s.left = 0; bar.appendChild(b);
  }
  const fbtn = document.createElement('div');
  fbtn.style.cssText = SK.slash.el.style.cssText; fbtn.style.width = '74px'; fbtn.innerHTML = '<b style="font-size:18px;color:#ffe9b0">Z</b><span>Cất kiếm</span>';
  bar.appendChild(fbtn); document.body.appendChild(bar);
  const score = document.createElement('div');
  score.style.cssText = 'position:fixed;top:30px;right:12px;color:#fff;font:600 16px "Segoe UI",sans-serif;' +
    'background:rgba(20,30,45,.45);padding:6px 16px;border-radius:16px;z-index:2';
  document.body.appendChild(score);
  let total = 0, combo = 0, comboT = 0, best = 0;
  const showScore = () => (score.innerHTML = `Đòn trúng: <b>${total}</b> &nbsp;·&nbsp; Combo: <b style="color:#ffd86a">${combo}</b> &nbsp;·&nbsp; Cao nhất: ${best}`);
  showScore();

  // ---------------------------------------------------------- trạng thái
  let armed = true, skill = null, hitstop = 0, shake = 0;
  const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3();
  const A = linh.actions, I = linh.info;

  function setArmed(v) {
    armed = v; sword.visible = v; fbtn.querySelector('span').textContent = v ? 'Cất kiếm' : 'Rút kiếm';
    bar.style.opacity = v ? 1 : 0.5;
  }

  let extra = () => [];
  const targets = () => dummies.concat(extra().filter((e) => e.alive));
  function faceTarget(range = 4.5, cone = 1.3) {          // tự xoay về mục tiêu gần nhất phía trước
    let best = null, bd = 1e9;
    for (const d of targets()) {
      const dx = d.root.position.x - P.pos.x, dz = d.root.position.z - P.pos.z, dist = Math.hypot(dx, dz);
      const ang = Math.abs(Math.atan2(Math.sin(Math.atan2(dx, dz) - P.heading), Math.cos(Math.atan2(dx, dz) - P.heading)));
      if (dist < range && ang < cone && dist < bd) { bd = dist; best = Math.atan2(dx, dz); }
    }
    if (best !== null) P.heading = best;
  }

  // hướng ra chiêu: đang giữ phím mũi tên thì theo phím, không thì quay về phía con trỏ chuột trên mặt đất
  const _f = new THREE.Vector3(), _r = new THREE.Vector3(), _v = new THREE.Vector3();
  function moveDir() {
    const yaw = camYaw(); _f.set(-Math.sin(yaw), 0, -Math.cos(yaw)); _r.set(-_f.z, 0, _f.x); _v.set(0, 0, 0);
    if (keys.has('ArrowUp')) _v.add(_f);
    if (keys.has('ArrowDown')) _v.sub(_f);
    if (keys.has('ArrowRight')) _v.add(_r);
    if (keys.has('ArrowLeft')) _v.sub(_r);
    if (_v.lengthSq() > 0) { P.heading = Math.atan2(_v.x, _v.z); return; }
    const a = aim();
    if (a && Math.hypot(a.x - P.pos.x, a.z - P.pos.z) > 0.3) P.heading = Math.atan2(a.x - P.pos.x, a.z - P.pos.z);
  }
  let camYaw = () => 0, aim = () => null;

  function start(id) {
    if (P.air || !(P.mode === 'move' || (P.mode === 'skill' && skill?.id === 'slash' && skill.canChain))) return;
    const s = SK[id]; if (s.left > 0) return;
    if (P.mode === 'skill' && id !== 'slash') return;
    if (!armed) setArmed(true);                          // dùng chiêu thì tự rút kiếm
    sfx.unlock(); P.moveTarget = null;
    moveDir(); faceTarget(id === 'dash' ? 7 : id === 'wave' ? 14 : id === 'leap' ? 8 : id === 'flash' ? 10 : 4.5, id === 'wave' || id === 'flash' ? 0.6 : 1.2);
    const chain = P.mode === 'skill';
    P.mode = 'skill'; P.speed = 0; s.left = s.cd;
    const a = A.Sword_Attack;
    const rate = { slash: 1.45, spin: 1.5, dash: 1.25, wave: 1.6, leap: 0.95, rain: 0.8, flash: 1.0 }[id];
    a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true;
    setCur(a, 0.1);
    if (chain) { a.reset(); a.play(); a.time = 0.25; }   // combo: bỏ bớt nhịp lấy đà
    a.timeScale = rate;
    skill = { id, t: chain ? 0.25 : 0, a, rate, hit: new Set(), start: P.pos.clone(), h0: P.heading, fired: false, canChain: false };
    trail.setColor({ wave: 0x9fe6ff, spin: 0xffd27a, dash: 0xff9a7a, leap: 0xffcf5a, rain: 0x8fd8ff, flash: 0xffffff }[id] || 0xbfe8ff);
    if (id === 'spin') sfx.spin(); else sfx.swing();
    if (SK[id].special) { showBanner(SK[id].name + '!', '#ffe08a', 1.1); }
    if (id === 'flash') startFlash();
    if (id === 'rain') startRain();
  }
  let setCur = () => {};

  function hitDummy(d, from, power, label) {
    const dir = new THREE.Vector2(d.root.position.x - from.x, d.root.position.z - from.z).normalize();
    const dmg = Math.round(11 * power * (0.9 + Math.random() * 0.2));
    if (d.onHit) { d.onHit(dmg, dir); label = String(dmg); }
    else { d.vel.addScaledVector(dir, 3.2 * power); d.hits++; }
    d.flash = 1;
    total++; combo++; comboT = 2.2; best = Math.max(best, combo); showScore();
    const p = d.root.position.clone(); p.y += d.hitY ?? 1.1;
    for (let k = 0; k < 10; k++) {
      const c = chipS[chipI++ % CH];
      c.p.copy(p); c.v.set(dir.x * 2 + (Math.random() - 0.5) * 3, 1.5 + Math.random() * 2.5, dir.y * 2 + (Math.random() - 0.5) * 3); c.life = 1.2;
    }
    ring(p, power > 1.2 ? 0xffc86a : 0xfff2b0, power);
    popup(p.clone().add(new THREE.Vector3(0, 0.6, 0)), label, power > 1.2);
    sfx.hit(Math.min(1.3, power));
    hitstop = Math.max(hitstop, 0.06 * power); shake = Math.max(shake, 0.06 * power);
  }

  function updateSkill(dt) {
    const s = skill; s.t += dt * s.rate;
    const peak = I.Sword_Attack.peak || 0.6, dur = I.Sword_Attack.duration;
    const fwd = new THREE.Vector3(Math.sin(P.heading), 0, Math.cos(P.heading));
    const active = s.t > peak - 0.22 && s.t < peak + 0.12;
    if (s.id === 'spin') {                                 // xoay một vòng quanh mình trong lúc vung
      const u = THREE.MathUtils.smoothstep(s.t, peak - 0.35, peak + 0.25);
      P.heading = s.h0 + u * Math.PI * 2;
      if (u > 0.15 && u < 0.95)
        for (const d of targets()) if (!s.hit.has(d) && d.root.position.distanceTo(P.pos) < 2.7 + (d.radius || 0)) { s.hit.add(d); hitDummy(d, P.pos, 1.3, 'Xoáy!'); }
    } else if (s.id === 'dash') {                          // lướt tới trước rồi chém
      const u = THREE.MathUtils.smoothstep(s.t, 0.05, peak + 0.05);
      const target = s.start.clone().addScaledVector(new THREE.Vector3(Math.sin(s.h0), 0, Math.cos(s.h0)), 4.2 * u);
      const before = P.pos.clone(); P.pos.x = target.x; P.pos.z = target.z;
      for (const c of colliders) {                       // dừng lại trước vật cản
        const dx = P.pos.x - c.x, dz = P.pos.z - c.z, dd = Math.hypot(dx, dz);
        if (dd < c.r) { P.pos.x = before.x; P.pos.z = before.z; s.start.copy(P.pos).addScaledVector(new THREE.Vector3(Math.sin(s.h0), 0, Math.cos(s.h0)), -4.2 * u); }
      }
      for (const d of targets()) {
        const rel = d.root.position.clone().sub(P.pos); rel.y = 0;
        if (!s.hit.has(d) && u > 0.3 && rel.length() < 1.8 + (d.radius || 0) && rel.dot(fwd) > -0.3) { s.hit.add(d); hitDummy(d, P.pos, 1.5, 'Lướt chém!'); }
      }
    } else if (s.id === 'wave') {
      if (!s.fired && s.t > peak - 0.05) { s.fired = true; spawnWave(); sfx.wave(); }
    } else if (s.id === 'leap') {                           // bật cao, bổ xuống tạo vụ nổ ánh sáng
      const u = Math.min(1, s.t / (peak + 0.02));
      P.lift = Math.sin(u * Math.PI) * 2.6 * (u < 1 ? 1 : 0);
      const f = new THREE.Vector3(Math.sin(s.h0), 0, Math.cos(s.h0));
      const target = s.start.clone().addScaledVector(f, 3.2 * THREE.MathUtils.smoothstep(u, 0, 1));
      P.pos.x = target.x; P.pos.z = target.z;
      if (!s.fired && u >= 1) {
        s.fired = true; P.lift = 0;
        const c = P.pos.clone().addScaledVector(f, 0.8);
        impact(c, 4.2, 2.4, 'Thiên Kiếm!', 0xffcf5a);
        pillars(c, 0xffe08a);
      }
    } else if (s.id === 'rain') {                           // giơ kiếm gọi kiếm ánh sáng, mưa kiếm rơi xuống
      if (!s.fired && s.t > peak) { s.fired = true; launchRain(); }
    } else if (s.id === 'flash') {                          // xuất hiện ở đầu kia, vết chém nổ sau một nhịp
      if (s.t > 0.6 && !s.fired) { s.fired = true; detonateFlash(); }
    } else if (active) {                                   // chém thường: hình quạt phía trước
      for (const d of targets()) {
        const rel = d.root.position.clone().sub(P.pos); rel.y = 0;
        const dist = rel.length();
        if (!s.hit.has(d) && dist < 2.1 + (d.radius || 0) && rel.normalize().dot(fwd) > 0.35) { s.hit.add(d); hitDummy(d, P.pos, 1.0, combo >= 2 ? `${combo + 1} hit!` : 'Trúng!'); }
      }
    }
    s.canChain = s.id === 'slash' && s.t > peak + 0.05;
    if (s.id === 'flash' && s.t < 0.6) trail.gain = 0;
    trail.gain = active || (s.id === 'spin' && s.t > peak - 0.4 && s.t < peak + 0.3) || (s.id === 'dash' && s.t > 0.2 && s.t < peak + 0.12) ? 1 : trail.gain * Math.pow(0.02, dt);
    if (s.t >= dur - 0.05) { skill = null; P.lift = 0; P.mode = 'move'; go(armed ? 'Sword_Idle' : 'Idle_Loop', 0.25); }
  }

  function update(dt) {
    updatePlayerState(dt);
    for (const s of Object.values(SK)) {
      s.left = Math.max(0, s.left - dt);
      s.cover.style.height = s.cd ? `${(s.left / s.cd) * 100}%` : '0';
    }
    if (skill) updateSkill(dt * (hitstop > 0 ? 0.08 : 1)); else trail.gain *= Math.pow(0.02, dt);
    comboT -= dt; if (comboT < 0 && combo) { combo = 0; showScore(); }
    hitstop = Math.max(0, hitstop - dt);
  }

  function post(dt) {                                       // sau khi xương đã cập nhật
    for (let i = fx.length - 1; i >= 0; i--) {
      const f = fx[i]; f.t += dt; f.tick(f.obj, f.t);
      if (f.t > f.life) {                                  // hiệu ứng tạm: hình khối + vật liệu tạo riêng, giải phóng luôn
        scene.remove(f.obj); f.obj.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); }); fx.splice(i, 1);
      }
    }
    updateRain(dt);
    sword.updateWorldMatrix(true, true);
    trail.push(sword.base.getWorldPosition(tmpA), sword.tip.getWorldPosition(tmpB));
    for (const d of dummies) {                             // cọc nghiêng rồi bật lại như lò xo
      d.vel.addScaledVector(d.tilt, -55 * dt); d.vel.multiplyScalar(Math.pow(0.04, dt));
      d.tilt.addScaledVector(d.vel, dt);
      // nghiêng theo trục thế giới: bù góc xoay của cọc
      const ry = d.root.rotation.y, c = Math.cos(ry), s = Math.sin(ry);
      const lx = d.tilt.x * c - d.tilt.y * s, lz = d.tilt.x * s + d.tilt.y * c;
      d.pivot.rotation.set(lz * 0.35, 0, -lx * 0.35);
      d.flash = Math.max(0, d.flash - dt * 4);
      for (const m of d.flashMats) m.emissive.setRGB(d.flash * 0.9, d.flash * 0.7, d.flash * 0.3);
    }
    for (let i = 0; i < CH; i++) {
      const c = chipS[i];
      if (c.life > 0) {
        c.life -= dt; c.v.y -= 9.8 * dt; c.p.addScaledVector(c.v, dt);
        const gy = heightAt(c.p.x, c.p.z) + 0.01; if (c.p.y < gy) { c.p.y = gy; c.v.multiplyScalar(0.3); }
        e4.set(c.r + c.life * 9, c.r * 2 + c.life * 7, 0); q4.setFromEuler(e4);
        m4.compose(c.p, q4, c.life > 0 ? one : zero);
      } else m4.compose(c.p, q4, zero);
      chips.setMatrixAt(i, m4);
    }
    chips.instanceMatrix.needsUpdate = true;
    for (let i = rings.length - 1; i >= 0; i--) {
      const r = rings[i]; r.t += dt;
      r.m.scale.setScalar((0.3 + r.t * 3.5) * r.size); r.m.material.opacity = Math.max(0, 1 - r.t * 3.5); r.m.lookAt(camera.position);
      if (r.t > 0.3) { scene.remove(r.m); r.m.geometry.dispose(); r.m.material.dispose(); rings.splice(i, 1); }
    }
    for (let i = waves.length - 1; i >= 0; i--) {
      const w = waves[i], step = 15 * dt; w.d += step;
      w.m.position.addScaledVector(w.dir, step); w.m.scale.setScalar(1 + w.d * 0.06);
      w.m.material.opacity = Math.max(0, 1 - w.d / 16);
      for (const d of targets()) {
        const p = d.root.position, dx = p.x - w.m.position.x, dz = p.z - w.m.position.z;
        if (!w.hit.has(d) && Math.hypot(dx, dz) < 1.0 + w.d * 0.05 + (d.radius || 0)) { w.hit.add(d); hitDummy(d, w.m.position.clone().addScaledVector(w.dir, -1), 1.4, 'Kiếm khí!'); }
      }
      if (w.d > 16) { scene.remove(w.m); waves.splice(i, 1); }
    }
    for (let i = pops.length - 1; i >= 0; i--) {
      const p = pops[i]; p.t += dt; p.p.y += dt * 0.8;
      const v = p.p.clone().project(camera);
      p.el.style.left = `${(v.x * 0.5 + 0.5) * innerWidth}px`; p.el.style.top = `${(-v.y * 0.5 + 0.5) * innerHeight}px`;
      p.el.style.opacity = String(Math.max(0, 1 - p.t / 0.9)); p.el.style.display = v.z < 1 ? '' : 'none';
      if (p.t > 0.9) { p.el.remove(); pops.splice(i, 1); }
    }
  }

  // ---------------------------------------------------------- máu, né lăn, bị đánh, ngã
  const hpBox = document.createElement('div');
  hpBox.style.cssText = 'position:fixed;left:16px;bottom:92px;width:260px;z-index:2;color:#fff;font:600 13px "Segoe UI",sans-serif;user-select:none';
  hpBox.innerHTML = '<div>Linh <span id="hpTxt"></span></div><div style="height:14px;background:rgba(0,0,0,.45);border-radius:7px;overflow:hidden;margin-top:3px">' +
    '<div id="hpFill" style="height:100%;width:100%;background:linear-gradient(90deg,#3ad17a,#9be86a);transition:width .15s"></div></div>' +
    '<div style="margin-top:4px;font-weight:400;opacity:.85"><b style="color:#ffe9b0">Shift</b>: lăn né &nbsp; <b style="color:#ffe9b0">N</b>: hồi sinh quái + boss</div>';
  document.body.appendChild(hpBox);
  const vign = document.createElement('div');
  vign.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:1;box-shadow:inset 0 0 160px 40px rgba(220,30,30,0)';
  document.body.appendChild(vign);
  const banner = document.createElement('div');
  banner.style.cssText = 'position:fixed;left:50%;top:38%;transform:translate(-50%,-50%);font:800 46px "Segoe UI",sans-serif;color:#fff;' +
    'text-shadow:0 3px 10px rgba(0,0,0,.6);z-index:4;display:none;pointer-events:none';
  document.body.appendChild(banner);
  let bannerT = 0, hurtFx = 0, regenT = 0, deadT = 0, roll = null;
  function showBanner(t, c = '#fff', dur = 2.5) { banner.textContent = t; banner.style.color = c; banner.style.display = ''; bannerT = dur; }
  P.hp = P.hpMax = 100; P.inv = 0;
  const showHp = () => {
    document.getElementById('hpFill').style.width = `${Math.max(0, P.hp / P.hpMax) * 100}%`;
    document.getElementById('hpTxt').textContent = `${Math.max(0, Math.ceil(P.hp))} / ${P.hpMax}`;
  };
  showHp();

  function damagePlayer(dmg, from) {
    if (P.mode === 'dead' || P.inv > 0 || roll) return false;
    P.hp -= dmg; P.inv = 0.7; hurtFx = 1; regenT = 4; shake = Math.max(shake, 0.12); showHp();
    sfx.hit(1.2);
    popup(P.pos.clone().add(new THREE.Vector3(0, 1.9, 0)), `-${dmg}`, false);
    if (P.hp <= 0) {                                         // ngã
      P.hp = 0; showHp(); skill = null; P.mode = 'dead'; deadT = 3.2; P.air = false;
      const a = A.Death01; if (a) { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; setCur(a, 0.15); }
      showBanner('Linh bị hạ gục…', '#ffb0a0', 3);
      return true;
    }
    if (P.mode === 'move' && !P.air) {                      // khựng lại (đang ra chiêu thì không bị ngắt)
      P.mode = 'hurt'; P.hurtT = 0.45; P.speed = 0;
      const a = A.Hit_Chest; if (a) { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; setCur(a, 0.06); a.timeScale = 1.6; }
      if (from) { const d = P.pos.clone().sub(from).setY(0).normalize(); P.knock = d.multiplyScalar(4); }
    }
    return true;
  }

  function startRoll() {
    if (P.mode !== 'move' || P.air || roll) return;
    moveDir(); P.moveTarget = null;
    P.mode = 'roll'; P.speed = 0;
    const a = A.Roll; a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; setCur(a, 0.06); a.timeScale = 1.7;
    roll = { t: 0, h: P.heading, dur: (I.Roll?.duration || 1.47) / 1.7 };
    sfx.unlock(); sfx.swing();
  }

  function updatePlayerState(dt) {
    P.inv = Math.max(0, P.inv - dt);
    hurtFx = Math.max(0, hurtFx - dt * 2.5);
    vign.style.boxShadow = `inset 0 0 160px 40px rgba(220,30,30,${(hurtFx * 0.55).toFixed(2)})`;
    if (bannerT > 0) { bannerT -= dt; if (bannerT <= 0) banner.style.display = 'none'; }
    if (P.mode !== 'dead') {
      regenT -= dt;
      if (regenT < 0 && P.hp < P.hpMax) { P.hp = Math.min(P.hpMax, P.hp + 6 * dt); showHp(); }
    }
    if (P.mode === 'hurt') {
      P.hurtT -= dt;
      if (P.knock) { P.pos.addScaledVector(P.knock, dt); P.knock.multiplyScalar(Math.pow(0.02, dt)); }
      if (P.hurtT <= 0) { P.mode = 'move'; P.knock = null; go(armed ? 'Sword_Idle' : 'Idle_Loop', 0.2); }
    } else if (P.mode === 'roll' && roll) {
      roll.t += dt;
      const u = roll.t / roll.dur, sp = 5.2 * (1 - THREE.MathUtils.smoothstep(u, 0.55, 1.0));
      P.heading = roll.h;
      P.pos.x += Math.sin(roll.h) * sp * dt; P.pos.z += Math.cos(roll.h) * sp * dt;
      if (u >= 0.92) { roll = null; P.mode = 'move'; go(armed ? 'Sword_Idle' : 'Idle_Loop', 0.15); }
    } else if (P.mode === 'dead') {
      deadT -= dt;
      if (deadT <= 0) {                                      // hồi sinh ở điểm xuất phát
        P.pos.copy(spawn); P.pos.y = heightAt(P.pos.x, P.pos.z); P.hp = P.hpMax; showHp();
        P.mode = 'move'; P.inv = 2; go(armed ? 'Sword_Idle' : 'Idle_Loop', 0.2);
        showBanner('Hồi sinh!', '#bff5c0', 1.5);
      }
    }
  }

  function input(code) {
    if (code === 'ShiftLeft' || code === 'ShiftRight') { startRoll(); return; }   // Shift: lăn né (có miễn sát thương)
    if (BY_CODE[code]) start(BY_CODE[code]);
    else if (code === 'KeyZ' && P.mode === 'move') { setArmed(!armed); sfx.unlock(); }
  }

  const gq = { w: new THREE.Quaternion(), p: new THREE.Quaternion(), d: new THREE.Quaternion() };
  const gv = { cur: new THREE.Vector3(), want: new THREE.Vector3(), f: new THREE.Vector3(), l: new THREE.Vector3() };
  function grip() {                                        // gọi sau mixer.update, trước vrm.update
    if (!armed) return;
    for (const [n, q] of fistNodes) n.quaternion.copy(q);
    // thủ thế anime: lúc đứng yên, xoay cổ tay để lưỡi kiếm dựng chéo lên phía trước
    const a = A.Sword_Idle, w = a.isRunning() ? Math.min(1, a.getEffectiveWeight()) : 0;
    if (w < 0.01 || P.mode !== 'move') return;
    hand.parent.updateWorldMatrix(true, false); hand.updateMatrixWorld();
    hand.getWorldQuaternion(gq.w);
    gv.cur.set(0, 0, -1).applyQuaternion(gq.w);             // hướng lưỡi kiếm hiện tại
    const f = gv.f.set(Math.sin(P.heading), 0, Math.cos(P.heading));
    const left = gv.l.set(f.z, 0, -f.x);
    gv.want.set(0, 0.86, 0).addScaledVector(f, 0.5).addScaledVector(left, 0.12).normalize();
    gq.d.setFromUnitVectors(gv.cur, gv.want).multiply(gq.w);
    hand.parent.getWorldQuaternion(gq.p);
    gq.d.premultiply(gq.p.invert());
    hand.quaternion.slerp(gq.d, w);
  }

  return {
    input, update, post, grip, FIST: fistNodes,
    get armed() { return armed; },
    damagePlayer, showBanner, ring, popup, sfx,
    burst(p, n = 14) {
      for (let k = 0; k < n; k++) {
        const c = chipS[chipI++ % CH];
        c.p.copy(p); c.v.set((Math.random() - 0.5) * 5, 1 + Math.random() * 3.5, (Math.random() - 0.5) * 5); c.life = 1.0;
      }
    },
    setTargets(fn) { extra = fn; }, addShake(v) { shake = Math.max(shake, v); },
    get timeScale() { return hitstop > 0 ? 0.08 : 1; },
    get shake() { const s = shake; shake = Math.max(0, shake - 0.016); return s; },
    bind(o) { camYaw = o.camYaw; setCur = o.setCur; if (o.aim) aim = o.aim; },
    // để kiểm thử: hồi chiêu còn lại (giây) và chiêu đang ra
    get skills() { return Object.fromEntries(Object.entries(SK).map(([id, s]) => [id, { key: s.key, left: +s.left.toFixed(2) }])); },
    get skill() { return skill?.id || null; },
    resetCooldowns() { for (const s of Object.values(SK)) s.left = 0; },
    dummies, sword,
  };
}
