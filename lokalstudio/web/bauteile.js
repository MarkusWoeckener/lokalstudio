import * as T from "three";
import {makeMaterials} from "./werkstoffe.js";
import {bakeContactAO} from "./kontakt-ao.js";
import {environmentMap} from "./world.js";

// At the public boundary accept field names used by saved workshop plans.
const layoutFields = {"titel": "title", "teile": "parts", "hintergrund": "background", "sonne": "sun"};
const partFields = {"typ": "type", "breite": "width", "tiefe": "depth", "hoehe": "height", "winkel": "angle", "blaetter": "leaves", "blattform": "leaf_shape", "pfad": "path", "gefaess": "pot_material", "aeste": "branches", "stamm": "trunk_material", "boeden": "shelves", "falten": "folds", "faltentiefe": "fold_depth", "ueberhang": "overhang"};

function equalField(a,b){
  if(a === b) return true;
  if(!a || !b || typeof a !== "object" || typeof b !== "object" || Array.isArray(a) !== Array.isArray(b)) return false;
  return Object.keys(a).length === Object.keys(b).length &&
    Object.keys(a).every(key=>Object.hasOwn(b,key) && equalField(a[key],b[key]));
}
function canonicalFields(input,aliases){
  const result={...input};
  for(const [old,key] of Object.entries(aliases)){
    if(!Object.hasOwn(result,old)) continue;
    if(Object.hasOwn(result,key) && !equalField(result[key],result[old])) throw Error("Conflicting values for "+key+" and "+old);
    result[key]=result[old];
    delete result[old];
  }
  return result;
}
function canonicalLayout(input){
  const plan={...input};
  for(const key of ["parts","teile"]){
    if(Array.isArray(plan[key])) plan[key]=plan[key].map(part=>canonicalFields(part,partFields));
  }
  return canonicalFields(plan,layoutFields);
}

const box=new T.BoxGeometry(1,1,1);
function mesh(parent,geo,mat,x=0,y=0,z=0){
  const m=new T.Mesh(geo,mat);m.position.set(x,y,z);m.castShadow=m.receiveShadow=true;parent.add(m);return m;
}
function block(parent,mat,x,y,z,w,h,d){
  const m=mesh(parent,box,mat,x,y,z);m.scale.set(w,h,d);return m;
}

export function foldedGeometry(width,height,folds=5,depth=.09,segments=Math.max(32,Math.ceil(folds*8))) {
  const g=new T.PlaneGeometry(width,height,segments,22);
  const pos=g.attributes.position;
  for(let i=0;i<pos.count;i++){
    const u=g.attributes.uv.getX(i), v=g.attributes.uv.getY(i), phase=u*2*Math.PI*folds;
    pos.setZ(i,depth*(Math.sin(phase+v*.9)+.33*Math.cos(v*7+u*12)));
    pos.setY(i,pos.getY(i)-.45*depth*(1-v)*Math.cos(phase));
  }
  g.computeVertexNormals();return g;
}

export function leafGeometry(form="oval"){
  const shape=new T.Shape();shape.moveTo(0,0);
  if(form==="herz"){
    shape.bezierCurveTo(.34,-.24,.55,.28,0,1);shape.bezierCurveTo(-.55,.28,-.34,-.24,0,0);
  }else if(form==="oval"||form==="lanzette"){
    const w=form==="oval"?.32:.155;
    shape.quadraticCurveTo(w,.32,0,1);shape.quadraticCurveTo(-w*.9375,.45,0,0);
  }else throw Error("Set leaf shape to oval, lanzette or herz.");
  return new T.ShapeGeometry(shape,5);
}
function pathCurve(points){
  if(!Array.isArray(points)||points.length<2||points.some(p=>!Array.isArray(p)||p.length!==3||!p.every(Number.isFinite)))
    throw Error("Specify at least two local XYZ points for the path.");
  return new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v)));
}
function length(v,defaultValue) {
  v=v??defaultValue;if(!Number.isFinite(v)||v<=0)throw Error("Dimensions must be positive.");return v;
}
function count(v,defaultValue){
  v=v??defaultValue;if(!Number.isInteger(v)||v<1||v>128)throw Error("Choose a count from 1 to 128.");return v;
}
function sewPlant(group,p,materials){
  const h=length(p.height,.84), n=count(p.leaves,11), radius=.19*h;
  const pot=materials[p.pot_material??"keramik"], foliage=materials[p.material??"laub"];
  mesh(group,new T.CylinderGeometry(radius,radius*.69,h*.28,28),pot,0,h*.14,0);
  const path=p.path?pathCurve(p.path):null;
  let prev=path?path.getPoint(0):new T.Vector3(0,h*.28,0);
  const hanging=p.type==="ranke", radial=leafGeometry(p.leaf_shape), up=new T.Vector3(0,1,0);
  function stem(a,b,width){
    const dir=b.clone().sub(a);
    const m=mesh(group,new T.CylinderGeometry(width*.78,width,dir.length(),6),foliage);
    m.quaternion.setFromUnitVectors(up,dir.normalize());m.position.copy(a).lerp(b,.5);
  }
  for(let j=1;j<=n;j++){
    const t=j/n, phase=j*2.399963;
    const next=path?path.getPoint(t):new T.Vector3(h*(hanging?.42*Math.sin(t*Math.PI*.55):.09*Math.sin(4*t)),
      h*(.28+(hanging?.38*Math.sin(4*t)-.65*t:t)),h*.11*Math.sin(6*t));
    stem(prev,next,h*.014);
    const tip=next.clone().add(new T.Vector3(Math.cos(phase),.45,Math.sin(phase)).multiplyScalar(h*.19));
    stem(next,tip,h*.008);
    const l=mesh(group,radial,foliage);l.position.copy(tip);
    l.rotation.set(.36,phase,j%2?.7:-.7);l.scale.set(h*.43,h*.26,h*.41);prev=next;
  }
}

