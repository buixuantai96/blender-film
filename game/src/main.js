import * as THREE from 'three';
import { loadWorld, shared } from './world.js';
import { makeGrass, makeLeaves } from './grass.js';
import { makeFauna } from './fauna.js';
import { loadLinh } from './linh.js';
import { makeCombat } from './combat.js';
import { makeEnemies, loadBossRock } from './enemies.js';
import { makeSoldiers } from './soldiers.js';
import { makePost } from './post.js';

const $ = (id) => document.getElementById(id);
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.0;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, innerWidth / innerHeight, 0.1, 600);
addEventListener('resize', () => {
  renderer.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
});

const W = await loadWorld(scene, (t) => ($('ltext').textContent = t));
$('ltext').textContent = 'Đang tải Linh và động tác…';
const linh = await loadLinh(scene);
const post = makePost(renderer, scene, camera);
const grass = makeGrass(scene, W);
const leaves = makeLeaves(scene, W.heightAt);
const fauna = makeFauna(scene, W.heightAt);
const { world, heightAt } = W;

// ---------------------------------------------------------- trạng thái người chơi
const P = {
  pos: new THREE.Vector3(...world.spawn), heading: Math.atan2(world.spawn_dir[0], world.spawn_dir[2]),
  speed: 0, mode: 'move', target: null, air: false, vy: 0, land: 0,
};
P.pos.y = heightAt(P.pos.x, P.pos.z);
const WALK = 1.35, RUN = 3.4, JOG_NATURAL = 3.1;   // tốc độ tự nhiên của chu kỳ chạy UAL (m/s)
const A = linh.actions, I = linh.info;
let cur = A.Idle_Loop; cur.play();
function go(name, fade = 0.25) {
  const a = A[name]; if (!a || a === cur) return a;
  a.reset(); a.setEffectiveWeight(1); a.play(); cur.crossFadeTo(a, fade, false); cur = a; return a;
}

// ---------------------------------------------------------- điều khiển
const keys = new Set();
let music = null, battle = null, helpOn = true;
// Bố cục phím kiểu MOBA / ARPG: chuột phải đi (giữ để đi theo con trỏ), chuột trái đánh, Q W E R + D F ra chiêu,
// Shift lăn né, Space nhảy, mũi tên cũng đi được. T ngồi ghế, N hồi sinh quái, Z cất / rút kiếm.
addEventListener('keydown', (e) => {
  keys.add(e.code);
  if (/^(Key[QWERDFTZN]|Space|Arrow)/.test(e.code)) e.preventDefault();
  if (e.code === 'KeyT') trySit();
  if (e.code === 'Space') jump();
  if (!e.repeat) combat.input(e.code);
  if (e.code === 'KeyN' && !e.repeat) enemies.reset();
  if (e.code === 'KeyM' && music) { const off = !music.paused; for (const a of [music, battle]) off ? a.pause() : a.play(); }
  if (e.code === 'KeyH') { helpOn = !helpOn; $('help').style.display = helpOn ? '' : 'none'; }
});
addEventListener('keyup', (e) => keys.delete(e.code));
addEventListener('blur', () => keys.clear());

