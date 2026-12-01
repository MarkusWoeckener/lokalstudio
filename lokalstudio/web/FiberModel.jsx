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
      if(u.origin!==location.origin&&!["blob:","data:"].includes(u.protocol))throw Error("Externe Modellressource.");
      return u.href;
    });
    const load=src?new GLTFLoader(manager).loadAsync(src).then(g=>g.scene):
      Promise.resolve().then(()=>{const g=new THREE.Group();buildWaterwheel(g);return g;});
    load.then(object=>{
      if(!current)return;
      const bounds=new THREE.Box3().setFromObject(object);
      const size=bounds.getSize(new THREE.Vector3()),center=bounds.getCenter(new THREE.Vector3());
      const scale=2.8/Math.max(size.x,size.y,size.z);
      if(!Number.isFinite(scale))throw Error("Leeres Modell.");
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
  const ready=()=>{document.querySelector("#state").textContent="React Three Fiber bereit.";};
  const error=e=>{document.querySelector("#state").textContent=e.message;};
  function Viewer(){
    const [angle,setAngle]=useState(15);
    return <><div style={{height:"min(60vh,32rem)"}}>
      <Canvas frameloop="demand" camera={q.get("top")==="1"?{position:[0,4.3,0],up:[0,0,-1],fov:40}:{position:[0,.35,4.6],fov:40}}>
        <color attach="background" args={["#203340"]}/><hemisphereLight intensity={1.65}/>
        <directionalLight position={[-3,4,4]} intensity={2.2}/>
        <StudioModel src={q.get("model")} angle={angle} onReady={ready} onError={error}/>
      </Canvas></div><label>Drehwinkel <input type="range" min="-80" max="80" value={angle} onChange={e=>setAngle(Number(e.target.value))}/> {angle}°</label></>;
  }
  createRoot(root).render(<Viewer/>);
}
