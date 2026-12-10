// Hậu kỳ: bóng tối chỗ khuất (GTAO) + quầng sáng (bloom). Phím G bật/tắt để so sánh hoặc khi máy yếu.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

export function makePost(renderer, scene, camera) {
  const w = innerWidth, h = innerHeight;
  const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  const ao = new GTAOPass(scene, camera, w, h);
  ao.updateGtaoMaterial({ radius: 0.6, distanceExponent: 1.5, thickness: 1.0, scale: 1.0, samples: 12 });
  ao.blendIntensity = 0.85;
  composer.addPass(ao);
  const bloom = new UnrealBloomPass(new THREE.Vector2(w, h), 0.28, 0.5, 0.88);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  let on = localStorage.getItem('post') !== '0';
  addEventListener('resize', () => composer.setSize(innerWidth, innerHeight));
  addEventListener('keydown', (e) => {
    if (e.code === 'KeyG' && !e.repeat) { on = !on; localStorage.setItem('post', on ? '1' : '0'); }
  });
  return {
    composer, ao, bloom,
    get on() { return on; }, set on(v) { on = v; },
    render() { if (on) composer.render(); else renderer.render(scene, camera); },
  };
}