const cam = { yaw: P.heading + Math.PI, pitch: 0.28, dist: 4.2, target: new THREE.Vector3() };
let drag = null, rightHeld = false;
const mouse = new THREE.Vector2(0, 0), ray = new THREE.Raycaster(), _hit = new THREE.Vector3();
// điểm trên mặt đất dưới con trỏ: dò theo tia từ máy quay (địa hình là lưới độ cao nên đi từng bước là đủ)
function groundPick() {
  ray.setFromCamera(mouse, camera);
  const o = ray.ray.origin, d = ray.ray.direction;
  let prev = 0;
  for (let t = 0.5; t < 160; t += t < 20 ? 0.25 : 1) {
    const x = o.x + d.x * t, y = o.y + d.y * t, z = o.z + d.z * t;
    if (y <= heightAt(x, z)) {                             // tinh lại giữa bước trước và bước này
      let a = prev, b = t;
      for (let k = 0; k < 8; k++) { const m = (a + b) / 2; if (o.y + d.y * m <= heightAt(o.x + d.x * m, o.z + d.z * m)) b = m; else a = m; }
      const hx = o.x + d.x * b, hz = o.z + d.z * b;
      return _hit.set(hx, heightAt(hx, hz), hz);
    }
    prev = t;
  }
  return null;
}
// vòng đánh dấu chỗ bấm đi
const marker = new THREE.Mesh(new THREE.RingGeometry(0.18, 0.26, 24), new THREE.MeshBasicMaterial({ color: 0x9cff8a, transparent: true, depthWrite: false }));
marker.rotation.x = -Math.PI / 2; marker.visible = false; marker.userData.t = 0; scene.add(marker);
function moveTo(showMark) {
  const g = groundPick(); if (!g) return;
  P.moveTarget = g.clone();
  if (showMark) { marker.position.copy(g); marker.position.y += 0.04; marker.visible = true; marker.userData.t = 0; }
}
const setMouse = (e) => mouse.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
renderer.domElement.addEventListener('contextmenu', (e) => e.preventDefault());
renderer.domElement.addEventListener('pointerdown', (e) => {
  setMouse(e); renderer.domElement.setPointerCapture(e.pointerId);
  if (e.button === 2) { rightHeld = true; if (P.mode === 'move') moveTo(true); else if (P.mode === 'sit') standUp(); return; }
  drag = { x: e.clientX, y: e.clientY, moved: 0 };
});
renderer.domElement.addEventListener('pointerup', (e) => {
  if (e.button === 2) { rightHeld = false; return; }
  if (drag && drag.moved < 6 && e.button === 0) combat.input('Mouse0');   // bấm chuột trái = chém
  drag = null;
});
renderer.domElement.addEventListener('pointermove', (e) => {
  setMouse(e);
  if (!drag) return;
  drag.moved += Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y);
  cam.yaw -= (e.clientX - drag.x) * 0.006; cam.pitch += (e.clientY - drag.y) * 0.004;
  cam.pitch = Math.min(Math.max(cam.pitch, -0.25), 1.25); drag.x = e.clientX; drag.y = e.clientY;
});
renderer.domElement.addEventListener('wheel', (e) => { cam.dist = Math.min(Math.max(cam.dist * (1 + e.deltaY * 0.001), 1.6), 14); }, { passive: true });

// ---------------------------------------------------------- ghế
const B = world.bench, seat = new THREE.Vector3(...B.seat), benchFace = new THREE.Vector3(...B.face);
const sitHeading = Math.atan2(benchFace.x, benchFace.z);
function sitRoot() {                                    // đặt gốc sao cho hông nằm trên mặt ghế (như bản phim)
  const h = I.Sitting_Idle_Loop.hip0, c = Math.cos(sitHeading), s = Math.sin(sitHeading);
  const hw = new THREE.Vector3(h.x * c + h.z * s, h.y, -h.x * s + h.z * c);
  return seat.clone().addScaledVector(benchFace, -0.04).add(new THREE.Vector3(0, 0.10, 0)).sub(hw);
}
const nearBench = () => P.mode === 'move' && Math.hypot(P.pos.x - seat.x, P.pos.z - seat.z) < 2.6;
function trySit() {
  if (P.mode === 'sit') { standUp(); return; }
  if (!nearBench()) return;
  P.mode = 'toSeat'; P.target = sitRoot();
}
function standUp() {
  P.mode = 'standing';
  const a = go('Sitting_Exit', 0.2);
  const done = (e) => {
    if (e.action !== a) return;
    linh.mixer.removeEventListener('finished', done);
    P.pos.addScaledVector(benchFace, 0.35); P.mode = 'move'; go('Idle_Loop', 0.3);
  };
  linh.mixer.addEventListener('finished', done);
}

