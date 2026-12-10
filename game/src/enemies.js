// Quái slime + boss Golem đá, dựng hoàn toàn bằng code (không dùng model ngoài).
import * as THREE from 'three';
import { toonGradient } from './world.js';

const GRAD = toonGradient();
const toon = (c, e = 0) => new THREE.MeshToonMaterial({ color: c, gradientMap: GRAD, emissive: e });
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const angTo = (from, to) => Math.atan2(to.x - from.x, to.z - from.z);
const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));

// thanh máu nhỏ nổi trên đầu
function hpBar(w = 0.8) {
  const g = new THREE.Group();
  const bg = new THREE.Mesh(new THREE.PlaneGeometry(w, 0.09), new THREE.MeshBasicMaterial({ color: 0x220000, depthTest: false, transparent: true, opacity: 0.7 }));
  const fg = new THREE.Mesh(new THREE.PlaneGeometry(w, 0.09), new THREE.MeshBasicMaterial({ color: 0xff4a3a, depthTest: false }));
  fg.geometry.translate(w / 2, 0, 0); fg.position.x = -w / 2; fg.position.z = 0.001;
  bg.renderOrder = fg.renderOrder = 10;
  g.add(bg, fg); g.fg = fg; g.visible = false;
  return g;
}

// ---------------------------------------------------------- slime
const SLIME_TYPES = [
  { name: 'Slime xanh', color: 0x58d36b, hp: 40, dmg: 6, speed: 2.1, scale: 1.0 },
  { name: 'Slime nước', color: 0x4fb4ff, hp: 55, dmg: 8, speed: 2.4, scale: 1.1 },
  { name: 'Slime lửa', color: 0xff7a4a, hp: 70, dmg: 11, speed: 2.7, scale: 1.2 },
];

function makeSlime(type) {
  const root = new THREE.Group(), body = new THREE.Group(); root.add(body);
  const s = 0.42 * type.scale;
  const blob = new THREE.Mesh(new THREE.SphereGeometry(s, 24, 16), toon(type.color));
  blob.geometry.scale(1, 0.82, 1); blob.geometry.translate(0, s * 0.8, 0);
  blob.castShadow = true;
  const shine = new THREE.Mesh(new THREE.SphereGeometry(s * 0.18, 10, 8), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.7 }));
  shine.position.set(-s * 0.35, s * 1.25, s * 0.55); shine.scale.set(1, 0.6, 0.4);
  const eyeM = new THREE.MeshBasicMaterial({ color: 0x1a1a22 }), hiM = new THREE.MeshBasicMaterial({ color: 0xffffff });
  for (const x of [-1, 1]) {
    const e = new THREE.Mesh(new THREE.SphereGeometry(s * 0.12, 10, 8), eyeM);
    e.position.set(x * s * 0.3, s * 0.95, s * 0.86); e.scale.set(0.8, 1.2, 0.5);
    const h = new THREE.Mesh(new THREE.SphereGeometry(s * 0.04, 6, 6), hiM); h.position.set(x * s * 0.27, s * 1.0, s * 0.93);
    body.add(e, h);
  }
  const mouth = new THREE.Mesh(new THREE.TorusGeometry(s * 0.1, s * 0.022, 6, 12, Math.PI), eyeM);
  mouth.position.set(0, s * 0.72, s * 0.9); mouth.rotation.z = Math.PI;
  body.add(blob, shine, mouth);
  const bar = hpBar(0.7 * type.scale); bar.position.y = s * 2.1; root.add(bar);
  return { root, body, blob, bar, s };
}

