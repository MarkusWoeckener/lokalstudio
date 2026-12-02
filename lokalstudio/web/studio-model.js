import {Box3, LoadingManager, Vector3} from "three";
import {GLTFLoader} from "./vendor/loaders/GLTFLoader.js";

export function modelBounds(object) {
  const bounds = new Box3().setFromObject(object);
  const size = bounds.getSize(new Vector3());
  const largest = Math.max(size.x, size.y, size.z);
  if (!Number.isFinite(largest) || largest <= 0) {
    throw new Error("The GLB contains no renderable geometry.");
  }
  return {bounds, center:bounds.getCenter(new Vector3()), largest};
}

export async function loadStudioModel(src) {
  let resourceError;
  // GLTFLoader can continue without an image. Report that failure to both viewers.
  const manager = new LoadingManager(undefined, undefined, () => {
    resourceError ??= new Error("Could not load a GLB resource. Check that the model and its resources are available locally.");
  });
  manager.setURLModifier(value => {
    const url = new URL(value, document.baseURI);
    if (url.origin === location.origin || url.protocol === "data:" || url.protocol === "blob:") return url.href;
    resourceError = new Error("The model references an external resource. Embed the resource in the GLB.");
    throw resourceError;
  });
  const {scene:object, animations} = await new GLTFLoader(manager).loadAsync(src).catch(error => {
    throw resourceError ?? error;
  });
  if (resourceError) throw resourceError;
  return {object, animations, ...modelBounds(object)};
}