// ---------------------------------------------------------- va chạm (cây, đá, đồ vật)
const COL = world.colliders.map(([x, z, r]) => ({ x, z, r: Math.max(r, 0.25) + 0.25 }));
const combat = makeCombat({ scene, camera, linh, P, go, heightAt, colliders: COL, keys, spawn: new THREE.Vector3(...world.spawn) });
combat.bind({
  camYaw: () => cam.yaw, aim: () => groundPick(),
  setCur: (a, fade) => { if (a !== cur) { a.reset(); a.setEffectiveWeight(1); a.play(); cur.crossFadeTo(a, fade, false); cur = a; } },
});
go('Sword_Idle', 0);
await loadBossRock();
const enemies = makeEnemies({ scene, camera, P, heightAt, combat, colliders: COL, path: world.path });
const soldiers = await makeSoldiers({ scene, camera, P, heightAt, combat, colliders: COL, path: world.path, enemies });
function collide(p) {
  for (const c of COL) {
    const dx = p.x - c.x, dz = p.z - c.z, d = Math.hypot(dx, dz);
    if (d < c.r && d > 1e-4) { p.x = c.x + (dx / d) * c.r; p.z = c.z + (dz / d) * c.r; }
  }
  p.x = Math.min(Math.max(p.x, -95), 95); p.z = Math.min(Math.max(p.z, -105), 85);
}

function jump() {                                       // nhảy: Space
  if (P.mode !== 'move' || P.air) return;   // không nhảy khi đang ngồi / đang ra chiêu
  P.air = true; P.vy = 4.2; P.land = 0;
  const a = go('Jump_Start', 0.08); if (a) a.timeScale = 1.5;
}

const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
const fwd = new THREE.Vector3(), right = new THREE.Vector3(), mv = new THREE.Vector3(), _tgt = new THREE.Vector3(), _cp = new THREE.Vector3();
let promptState = '';