const defaults={boden:"kalkstein",block:"eiche",tisch:"nussbaum",hocker:"eiche",regal:"nussbaum",buch:"leinen",
  krug:"keramik",stoffbahn:"leinen",decke:"wolle",beutel:"leinen",kabel:"lackeisen",baum:"laub",pflanze:"laub",ranke:"laub",kugel:"bronze"};

export function makePart(part,materials){
  return buildPart(canonicalFields(part,partFields),materials);
}
function buildPart(p,materials){
  if(!Object.hasOwn(defaults,p.type))throw Error("Unknown component: "+p.type);
  const group=new T.Group(), mat=materials[p.material??defaults[p.type]];
  if(!mat)throw Error("Missing material on component "+p.type);
  const w=length(p.width,1),h=length(p.height,1),d=length(p.depth,.6);
  switch(p.type){
    case "boden":{
      const floor=mesh(group,new T.PlaneGeometry(w,d),mat);floor.rotation.x=-Math.PI/2;floor.userData.receiver=true;
      break;
    }
    case "kugel":mesh(group,new T.SphereGeometry(w*.5,36,24),mat,0,w*.5,0);break;
    case "block":block(group,mat,0,h/2,0,w,h,d);break;
    case "buch":{
      const paper=new T.MeshStandardMaterial({color:0xd9cba7,roughness:.91}),t=h*.09;
      block(group,paper,0,h/2,0,w*.976,h-2*t,d*.962);
      for(const y of [t/2,h-t/2])block(group,mat,0,y,0,w,t,d);
      block(group,mat,-w*.485,h/2,0,.03*w,h,d);break;
    }
    case "tisch":case "hocker":{
      const thick=Math.min(.085,h*.13),foot=Math.min(w,d)*.11;
      block(group,mat,0,h-thick/2,0,w,thick,d);
      for(const x of [-1,1])for(const z of [-1,1])
        block(group,mat,x*(w/2-foot),h/2-thick/2,z*(d/2-foot),foot,h-thick,foot);
      break;
    }
    case "regal":{
      const t=Math.min(.07,w*.09,h*.09), shelves=Math.max(2,count(p.shelves,4));
      for(const sign of [-1,1])block(group,mat,sign*(w-t)/2,h/2,0,t,h,d);
      for(let j=0;j<shelves;j++)block(group,mat,0,t/2+(h-t)*j/(shelves-1),0,w-2*t,t,d);
      break;
    }
    case "krug":{
      const profile=[[.25,0],[.39,.04],[.5,.38],[.48,.57],[.26,.84],[.25,.97],[.28,1],[.23,1],[.21,.96],[.24,.85]];
      mesh(group,new T.LatheGeometry(profile.map(([x,y])=>new T.Vector2(x*w,y*h)),40),mat);
      break;
    }
    case "stoffbahn":mesh(group,foldedGeometry(w,h,count(p.folds,5),length(p.fold_depth,.07)),mat,0,h/2,0);break;
    case "decke":{
      const drop=length(p.overhang,.18),g=new T.PlaneGeometry(w+2*drop,d+2*drop,60,48),pos=g.attributes.position;
      for(let i=0;i<pos.count;i++){
        const x=pos.getX(i),z=-pos.getY(i),ox=Math.max(0,Math.abs(x)-w/2),oz=Math.max(0,Math.abs(z)-d/2);
        const fall=Math.hypot(ox,oz),wave=Math.sin(20*x+2*z)*Math.cos(21*z-x)*.075*fall/drop;
        pos.setXYZ(i,Math.sign(x)*(Math.min(Math.abs(x),w/2)+.21*ox+wave*ox/drop),.018-fall,
          Math.sign(z)*(Math.min(Math.abs(z),d/2)+.21*oz+wave*oz/drop));
      }
      g.computeVertexNormals();mesh(group,g,mat);break;
    }
    case "beutel":{
      const profile=[[.1,0],[.44,.06],[.49,.32],[.41,.62],[.19,.86],[.26,1],[.15,1]];
      const g=new T.LatheGeometry(profile.map(([x,y])=>new T.Vector2(x*w,y*h)),48),pos=g.attributes.position;
      for(let i=0;i<pos.count;i++){
        const a=Math.atan2(pos.getX(i),pos.getZ(i)),t=pos.getY(i)/h,k=1+.11*Math.cos(11*a+t*2)*t;
        pos.setXYZ(i,pos.getX(i)*k,pos.getY(i),pos.getZ(i)*k);
      }
      g.computeVertexNormals();mesh(group,g,mat);break;
    }
    case "kabel":{
      const curve=pathCurve(p.path);
      mesh(group,new T.TubeGeometry(curve,Math.max(32,curve.points.length*6),length(p.radius,.015),8,false),mat);
      break;
    }
    case "baum":{
      const trunk=materials[p.trunk_material??"nussbaum"], up=new T.Vector3(0,1,0);
      mesh(group,new T.CylinderGeometry(.025*h,.066*h,.70*h,12),trunk,0,.35*h,0);
      const g=leafGeometry(p.leaf_shape);
      for(let j=0;j<count(p.branches,11);j++){
        const angle=j*2.39996,y=.4+.27*((j%4)/3),spread=(.27-.09*(j%3)/2)*h;
        const start=new T.Vector3(0,y*h,0),end=new T.Vector3(Math.cos(angle)*spread,(y+.25)*h,Math.sin(angle)*spread);
        const dir=end.clone().sub(start),limb=mesh(group,new T.CylinderGeometry(h*.012,h*.029,dir.length(),8),trunk);
        limb.position.copy(start).lerp(end,.5);limb.quaternion.setFromUnitVectors(up,dir.normalize());
        for(let k=0;k<14;k++){
          const a=k*2.39996+j,v=(k+.5)/14,rr=Math.sqrt(v*(1-v))*.42*h;
          const l=mesh(group,g,mat,end.x+Math.cos(a)*rr,end.y+(v-.54)*h*.32,end.z+Math.sin(a)*rr);
          l.rotation.set(.6,a,.4);l.scale.setScalar(.22*h);
        }
      }
      break;
    }
    case "ranke":case "pflanze":sewPlant(group,p,materials);break;
  }
  return group;
}

