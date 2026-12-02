import * as THREE from "three";
import {setupWorld} from "./world.js";

const canvas = document.querySelector("canvas");
const state = document.querySelector("#state");
const slider = document.querySelector("#camera");
const toggle = document.querySelector("#motion");
const shot = document.querySelector("#shot");
const zoom = document.querySelector("#zoom");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");

async function start() {
  const renderer = new THREE.WebGLRenderer({canvas, antialias:true});
  const scale=THREE.MathUtils.clamp(Number(new URLSearchParams(location.search).get("scale")||1),.25,2);
  renderer.setSize(Math.round(canvas.width*scale), Math.round(canvas.height*scale), false);
  renderer.setClearColor(0x163247);
  const scene = new THREE.Scene();
  const query = new URLSearchParams(location.search);
  const model = query.get("model");
  const interior = !model && query.get("scene")==="interior";
  const kit = !model && (query.get("scene")==="werkstatt" || query.has("bauplan"));
  let plan;
  if(kit){
    const src=new URL(query.get("bauplan")||"werkstatt.json",document.baseURI);
    if(src.origin!==location.origin)throw Error("Load the building plan from the local origin.");
    const response=await fetch(src);if(!response.ok)throw Error("Building plan not found.");plan=await response.json();
    document.querySelector("h1").textContent=plan.titel||"Eigener Bauplan";
    canvas.setAttribute("aria-label",plan.titel||"Eigene Bauteilszene");
  }
  const world = kit ? await (await import("./bauteile.js")).partsWorld(scene,plan,query) :
    interior ? await (await import("./interior.js")).setupInterior(scene,query) :
    !model&&query.get("scene")==="focus"?(await import("./focus.js")).focusChart(scene):await setupWorld(scene, model);
  renderer.shadowMap.enabled=interior;
  renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  if(interior){
    document.querySelector("h1").textContent="Lesezimmer";
    canvas.setAttribute("aria-label","Lesezimmer mit Vorhang, Schreibtisch, Büchern, Pflanzen und Glaskrug");
    if(!query.get("omit")?.split(",").includes("grade")) renderer.toneMapping=THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.18;
    window.studioBakeScene=world.snapshot;
  }
  const camera = new THREE.PerspectiveCamera(36, canvas.width / canvas.height, 0.01, 60);
  if(query.has("focal"))camera.setFocalLength(Number(query.get("focal")));
  const fill = new THREE.HemisphereLight(0xfff5da, 0x738595, 0.95);
  const key = new THREE.DirectionalLight(0xffedc0, 2.2);
  key.position.set(-3,5,4);
  if(!interior&&!kit) scene.add(fill,key);
  let elapsed = 0, started = null, lost = false;
  function time() { return elapsed + (started === null ? 0 : (performance.now() - started) / 1000); }
  function render(seconds, degrees = Number(slider.value), framing = shot.value, lensX = 0, lensY = 0) {
    if(framing==="sequence"){
      const local=seconds%6;
      framing=local<2?"wide":local<4?"detail":"fahrt";
      degrees=framing==="wide"?14:framing==="detail"?9:-15+(local-4)*12;
    }
    const detail = framing === "detail";
    const drift = framing === "fahrt" ? 26 * Math.sin(seconds * 0.4) : 0;
    const angle = THREE.MathUtils.degToRad(degrees + drift);
    const radius = (Number(query.get("radius")) || (detail ? 2.55 : 6.4)) / Number(zoom.value);
    const target = query.has("target")?new THREE.Vector3(...query.get("target").split(",").map(Number)):
      detail&&interior?new THREE.Vector3(.20,1.34,-.36):
      detail && !model ? new THREE.Vector3(0.35, 1.85, 0.3) : new THREE.Vector3(0, 1.25, 0);
    const rise=query.get("front")==="1"?0:radius*.3;
    camera.position.copy(target).add(new THREE.Vector3(radius*Math.sin(angle), rise, radius*Math.cos(angle)));
    if(query.get("top")==="1"){
      camera.up.set(0,0,-1);
      camera.position.copy(target).add(new THREE.Vector3(0,radius,0));
    }
    camera.lookAt(target);
    camera.updateProjectionMatrix();
    if (lensX || lensY) {
      camera.translateX(lensX);
      camera.translateY(lensY);
      const start=Number(query.get("focus"))||camera.position.distanceTo(target);
      const end=Number(query.get("focusEnd"))||start;
      const focus=THREE.MathUtils.lerp(start,end,Math.min(1,Math.max(0,seconds/(Number(query.get("pullSeconds"))||1))));
      camera.projectionMatrix.elements[8]-=lensX*camera.projectionMatrix.elements[0]/focus;
      camera.projectionMatrix.elements[9]-=lensY*camera.projectionMatrix.elements[5]/focus;
      camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    }
    world.setTime(seconds);
    world.prepare?.(renderer,camera);
    renderer.render(scene, camera);
  }
  function draw() { if (!lost) render(time()); }
  function updateControls() {
    for (const control of [slider, shot, zoom]) control.disabled = lost;
    toggle.disabled = lost || (!world.animated && shot.value !== "fahrt");
    toggle.setAttribute("aria-pressed", String(started !== null));
    toggle.textContent = started === null ? "Bewegung starten" : "Bewegung anhalten";
    state.textContent = lost ? "3D-Grafik unterbrochen. Wiederherstellung wird abgewartet."
      : started === null ? world.info : model || interior || kit ? "Animation läuft." : "Das Rad dreht sich.";
  }
  function stop() {
    elapsed = time();
    started = null;
    renderer.setAnimationLoop(null);
    updateControls();
  }
  function change(control, value) {
    control.value = String(THREE.MathUtils.clamp(value, Number(control.min), Number(control.max)));
    const degrees = control === slider;
    const measured = degrees ? Math.round(Number(control.value)) : Number(control.value).toFixed(2);
    control.setAttribute("aria-valuetext", measured + (degrees ? " Grad" : " fach"));
    document.querySelector('output[for="' + control.id + '"]').textContent = measured + (degrees ? "°" : "×");
    draw();
  }
  for (const control of [slider, zoom]) control.addEventListener("input", () => change(control, Number(control.value)));
  const scroll=document.querySelector("#scroll");
  function scrollMode(on){
    document.body.classList.toggle("scroll-mode",on);
    scroll.setAttribute("aria-pressed",String(on));
  }
  scroll.disabled=false;
  scroll.addEventListener("click",()=>scrollMode(scroll.getAttribute("aria-pressed")!=="true"));
  let scrollPending=false;
  window.addEventListener("scroll",()=>{
    if(scrollPending||!document.body.classList.contains("scroll-mode"))return;
    scrollPending=true;
    requestAnimationFrame(()=>{
      scrollPending=false;
      const end=document.documentElement.scrollHeight-innerHeight;
      if(end>0 && document.body.classList.contains("scroll-mode"))change(slider,-65+130*Math.min(1,Math.max(0,scrollY/end)));
    });
  },{passive:true});
  if(query.get("scroll")==="1"&&!reduced.matches)scrollMode(true);
  reduced.addEventListener("change",event=>{if(event.matches)scrollMode(false);});
  if(query.get("front")==="1")change(slider,0);
  shot.addEventListener("change", () => { stop(); draw(); });
  toggle.addEventListener("click", () => {
    if (started === null) {
      started = performance.now();
      renderer.setAnimationLoop(draw);
      updateControls();
    } else stop();
    draw();
  });
  reduced.addEventListener("change", event => { if (event.matches) { stop(); draw(); } });
  let drag = null;
  canvas.addEventListener("pointerdown", event => {
    if (event.button !== 0 || lost || !event.isPrimary) return;
    drag = {id:event.pointerId, x:event.clientX, angle:Number(slider.value)};
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", event => {
    if (drag?.id === event.pointerId) change(slider, drag.angle + (event.clientX - drag.x) * 0.33);
  });
  canvas.addEventListener("lostpointercapture", () => { drag = null; });
  canvas.addEventListener("wheel", event => {
    if (!event.shiftKey || lost) return;
    event.preventDefault();
    const delta = event.deltaY || event.deltaX;
    change(zoom, Number(zoom.value) - Math.sign(delta) * 0.1);
  }, {passive:false});
  canvas.addEventListener("webglcontextlost", event => {
    event.preventDefault();
    lost = true;
    stop();
  });
  canvas.addEventListener("webglcontextrestored", () => {
    lost = false;
    updateControls();
    draw();
  });
  if (model) {
    document.querySelector("h1").textContent = "3D-Modell";
    canvas.setAttribute("aria-label","Interaktive Ansicht des geladenen 3D-Modells");
  }
  const copy = document.createElement("canvas");
  copy.width = canvas.width;
  copy.height = canvas.height;
  const pixels = copy.getContext("2d", {willReadFrequently:true});
  const toLinear = Array.from({length:256}, (_,byte) => THREE.ColorManagement.toWorkingColorSpace(
    new THREE.Color(byte/255,0,0), THREE.SRGBColorSpace).r);
  window.renderStudioFrame = (seconds, degrees, framing, options = {}) => {
    if (lost) throw new Error("WebGL context lost.");
    const {samples=1, shutterSeconds=0, aperture=0} = options;
    if (samples === 1) {
      render(seconds, degrees, framing);
      return canvas.toDataURL("image/png");
    }
    const sum = new Float32Array(copy.width * copy.height * 3);
    const image = pixels.createImageData(copy.width, copy.height);
    for (let k=0; k<samples; k++) {
      const fraction = (k + 0.5) / samples;
      const radius = aperture * Math.sqrt(fraction), theta = 2.39996323 * k;
      render(seconds + shutterSeconds*fraction, degrees, framing, radius*Math.cos(theta), radius*Math.sin(theta));
      pixels.drawImage(canvas, 0, 0);
      const data = pixels.getImageData(0, 0, copy.width, copy.height).data;
      for (let p=0, i=0; p<data.length; p+=4, i+=3) {
        sum[i] += toLinear[data[p]];
        sum[i+1] += toLinear[data[p+1]];
        sum[i+2] += toLinear[data[p+2]];
      }
    }
    for (let p=0, i=0; p<image.data.length; p+=4, i+=3) {
      for (let c=0; c<3; c++) {
        const x = sum[i+c] / samples;
        image.data[p+c] = 255 * (x <= 0.0031308 ? 12.92*x : 1.055*x**(1/2.4)-0.055);
      }
      image.data[p+3] = 255;
    }
    pixels.putImageData(image,0,0);
    return copy.toDataURL("image/png");
  };
  updateControls();
  draw();
  const geometries=new Set(),textures=new Set();
  scene.traverse(m=>{if(!m.isMesh)return; geometries.add(m.geometry);
    for(const mat of [].concat(m.material))for(const value of Object.values(mat))if(value?.isTexture)textures.add(value);});
  const arrays=new Set();
  for(const g of geometries){
    for(const attribute of [...Object.values(g.attributes),g.index].filter(Boolean))arrays.add(attribute.array??attribute.data.array);
  }
  const geometryBytes=[...arrays].reduce((n,a)=>n+a.byteLength,0);
  const textureBytes=[...textures].reduce((n,t)=>n+(t.image?.width||0)*(t.image?.height||0)*4*(t.generateMipmaps?4/3:1),0);
  window.studioStats = {readyMs:performance.now(),width:canvas.width,height:canvas.height,triangles:renderer.info.render.triangles,geometryBytes,textureBytesRGBA:Math.ceil(textureBytes),
                       drawCalls:renderer.info.render.calls, reducedMotion:reduced.matches,ao:world.ao,materialien:world.materialien};
  window.studioBenchmark=(n=12)=>{
    const times=[],gl=renderer.getContext();
    const pixel=new Uint8Array(4);
    for(let i=0;i<=n;i++){
      const t=performance.now();render(i/24,i*.65);
      gl.readPixels(canvas.width>>1,canvas.height>>1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
      if(i)times.push(performance.now()-t);
    }
    times.sort((a,b)=>a-b);draw();
    return {medianMs:times[Math.ceil(n*.5)-1],p95Ms:times[Math.ceil(n*.95)-1]};
  };
  if(world.groups)window.studioProfile=async(samples=4)=>{
    const result={};
    const gl=renderer.getContext(),pixel=new Uint8Array(4);
    for(const hidden of ["none",...Object.keys(world.groups)]) {
      const group=world.groups[hidden],old=group?.visible;if(group)group.visible=false;
      const times=[];
      for(let i=0;i<=samples;i++){const t=performance.now();draw();gl.readPixels(canvas.width>>1,canvas.height>>1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);if(i)times.push(performance.now()-t);}
      times.sort((a,b)=>a-b);
      result[hidden]={medianMs:times[Math.ceil(times.length/2)-1],triangles:renderer.info.render.triangles,calls:renderer.info.render.calls};
      if(group)group.visible=old;
    }draw();return result;
  };
}
start().catch(error => {
  const q=new URLSearchParams(location.search),model=q.get("model"),poster=q.get("poster");
  const img=document.querySelector("#poster");
  const modelPoster=model?new URL(model,document.baseURI):null;
  if(modelPoster)modelPoster.pathname=modelPoster.pathname.replace(/\.glb$/i,".jpg");
  const candidate=poster||(modelPoster?modelPoster.href:q.has("bauplan")?null:q.get("scene")==="werkstatt"?"werkstatt-poster.jpg":q.get("scene")==="interior"?"interior-poster.jpg":"waterwheel-poster.jpg");
  if(candidate){
    const source=new URL(candidate,document.baseURI);
    if(source.origin===location.origin){
      img.onload=()=>{img.hidden=false;canvas.hidden=true;
        state.textContent="Statische Ansicht. Interaktive 3D-Grafik ist nicht verfügbar.";};
      img.alt=model?"Statische Ansicht des Modells":q.has("bauplan")?"Statische Ansicht des Bauplans":q.get("scene")==="werkstatt"?"Werkstatt mit Werkbank, Ranke und Wandstoff":q.get("scene")==="interior"?"Lesezimmer mit Schreibtisch und Fenster":"Hölzernes Wasserrad";
      img.src=source.href;
    }
  }
  state.dataset.error = error.message;
  state.textContent = "3D-Ansicht nicht verfügbar. " + error.message;
  console.error(error);
});