function update(dt) {
  // hướng theo máy quay
  fwd.set(-Math.sin(cam.yaw), 0, -Math.cos(cam.yaw)); right.set(-fwd.z, 0, fwd.x);
  mv.set(0, 0, 0);
  if (keys.has('ArrowUp')) mv.add(fwd);
  if (keys.has('ArrowDown')) mv.sub(fwd);
  if (keys.has('ArrowRight')) mv.add(right);
  if (keys.has('ArrowLeft')) mv.sub(right);
  if (mv.lengthSq() > 0) P.moveTarget = null;               // phím mũi tên huỷ lệnh đi bằng chuột
  else if (P.mode === 'move' && rightHeld) moveTo(false);   // giữ chuột phải: đi theo con trỏ
  if (P.moveTarget && P.mode === 'move') {
    const dx = P.moveTarget.x - P.pos.x, dz = P.moveTarget.z - P.pos.z;
    if (Math.hypot(dx, dz) < 0.25) P.moveTarget = null; else mv.set(dx, 0, dz);
  }
  const run = !(keys.has('ControlLeft') || keys.has('ControlRight'));   // mặc định chạy, giữ Ctrl để đi bộ
  if (marker.visible) { marker.userData.t += dt; marker.scale.setScalar(1 + marker.userData.t * 1.5); marker.material.opacity = Math.max(0, 1 - marker.userData.t * 2); if (marker.userData.t > 0.5) marker.visible = false; }

  if (P.mode === 'sit' && mv.lengthSq() > 0) { P.moveTarget = null; standUp(); }
  if (P.mode === 'move') {
    let want = 0;
    if (mv.lengthSq() > 0) {
      mv.normalize(); want = run ? RUN : WALK;
      const h = Math.atan2(mv.x, mv.z);
      P.heading += angDiff(h, P.heading) * Math.min(1, dt * 9);
    }
    if (!P.air) P.speed += (want - P.speed) * Math.min(1, dt * (want > P.speed ? 5 : 8));
    if (P.speed < 0.02) P.speed = 0;
    P.pos.x += Math.sin(P.heading) * P.speed * dt; P.pos.z += Math.cos(P.heading) * P.speed * dt;
    collide(P.pos);
    // chọn động tác theo tốc độ, chỉnh tốc độ phát để chân không trượt
    if (P.air) {
      P.vy -= 11 * dt; P.pos.y += P.vy * dt;
      if (P.vy < 1.5) go('Jump_Loop', 0.2);
      const g0 = heightAt(P.pos.x, P.pos.z);
      if (P.pos.y <= g0 && P.vy < 0) {                    // chạm đất
        P.pos.y = g0; P.air = false; P.vy = 0; P.land = 0.3;
        const a = go('Jump_Land', 0.08); if (a) a.timeScale = 1.4;
      }
    } else if (P.land > 0 && P.speed < 2.3) { P.land -= dt; }
    else if (P.speed < 0.25) go(combat.armed ? 'Sword_Idle' : 'Idle_Loop', 0.3);
    else if (P.speed < 2.3) { go('Walk_Loop', 0.3); A.Walk_Loop.timeScale = P.speed / (I.Walk_Loop.speed || 1.1); }
    else { go('Jog_Fwd_Loop', 0.3); A.Jog_Fwd_Loop.timeScale = P.speed / JOG_NATURAL; }
  } else if (P.mode === 'toSeat') {                     // tự đi tới chỗ ngồi rồi quay lưng vào ghế
    const d = new THREE.Vector3(P.target.x - P.pos.x, 0, P.target.z - P.pos.z), L = d.length();
    if (L > 0.06) {
      go('Walk_Loop', 0.25); A.Walk_Loop.timeScale = 1;
      const h = Math.atan2(d.x, d.z); P.heading += angDiff(h, P.heading) * Math.min(1, dt * 8);
      const st = Math.min(L, (I.Walk_Loop.speed || 1.1) * dt);
      P.pos.addScaledVector(d.normalize(), st);
    } else {
      go('Idle_Loop', 0.2);
      P.heading += angDiff(sitHeading, P.heading) * Math.min(1, dt * 6);
      if (Math.abs(angDiff(sitHeading, P.heading)) < 0.05) {
        P.heading = sitHeading; P.mode = 'sitting';
        const a = go('Sitting_Enter', 0.2);
        const done = (e) => {
          if (e.action !== a) return;
          linh.mixer.removeEventListener('finished', done); P.mode = 'sit'; go('Sitting_Idle_Loop', 0.35);
        };
        linh.mixer.addEventListener('finished', done);
      }
    }
    P.speed = 0;
  }
  const sitting = P.mode === 'sit' || P.mode === 'sitting' || P.mode === 'standing';
  const gy = heightAt(P.pos.x, P.pos.z);
  if (!P.air) P.pos.y += ((sitting ? P.target.y : gy) - P.pos.y) * Math.min(1, dt * 12);
  linh.root.position.copy(P.pos); linh.root.position.y += P.lift || 0;
  linh.root.rotation.y = P.heading;
  combat.update(dt);
  enemies.update(dt * (combat.timeScale < 1 ? 0.15 : 1));
  if (P.mode === 'hurt' || P.mode === 'roll') collide(P.pos);
  linh.mixer.update(dt * combat.timeScale);
  combat.grip();
  linh.vrm.update(dt);
  combat.post(dt);
  // chỉ chạm DOM khi trạng thái đổi (ghi innerHTML mỗi khung gây layout thừa)
  const ps = P.mode === 'sit' ? 'up' : nearBench() ? 'sit' : '';
  if (ps !== promptState) {
    promptState = ps; $('prompt').style.display = ps ? '' : 'none';
    if (ps) $('prompt').innerHTML = ps === 'up' ? 'Nhấn <b>T</b> hoặc bấm đi để đứng dậy' : 'Nhấn <b>T</b> để ngồi';
  }

  // máy quay bám theo, không chui xuống đất
  _tgt.set(P.pos.x, P.pos.y + (sitting ? 1.0 : 1.35), P.pos.z);   // dùng lại vector, không cấp phát mỗi khung
  cam.target.lerp(_tgt, Math.min(1, dt * 6));
  const cp = _cp.set(Math.sin(cam.yaw) * Math.cos(cam.pitch), Math.sin(cam.pitch), Math.cos(cam.yaw) * Math.cos(cam.pitch))
    .multiplyScalar(cam.dist).add(cam.target);
  cp.y = Math.max(cp.y, heightAt(cp.x, cp.z) + 0.35);
  camera.position.copy(cp); camera.lookAt(cam.target);
  const sh = combat.shake; if (sh) { camera.position.x += (Math.random() - 0.5) * sh; camera.position.y += (Math.random() - 0.5) * sh; }

  // bóng nắng đi theo người chơi
  W.sun.target.position.copy(P.pos);
  W.sun.position.copy(P.pos).addScaledVector(W.sunDir, 60);
}