// ---------------------------------------------------------- golem đá (boss)
// khối đá chi tiết gen bằng Hunyuan3D (build/bake_rock.py), bán kính 1; thiếu file thì dùng khối đa diện cũ
// giải phóng bộ nhớ GPU của quái đã bỏ (hình khối + vật liệu tạo riêng cho nó; texture dùng chung thì giữ)
function disposeTree(o) {
  o.removeFromParent();
  o.traverse((m) => {
    m.geometry?.dispose();
    for (const mt of [m.material ?? []].flat()) mt.dispose();
  });
}
const FAR2 = 42 * 42;   // quái / lính xa hơn 42 m thì ẩn và tạm dừng
let ROCK = null;
export async function loadBossRock() {
  try {
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const g = await new GLTFLoader().loadAsync('assets/rock_boss.glb');
    g.scene.traverse((o) => { if (o.isMesh && !ROCK) ROCK = { geo: o.geometry, mat: o.material }; });
  } catch (e) { console.warn('chưa có rock_boss.glb', e); }
}
const _q = new THREE.Quaternion(), _e = new THREE.Euler(), _m4 = new THREE.Matrix4();
function rock(r, detail = 0, color = 0x8a8478) {
  if (ROCK) {
    const g = ROCK.geo.clone();
    _e.set(Math.random() * 6.28, Math.random() * 6.28, Math.random() * 6.28);
    g.applyMatrix4(_m4.makeRotationFromEuler(_e)); g.scale(r * 1.12, r * 1.12, r * 1.12);
    const mat = ROCK.mat.clone();
    mat.color = new THREE.Color(color).lerp(new THREE.Color(0xffffff), 0.7).multiplyScalar(1.35);
    mat.metalness = 0; mat.roughness = 1; mat.envMapIntensity = 3.2;   // đá: không kim loại
    // mặt ngược nắng: tự sáng nhẹ theo chính màu đá (emissiveMap = map) để không tối đen
    mat.emissiveMap = mat.map; mat.emissive = mat.color.clone().multiplyScalar(0.3);
    const m = new THREE.Mesh(g, mat); m.castShadow = true; m.receiveShadow = true;
    return m;
  }
  const g = new THREE.DodecahedronGeometry(r, detail);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {                       // méo nhẹ cho giống đá
    const k = 1 + (Math.sin(p.getX(i) * 7.1 + p.getY(i) * 3.3) * 0.08 + Math.cos(p.getZ(i) * 5.7) * 0.06);
    p.setXYZ(i, p.getX(i) * k, p.getY(i) * k, p.getZ(i) * k);
  }
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, toon(color)); m.castShadow = true; m.receiveShadow = true;
  return m;
}

function makeGolem() {
  const root = new THREE.Group(), body = new THREE.Group(); root.add(body);
  const S = 1.35;
  body.scale.setScalar(S);
  const hips = new THREE.Group(); hips.position.y = 1.05; body.add(hips);
  const torso = rock(0.75, 1, 0x8d8579); torso.scale.set(1.15, 1.0, 0.85); torso.position.y = 0.75; hips.add(torso);
  const chestR = rock(0.45, 0, 0x7a7368); chestR.position.set(0.4, 1.1, 0.15); hips.add(chestR);
  const chestL = rock(0.42, 0, 0x7a7368); chestL.position.set(-0.42, 1.05, 0.1); hips.add(chestL);
  const coreMat = new THREE.MeshBasicMaterial({ color: 0xff9a2a });
  const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.2, 0), coreMat); core.position.set(0, 0.8, 0.62); hips.add(core);
  const head = rock(0.36, 0, 0x96907f); head.position.set(0, 1.65, 0.12); head.scale.set(1.1, 0.85, 1); hips.add(head);
  const eyeMat = new THREE.MeshBasicMaterial({ color: 0xffb030 });
  for (const x of [-0.13, 0.13]) {
    const e = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.05, 0.05), eyeMat); e.position.set(x, 1.68, 0.44); hips.add(e);
  }
  // rêu trên vai cho hợp cánh đồng
  for (const [x, y, z, r] of [[0.55, 1.45, 0, 0.22], [-0.5, 1.4, -0.1, 0.2], [0.1, 1.42, -0.3, 0.18]]) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2), toon(0x4f8a3a));
    m.position.set(x, y, z); m.scale.y = 0.45; hips.add(m);
  }
  const arms = [];
  for (const side of [-1, 1]) {
    const sh = new THREE.Group(); sh.position.set(side * 0.95, 1.25, 0); hips.add(sh);
    const ball = rock(0.33, 0, 0x857e72); sh.add(ball);
    const upper = rock(0.27, 0, 0x8d8579); upper.position.y = -0.45; upper.scale.set(0.9, 1.4, 0.9); sh.add(upper);
    const elbow = new THREE.Group(); elbow.position.y = -0.8; sh.add(elbow);
    const fore = rock(0.3, 0, 0x8d8579); fore.position.y = -0.3; fore.scale.set(1, 1.3, 1); elbow.add(fore);
    const fist = rock(0.42, 0, 0x7d766b); fist.position.y = -0.75; elbow.add(fist);
    arms.push({ sh, elbow, fist, side });
  }
  const legs = [];
  for (const side of [-1, 1]) {
    const hip = new THREE.Group(); hip.position.set(side * 0.42, 1.05, 0); body.add(hip);
    const thigh = rock(0.3, 0, 0x857e72); thigh.position.y = -0.4; thigh.scale.set(1, 1.35, 1); hip.add(thigh);
    const foot = rock(0.34, 0, 0x7a7368); foot.position.set(0, -0.92, 0.08); foot.scale.set(1, 0.6, 1.25); hip.add(foot);
    legs.push(hip);
  }
  return { root, body, hips, arms, legs, core, coreMat, eyeMat, S };
}

