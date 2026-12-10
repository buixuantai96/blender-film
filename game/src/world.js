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

export function toonify(m, opts = {}) {
  const t = new THREE.MeshToonMaterial({
    color: m.color ? m.color.clone() : new THREE.Color(1, 1, 1), map: m.map || null, gradientMap: GRAD,
    vertexColors: !!opts.vertexColors, alphaTest: m.alphaTest || (m.map && m.transparent ? 0.5 : 0),
    side: m.side, emissive: m.emissive ? m.emissive.clone() : new THREE.Color(0), emissiveMap: m.emissiveMap || null,
  });
  if (opts.wind) addWind(t, opts.wind, opts.windH);
  return t;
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
  const g1 = new THREE.Color(0.08, 0.30, 0.04), g2 = new THREE.Color(0.25, 0.55, 0.06);
  const d1 = new THREE.Color(0.30, 0.19, 0.10), d2 = new THREE.Color(0.46, 0.33, 0.19), c = new THREE.Color(), dc = new THREE.Color();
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
  for (let [name, arr] of Object.entries(world.instances)) {
    const node = lib.scene.getObjectByName(name);
    if (!node) { console.warn('thiếu', name); continue; }
    const kind = world.kinds[name] || '';
    const tree = /Tree/.test(kind);
    if (/Flower|Clover|Petal/.test(kind)) arr = arr.filter((_, j) => Math.floor(j / 16) % 2 === 0);   // hoa: giữ một nửa cho nhẹ
    const count = arr.length / 16;
    const wind = tree ? 0.015 : /Bush|Fern|Plant/.test(kind) ? 0.012 : /Flower|Clover|Petal/.test(kind) ? 0.25 : 0;
    inv.copy(node.matrixWorld).invert();
    node.traverse((m) => {
      if (!m.isMesh) return;
      rel.multiplyMatrices(inv, m.matrixWorld);
      const im = new THREE.InstancedMesh(m.geometry, toonify(m.material, { wind, windH: tree ? treeH(m.geometry) : 0, vertexColors: !!m.geometry.attributes.color }), count);
      for (let i = 0; i < count; i++) { tmp.fromArray(arr, i * 16).multiply(rel); im.setMatrixAt(i, tmp); }
      im.instanceMatrix.needsUpdate = true;
      im.castShadow = tree || /Rock|Bush/.test(kind); im.receiveShadow = true;
      im.computeBoundingSphere();
      scene.add(im);
    });
  }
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
  scene.background = sky; scene.backgroundIntensity = 0.85;
  scene.environment = sky; scene.environmentIntensity = 0.35;
  scene.fog = new THREE.Fog(new THREE.Color(0.70, 0.80, 0.90), 45, 190);

  const sunDir = new THREE.Vector3(-0.524, 0.407, -0.749).normalize();   // từ final_field: nắng chiều, ngược sáng
  const sun = new THREE.DirectionalLight(new THREE.Color(1.0, 0.86, 0.66), 2.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 22, bottom: -22, near: 1, far: 120 });
  sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.03;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight(new THREE.Color(0.65, 0.78, 1.0), new THREE.Color(0.35, 0.42, 0.2), 1.1));

  // đèn lồng đá phát sáng nhẹ
  return { world, heightAt, pathAt, terrainTex, sun, sunDir, grid: { x0, x1, y0, y1, nx, ny } };
}
