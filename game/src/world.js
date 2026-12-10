// Cánh đồng: địa hình từ lưới độ cao Blender, cây/hoa/đá dạng InstancedMesh, đồ vật AI, bầu trời HDRI
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

export const shared = { time: { value: 0 } };

export function toonGradient() {
  const d = new Uint8Array([90, 170, 255]);            // 3 bậc sáng kiểu anime
  const t = new THREE.DataTexture(d, 3, 1, THREE.RedFormat);
  t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true;
  return t;
}
const GRAD = toonGradient();

// màu theo style frame (assets/nanobanana/output): sRGB -> linear
export const srgb = (r, g, b) => new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);

export function toonify(m, opts = {}) {
  const t = new THREE.MeshToonMaterial({
    color: m.color ? m.color.clone() : new THREE.Color(1, 1, 1), map: m.map || null, gradientMap: GRAD,
    vertexColors: !!opts.vertexColors, alphaTest: m.alphaTest || (m.map && m.transparent ? 0.5 : 0),
    side: m.side, emissive: m.emissive ? m.emissive.clone() : new THREE.Color(0), emissiveMap: m.emissiveMap || null,
  });
  if (opts.wind) addWind(t, opts.wind, opts.windH);
  if (opts.ramp) addRamp(t, opts.ramp);
  if (opts.mul) t.color.multiply(opts.mul);
  return t;
}

// nhuộm lại texture theo độ sáng (lá cây đỏ: giữ vân sáng tối của texture lá xanh gốc)
function addRamp(mat, [c0, c1, k = 2.2]) {
  const prev = mat.onBeforeCompile, key = mat.customProgramCacheKey;
  mat.customProgramCacheKey = () => (key ? key.call(mat) : '') + `_ramp_${c0.getHexString()}_${c1.getHexString()}`;
  mat.onBeforeCompile = (sh, r) => {
    prev?.call(mat, sh, r);
    sh.uniforms.uR0 = { value: c0 }; sh.uniforms.uR1 = { value: c1 };
    sh.fragmentShader = 'uniform vec3 uR0, uR1;\n' + sh.fragmentShader.replace('#include <map_fragment>', `
      #include <map_fragment>
      float lum = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
      diffuseColor.rgb = mix(uR0, uR1, smoothstep(0.0, 1.0, lum * ${k.toFixed(2)}));`);
  };
}

