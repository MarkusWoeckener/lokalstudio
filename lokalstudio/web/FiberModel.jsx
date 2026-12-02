import React, {useEffect,useState} from "react";
import {Canvas,useThree} from "@react-three/fiber";
import {createRoot} from "react-dom/client";
import * as THREE from "three";
import {loadStudioModel,modelBounds} from "./studio-model.js";
import {buildWaterwheel} from "./world.js";

export function StudioModel({src,angle=15,onReady,onError}){
  const {invalidate}=useThree();
  const [model,setModel]=useState(null);
  useEffect(()=>{
    let current=true;
    const load=src?loadStudioModel(src):Promise.resolve().then(()=>{
      const object=new THREE.Group();
      buildWaterwheel(object);
      return {object,...modelBounds(object)};
    });
    load.then(({object,center,largest})=>{
      if(!current)return;
      const scale=2.8/largest;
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
