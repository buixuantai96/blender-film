// Bướm bay chập chờn quanh Linh, đàn chim lượn vòng trên cao. Mỗi cánh là một InstancedMesh (2 lệnh vẽ cho mỗi loài).
import * as THREE from 'three';
import { srgb } from './world.js';

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _qw = new THREE.Quaternion(), _e = new THREE.Euler();
const _p = new THREE.Vector3(), _s = new THREE.Vector3(), _x = new THREE.Vector3(1, 0, 0), _z0 = new THREE.Vector3();

// cánh: tam giác/thoi nằm ngang, gốc ở trục thân (x = 0), sải theo +x; cánh trái = lật x
function wingGeo(shape, flip) {
  const g = new THREE.BufferGeometry();
  const v = shape.map(([x, z]) => [flip ? -x : x, 0, z]).flat();
  g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
  g.setIndex(shape.length === 4 ? (flip ? [0, 2, 1, 0, 3, 2] : [0, 1, 2, 0, 2, 3]) : (flip ? [0, 2, 1] : [0, 1, 2]));
  g.computeVertexNormals();
  return g;
}

function pair(scene, shape, mat, n) {
  const L = new THREE.InstancedMesh(wingGeo(shape, true), mat, n), R = new THREE.InstancedMesh(wingGeo(shape, false), mat, n);
  for (const im of [L, R]) { im.frustumCulled = false; scene.add(im); }
  return { L, R };
}

// đặt 2 cánh: thân tại p, hướng bay yaw, cánh vỗ góc a (quanh trục thân)
function setWings(w, i, p, yaw, pitch, a, s) {
  _e.set(pitch, yaw, 0, 'YXZ'); _q.setFromEuler(_e); _s.setScalar(s);
  _qw.setFromAxisAngle(_x.set(0, 0, 1), a); _m.compose(p, _qw.premultiply(_q), _s); w.R.setMatrixAt(i, _m);
  _qw.setFromAxisAngle(_x.set(0, 0, 1), -a); _m.compose(p, _qw.premultiply(_q), _s); w.L.setMatrixAt(i, _m);
}

export function makeFauna(scene, heightAt, { butterflies = 22, R = 10, flocks = 3 } = {}) {
  // ------------------------------------------------------ bướm: cánh thoi, trắng / vàng / cam, lượn ngẫu nhiên gần mặt cỏ
  const bmat = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, fog: true });
  const bw = pair(scene, [[0, 0.02], [0.05, -0.035], [0.07, 0.01], [0.035, 0.045]], bmat, butterflies);
  const cols = [srgb(250, 248, 236), srgb(250, 214, 80), srgb(246, 150, 60), srgb(170, 210, 250)];
  const B = [];
  for (let i = 0; i < butterflies; i++) {
    B.push({ x: (Math.random() - 0.5) * 2 * R, z: (Math.random() - 0.5) * 2 * R, h: 0.8 + Math.random() * 1.0, yaw: Math.random() * 6.28,
      ph: Math.random() * 10, sp: 0.6 + Math.random() * 0.5, s: 0.8 + Math.random() * 0.5, rest: 0 });
    const c = cols[i % cols.length]; bw.L.setColorAt(i, c); bw.R.setColorAt(i, c);
  }

  // ------------------------------------------------------ chim: bóng tối nhỏ, đàn bay vòng rộng trên cao, lúc vỗ lúc lượn
  const per = 6, nb = flocks * per;
  const cmat = new THREE.MeshBasicMaterial({ color: srgb(52, 58, 70), side: THREE.DoubleSide, fog: false });
  const cw = pair(scene, [[0, 0.06], [0.42, -0.05], [0, -0.1]], cmat, nb);
  const F = [];
  for (let f = 0; f < flocks; f++) {
    F.push({ cx: -12 + Math.random() * 24, cz: -12 + Math.random() * 24, r: 18 + Math.random() * 16, y: 13 + Math.random() * 9,
      w: (0.06 + Math.random() * 0.04) * (Math.random() < 0.5 ? -1 : 1), a0: Math.random() * 6.28,
      off: Array.from({ length: per }, (_, k) => [(-1) ** k * Math.ceil(k / 2) * 1.6, -Math.ceil(k / 2) * 1.4, Math.random() * 6]) });
  }

  return {
    update(t, dt, c, eye) {
      // bướm: bay theo hướng lắc lư, đổi hướng dần; cuộn quanh người chơi; thi thoảng đậu (cánh khép chậm)
      for (let i = 0; i < butterflies; i++) {
        const b = B[i];
        b.yaw += (Math.sin(t * 0.9 + b.ph) * 1.6 + Math.sin(t * 2.3 + b.ph * 3) * 0.8) * dt;
        if (b.rest > 0) b.rest -= dt; else if (Math.random() < dt * 0.04) b.rest = 1.5 + Math.random() * 2;
        const v = b.rest > 0 ? 0 : b.sp;
        b.x += Math.sin(b.yaw) * v * dt; b.z += Math.cos(b.yaw) * v * dt;
        b.x = c.x + ((((b.x - c.x + R) % (2 * R)) + 2 * R) % (2 * R)) - R;
        b.z = c.z + ((((b.z - c.z + R) % (2 * R)) + 2 * R) % (2 * R)) - R;
        const g = heightAt(b.x, b.z);
        const hy = b.rest > 0 ? 0.62 : b.h + Math.sin(t * 3.1 + b.ph) * 0.18 + Math.sin(t * 7.3 + b.ph * 2) * 0.05;
        _p.set(b.x, g + hy, b.z);
        const flap = b.rest > 0 ? 1.1 + 0.25 * Math.sin(t * 2 + b.ph) : 0.15 + 1.1 * (0.5 + 0.5 * Math.sin(t * 22 + b.ph));
        const near = eye && _p.distanceToSquared(eye) < 0.8;              // sát máy quay thì ẩn
        setWings(bw, i, _p, b.yaw, 0, flap, near ? 0 : b.s * 2.6);   // to hơn thật một chút cho dễ thấy (kiểu anime)
      }
      bw.L.instanceMatrix.needsUpdate = bw.R.instanceMatrix.needsUpdate = true;
      // chim
      let k = 0;
      for (const f of F) {
        const a = f.a0 + t * f.w, dir = Math.sign(f.w);
        const yaw = Math.atan2(-Math.sin(a) * dir, Math.cos(a) * dir) ;
        for (const [ox, oz, ph] of f.off) {
          const fx = Math.cos(a) * f.r, fz = Math.sin(a) * f.r;
          const s = Math.sin(yaw), co = Math.cos(yaw);
          _p.set(c.x + f.cx + fx + ox * co + oz * s, c.y + f.y + Math.sin(t * 0.4 + ph) * 1.2, c.z + f.cz + fz - ox * s + oz * co);   // đàn bay vòng quanh vùng người chơi
          const glide = Math.sin(t * 0.5 + ph) > 0.3;                     // lúc lượn: cánh dang hơi nâng
          const flap = glide ? 0.12 : 0.55 * Math.sin(t * 9 + ph);
          setWings(cw, k++, _p, yaw, 0, flap, 1.8);
        }
      }
      cw.L.instanceMatrix.needsUpdate = cw.R.instanceMatrix.needsUpdate = true;
    },
  };
}