// gió: lắc đỉnh theo độ cao đỉnh (position.y) và vị trí instance
function addWind(mat, amp, H = 0) {   // H > 0: lắc theo tỉ lệ chiều cao mẫu (ngọn lệch amp × chiều cao)
  mat.customProgramCacheKey = () => `wind_${amp}_${H}`;   // mỗi biên độ một shader riêng
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = shared.time;
    sh.vertexShader = 'uniform float uTime;\n' + sh.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      #ifdef USE_INSTANCING
        vec3 ip = instanceMatrix[3].xyz;
      #else
        vec3 ip = vec3(0.0);
      #endif
      float wv = sin(uTime * 1.3 + ip.x * 0.3 + ip.z * 0.2) * 0.6 + sin(uTime * 2.9 + ip.x * 0.8) * 0.25;
      ${H > 0 ? `float hn = clamp(position.y / ${H.toFixed(4)}, 0.0, 1.0);
      transformed.x += wv * ${(amp * H).toFixed(5)} * hn * hn;
      transformed.z += wv * ${(amp * H * 0.6).toFixed(5)} * hn * hn;` : `float hh = max(position.y, 0.0);
      transformed.x += wv * ${amp.toFixed(4)} * hh * hh;
      transformed.z += wv * ${(amp * 0.6).toFixed(4)} * hh * hh;`}`);
  };
}

export async function loadWorld(scene, onProgress) {
  const base = 'assets/';
  const world = await (await fetch(base + 'world.json')).json();
  const buf = await (await fetch(base + 'terrain.bin')).arrayBuffer();
  const { nx, ny, x0, x1, y0, y1 } = world.grid;
  const N = nx * ny, L = {};
  world.grid.layers.forEach((k, i) => (L[k] = new Float32Array(buf, i * N * 4, N)));
  const dx = (x1 - x0) / (nx - 1), dy = (y1 - y0) / (ny - 1);

  // three (X, Y, Z) = blender (x, z, -y)
  function sample(arr, X, Z) {
    let fx = (X - x0) / dx, fy = (-Z - y0) / dy;
    fx = Math.min(Math.max(fx, 0), nx - 1.001); fy = Math.min(Math.max(fy, 0), ny - 1.001);
    const ix = Math.floor(fx), iy = Math.floor(fy), tx = fx - ix, ty = fy - iy, i = iy * nx + ix;
    const a = arr[i] + (arr[i + 1] - arr[i]) * tx, b = arr[i + nx] + (arr[i + nx + 1] - arr[i + nx]) * tx;
    return a + (b - a) * ty;
  }
  const heightAt = (X, Z) => sample(L.h, X, Z);
  const pathAt = (X, Z) => sample(L.path, X, Z);

  // ---------------------------------------------------------- địa hình
  const pos = new Float32Array(N * 3), col = new Float32Array(N * 3);
  // bảng màu đo từ style frame: cỏ vàng-xanh olive, đường đất vàng ấm
  const g1 = srgb(92, 112, 44), g2 = srgb(132, 140, 64);
  const d1 = srgb(160, 128, 80), d2 = srgb(204, 170, 114), c = new THREE.Color(), dc = new THREE.Color();
  for (let iy = 0; iy < ny; iy++) for (let ix = 0; ix < nx; ix++) {
    const i = iy * nx + ix, x = x0 + ix * dx, y = y0 + iy * dy;
    pos.set([x, L.h[i], -y], i * 3);
    const n1 = 0.5 + 0.25 * Math.sin(x * 0.11 + Math.sin(y * 0.07) * 2) + 0.25 * Math.sin(y * 0.13 + Math.cos(x * 0.05) * 2);
    c.copy(g1).lerp(g2, Math.min(Math.max(n1, 0), 1));
    const n2 = 0.5 + 0.5 * Math.sin(x * 2.1 + y * 1.3) * Math.sin(y * 2.7 - x * 0.9);
    dc.copy(d1).lerp(d2, n2);
    c.lerp(dc, L.path[i]);
    col.set([c.r, c.g, c.b], i * 3);
  }
  const idx = new Uint32Array((nx - 1) * (ny - 1) * 6);
  let k = 0;
  for (let iy = 0; iy < ny - 1; iy++) for (let ix = 0; ix < nx - 1; ix++) {
    const a = iy * nx + ix, b = a + 1, cc = a + nx, d = cc + 1;
    idx.set([a, b, cc, b, d, cc], k); k += 6;
  }
  const tg = new THREE.BufferGeometry();
  tg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  tg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  tg.setIndex(new THREE.BufferAttribute(idx, 1));
  tg.computeVertexNormals();
  const terrain = new THREE.Mesh(tg, new THREE.MeshToonMaterial({ vertexColors: true, gradientMap: GRAD }));
  terrain.receiveShadow = true;
  scene.add(terrain);
  onProgress?.('Địa hình xong, đang tải cây cối…');

  // texture dữ liệu cho cỏ (R = cao, G = đường, B = mặt nạ cỏ, A = hoa)
  const td = new Float32Array(N * 4);
  for (let i = 0; i < N; i++) { td[i * 4] = L.h[i]; td[i * 4 + 1] = L.path[i]; td[i * 4 + 2] = L.grass[i]; td[i * 4 + 3] = L.flower[i]; }
  const terrainTex = new THREE.DataTexture(td, nx, ny, THREE.RGBAFormat, THREE.FloatType);
  terrainTex.minFilter = terrainTex.magFilter = THREE.LinearFilter; terrainTex.needsUpdate = true;

  // ---------------------------------------------------------- cây, bụi, hoa, đá
  const gl = new GLTFLoader();
  const lib = await gl.loadAsync(base + 'lib.glb');
  lib.scene.updateMatrixWorld(true);
  const treeH = (g) => { if (!g.boundingBox) g.computeBoundingBox(); return Math.max(1e-3, g.boundingBox.max.y); };
  const tmp = new THREE.Matrix4(), rel = new THREE.Matrix4(), inv = new THREE.Matrix4();
  // Hiệu năng: InstancedMesh chỉ bị loại khỏi khung nhìn theo cả khối, nên chia instance theo ô lưới
  // (mỗi ô một InstancedMesh) để frustum culling và bóng đổ bỏ được các ô ngoài tầm nhìn,
  // cộng thêm cắt theo khoảng cách (hoa nhỏ ở xa vốn chìm trong sương / không thấy).
  const chunks = [];
  for (let [name, arr] of Object.entries(world.instances)) {
    const node = lib.scene.getObjectByName(name);
    if (!node) { console.warn('thiếu', name); continue; }
    const kind = world.kinds[name] || '';
    const tree = /Tree/.test(kind), flower = /Flower|Clover|Petal/.test(kind);
    if (flower) arr = arr.filter((_, j) => Math.floor(j / 16) % 2 === 0);   // hoa: giữ một nửa cho nhẹ
    const count = arr.length / 16;
    const wind = tree ? 0.015 : /Bush|Fern|Plant/.test(kind) ? 0.012 : flower ? 0.25 : 0;
    // ô to vừa phải: ô nhỏ cắt được nhiều tam giác nhưng tăng số lệnh vẽ (card tích hợp rất nhạy với số lệnh vẽ)
    const cell = flower ? 28 : tree ? 64 : 48;
    const maxD = flower ? 34 : /Bush|Pebble/.test(kind) ? 80 : 230;
    const cells = new Map();
    for (let i = 0; i < count; i++) {
      const key = Math.floor(arr[i * 16 + 12] / cell) + ',' + Math.floor(arr[i * 16 + 14] / cell);
      (cells.get(key) || cells.set(key, []).get(key)).push(i);
    }
    inv.copy(node.matrixWorld).invert();
    node.traverse((m) => {
      if (!m.isMesh) return;
      rel.multiplyMatrices(inv, m.matrixWorld);
      const red = kind === 'TwistedTree', leaf = /Leaves/i.test(m.material.name || '');
      const mat = toonify(m.material, {
        wind, windH: tree ? treeH(m.geometry) : 0, vertexColors: !!m.geometry.attributes.color,
        ramp: red && leaf ? [srgb(150, 36, 22), srgb(244, 118, 58), 3.0] : null,     // cây đỏ trên đồi
        mul: red && !leaf ? new THREE.Color(1.7, 1.45, 1.2) : null,             // vỏ cây nâu ấm, sáng hơn texture gốc
      });
      for (const ids of cells.values()) {
        const im = new THREE.InstancedMesh(m.geometry, mat, ids.length);
        let cx = 0, cz = 0;
        ids.forEach((id, k) => { tmp.fromArray(arr, id * 16).multiply(rel); im.setMatrixAt(k, tmp); cx += arr[id * 16 + 12]; cz += arr[id * 16 + 14]; });
        im.instanceMatrix.needsUpdate = true;
        im.castShadow = tree || /Rock|Bush/.test(kind); im.receiveShadow = !flower;   // hoa nhỏ: bỏ nhận bóng cho rẻ
        im.computeBoundingSphere();
        im.matrixAutoUpdate = false;
        scene.add(im);
        const r = im.boundingSphere.radius;
        chunks.push({ mesh: im, x: cx / ids.length, z: cz / ids.length, d2: (maxD + r) * (maxD + r) });
      }
    });
  }
  // gọi mỗi khung: ẩn ô ở quá xa máy quay (rẻ: vài trăm phép trừ)
  const cullFar = (eye) => {
    for (const c of chunks) { const dx = c.x - eye.x, dz = c.z - eye.z; c.mesh.visible = dx * dx + dz * dz < c.d2; }
  };
  onProgress?.('Cây cối xong, đang tải đồ vật…');

  // ---------------------------------------------------------- đồ vật AI (đèn đá, biển gỗ, ghế)
  const props = await gl.loadAsync(base + 'props.glb');
  props.scene.traverse((m) => {
    if (!m.isMesh) return;
    m.material = toonify(m.material); m.castShadow = true; m.receiveShadow = true;
  });
  scene.add(props.scene);

  // ---------------------------------------------------------- trời, nắng, sương
  const sky = await new HDRLoader().loadAsync(base + 'sky.hdr');
  sky.mapping = THREE.EquirectangularReflectionMapping;
  scene.background = sky; scene.backgroundIntensity = 0.95;
  scene.backgroundBlurriness = 0.0;
  scene.environment = sky; scene.environmentIntensity = 0.35;
  scene.fog = new THREE.Fog(srgb(176, 204, 226), 50, 200);   // sương xanh lơ: đồi xa ngả lam như style frame

  const sunDir = new THREE.Vector3(-0.524, 0.407, -0.749).normalize();   // từ final_field: nắng chiều, ngược sáng
  const sun = new THREE.DirectionalLight(new THREE.Color(1.0, 0.92, 0.78), 2.7);   // nắng trưa muộn, ấm nhẹ
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 22, bottom: -22, near: 1, far: 120 });
  sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.03;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight(new THREE.Color(0.65, 0.78, 1.0), new THREE.Color(0.35, 0.42, 0.2), 1.1));

  // đèn lồng đá phát sáng nhẹ
  return { world, heightAt, pathAt, terrainTex, sun, sunDir, cullFar, chunks, grid: { x0, x1, y0, y1, nx, ny } };
}