// vòng cảnh báo trên mặt đất
function warnDecal(scene) {
  const mat = new THREE.MeshBasicMaterial({ color: 0xff3020, transparent: true, opacity: 0.35, depthWrite: false });
  const fillMat = new THREE.MeshBasicMaterial({ color: 0xff5030, transparent: true, opacity: 0.45, depthWrite: false });
  const disc = new THREE.Mesh(new THREE.CircleGeometry(1, 40), mat);
  const fill = new THREE.Mesh(new THREE.CircleGeometry(1, 40), fillMat);
  disc.rotation.x = fill.rotation.x = -Math.PI / 2;
  disc.renderOrder = fill.renderOrder = 5;
  disc.visible = fill.visible = false;
  scene.add(disc, fill);
  return { disc, fill };
}

export function makeEnemies({ scene, camera, P, heightAt, combat, colliders, path }) {
  const list = [];
  const groundAt = (p) => heightAt(p.x, p.z);
  const toPlayer = new THREE.Vector3();

  // ---------------------------------------------------------- slime
  // các ổ slime nằm sát đường đất (nơi không có cây)
  const pathPt = (i, side) => {
    const a = V(...path[i]), b = V(...path[i + 1]), d = b.clone().sub(a).setY(0).normalize();
    return a.clone().lerp(b, 0.5).add(V(d.z, 0, -d.x).multiplyScalar(side));
  };
  const camps = [
    { c: pathPt(1, 7), n: 3, types: [0, 0, 1] },
    { c: pathPt(1, -8), n: 3, types: [0, 1, 1] },
    { c: pathPt(2, 7), n: 4, types: [1, 1, 2, 2] },
    { c: pathPt(2, -7), n: 3, types: [2, 2, 1] },
  ];
  function spawnSlime(camp, ti, i) {
    const type = SLIME_TYPES[ti];
    const m = makeSlime(type);
    const home = camp.c.clone().add(V(Math.cos(i * 2.4) * 2.2, 0, Math.sin(i * 2.4) * 2.2));
    home.y = groundAt(home);
    m.root.position.copy(home);
    scene.add(m.root);
    const e = {
      kind: 'slime', type, ...m, home, alive: true, hp: type.hp, hpMax: type.hp, radius: 0.35 * type.scale, hitY: 0.5,
      state: 'idle', t: Math.random() * 3, hop: 0, vy: 0, y: 0, heading: Math.random() * 6.28, flash: 0, cd: 0,
      knock: V(), squash: 0, dir: V(),
      onHit(dmg, dir) {
        e.hp -= dmg; e.flash = 1; e.knock.set(dir.x, 0, dir.y).multiplyScalar(5); e.squash = 0.5; e.bar.visible = true;
        e.state = 'chase';
        if (e.hp <= 0) die(e);
      },
    };
    list.push(e);
  }
  function die(e) {
    e.alive = false; e.dieT = 0;
    combat.burst(e.root.position.clone().add(V(0, 0.4, 0)), 18);
    combat.ring(e.root.position.clone().add(V(0, 0.5, 0)), e.kind === 'boss' ? 0xffb040 : e.type.color, e.kind === 'boss' ? 4 : 1.4);
    if (e.kind === 'slime') e.respawn = 10;
  }

  function updateSlime(e, dt) {
    const p = e.root.position;
    if (!e.alive) {
      e.dieT += dt;
      const k = Math.max(0, 1 - e.dieT * 4); e.body.scale.set(1 + e.dieT * 2, k, 1 + e.dieT * 2); e.bar.visible = false;
      if (e.dieT > 0.3) e.root.visible = false;
      e.respawn -= dt;
      if (e.respawn <= 0) { e.alive = true; e.hp = e.hpMax; e.root.visible = true; p.copy(e.home); e.state = 'idle'; e.body.scale.set(1, 1, 1); e.bar.visible = false; }
      return;
    }
    e.t += dt; e.cd -= dt;
    toPlayer.copy(P.pos).sub(p).setY(0);
    const dist = toPlayer.length();
    const playerOk = P.mode !== 'dead';
    if (e.state === 'idle' && dist < 9 && playerOk) e.state = 'chase';
    if (e.state === 'chase' && (dist > 16 || !playerOk)) e.state = 'return';
    if (e.state === 'return' && p.distanceTo(e.home) < 1) e.state = 'idle';

    let move = 0, want = e.heading;
    if (e.state === 'chase') {
      want = Math.atan2(toPlayer.x, toPlayer.z);
      if (dist < 1.7 && e.cd <= 0 && !e.atk) { e.atk = { t: 0, hit: false }; e.cd = 2.2; }
      else if (dist > 1.2) move = e.type.speed;
    } else if (e.state === 'return') {
      want = angTo(p, e.home); move = e.type.speed * 0.7;
    } else if (Math.sin(e.t * 0.7 + e.home.x) > 0.6) { want = e.heading + 0.02; move = 0.6; }   // lang thang
    e.heading += angDiff(want, e.heading) * Math.min(1, dt * 6);

    if (e.atk) {                                             // nhún lấy đà rồi lao tới cắn
      const a = e.atk; a.t += dt;
      if (a.t < 0.45) { e.squash = 0.35 * (a.t / 0.45); e.flash = Math.max(e.flash, 0.4 * Math.sin(a.t * 30)); }
      else if (a.t < 0.75) {
        const f = V(Math.sin(e.heading), 0, Math.cos(e.heading));
        p.addScaledVector(f, 6.5 * dt); e.y = Math.sin(((a.t - 0.45) / 0.3) * Math.PI) * 0.5; e.squash = -0.25;
        if (!a.hit && P.pos.distanceTo(p) < 0.6 + e.radius + 0.3) { a.hit = true; combat.damagePlayer(e.type.dmg, p); }
      } else { e.y = 0; e.squash = 0.2; if (a.t > 1.0) e.atk = null; }
    } else if (move > 0) {                                   // đi bằng cách nhảy tưng tưng
      e.hop += dt * 3.2;
      const ph = e.hop % 1;
      e.y = Math.sin(ph * Math.PI) * 0.28;
      e.squash = ph < 0.12 ? 0.25 * (1 - ph / 0.12) : -0.12 * Math.sin(ph * Math.PI);
      p.x += Math.sin(e.heading) * move * dt; p.z += Math.cos(e.heading) * move * dt;
    } else { e.y *= 0.8; e.squash = 0.05 * Math.sin(e.t * 3); }

    p.addScaledVector(e.knock, dt); e.knock.multiplyScalar(Math.pow(0.01, dt));
    for (const o of list) {                                  // không chồng lên nhau
      if (o === e || !o.alive) continue;
      const dx = p.x - o.root.position.x, dz = p.z - o.root.position.z, d = Math.hypot(dx, dz), r = e.radius + o.radius + 0.1;
      if (d < r && d > 1e-3) { p.x += (dx / d) * (r - d) * 0.5; p.z += (dz / d) * (r - d) * 0.5; }
    }
    for (const c of colliders) {
      const dx = p.x - c.x, dz = p.z - c.z, d = Math.hypot(dx, dz);
      if (d < c.r && d > 1e-4) { p.x = c.x + (dx / d) * c.r; p.z = c.z + (dz / d) * c.r; }
    }
    p.y = groundAt(p) + e.y;
    e.root.rotation.y = e.heading;
    const sq = e.squash; e.body.scale.set(1 + sq * 0.6, 1 - sq, 1 + sq * 0.6);
    e.flash = Math.max(0, e.flash - dt * 4);
    e.blob.material.emissive.setRGB(e.flash, e.flash, e.flash);
    e.bar.fg.scale.x = Math.max(0.001, e.hp / e.hpMax);
    e.bar.quaternion.copy(camera.quaternion);               // luôn quay về máy quay
    e.bar.quaternion.premultiply(_q.copy(e.root.quaternion).invert());
  }

  // ---------------------------------------------------------- boss
  const bossUI = document.createElement('div');
  bossUI.style.cssText = 'position:fixed;top:52px;left:50%;transform:translateX(-50%);width:min(520px,70vw);z-index:2;display:none;' +
    'color:#fff;font:700 15px "Segoe UI",sans-serif;text-align:center;text-shadow:0 2px 4px rgba(0,0,0,.6)';
  bossUI.innerHTML = '<div>Thạch Vương — Golem đá cổ</div><div style="height:16px;background:rgba(0,0,0,.5);border-radius:8px;overflow:hidden;margin-top:4px;border:1px solid rgba(255,255,255,.3)">' +
    '<div id="bossFill" style="height:100%;width:100%;background:linear-gradient(90deg,#ff7a2a,#ffc04a)"></div></div>';
  document.body.appendChild(bossUI);

  const bossHome = pathPt(3, 10);
  bossHome.y = groundAt(bossHome);
  const G = makeGolem();
  G.root.position.copy(bossHome);
  scene.add(G.root);
  // ụ đá đánh dấu bãi boss
  for (let i = 0; i < 7; i++) {
    const a = (i / 7) * Math.PI * 2, r = rock(0.35 + Math.random() * 0.25, 0, 0x7f786c);
    const pos = bossHome.clone().add(V(Math.cos(a) * 9.5, 0, Math.sin(a) * 9.5)); pos.y = groundAt(pos) + 0.1;
    r.position.copy(pos); r.rotation.set(Math.random(), Math.random() * 6, Math.random()); scene.add(r);
  }
  const warn = warnDecal(scene);
  const shock = new THREE.Mesh(new THREE.RingGeometry(0.92, 1, 64), new THREE.MeshBasicMaterial({
    color: 0xffd080, transparent: true, opacity: 0.8, depthWrite: false, side: THREE.DoubleSide }));
  shock.rotation.x = -Math.PI / 2; shock.visible = false; scene.add(shock);
  const chargeLine = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 1), new THREE.MeshBasicMaterial({
    color: 0xff3020, transparent: true, opacity: 0.3, depthWrite: false }));
  chargeLine.geometry.translate(0, 0.5, 0); chargeLine.rotation.x = -Math.PI / 2; chargeLine.visible = false;
  const chargeHolder = new THREE.Group(); chargeHolder.add(chargeLine); scene.add(chargeHolder);

  const boss = {
    kind: 'boss', ...G, home: bossHome, alive: true, hpMax: 900, hp: 900, radius: 1.3, hitY: 1.8,
    state: 'sleep', t: 0, heading: 0, flash: 0, act: null, cd: 1.5, summoned: new Set(), walk: 0,
    onHit(dmg) {
      if (boss.state === 'sleep') wake();
      boss.hp -= dmg; boss.flash = 1; showBossHp();
      if (boss.hp <= 0 && boss.alive) bossDie();
    },
  };
  list.push(boss);
  const showBossHp = () => (document.getElementById('bossFill').style.width = `${Math.max(0, boss.hp / boss.hpMax) * 100}%`);
  colliders.push(boss.col = { x: bossHome.x, z: bossHome.z, r: 1.4 });

  function wake() {
    boss.state = 'fight'; bossUI.style.display = ''; showBossHp(); boss.cd = 1.2;
    combat.showBanner('Thạch Vương thức giấc!', '#ffc070', 2.2); combat.addShake(0.2);
  }
  function bossDie() {
    boss.alive = false; boss.state = 'dead'; boss.dieT = 0; boss.act = null;
    warn.disc.visible = warn.fill.visible = false; chargeLine.visible = false;
    combat.showBanner('Chiến thắng!', '#ffe080', 4);
    boss.parts = [];
    boss.root.updateMatrixWorld(true);
    boss.root.traverse((o) => { if (o.isMesh) boss.parts.push(o); });
    for (const o of boss.parts) {                           // vỡ vụn: từng tảng đá văng ra
      const wp = o.getWorldPosition(V()), wq = o.getWorldQuaternion(new THREE.Quaternion()), ws = o.getWorldScale(V());
      scene.attach(o); o.position.copy(wp); o.quaternion.copy(wq); o.scale.copy(ws);
      o.userData.v = V((Math.random() - 0.5) * 6, 2 + Math.random() * 5, (Math.random() - 0.5) * 6);
      o.userData.w = V(Math.random() * 6, Math.random() * 6, Math.random() * 6);
    }
    die(boss);
    boss.col.r = 0;
    bossUI.style.display = 'none';
  }

  function chooseAttack(dist) {
    const r = Math.random();
    for (const th of [0.6, 0.3]) {                           // gọi slime khi còn 60% và 30% máu
      if (boss.hp / boss.hpMax < th && !boss.summoned.has(th)) { boss.summoned.add(th); return 'summon'; }
    }
    if (dist < 4.2) return r < 0.6 ? 'slam' : 'stomp';
    if (dist < 13) return r < 0.5 ? 'charge' : r < 0.8 ? 'stomp' : 'walk';
    return 'walk';
  }

  function updateBoss(dt) {
    const p = boss.root.position;
    if (boss.state === 'dead') {
      boss.dieT += dt;
      for (const o of boss.parts) {
        const v = o.userData.v; v.y -= 12 * dt; o.position.addScaledVector(v, dt);
        const gy = heightAt(o.position.x, o.position.z) + 0.15;
        if (o.position.y < gy) { o.position.y = gy; v.multiplyScalar(0.35); v.y = Math.abs(v.y) * 0.3; o.userData.w.multiplyScalar(0.6); }
        o.rotation.x += o.userData.w.x * dt; o.rotation.z += o.userData.w.z * dt;
        if (boss.dieT > 6) o.scale.multiplyScalar(Math.pow(0.2, dt));
      }
      return;
    }
    boss.t += dt;
    toPlayer.copy(P.pos).sub(p).setY(0);
    const dist = toPlayer.length();
    // thở / lắc nhẹ
    const breath = Math.sin(boss.t * 2) * 0.03;
    boss.hips.position.y = 1.05 + breath;
    boss.core.rotation.y += dt * 2; boss.core.scale.setScalar(1 + Math.sin(boss.t * 5) * 0.15);
    boss.flash = Math.max(0, boss.flash - dt * 5);
    boss.coreMat.color.setRGB(1, 0.6 + boss.flash * 0.4, 0.16 + boss.flash * 0.8).multiplyScalar(3.5);

    if (boss.state === 'sleep') {                            // ngồi im, mắt mờ; người chơi tới gần thì thức
      boss.eyeMat.color.setRGB(0.35, 0.25, 0.15);
      boss.body.position.y = -0.35; boss.arms.forEach((a) => (a.sh.rotation.x = 0.4));
      if (dist < 9 && P.mode !== 'dead') wake();
      return;
    }
    boss.eyeMat.color.setRGB(1, 0.69 + Math.sin(boss.t * 8) * 0.1, 0.19).multiplyScalar(4);
    boss.body.position.y += (0 - boss.body.position.y) * Math.min(1, dt * 3);
    if (P.mode === 'dead' && !boss.act) {                    // người chơi ngã: về chỗ cũ, hồi máu
      boss.hp = boss.hpMax; showBossHp(); boss.state = 'sleep'; bossUI.style.display = 'none';
      p.copy(boss.home); boss.summoned.clear(); return;
    }
    const face = (target, k = 3) => { boss.heading += angDiff(target, boss.heading) * Math.min(1, dt * k); };
    const A = boss.act;
    const pose = { armL: 0, armR: 0, elbow: -0.3, lean: 0, legPhase: 0, walk: false };

    if (!A) {
      boss.cd -= dt;
      face(Math.atan2(toPlayer.x, toPlayer.z), 2.5);
      if (dist > 3.2) {                                      // bước tới
        p.x += Math.sin(boss.heading) * 1.7 * dt; p.z += Math.cos(boss.heading) * 1.7 * dt; pose.walk = true;
      }
      if (boss.cd <= 0) {
        const kind = chooseAttack(dist);
        boss.act = { kind, t: 0, done: false };
        if (kind === 'walk') { boss.act.dur = 1.2; }
      }
    } else {
      A.t += dt;
      if (A.kind === 'walk') {
        face(Math.atan2(toPlayer.x, toPlayer.z), 3);
        p.x += Math.sin(boss.heading) * 2.0 * dt; p.z += Math.cos(boss.heading) * 2.0 * dt; pose.walk = true;
        if (A.t > A.dur) end(0.3);
      } else if (A.kind === 'slam') {                        // giơ hai tay, đập xuống trước mặt
        const f = V(Math.sin(boss.heading), 0, Math.cos(boss.heading));
        if (A.t < 0.2) face(Math.atan2(toPlayer.x, toPlayer.z), 8);
        A.at ||= p.clone().addScaledVector(f, 2.6);
        const R = 2.6;
        if (A.t < 1.1) {
          const u = A.t / 1.1;
          pose.armL = pose.armR = -2.6 * Math.min(1, u * 1.6); pose.lean = -0.15 * u;
          showWarn(A.at, R, u);
        } else {
          const u = Math.min(1, (A.t - 1.1) / 0.15);
          pose.armL = pose.armR = -2.6 + 3.5 * u; pose.lean = 0.35 * u; pose.elbow = -0.1;
          if (!A.done && u >= 1) {
            A.done = true; hideWarn(); combat.addShake(0.35); combat.sfx.hit(1.6);
            combat.ring(A.at.clone().add(V(0, 0.2, 0)), 0xffc070, 3); combat.burst(A.at.clone().add(V(0, 0.3, 0)), 20);
            if (V(P.pos.x - A.at.x, 0, P.pos.z - A.at.z).length() < R + 0.3) combat.damagePlayer(26, A.at);
          }
          if (A.t > 2.0) end(1.0);
        }
      } else if (A.kind === 'stomp') {                        // dậm đất: sóng xung kích lan ra, nhảy (Space) để tránh
        if (A.t < 0.8) { pose.lean = -0.1; boss.body.position.y = Math.sin((A.t / 0.8) * Math.PI / 2) * 0.6; showWarn(p, 1.2, A.t / 0.8); }
        else {
          boss.body.position.y = Math.max(0, boss.body.position.y - dt * 6);
          if (!A.done) {
            A.done = true; hideWarn(); A.r = 0.8; shock.visible = true; combat.addShake(0.3); combat.sfx.hit(1.4);
            combat.ring(p.clone().add(V(0, 0.2, 0)), 0xffd080, 2);
          }
          A.r += dt * 9;
          shock.position.set(p.x, groundAt(p) + 0.15, p.z); shock.scale.setScalar(A.r);
          shock.material.opacity = Math.max(0, 0.9 - A.r / 14);
          const d = V(P.pos.x - p.x, 0, P.pos.z - p.z).length();
          if (!A.hit && Math.abs(d - A.r) < 0.55 && !P.air) { A.hit = true; combat.damagePlayer(16, p); }
          if (A.r > 13) { shock.visible = false; end(0.9); }
        }
      } else if (A.kind === 'charge') {                       // cúi người, vạch đường đỏ, lao thẳng
        if (A.t < 0.9) {
          face(Math.atan2(toPlayer.x, toPlayer.z), 6);
          pose.lean = 0.35; pose.armL = pose.armR = 0.9;
          chargeLine.visible = true; chargeHolder.position.set(p.x, groundAt(p) + 0.12, p.z); chargeHolder.rotation.y = boss.heading;
          chargeLine.scale.y = 14 * Math.min(1, A.t / 0.5); chargeLine.material.opacity = 0.2 + 0.2 * Math.sin(A.t * 20);
          A.h = boss.heading;
        } else if (A.t < 2.0) {
          chargeLine.visible = false; pose.lean = 0.5; pose.walk = true; pose.armL = pose.armR = 1.2;
          const before = p.clone();
          p.x += Math.sin(A.h) * 13 * dt; p.z += Math.cos(A.h) * 13 * dt;
          if (Math.random() < 0.5) combat.burst(p.clone().add(V(0, 0.2, 0)), 1);
          if (!A.hit && V(P.pos.x - p.x, 0, P.pos.z - p.z).length() < 1.9) { A.hit = true; combat.damagePlayer(22, before); }
          if (p.distanceTo(boss.home) > 16) A.t = 2.0;
        } else end(1.2);
      } else if (A.kind === 'summon') {                       // gầm lên gọi slime
        pose.armL = pose.armR = -2.9 * Math.min(1, A.t * 2); boss.coreMat.color.setRGB(1, 0.3, 0.1).multiplyScalar(4);
        if (!A.done && A.t > 0.7) {
          A.done = true; combat.showBanner('Thạch Vương gọi đàn slime!', '#ffd0a0', 1.8); combat.addShake(0.2);
          for (let i = 0; i < 4; i++) {
            const camp = { c: p.clone().add(V(Math.cos(i * 1.57) * 3.5, 0, Math.sin(i * 1.57) * 3.5)) };
            spawnSlime(camp, i % 3, i);
            const e = list[list.length - 1]; e.state = 'chase'; e.temp = true; e.respawn = Infinity;
            combat.ring(e.root.position.clone().add(V(0, 0.4, 0)), 0x9cff8a, 1.2);
          }
        }
        if (A.t > 1.6) end(0.8);
      }
    }
    // không đi quá xa bãi
    const off = V(p.x - boss.home.x, 0, p.z - boss.home.z);
    if (off.length() > 16) { off.setLength(16); p.x = boss.home.x + off.x; p.z = boss.home.z + off.z; }
    // cử động tay chân
    if (pose.walk) boss.walk += dt * 5;
    const w = pose.walk ? Math.sin(boss.walk) : 0;
    boss.legs[0].rotation.x = w * 0.5; boss.legs[1].rotation.x = -w * 0.5;
    const swing = pose.walk && !boss.act ? w * 0.4 : 0;
    const [aL, aR] = boss.arms;
    aL.sh.rotation.x += ((pose.armL + swing) - aL.sh.rotation.x) * Math.min(1, dt * 14);
    aR.sh.rotation.x += ((pose.armR - swing) - aR.sh.rotation.x) * Math.min(1, dt * 14);
    aL.sh.rotation.z = -0.15; aR.sh.rotation.z = 0.15;
    aL.elbow.rotation.x = aR.elbow.rotation.x = pose.elbow;
    boss.hips.rotation.x += (pose.lean - boss.hips.rotation.x) * Math.min(1, dt * 8);
    boss.body.position.y = Math.max(boss.body.position.y, Math.abs(w) * 0.06);
    p.y = groundAt(p);
    boss.root.rotation.y = boss.heading;
    boss.col.x = p.x; boss.col.z = p.z;
    // đẩy người chơi ra khỏi thân boss
    const dx = P.pos.x - p.x, dz = P.pos.z - p.z, d = Math.hypot(dx, dz);
    if (d < 1.5 && d > 1e-3) { P.pos.x = p.x + (dx / d) * 1.5; P.pos.z = p.z + (dz / d) * 1.5; }
  }
  function end(cd) { boss.act = null; boss.cd = cd; }
  function showWarn(c, r, u) {
    const y = groundAt(c) + 0.1;
    warn.disc.visible = warn.fill.visible = true;
    warn.disc.position.set(c.x, y, c.z); warn.disc.scale.setScalar(r);
    warn.fill.position.set(c.x, y + 0.01, c.z); warn.fill.scale.setScalar(Math.max(0.01, r * Math.min(1, u)));
  }
  function hideWarn() { warn.disc.visible = warn.fill.visible = false; }

  for (const camp of camps) for (let i = 0; i < camp.n; i++) spawnSlime(camp, camp.types[i], i);

  function reset() {
    for (let i = list.length - 1; i >= 0; i--) {
      const e = list[i];
      if (e.kind === 'slime') { disposeTree(e.root); list.splice(i, 1); }
    }
    for (const camp of camps) for (let i = 0; i < camp.n; i++) spawnSlime(camp, camp.types[i], i);
    // boss mới
    if (boss.parts) for (const o of boss.parts) disposeTree(o);
    const g = makeGolem();
    disposeTree(boss.root);
    Object.assign(boss, g, { alive: true, hp: boss.hpMax, state: 'sleep', act: null, cd: 1.5, parts: null, flash: 0 });
    boss.summoned.clear();
    boss.root.position.copy(boss.home); scene.add(boss.root);
    boss.col.r = 1.4; bossUI.style.display = 'none'; hideWarn(); shock.visible = false; chargeLine.visible = false;
    combat.showBanner('Quái và boss đã hồi sinh', '#d0f0ff', 1.6);
  }

  combat.setTargets(() => list);
  return {
    list, boss, reset,
    update(dt) {
      for (let i = list.length - 1; i >= 0; i--) {
        const e = list[i];
        // ở xa (ngoài tầm đánh nhau, gần chìm trong sương): ẩn và bỏ qua AI + hoạt hoạ -> bớt lệnh vẽ và CPU
        if (e.kind !== 'boss') {
          const dx = e.root.position.x - P.pos.x, dz = e.root.position.z - P.pos.z, far = dx * dx + dz * dz > FAR2;
          if (far) { if (!e.distHid && e.root.visible) { e.root.visible = false; e.distHid = true; } if (e.distHid || !e.alive) continue; }
          else if (e.distHid) { e.root.visible = true; e.distHid = false; }
        }
        if (e.kind === 'boss') updateBoss(dt);
        else if (e.update) e.update(dt);
        else {
          updateSlime(e, dt);
          if (!e.alive && e.temp && e.dieT > 0.5) { disposeTree(e.root); list.splice(i, 1); }
        }
      }
    },
  };
}
