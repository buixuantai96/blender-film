// Linh: VRoid VRM (CC0) + động tác Quaternius UAL (CC0), retarget lúc chạy sang xương "normalized" của three-vrm.
// Tóc và váy dùng spring bone gốc của file VRM (chạy thời gian thực).
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { VRMLoaderPlugin, VRMUtils, VRMHumanBoneParentMap } from '@pixiv/three-vrm';

const S = (n) => THREE.PropertyBinding.sanitizeNodeName(n);
const MAP = {
  hips: 'DEF-hips', spine: 'DEF-spine.001', chest: 'DEF-spine.002', upperChest: 'DEF-spine.003',
  neck: 'DEF-neck', head: 'DEF-head',
};
for (const [side, s] of [['left', 'L'], ['right', 'R']]) {
  Object.assign(MAP, {
    [side + 'Shoulder']: `DEF-shoulder.${s}`, [side + 'UpperArm']: `DEF-upper_arm.${s}`,
    [side + 'LowerArm']: `DEF-forearm.${s}`, [side + 'Hand']: `DEF-hand.${s}`,
    [side + 'UpperLeg']: `DEF-thigh.${s}`, [side + 'LowerLeg']: `DEF-shin.${s}`,
    [side + 'Foot']: `DEF-foot.${s}`, [side + 'Toes']: `DEF-toe.${s}`,
    [side + 'ThumbMetacarpal']: `DEF-thumb.01.${s}`, [side + 'ThumbProximal']: `DEF-thumb.02.${s}`,
    [side + 'ThumbDistal']: `DEF-thumb.03.${s}`,
  });
  for (const [f, u] of [['Index', 'f_index'], ['Middle', 'f_middle'], ['Ring', 'f_ring'], ['Little', 'f_pinky']]) {
    MAP[side + f + 'Proximal'] = `DEF-${u}.01.${s}`;
    MAP[side + f + 'Intermediate'] = `DEF-${u}.02.${s}`;
    MAP[side + f + 'Distal'] = `DEF-${u}.03.${s}`;
  }
}

export const CLIPS = ['Idle_Loop', 'Walk_Loop', 'Jog_Fwd_Loop', 'Sprint_Loop', 'Sitting_Enter', 'Sitting_Idle_Loop',
  'Sitting_Exit', 'Jump_Start', 'Jump_Loop', 'Jump_Land', 'Sword_Idle', 'Sword_Attack', 'Sword_Attack_RM',
  'Spell_Simple_Shoot', 'Roll', 'Death01', 'Hit_Chest'];

// Hiệu năng: gộp các SkinnedMesh cùng vật liệu, cùng cha, cùng bộ xương thành một (mỗi mảnh = 1 lệnh vẽ,
// có viền MToon thì 2). Bỏ qua mesh có morph (mặt / biểu cảm) hoặc nhiều vật liệu.
function mergeSameMaterial(root) {
  const groups = new Map();
  root.traverse((o) => {
    if (!o.isSkinnedMesh || Array.isArray(o.material) || Object.keys(o.geometry.morphAttributes).length) return;
    const m = o.material;   // VRoid tách mỗi mảnh một bản sao vật liệu giống hệt nhau: so theo nội dung, không theo uuid
    const sig = [m.type, m.map?.uuid, m.normalMap?.uuid, m.color?.getHex(), m.shadeColorFactor?.getHex(), m.shadeMultiplyTexture?.uuid,
      m.outlineWidthMode, m.outlineWidthFactor, m.transparent, m.side, m.alphaTest, m.depthWrite, o.renderOrder].join();
    const k = [sig, o.parent.uuid, o.skeleton.uuid, o.matrix.elements.join(), o.bindMatrix.elements.join(),
      Object.keys(o.geometry.attributes).sort().join(), !!o.geometry.index].join('|');
    (groups.get(k) || groups.set(k, []).get(k)).push(o);
  });
  for (const list of groups.values()) {
    if (list.length < 2) continue;
    const merged = mergeGeometries(list.map((o) => o.geometry));
    if (!merged) continue;
    const [keep, ...rest] = list;
    keep.geometry = merged; keep.geometry.computeBoundingSphere();
    for (const o of rest) o.removeFromParent();
  }
}

