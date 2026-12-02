import React, {useEffect,useState} from "react";
import {Canvas,useThree} from "@react-three/fiber";
import {createRoot} from "react-dom/client";
import * as THREE from "three";
import {GLTFLoader} from "./vendor/loaders/GLTFLoader.js";
import {buildWaterwheel} from "./world.js";

export function StudioModel({src,angle=15,onReady,onError}){
  const {invalidate}=useThree();
  const [model,setModel]=useState(null);
  useEffect(()=>{
    let current=true;
    const manager=new THREE.LoadingManager();
    manager.setURLModifier(value=>{
      const u=new URL(value,location.href);
      if(u.origin!==location.origin&&!["blob:","data:"].includes(u.protocol))throw Error("The model references an external resource. Embed the resource in the GLB.");
      return u.href;
    });
    const load=src?new GLTFLoader(manager).loadAsync(src).then(g=>g.scene):
      Promise.resolve().then(()=>{const g=new THREE.Group();buildWaterwheel(g);return g;});
    load.then(object=>{
      if(!current)return;
      const bounds=new THREE.Box3().setFromObject(object);
      const size=bounds.getSize(new THREE.Vector3()),center=bounds.getCenter(new THREE.Vector3());
      const scale=2.8/Math.max(size.x,size.y,size.z);
      if(!Number.isFinite(scale))throw Error("The model contains no renderable geometry.");
      const pivot=new THREE.Group();
      pivot.scale.setScalar(scale);pivot.position.copy(center).multiplyScalar(-scale);pivot.add(object);
      setModel(pivot);invalidate();onReady?.();
    }).catch(error=>{if(current)onError?.(error);});
    return ()=>{current=false;};
  },[src,invalidate,onReady,onError]);
  return model?<group rotation={[0,THREE.MathUtils.degToRad(angle),0]}><primitive object={model}/></group>:null;
}

const root=document.getElementById("fiberDemo");
if(root){
  const q=new URLSearchParams(location.search);
  const status=document.querySelector("#state");
  status.textContent="Loading the model.";
  const ready=()=>{status.textContent="Model ready. Use the arrow keys to adjust the rotation angle.";};
  const error=e=>{
    root.hidden=true;
    status.textContent="3D view unavailable. "+e.message;
  };
  root.addEventListener("webglcontextcreationerror",()=>error(new Error("WebGL could not start.")),true);
  function Viewer(){
    const [angle,setAngle]=useState(15);
    return <><div role="img" aria-label={q.get("model")?"View of the selected 3D model":"Wooden waterwheel with twelve paddles between two stone supports"} style={{height:"min(60vh,32rem)"}}>
      <Canvas frameloop="demand" camera={q.get("top")==="1"?{position:[0,4.3,0],up:[0,0,-1],fov:40}:{position:[0,.35,4.6],fov:40}}>
        <color attach="background" args={["#203340"]}/><hemisphereLight intensity={1.65}/>
        <directionalLight position={[-3,4,4]} intensity={2.2}/>
        <StudioModel src={q.get("model")} angle={angle} onReady={ready} onError={error}/>
      </Canvas></div><label htmlFor="angle">Rotation angle</label>{" "}
      <input id="angle" type="range" min="-80" max="80" value={angle}
        aria-valuetext={angle+(Math.abs(angle)===1?" degree":" degrees")} onChange={e=>setAngle(Number(e.target.value))}/>
      {" "}<output htmlFor="angle">{angle}°</output></>;
  }
  createRoot(root).render(<Viewer/>);
}
