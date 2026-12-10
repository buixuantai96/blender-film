// Cỏ vẽ bằng shader: một mảng ngọn cỏ cố định trong thế giới, cuộn theo người chơi (mod theo kích thước mảng),
// độ cao + mặt nạ cỏ đọc từ texture địa hình, gió + bị rẽ ra khi Linh đi qua.
import * as THREE from 'three';

export function makeGrass(scene, terrain, { size = 46, count = 130000 } = {}) {
  // ngọn cỏ: 7 đỉnh, nhọn dần, toạ độ x = bề rộng, y = 0..1
  const W = 0.055;
  const bp = new Float32Array([
    -W, 0, 0, W, 0, 0,
    -W * 0.8, 0.35, 0, W * 0.8, 0.35, 0,
    -W * 0.5, 0.7, 0, W * 0.5, 0.7, 0,
    0, 1, 0,
  ]);
  const blade = new THREE.InstancedBufferGeometry();
  blade.setAttribute('position', new THREE.BufferAttribute(bp, 3));
  blade.setIndex([0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4, 4, 5, 6]);
  const off = new Float32Array(count * 2), rnd = new Float32Array(count * 4);
  // lưới rung (jitter) cho đều mà vẫn tự nhiên
  const side = Math.ceil(Math.sqrt(count)), cell = size / side;
  for (let i = 0; i < count; i++) {
    const gx = i % side, gy = Math.floor(i / side);
    off[i * 2] = (gx + Math.random()) * cell; off[i * 2 + 1] = (gy + Math.random()) * cell;
    rnd.set([Math.random(), Math.random(), Math.random(), Math.random()], i * 4);
  }
  blade.setAttribute('aOffset', new THREE.InstancedBufferAttribute(off, 2));
  blade.setAttribute('aRand', new THREE.InstancedBufferAttribute(rnd, 4));
  blade.instanceCount = count;

  const g = terrain.grid;
  const uniforms = {
    uTime: { value: 0 }, uSize: { value: size }, uCenter: { value: new THREE.Vector2() },
    uPlayer: { value: new THREE.Vector3() }, uTerrain: { value: terrain.terrainTex },
    uGrid: { value: new THREE.Vector4(g.x0, g.x1, g.y0, g.y1) }, uRes: { value: new THREE.Vector2(g.nx, g.ny) },
    uSun: { value: terrain.sunDir.clone() },
    fogColor: { value: scene.fog.color }, fogNear: { value: scene.fog.near }, fogFar: { value: scene.fog.far },
  };
  const mat = new THREE.ShaderMaterial({
    uniforms, side: THREE.DoubleSide,
    vertexShader: /* glsl */`
      uniform float uTime, uSize; uniform vec2 uCenter, uRes; uniform vec3 uPlayer; uniform vec4 uGrid;
      uniform sampler2D uTerrain;
      attribute vec2 aOffset; attribute vec4 aRand;
      varying float vY; varying vec3 vTint; varying float vDepth; varying float vFlower;
      void main() {
        vec2 base = uCenter - uSize * 0.5;
        vec2 w = base + mod(aOffset - base, uSize);                       // vị trí cố định trong thế giới
        vec2 uv = vec2(((w.x - uGrid.x) / (uGrid.y - uGrid.x) * (uRes.x - 1.0) + 0.5) / uRes.x,
                       ((-w.y - uGrid.z) / (uGrid.w - uGrid.z) * (uRes.y - 1.0) + 0.5) / uRes.y);
        vec4 T = texture2D(uTerrain, uv);
        float keep = step(aRand.w, T.b * 1.15) * (1.0 - smoothstep(0.25, 0.6, T.g));
        float dist = length(w - uCenter);
        float fade = 1.0 - smoothstep(uSize * 0.36, uSize * 0.49, dist);
        float hgt = (0.22 + 0.42 * aRand.y * aRand.y) * keep * fade;
        float ang = aRand.x * 6.2831853;
        vec2 dir = vec2(cos(ang), sin(ang));
        float wv = sin(uTime * 1.5 + w.x * 0.33 + w.y * 0.21) * 0.55 + sin(uTime * 2.6 + w.x * 0.9 - w.y * 0.4) * 0.2
                 + sin(uTime * 0.6 + w.y * 0.05) * 0.3;
        vec2 bend = vec2(0.75, 0.66) * (wv * 0.35 + 0.15) + dir.yx * (aRand.z - 0.5) * 0.5;
        vec2 dp = w - uPlayer.xz; float pd = length(dp);
        bend += dp / max(pd, 1e-3) * (1.0 - smoothstep(0.15, 0.75, pd)) * 1.4 * step(abs(uPlayer.y - T.r), 1.5);
        float y = position.y, k = y * y;
        vec3 p;
        p.xz = w + dir * position.x * (0.8 + aRand.z * 0.6) + bend * k * hgt;
        p.y = T.r + y * hgt * (1.0 - 0.35 * k * min(length(bend), 1.2)) - 0.02;
        vY = y;
        vTint = mix(vec3(0.85, 1.0, 0.75), vec3(1.15, 1.05, 0.7), aRand.z) * (0.85 + 0.3 * aRand.w);
        vFlower = step(0.972, aRand.x) * step(0.25, T.a) + step(0.994, aRand.x) * 0.5;   // hoa nhỏ: nhiều hơn gần vệt hoa
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        vDepth = -mv.z;
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */`
      uniform vec3 fogColor; uniform float fogNear, fogFar;
      varying float vY; varying vec3 vTint; varying float vDepth; varying float vFlower;
      void main() {
        // olive như style frame: gốc xanh rêu tối, giữa xanh olive, ngọn vàng nắng
        vec3 root = vec3(0.035, 0.075, 0.012), mid = vec3(0.13, 0.20, 0.035), tip = vec3(0.42, 0.44, 0.10);
        vec3 c = vY < 0.55 ? mix(root, mid, vY / 0.55) : mix(mid, tip, (vY - 0.55) / 0.45);
        c *= vTint;
        vec3 fc = fract(vTint.x * 7.0) < 0.5 ? vec3(0.95, 0.93, 0.85) : vec3(0.98, 0.80, 0.22);   // cúc trắng / hoa vàng
        c = mix(c, fc, min(vFlower, 1.0) * step(0.78, vY));
        c = mix(c, fogColor, smoothstep(fogNear, fogFar, vDepth));
        gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
      }`,
  });
  const mesh = new THREE.Mesh(blade, mat);
  mesh.frustumCulled = false;
  scene.add(mesh);
  return {
    update(t, player) {
      uniforms.uTime.value = t;
      uniforms.uCenter.value.set(player.x, player.z);
      uniforms.uPlayer.value.copy(player);
    },
  };
}

// lá đỏ bay quanh người chơi
export function makeLeaves(scene, heightAt, n = 160, R = 16) {
  const geo = new THREE.PlaneGeometry(0.09, 0.06);
  const mat = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide });
  const im = new THREE.InstancedMesh(geo, mat, n);
  const cols = [new THREE.Color(0.80, 0.10, 0.08), new THREE.Color(0.95, 0.38, 0.10), new THREE.Color(0.70, 0.06, 0.12)];
  const L = [];
  for (let i = 0; i < n; i++) {
    L.push({ x: (Math.random() - 0.5) * 2 * R, z: (Math.random() - 0.5) * 2 * R, y: Math.random() * 6, s: Math.random() * 10,
      v: 0.4 + Math.random() * 0.5, r: Math.random() * 6 });
    im.setColorAt(i, cols[i % 3]);
  }
  im.frustumCulled = false;
  scene.add(im);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = new THREE.Vector3(), s = new THREE.Vector3(1, 1, 1), z0 = new THREE.Vector3(0, 0, 0);
  const wind = new THREE.Vector2(0.9, -1.3);
  return {
    update(t, dt, c, eye) {
      for (let i = 0; i < n; i++) {
        const l = L[i];
        l.x += (wind.x + Math.sin(t * 0.7 + l.s) * 0.4) * dt; l.z += (wind.y + Math.cos(t * 0.5 + l.s) * 0.4) * dt;
        l.y -= l.v * dt * (0.6 + 0.4 * Math.sin(t * 2 + l.s));
        const wx = c.x + ((((l.x - c.x + R) % (2 * R)) + 2 * R) % (2 * R)) - R;   // cuộn quanh người chơi
        const wz = c.z + ((((l.z - c.z + R) % (2 * R)) + 2 * R) % (2 * R)) - R;
        l.x = wx; l.z = wz;
        const gnd = heightAt(wx, wz);
        if (l.y < 0.03) { l.y = 3 + Math.random() * 4; }
        p.set(wx, gnd + l.y, wz);
        e.set(t * (2 + l.r) + l.s, t * (1.5 + l.r * 0.5), l.s * 7); q.setFromEuler(e);
        m.compose(p, q, eye && p.distanceToSquared(eye) < 2.5 ? z0 : s); im.setMatrixAt(i, m);   // lá sát máy quay thì ẩn
      }
      im.instanceMatrix.needsUpdate = true;
    },
  };
}
