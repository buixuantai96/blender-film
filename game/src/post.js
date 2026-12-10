// Hậu kỳ theo mức đồ họa (phím G xoay vòng, nhớ trong localStorage['post']):
//   0 = thấp: vẽ thẳng, không hậu kỳ
//   1 = vừa (mặc định): quầng sáng bloom + FXAA
//   2 = cao: thêm bóng khuất GTAO. GTAO phải vẽ lại toàn cảnh một lần nữa (pháp tuyến + độ sâu)
//       nên gần như nhân đôi số tam giác mỗi khung; chỉ bật khi máy khoẻ.
// Nếu đang ở mức cao mà FPS trung bình < 40 trong 3 giây thì tự hạ xuống mức vừa.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { FXAAShader } from 'three/addons/shaders/FXAAShader.js';

const NAMES = ['thấp', 'vừa', 'cao'];

export function makePost(renderer, scene, camera) {
  const w = innerWidth, h = innerHeight;
  const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  const ao = new GTAOPass(scene, camera, w, h);
  ao.updateGtaoMaterial({ radius: 0.6, distanceExponent: 1.5, thickness: 1.0, scale: 1.0, samples: 8 });
  ao.blendIntensity = 0.85;
  composer.addPass(ao);
  const bloom = new UnrealBloomPass(new THREE.Vector2(w / 2, h / 2), 0.28, 0.5, 0.88);   // bloom nửa độ phân giải
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  // khử răng cưa: mức vừa dùng FXAA (rẻ), mức cao dùng MSAA 4x (đẹp hơn, trên card tích hợp tốn ~9 ms)
  const fxaa = new ShaderPass(FXAAShader);
  composer.addPass(fxaa);
  const setFxaaRes = () => fxaa.material.uniforms.resolution.value.set(1 / (innerWidth * renderer.getPixelRatio()), 1 / (innerHeight * renderer.getPixelRatio()));
  setFxaaRes();

  const saved = localStorage.getItem('post');
  let level = saved === null ? 1 : Math.min(Math.max(parseInt(saved, 10) || 0, 0), 2);
  const apply = () => {
    ao.enabled = level === 2; fxaa.enabled = level === 1;
    const s = level === 2 ? 4 : 0;
    if (composer.renderTarget1.samples !== s) {
      for (const t of [composer.renderTarget1, composer.renderTarget2]) { t.samples = s; t.dispose(); }
    }
  };
  apply();
  const set = (v) => { level = v; localStorage.setItem('post', String(v)); apply(); };

  addEventListener('resize', () => { composer.setSize(innerWidth, innerHeight); bloom.setSize(innerWidth / 2, innerHeight / 2); setFxaaRes(); });
  addEventListener('keydown', (e) => { if (e.code === 'KeyG' && !e.repeat) set((level + 1) % 3); });

  let slow = 0;
  return {
    composer, ao, bloom,
    get level() { return level; }, set level(v) { set(v); },
    get name() { return NAMES[level]; },
    get on() { return level > 0; }, set on(v) { set(v ? 1 : 0); },
    // fps: trung bình nửa giây, do vòng lặp chính đo
    watch(fps, dt) {
      if (level === 2 && fps < 40) { slow += dt; if (slow > 3) { set(1); slow = 0; console.info('FPS thấp: tự hạ đồ họa xuống mức vừa'); } }
      else slow = 0;
    },
    render() { if (level > 0) composer.render(); else renderer.render(scene, camera); },
  };
}