// ---------------------------------------------------------- vòng lặp
cam.target.set(P.pos.x, P.pos.y + 1.35, P.pos.z);
let frames = 0, acc = 0, last = performance.now();
function step(dt) {
  shared.time.value += dt;
  update(dt);
  grass.update(shared.time.value, P.pos);
  leaves.update(shared.time.value, dt, P.pos, camera.position);
  fauna.update(shared.time.value, dt, P.pos, camera.position);
  mixMusic(dt);
  W.cullFar(camera.position);
}
// nhạc: lớp chiến đấu (combat.wav) dâng lên khi có quái gần, nền (ambient.wav) lùi nhẹ; chuyển chậm cho êm
let fight = 0;
function inBattle() {
  for (const e of enemies.list) {
    if (!e.alive) continue;
    const r = e.kind === 'boss' ? 26 : 15;
    if (Math.hypot(e.root.position.x - P.pos.x, e.root.position.z - P.pos.z) < r) return true;
  }
  return false;
}
function mixMusic(dt) {
  fight += ((inBattle() ? 1 : 0) - fight) * Math.min(1, dt * (inBattle() ? 0.9 : 0.35));   // vào nhanh, ra chậm
  if (!music || !battle) return;
  music.volume = 0.55 * (1 - 0.35 * fight);
  battle.volume = 0.42 * fight;
}

function loop() {
  const now = performance.now(), dt = Math.min((now - last) / 1000, 1 / 20); last = now;
  if (!window.__game?.paused) step(dt);
  post.render();
  frames++; acc += dt;
  if (acc > 0.5) {
    const fps = frames / acc; post.watch(fps, acc);
    $('fps').textContent = `${Math.round(fps)} fps · đồ họa ${post.name} (G)`; frames = 0; acc = 0;
  }
  requestAnimationFrame(loop);
}
$('ltext').textContent = 'Đang dựng shader…';
await renderer.compileAsync(scene, camera);   // dựng shader trước (khi mọi ô cây/hoa còn hiện) để khung đầu không bị khựng
W.cullFar(camera.position);
loop();
window.__game = { P, cam, camera, linh, combat, enemies, soldiers, fauna, music: () => ({ fight, battle: battle?.volume ?? null }), scene, renderer, keys, step, post, render: () => post.render(),
  heightAt, world, aim: () => groundPick()?.clone() ?? null, mouse };     // để kiểm tra
window.__GAME__ = window.__game;   // tên theo skill game-qa
// trạng thái game dạng JSON gọn cho kiểm thử tự động / agent (không cần nhìn ảnh)
const r1 = (v) => Math.round(v * 10) / 10;
window.render_game_to_text = () => {
  const near = enemies.list
    .filter((e) => e.alive && Math.hypot(e.root.position.x - P.pos.x, e.root.position.z - P.pos.z) < 30)
    .map((e) => ({ kind: e.kind, hp: Math.round(e.hp), x: r1(e.root.position.x), z: r1(e.root.position.z), state: e.state }));
  return JSON.stringify({
    coords: 'three.js: y lên, mét', mode: P.mode, armed: combat.armed, gfx: post.name,
    player: { x: r1(P.pos.x), y: r1(P.pos.y), z: r1(P.pos.z), heading: r1(P.heading), speed: r1(P.speed), air: P.air, hp: P.hp },
    enemies: near,
    boss: { hp: Math.round(enemies.boss.hp), alive: enemies.boss.alive, state: enemies.boss.state, x: r1(enemies.boss.root.position.x), z: r1(enemies.boss.root.position.z) },
    info: { calls: renderer.info.render.calls, tris: renderer.info.render.triangles },
  });
};
// chạy game nhanh một khoảng thời gian cố định (bước 1/60 s), độc lập với requestAnimationFrame
window.advanceTime = (ms) => { for (let t = 0; t < ms; t += 1000 / 60) step(1 / 60); post.render(); };

$('ltext').textContent = 'Sẵn sàng!';
$('start').style.display = 'block';
$('start').onclick = () => {
  $('loading').style.display = 'none';
  music = new Audio('assets/ambient.wav'); music.loop = true; music.volume = 0.55; music.play().catch(() => {});
  battle = new Audio('assets/combat.wav'); battle.loop = true; battle.volume = 0; battle.play().catch(() => {});
};