export async function loadLinh(scene) {
  const loader = new GLTFLoader();
  loader.register((p) => new VRMLoaderPlugin(p));
  const [g, ual] = await Promise.all([loader.loadAsync('assets/linh.vrm'), new GLTFLoader().loadAsync('assets/ual.glb')]);
  const vrm = g.userData.vrm;
  VRMUtils.removeUnnecessaryVertices(vrm.scene);
  VRMUtils.combineSkeletons(vrm.scene);
  VRMUtils.rotateVRM0(vrm);                                    // VRM 0.x nhìn -Z -> quay về +Z như UAL
  const vrm0 = vrm.meta?.metaVersion === '0';
  mergeSameMaterial(vrm.scene);                                 // tóc VRoid ~49 mảnh -> vài mảnh: bớt ~90 lệnh vẽ mỗi khung
  vrm.scene.traverse((o) => { if (o.isMesh) { o.frustumCulled = false; o.castShadow = true; } });
  // nâng cấp hình ảnh: viền sáng kiểu anime, nét viền đậm hơn, thêm viền cho tóc (bản gốc không có)
  const hairOL = [];
  vrm.scene.traverse((o) => {
    if (!o.isMesh) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (!m.isMToonMaterial) continue;
      m.parametricRimColorFactor?.setRGB(0.55, 0.5, 0.45);
      if ('parametricRimFresnelPowerFactor' in m) m.parametricRimFresnelPowerFactor = 4.0;
      if ('parametricRimLiftFactor' in m) m.parametricRimLiftFactor = 0.0;
      if (m.outlineWidthMode === 'worldCoordinates') { m.outlineWidthFactor = Math.max(m.outlineWidthFactor, 0.0016); m.outlineColorFactor?.setRGB(0.12, 0.08, 0.1); m.outlineLightingMixFactor = 0.3; }
      if (o.isSkinnedMesh && m.outlineWidthMode === 'none' && /Hair/i.test(m.name) && !m.isOutline) hairOL.push(o);
    }
  });
  for (const o of new Set(hairOL)) {
    const om = new THREE.MeshBasicMaterial({ color: 0x151024, side: THREE.BackSide });
    om.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader.replace('#include <project_vertex>', 'transformed += normalize(objectNormal) * 0.0035;\n#include <project_vertex>');
    };
    om.customProgramCacheKey = () => 'linh-hair-outline';
    const ol = new THREE.SkinnedMesh(o.geometry, om); ol.frustumCulled = false;
    ol.bind(o.skeleton, o.bindMatrix);
    o.parent.add(ol); ol.position.copy(o.position); ol.quaternion.copy(o.quaternion); ol.scale.copy(o.scale);
  }
  const root = new THREE.Group();
  root.add(vrm.scene);
  scene.add(root);

  // ---------------------------------------------------------- retarget
  const src = ual.scene;
  const sm = new THREE.AnimationMixer(src);
  const clipBy = Object.fromEntries(ual.animations.map((c) => [c.name, c]));
  const bones = Object.keys(MAP).filter((b) => vrm.humanoid.getNormalizedBoneNode(b) && src.getObjectByName(S(MAP[b])));
  const srcNode = Object.fromEntries(bones.map((b) => [b, src.getObjectByName(S(MAP[b]))]));
  const parentOf = (b) => { let p = VRMHumanBoneParentMap[b]; while (p && !bones.includes(p)) p = VRMHumanBoneParentMap[p]; return p; };

  let cur = null;
  function pose(clip, t) {                                     // quaternion + vị trí thế giới của xương nguồn tại t
    if (cur !== clip) { sm.stopAllAction(); sm.clipAction(clip).play(); cur = clip; }
    sm.setTime(Math.min(t, clip.duration - 1e-4));
    src.updateMatrixWorld(true);
    const q = {}, hp = new THREE.Vector3();
    for (const b of bones) q[b] = srcNode[b].getWorldQuaternion(new THREE.Quaternion());
    srcNode.hips.getWorldPosition(hp);
    const hand = srcNode.rightHand.getWorldPosition(new THREE.Vector3()).sub(hp);
    return { q, hp, hand };
  }
  const T = pose(clipBy.A_TPose, 0);
  const Tinv = Object.fromEntries(bones.map((b) => [b, T.q[b].clone().invert()]));
  const vh = vrm.humanoid.getNormalizedBoneNode('hips');
  vrm.scene.updateMatrixWorld(true);
  const hipsRest = vh.position.clone();
  const ratio = vh.getWorldPosition(new THREE.Vector3()).y / T.hp.y;

  const FPS = 30, clips = {}, info = {};
  const qv = new THREE.Quaternion(), pinv = new THREE.Quaternion();
  for (const name of CLIPS) {
    const c = clipBy[name]; if (!c) continue;
    const n = Math.max(2, Math.round(c.duration * FPS) + 1), times = new Float32Array(n);
    const qs = Object.fromEntries(bones.map((b) => [b, new Float32Array(n * 4)]));
    const hp = new Float32Array(n * 3);
    let hip0 = null, prevHand = null, peak = 0, peakV = 0;
    for (let i = 0; i < n; i++) {
      const t = Math.min(c.duration, i / FPS); times[i] = t;
      const P = pose(c, t), D = {};
      if (prevHand) { const v = P.hand.distanceTo(prevHand); if (v > peakV) { peakV = v; peak = t; } }   // lúc tay vung nhanh nhất
      prevHand = P.hand;
      for (const b of bones) D[b] = P.q[b].clone().multiply(Tinv[b]);    // xoay thế giới so với T-pose
      for (const b of bones) {
        const pb = parentOf(b);
        qv.copy(D[b]);
        if (pb) qv.premultiply(pinv.copy(D[pb]).invert());
        if (vrm0) { qv.x = -qv.x; qv.z = -qv.z; }
        qv.toArray(qs[b], i * 4);
      }
      const d = P.hp.clone().sub(T.hp).multiplyScalar(ratio);
      const world = hipsRest.clone().add(d);                       // vị trí hông theo hướng +Z (hướng nhân vật)
      if (!hip0) hip0 = world.clone();
      if (vrm0) { d.x = -d.x; d.z = -d.z; }
      hipsRest.clone().add(d).toArray(hp, i * 3);
    }
    const tracks = bones.map((b) => new THREE.QuaternionKeyframeTrack(vrm.humanoid.getNormalizedBoneNode(b).name + '.quaternion', times, qs[b]));
    tracks.push(new THREE.VectorKeyframeTrack(vh.name + '.position', times, hp));
    clips[name] = new THREE.AnimationClip(name, c.duration, tracks);
    info[name] = { hip0, peak, duration: c.duration, speed: /Walk|Jog|Sprint/.test(name) ? stanceSpeed(c) * ratio : 0 };
  }

  function stanceSpeed(c) {                                     // tốc độ chân trụ -> tốc độ tiến không trượt chân
    const fl = src.getObjectByName(S('DEF-foot.L')), fr = src.getObjectByName(S('DEF-foot.R'));
    const n = Math.round(c.duration * 60), zs = { L: [], R: [] }, ys = { L: [], R: [] }, v = new THREE.Vector3();
    for (let i = 0; i <= n; i++) {
      pose(c, (i / n) * c.duration);
      for (const [k, f] of [['L', fl], ['R', fr]]) { f.getWorldPosition(v); zs[k].push(v.z); ys[k].push(v.y); }
    }
    const sp = [];
    for (const k of ['L', 'R']) {
      const ymin = Math.min(...ys[k]);
      for (let i = 0; i < n; i++)
        if (ys[k][i] < ymin + 0.012 && ys[k][i + 1] < ymin + 0.012) sp.push(Math.abs(zs[k][i + 1] - zs[k][i]) * (n / c.duration));
    }
    sp.sort((a, b) => a - b);
    return sp.length ? sp[Math.floor(sp.length / 2)] : 0;
  }

  const mixer = new THREE.AnimationMixer(vrm.scene);
  const actions = Object.fromEntries(Object.entries(clips).map(([k, c]) => [k, mixer.clipAction(c)]));
  for (const k of ['Sitting_Enter', 'Sitting_Exit', 'Jump_Start', 'Jump_Land']) {
    if (actions[k]) { actions[k].setLoop(THREE.LoopOnce, 1); actions[k].clampWhenFinished = true; }
  }
  console.log('Linh', { vrm0, ratio: ratio.toFixed(3), bones: bones.length,
    speed: Object.fromEntries(Object.entries(info).map(([k, v]) => [k, v.speed.toFixed(2)])) });
  return { vrm, root, mixer, actions, info };
}
