// Lính: mô hình gen bằng Hunyuan3D, gắn xương UAL trong Blender (build/rig_soldier.py), động tác UAL (CC0).
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { toonGradient } from './world.js';

const GRAD = toonGradient();
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const _q = new THREE.Quaternion();
const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));

function makeSpear() {
  const g = new THREE.Group();
  const wood = new THREE.MeshToonMaterial({ color: 0x6b4a2a, gradientMap: GRAD });
  const steel = new THREE.MeshStandardMaterial({ color: 0xd8dde4, metalness: 0.85, roughness: 0.3 });
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.02, 1.9, 8), wood);
  const head = new THREE.Mesh(new THREE.ConeGeometry(0.045, 0.24, 4), steel); head.position.y = 1.07;
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.05, 8), steel); ring.position.y = 0.93;
  for (const m of [shaft, head, ring]) { m.castShadow = true; g.add(m); }
  return g;
}

export async function makeSoldiers({ scene, camera, P, heightAt, combat, colliders, path, enemies, url = 'assets/' + (new URLSearchParams(location.search).get('soldier') || 'soldier.glb') }) {
  let gltf;
  try { gltf = await new GLTFLoader().loadAsync(url); } catch (e) { console.warn('chưa có soldier.glb', e); return null; }
  const HQ = !/v1/.test(location.search);
  const outlines = [];
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true; o.frustumCulled = false;
    const m = o.material;
    if (!HQ) { o.material = new THREE.MeshToonMaterial({ map: m.map || null, color: m.map ? 0xffffff : m.color, gradientMap: GRAD }); return; }
    // PBR đầy đủ (màu + normal bake + kim loại/độ nhám) + viền sáng kiểu anime
    m.envMapIntensity = 2.6;
    if (m.normalMap) m.normalScale.set(1, 1);
    m.userData.rim = m.onBeforeCompile = (sh) => {
      sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        float rimF = pow(1.0 - saturate(dot(normal, normalize(vViewPosition))), 3.0);
        totalEmissiveRadiance += vec3(1.0, 0.93, 0.8) * rimF * 0.55;`);
    };
    // nét viền đen (vỏ lộn ngược, phình theo pháp tuyến) — dùng chung khung xương
    if (o.isSkinnedMesh) {
      const om = new THREE.MeshBasicMaterial({ color: 0x1a1210, side: THREE.BackSide });
      om.onBeforeCompile = (sh) => {
        sh.vertexShader = sh.vertexShader.replace('#include <project_vertex>', `transformed += normalize(objectNormal) * 0.006;
          #include <project_vertex>`);
      };
      outlines.push([o, om]);
    }
  });
  for (const [o, om] of outlines) {
    const ol = new THREE.SkinnedMesh(o.geometry, om); ol.frustumCulled = false; ol.castShadow = false; ol.userData.outline = true;
    ol.bind(o.skeleton, o.bindMatrix);
    o.parent.add(ol); ol.position.copy(o.position); ol.quaternion.copy(o.quaternion); ol.scale.copy(o.scale);
    ol.userData.outlineOf = o.name;
  }
  const clips = Object.fromEntries(gltf.animations.map((c) => [c.name, c]));
  const list = enemies.list;
  const pathPt = (i, side) => {
    const a = V(...path[i]), b = V(...path[i + 1]), d = b.clone().sub(a).setY(0).normalize();
    return a.clone().lerp(b, 0.5).add(V(d.z, 0, -d.x).multiplyScalar(side));
  };
  const camps = [{ c: pathPt(3, -9), n: 4 }, { c: pathPt(1, 13), n: 3 }];

  function spawn(camp, i) {
    const root = new THREE.Group();
    const body = SkeletonUtils.clone(gltf.scene); root.add(body);
    const mixer = new THREE.AnimationMixer(body);
    const act = (n) => (clips[n] ? mixer.clipAction(clips[n]) : null);
    const A = { idle: act('Sword_Idle') || act('Idle_Loop'), walk: act('Walk_Loop'), run: act('Jog_Fwd_Loop'),
      atk: act('Sword_Attack'), hit: act('Hit_Chest'), die: act('Death01') };
    for (const k of ['atk', 'hit', 'die']) if (A[k]) { A[k].setLoop(THREE.LoopOnce, 1); A[k].clampWhenFinished = true; }
    let cur = A.idle; cur.play();
    const play = (a, fade = 0.2, ts = 1) => {
      if (!a) return; a.timeScale = ts;
      if (a === cur) return; a.reset(); a.play(); cur.crossFadeTo(a, fade, false); cur = a;
    };
    const hand = body.getObjectByName(THREE.PropertyBinding.sanitizeNodeName('DEF-hand.R'));
    const spear = makeSpear();
    if (hand) { hand.add(spear); spear.position.set(0, 0.08, 0.02); spear.rotation.set(Math.PI / 2, 0, 0); spear.scale.setScalar(1 / hand.getWorldScale(V()).x); }
    const bar = new THREE.Group();
    const bg = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.08), new THREE.MeshBasicMaterial({ color: 0x220000, depthTest: false, transparent: true, opacity: 0.7 }));
    const fg = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.08), new THREE.MeshBasicMaterial({ color: 0xff4a3a, depthTest: false }));
    fg.geometry.translate(0.4, 0, 0); fg.position.set(-0.4, 0, 0.001); bg.renderOrder = fg.renderOrder = 10;
    bar.add(bg, fg); bar.position.y = 2.15; bar.visible = false; root.add(bar);
    const home = camp.c.clone().add(V(Math.cos(i * 1.9) * 2.5, 0, Math.sin(i * 1.9) * 2.5)); home.y = heightAt(home.x, home.z);
    root.position.copy(home); scene.add(root);
    const mats = []; body.traverse((o) => {                 // vật liệu riêng mỗi lính để nháy trắng khi trúng đòn
      if (!o.isMesh || o.userData.outline) return;
      const rim = o.material.userData.rim; o.material = o.material.clone();
      if (rim) { o.material.onBeforeCompile = rim; o.material.customProgramCacheKey = () => 'soldier-rim'; }
      mats.push(o.material);
    });
    const e = {
      kind: 'soldier', root, body, mixer, A, home, alive: true, hp: 90, hpMax: 90, radius: 0.35, hitY: 1.2,
      heading: Math.random() * 6.28, state: 'idle', cd: 0, atk: null, flash: 0, knock: V(), stun: 0,
      onHit(dmg, dir) {
        e.hp -= dmg; e.flash = 1; bar.visible = true; e.state = 'chase';
        e.knock.set(dir.x, 0, dir.y).multiplyScalar(3);
        if (e.hp <= 0) { e.alive = false; e.dieT = 0; e.atk = null; play(A.die, 0.1); bar.visible = false; return; }
        if (!e.atk || e.atk.t > 0.9) { e.atk = null; e.stun = 0.45; play(A.hit, 0.06, 1.5); }
      },
      update(dt) {
        const p = root.position;
        mixer.update(dt);
        e.flash = Math.max(0, e.flash - dt * 5);
        for (const m of mats) m.emissive?.setRGB(e.flash * 0.8, e.flash * 0.8, e.flash * 0.8);
        if (!e.alive) {
          e.dieT += dt;
          if (e.dieT > 2.2) { body.position.y -= dt * 0.6; }
          if (e.dieT > 4) { root.visible = false; }
          if (e.dieT > 14) {                               // hồi sinh
            e.alive = true; e.hp = e.hpMax; root.visible = true; body.position.y = 0; p.copy(e.home); e.state = 'idle';
            A.die.stop(); cur = A.die; play(A.idle, 0);
          }
          return;
        }
        const to = P.pos.clone().sub(p).setY(0), dist = to.length();
        const ok = P.mode !== 'dead';
        if (e.state === 'idle' && dist < 11 && ok) e.state = 'chase';
        if (e.state === 'chase' && (dist > 20 || !ok)) e.state = 'return';
        if (e.state === 'return' && p.distanceTo(e.home) < 0.8) { e.state = 'idle'; }
        e.cd -= dt; e.stun -= dt;
        let speed = 0, want = e.heading;
        if (e.stun > 0) { /* khựng */ }
        else if (e.atk) {
          const a = e.atk; a.t += dt;
          if (!a.hit && a.t > 0.55 && a.t < 0.8) {               // mũi giáo đâm tới
            const f = V(Math.sin(e.heading), 0, Math.cos(e.heading));
            const rel = P.pos.clone().sub(p).setY(0);
            if (rel.length() < 2.3 && rel.normalize().dot(f) > 0.5) { a.hit = true; combat.damagePlayer(12, p); }
          }
          if (a.t > 1.3) { e.atk = null; e.cd = 1.4 + Math.random(); }
        } else if (e.state === 'chase') {
          want = Math.atan2(to.x, to.z);
          if (dist < 2.0 && e.cd <= 0 && Math.abs(angDiff(want, e.heading)) < 0.4) { e.atk = { t: 0, hit: false }; play(A.atk, 0.1, 1.15); }
          else if (dist > 1.7) speed = dist > 5 ? 3.0 : 1.4;
        } else if (e.state === 'return') { want = Math.atan2(e.home.x - p.x, e.home.z - p.z); speed = 1.4; }
        e.heading += angDiff(want, e.heading) * Math.min(1, dt * 6);
        if (!e.atk && e.stun <= 0) {
          if (speed > 2) play(A.run, 0.25, speed / 3.1);
          else if (speed > 0) play(A.walk, 0.25, speed / 1.1);
          else play(A.idle, 0.3);
        }
        p.x += Math.sin(e.heading) * speed * dt; p.z += Math.cos(e.heading) * speed * dt;
        p.addScaledVector(e.knock, dt); e.knock.multiplyScalar(Math.pow(0.02, dt));
        for (const o of list) {
          if (o === e || !o.alive) continue;
          const dx = p.x - o.root.position.x, dz = p.z - o.root.position.z, d = Math.hypot(dx, dz), r = e.radius + (o.radius || 0.3) + 0.1;
          if (d < r && d > 1e-3) { p.x += (dx / d) * (r - d) * 0.5; p.z += (dz / d) * (r - d) * 0.5; }
        }
        for (const c of colliders) {
          const dx = p.x - c.x, dz = p.z - c.z, d = Math.hypot(dx, dz);
          if (c.r && d < c.r && d > 1e-4) { p.x = c.x + (dx / d) * c.r; p.z = c.z + (dz / d) * c.r; }
        }
        p.y = heightAt(p.x, p.z);
        root.rotation.y = e.heading;
        fg.scale.x = Math.max(0.001, e.hp / e.hpMax);
        bar.quaternion.copy(camera.quaternion).premultiply(_q.copy(root.quaternion).invert());
      },
    };
    list.push(e);
    return e;
  }
  for (const c of camps) for (let i = 0; i < c.n; i++) spawn(c, i);
  return { camps, spawn };
}