export function buildParts(scene,plan,options){
  return buildLayout(scene,canonicalLayout(plan),options);
}
async function buildLayout(scene,plan,{ao=true,omitted=[]}={}){
  if(!Array.isArray(plan.parts)||!plan.parts.length)throw Error("Add at least one component to parts in the building plan.");
  const names=plan.parts.flatMap(p=>[p.material??defaults[p.type],...(["ranke","pflanze"].includes(p.type)?[p.pot_material??"keramik"]:[]),...(p.type==="baum"?[p.trunk_material??"nussbaum"]:[])]);
  const materials=await makeMaterials(names), groups=Object.create(null),meshes=[],receivers=[];
  for(const p of plan.parts){
    if(typeof p.name!=="string"||!p.name.trim()||Object.hasOwn(groups,p.name))throw Error("Give each component a unique name.");
    const part=buildPart(p,materials);groups[p.name]=part;
    const at=p.position??[0,0,0];if(!Array.isArray(at)||at.length!==3||!at.every(Number.isFinite))throw Error("Specify a position as three finite XYZ coordinates.");
    part.position.fromArray(at);part.rotation.y=T.MathUtils.degToRad(p.angle??0);
    part.visible=!omitted.includes(p.name);scene.add(part);part.name=p.name;
    if(part.visible)part.traverse(m=>{if(m.isMesh){meshes.push(m);if(m.userData.receiver)receivers.push(m);}});
  }
  scene.updateMatrixWorld(true);
  const measurements=ao?receivers.map(m=>bakeContactAO(m,meshes,plan.ao)): [];
  return {groups,ao:measurements,materialien:Object.keys(materials)};
}

export async function partsWorld(scene,plan,query){
  const excluded=(query.get("omit")??"").split(",");
  plan=canonicalLayout(plan);
  const result=await buildLayout(scene,plan,{ao:!excluded.includes("ao")&&!excluded.includes("contact"),omitted:excluded});
  scene.environment=environmentMap();scene.background=new T.Color(plan.background??0x35414a);
  scene.add(new T.HemisphereLight(0xfff4dd,0xb9c3cc,1.35));
  const power=Number(query.get("day")??plan.sun??1);
  if(power>0){const sun=new T.DirectionalLight(0xffedcf,power);sun.position.set(-2,4,3);scene.add(sun);}
  return {...result,info:plan.title||"Custom building plan",animated:false,setTime(){}};
}
