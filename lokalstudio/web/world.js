import * as THREE from 'three';
import { GLTFLoader } from "./vendor/loaders/GLTFLoader.js";

// A small studio panorama provides consistent reflections as the camera moves.
export function environmentMap() {
  const width = 128, height = 64;
  const data = new Uint8Array(width * height * 4);
  const sky = new THREE.Color(0x8ea6c3), ground = new THREE.Color(0x555046);
  const color = new THREE.Color();
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const u = x / width, v = y / height;
      color.copy(ground).lerp(sky, THREE.MathUtils.smoothstep(v, 0.45, 0.64));
      if (u > 0.56 && u < 0.62 && v > 0.5 && v < 0.81) color.setRGB(1, 0.93, 0.8);
      if (u > 0.13 && u < 0.17 && v > 0.52 && v < 0.7) color.setRGB(0.72, 0.82, 1);
      const i = (y * width + x) * 4;
      data.set([255 * color.r, 255 * color.g, 255 * color.b, 255], i);
    }
  }
  const texture = new THREE.DataTexture(data, width, height);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.minFilter = texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export async function setupWorld(scene, model) {
  scene.environment = environmentMap();
  let object;
  let mixer = null;
  let info;
  if (model) {
    const manager = new THREE.LoadingManager();
    manager.setURLModifier(value => {
      const url = new URL(value, document.baseURI);
      if (url.origin === location.origin || url.protocol === "data:" || url.protocol === "blob:") return url.href;
      throw new Error("The model references an external resource. Embed the resource in the GLB.");
    });
    const gltf = await new GLTFLoader(manager).loadAsync(model);
    object = gltf.scene;
    const bounds = new THREE.Box3().setFromObject(object);
    const size = bounds.getSize(new THREE.Vector3());
    const largest = Math.max(size.x, size.y, size.z);
    if (!(largest > 0)) throw new Error("The GLB contains no renderable geometry.");
    const center = bounds.getCenter(new THREE.Vector3());
    const placement = new THREE.Group();
    placement.scale.setScalar(2.7 / largest);
    placement.position.set(-center.x, -bounds.min.y, -center.z).multiplyScalar(placement.scale.x);
    placement.add(object);
    scene.add(placement);
    if (gltf.animations.length) {
      mixer = new THREE.AnimationMixer(object);
      mixer.clipAction(gltf.animations[0]).play();
    }
    info = "Model loaded.";
  } else {
    object = buildWaterwheel(scene);
    info = "The wheel is stationary.";
  }
  const ground = new THREE.PlaneGeometry(8, 6);
  ground.setAttribute("uv1", ground.getAttribute("uv").clone());
  const material = new THREE.MeshStandardMaterial({color:0x849197, roughness:0.94});
  if (!model) {
    const indirect = await new THREE.TextureLoader().loadAsync("./floor-indirect.png");
    indirect.channel = 1;
    material.lightMap = indirect;
    material.lightMapIntensity = 1.1;
  }
  const floor = new THREE.Mesh(ground, material);
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.005;
  scene.add(floor);
  return {info, animated: !model || Boolean(mixer), setTime(seconds) {
    if (mixer) mixer.setTime(seconds);
    else if (!model) object.rotation.z = -seconds * 0.8;
  }};
}

export function buildWaterwheel(scene) {
  const wood = new THREE.MeshStandardMaterial({color: 0xb46838, roughness: 0.75});
  const stone = new THREE.MeshStandardMaterial({color: 0x849197, roughness: 1});
  const metal = new THREE.MeshStandardMaterial({color: 0x344351, metalness: 0.55, roughness: 0.3});
  function mesh(parent, shape, material, x = 0, y = 0, z = 0) {
    const part = new THREE.Mesh(shape, material);
    part.position.set(x, y, z);
    parent.add(part);
    return part;
  }
  const wheel = new THREE.Group();
  wheel.position.y = 1.65;
  scene.add(wheel);
  for (const depth of [-0.38, 0.38]) {
    mesh(wheel, new THREE.TorusGeometry(1.14, 0.07, 8, 56), wood, 0, 0, depth);
  }
  const shaft = mesh(wheel, new THREE.CylinderGeometry(0.16, 0.16, 2.5, 16), metal);
  shaft.rotation.x = Math.PI / 2;
  for (let i = 0; i < 12; i++) {
    const blade = new THREE.Group();
    blade.rotation.z = i * Math.PI / 6;
    wheel.add(blade);
    mesh(blade, new THREE.BoxGeometry(0.11, 1.12, 0.32), wood, 0, 0.56);
    mesh(blade, new THREE.BoxGeometry(0.14, 0.37, 0.95), wood, 0, 1.15);
  }
  for (const depth of [-1.05, 1.05]) {
    mesh(scene, new THREE.BoxGeometry(0.42, 1.52, 0.52), stone, 0, 0.76, depth);
  }

  return wheel;
}
