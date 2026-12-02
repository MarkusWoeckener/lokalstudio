import * as T from "three";
import {environmentMap} from "./world.js";
import {foldedGeometry,leafGeometry} from "./bauteile.js";
import {bakeContactAO} from "./kontakt-ao.js";

const material = (color, options={}) => new T.MeshStandardMaterial({color, roughness:0.81, ...options});

// A fixed seed and absolute time keep the furnishings and the dust identical across exports.
function randomSource(seed) {
  return () => ((seed = (Math.imul(seed,1664525)+1013904223)>>>0) / 4294967296);
}

export async function setupInterior(scene, query) {
  const random = randomSource(1948);
  const groups = {};
  function group(name) {
    const object = new T.Group();
    object.name = name;
    groups[name] = object;
    scene.add(object);
    return object;
  }
  const shell=group("room"), furnishings=group("furniture"), textiles=group("cloth");
  const plants=group("plants"), props=group("props"), optics=group("glass"), air=group("volume");
  const wood=material(0x82523a), edge=material(0x543526), brass=material(0xbd9363,{metalness:.6,roughness:.36});
  const plaster=material(0xb6a889), floor=material(0x9b8269), trim=material(0xe2cf9c);
  const leaf=material(0x487448,{side:T.DoubleSide}), tip=material(0x829555,{side:T.DoubleSide});
  const cloth=material(0x376b6a,{side:T.DoubleSide}), ink=material(0x323646), terra=material(0xb76447);
  const box=new T.BoxGeometry(1,1,1), ball=new T.SphereGeometry(1,16,12);
  const receivers=[];
  function part(parent,geometry,mat,position,scale=[1,1,1]) {
    const m=new T.Mesh(geometry,mat);
    m.position.fromArray(position); m.scale.fromArray(scale);
    m.castShadow=true; m.receiveShadow=true;
    parent.add(m); return m;
  }
  const block=(parent,mat,x,y,z,w,h,d) => part(parent,box,mat,[x,y,z],[w,h,d]);
  function receiver(name,mat,pos,w,h,rx,ry) {
    const m=part(shell,new T.PlaneGeometry(w,h),mat.clone(),pos);
    m.rotation.set(rx,ry,0); m.userData.receiver=name; receivers.push(m);
  }
  receiver("floor",floor,[0,0,0],7,6,-Math.PI/2,0);
  receiver("back",plaster,[0,1.8,-3],7,3.6,0,0);
  receiver("ceiling",trim,[0,3.6,0],7,6,Math.PI/2,0);
  receiver("sill",plaster,[-3.5,.52,0],6,1.04,0,Math.PI/2);
  receiver("lintel",plaster,[-3.5,3.35,0],6,.5,0,Math.PI/2);
  receiver("jamb",plaster,[-3.5,2.07,-2.25],1.5,2.06,0,Math.PI/2);
  for (const z of [-1.5,-.1,1.3,2.8]) block(shell,wood,-3.46,2.06,z,.09,2.08,.08);
  for (const y of [1.04,2.05,3.10]) block(shell,wood,-3.46,y,.70,.1,.08,4.52);
  for (let z=-2.92; z<3; z+=.66) block(shell,edge,0,.013,z,7,.014,.012);
  block(shell,wood,0,.09,-2.98,7,.18,.06);
  function table(x,z,w,d,h) {
    block(furnishings,wood,x,h,z,w,.13,d);
    for (const dx of [-1,1]) for (const dz of [-1,1])
      block(furnishings,edge,x+dx*(w/2-.13),h/2,z+dz*(d/2-.12),.10,h,.10);
  }
  table(0,-.45,2.75,1.42,1.03); table(.98,1.05,.78,.75,.52);
  block(furnishings,wood,.98,.92,1.38,.77,.57,.09);
  for (let y=.5;y<2.6;y+=.63) block(furnishings,wood,1.73,y,-2.66,1.65,.08,.51);
  for (const x of [.89,2.57]) block(furnishings,edge,x,1.47,-2.66,.07,2.65,.51);
  const covers=[ink,terra,cloth,wood,trim];
  for (let row=0;row<4;row++) for(let j=0;j<8;j++) {
    const h=.21+random()*.25;
    const book=block(props,covers[(row+j)%5],1.04+j*.18,.54+row*.63+h/2,-2.59,.13,h,.32);
    book.rotation.z=.07*(random()-.5);
  }
  for(let i=0;i<3;i++) {
    const book=block(props,covers[i],-.72,1.14+i*.075,-.44,.66,.065,.46);
    book.rotation.y=.18*i;
  }
  function foldedCurtain(z,width) {
    const geometry=foldedGeometry(width,2.27,4.5,.10,32);
    const m=part(textiles,geometry,cloth,[-3.26,2.01,z]); m.rotation.y=Math.PI/2;
  }
  foldedCurtain(-1.18,.70); foldedCurtain(2.46,.73);
  const rug=block(textiles,cloth,.14,.032,.04,3.75,.025,2.83);
  for(let j=0;j<10;j++) block(textiles,trim,rug.position.x-1.67+j*.37,.047,.04,.018,.006,2.57);
  function branch(parent,from,to,r,mat){
    const v=new T.Vector3(...to).sub(new T.Vector3(...from));
    const m=part(parent,new T.CylinderGeometry(r*.68,r,v.length(),6),mat,
      from.map((n,i)=>(n+to[i])/2));
    m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());
  }
  const leafShape=leafGeometry();
  function sprig(x,y,z,n,scale,trail=false){
    let prev=[x,y,z];
    for(let j=1;j<=n;j++){
      const a=j*2.39996, t=j/n;
      const next=[x+Math.cos(a*.39)*.12*scale,y+scale*t*(trail?-1:1),z+Math.sin(a*.4)*.10*scale];
      branch(plants,prev,next,.015*scale,edge); prev=next;
      const to=[next[0]+Math.cos(a)*.30*scale,next[1]+.12*scale,next[2]+Math.sin(a)*.30*scale];
      branch(plants,next,to,.011*scale,wood);
      const l=part(plants,leafShape,j%3?leaf:tip,to,[.58*scale,.36*scale,.53*scale]);
      l.rotation.set(.4,a,(j%2?1:-1)*.7);
    }
  }
  for (const [x,y,z,h] of [[-1.96,.0,-1.75,1.85],[1.61,2.44,-2.42,.64]]){
    part(plants,new T.CylinderGeometry(h*.18,h*.11,h*.29,20),terra,[x,y+h*.15,z]);
    sprig(x,y+h*.29,z,11,h); sprig(x+.07,y+h*.32,z+.08,7,h*.7);
    if (h<1) sprig(x,y+h*.31,z+.18,12,1.32,true);
  }
  const glass=new T.MeshPhysicalMaterial({color:0xe0f0f0,transmission:1,thickness:.075,ior:1.51,roughness:.055});
  const liquid=new T.MeshPhysicalMaterial({color:0x98582b,transmission:.63,thickness:.22,ior:1.33,roughness:.11});
  part(optics,new T.LatheGeometry([[.01,0],[.17,.01],[.19,.13],[.14,.45],[.11,.55],[.096,.55],[.125,.45],[.17,.14],[.15,.04]].map(([x,y])=>new T.Vector2(x,y)),32),glass,[.48,1.10,-.47]);
  part(optics,new T.CylinderGeometry(.153,.15,.19,32),liquid,[.48,1.235,-.47]);
  // Glass glare and the back of shelved books remain visible in a camera orbit.
  scene.environment=environmentMap(); scene.background=new T.Color(0xb0c2c4);
  const sun=new T.DirectionalLight(0xffddad,2.35);
  sun.position.set(-7,4.2,.7); sun.target.position.set(.5,.12,-1.45);
  sun.castShadow=true; sun.shadow.mapSize.set(1024,1024);
  Object.assign(sun.shadow.camera,{left:-4.5,right:4.5,top:4,bottom:-4,near:.1,far:20});
  sun.shadow.normalBias=.012; scene.add(sun,sun.target);
  const lamp=new T.PointLight(0xffba77,11,7); lamp.position.set(1.0,2.55,-.7); scene.add(lamp);
  const globe=part(props,ball,material(0xffca83,{emissive:0xff9f43,emissiveIntensity:.6}),[1,2.76,-.7],[.17,.16,.17]);
  block(props,brass,globe.position.x,3.23,-.7,.024,.78,.024);
  const sky=new T.HemisphereLight(0xe6f0ff,0xb49b7d,.84);scene.add(sky);
  const time={value:0};
  const density={value:Math.max(0,Math.min(3,Number(query.get("density")??.29)))};
  const edgeWidth={value:Math.max(.01,Math.min(.8,Number(query.get("edge")??.16)))};
  const glow={value:Math.max(0,Math.min(2,Number(query.get("glow")??.09)))};
  const steps=Math.max(4,Math.min(48,Number(query.get("steps"))||16));
  const cutoff=Math.max(1,Math.min(80,Number(query.get("distance"))||18));
  // Integrate density in a bounded world-space box. Sample positions are deterministic.
  const depth=new T.WebGLRenderTarget(1,1,{depthTexture:new T.DepthTexture(1,1)});
  const fog=new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.BackSide,uniforms:{time,density,edgeWidth,glow,cutoff:{value:cutoff},
    sceneDepth:{value:depth.depthTexture},resolution:{value:new T.Vector2()},clipPlanes:{value:new T.Vector2()}},
    vertexShader:"varying vec3 pos;void main(){vec4 p=modelMatrix*vec4(position,1.);pos=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}",
    fragmentShader:`varying vec3 pos;uniform float time,density,cutoff,edgeWidth,glow;
    uniform sampler2D sceneDepth;uniform vec2 resolution,clipPlanes;
    void main(){vec3 ray=normalize(pos-cameraPosition);vec3 b0=vec3(-3.42,.12,-2.8),b1=vec3(2.85,3.29,2.85);
    vec3 inv=1./(ray+vec3(.00001));vec3 a=(b0-cameraPosition)*inv,b=(b1-cameraPosition)*inv;
    vec3 nearv=min(a,b),farv=max(a,b);float lo=max(0.,max(max(nearv.x,nearv.y),nearv.z));
    float deviceZ=texture2D(sceneDepth,gl_FragCoord.xy/resolution).r;
    float eyeZ=clipPlanes.x*clipPlanes.y/(clipPlanes.y-deviceZ*(clipPlanes.y-clipPlanes.x));
    float surface=eyeZ/max(.001,-(viewMatrix*vec4(ray,0.)).z);
    float hi=min(surface,min(cutoff,min(min(farv.x,farv.y),farv.z)));if(hi<=lo)discard;
    float stepSize=(hi-lo)/${steps}.;float opacity=0.;
    for(int i=0;i<${steps};i++){vec3 p=cameraPosition+ray*(lo+(float(i)+.5)*stepSize);
    vec2 intercept=vec2(p.y+.42*(p.x+3.5),p.z+.28*(p.x+3.5));
    float beam=smoothstep(1.12,1.12+edgeWidth,intercept.x)*(1.-smoothstep(2.83,2.83+edgeWidth,intercept.x))
      *smoothstep(-1.4,-1.4+edgeWidth,intercept.y)*(1.-smoothstep(2.52,2.52+edgeWidth,intercept.y));
    float bars=smoothstep(.025,.12,abs(sin((intercept.y+.1)*2.244)))*smoothstep(.03,.15,abs(intercept.x-2.05));
    float gas=.58+.22*sin(p.x*2.+time*.4+sin(p.z*3.))+.18*cos(p.y*4.-time*.31+p.z*2.);
    float emission=glow*exp(-1.8*length(p-vec3(1.,2.55,-.7)));
    opacity+=stepSize*(density*beam*bars+emission)*gas*.16;}gl_FragColor=vec4(1.,.84,.59,1.-exp(-opacity));}`});
  const fogBox=part(air,box,fog,[-.285,1.705,.025],[6.27,3.17,5.65]); fogBox.castShadow=false;
  fogBox.material.depthTest=false; fogBox.renderOrder=3;
  const points=new Float32Array(65*3);
  for(let i=0;i<points.length;i+=3) {points[i]=-3+random()*4;points[i+1]=.55+random()*2.2;points[i+2]=-1.45+random()*2.9;}
  const geometry=new T.BufferGeometry();geometry.setAttribute("position",new T.BufferAttribute(points,3));
  const dust=new T.Points(geometry,new T.PointsMaterial({color:0xffdda5,size:.012,transparent:true,opacity:.67,depthWrite:false}));air.add(dust);
  const strengths={day:Math.max(0,Math.min(3,Number(query.get("day")??1))),lamp:Math.max(0,Math.min(3,Number(query.get("lamp")??1)))};
  const baked=query.get("light")!=="live";
  if(baked) {
    for (const m of receivers) {
      const texture=await bakeTexture(m.userData.receiver,strengths);
      m.material=new T.MeshBasicMaterial({map:texture,color:m.material.color});
    }
  }
  sun.intensity*=strengths.day; sky.intensity*=strengths.day; lamp.intensity*=strengths.lamp;
  density.value*=strengths.day;
  const excluded=new Set((query.get("omit")||"").split(","));
  for(const [name,object] of Object.entries(groups)) object.visible=!excluded.has(name);
  dust.visible=!excluded.has("dust");
  glow.value*=strengths.lamp;
  if(excluded.has("contact")||excluded.has("shadow")) sun.castShadow=false;
  const ao=[];
  if(!excluded.has("ao")&&!excluded.has("contact")&&shell.visible){
    const solids=[];
    for(const g of [furnishings,plants,props])if(g.visible)g.traverse(o=>{if(o.isMesh)solids.push(o);});
    ao.push(bakeContactAO(receivers[0],solids,{resolution:64,samples:24,radius:.6}));
  }
  const glassMeshes=[...optics.children];
  if(excluded.has("refraction")) for(const m of glassMeshes){m.material=m.material.clone();m.material.transmission=0;}
  function snapshot(){
    scene.updateMatrixWorld(true);
    const meshes=[];
    for(const [name,g] of Object.entries(groups)){
      if(["glass","volume"].includes(name)) continue;
      g.traverse(m=>{
        if(!m.isMesh)return;
        const geo=m.geometry, positions=[], uv=[], idx=geo.index;
        for(let i=0;i<geo.attributes.position.count;i++){
          const p=new T.Vector3().fromBufferAttribute(geo.attributes.position,i).applyMatrix4(m.matrixWorld);
          positions.push([p.x,-p.z,p.y]);uv.push([geo.attributes.uv.getX(i),geo.attributes.uv.getY(i)]);
        }
        const faces=[];for(let i=0;i<(idx?.count??positions.length);i+=3) faces.push(idx?[idx.getX(i),idx.getX(i+1),idx.getX(i+2)]:[i,i+1,i+2]);
        meshes.push({name:m.userData.receiver||name,color:m.material.color.toArray(),receiver:!!m.userData.receiver,positions,uv,faces});
      });
    }
    return {meshes,sun:{position:sun.position.toArray(),target:sun.target.position.toArray()},lamp:lamp.position.toArray()};
  }
  const depthMat=new T.MeshDepthMaterial({side:T.DoubleSide});
  return {info:"Reading room lit by window light.", animated:true,groups,snapshot,ao,
    prepare(renderer,camera){
      const bounds=new T.Box3(new T.Vector3(-3.42,.12,-2.8),new T.Vector3(2.85,3.29,2.85));
      fogBox.visible=!excluded.has("beam")&&bounds.distanceToPoint(camera.position)<=cutoff;
      if(!air.visible||!fogBox.visible)return;
      renderer.getDrawingBufferSize(fog.uniforms.resolution.value);
      const {x,y}=fog.uniforms.resolution.value;
      if(depth.width!==x||depth.height!==y)depth.setSize(x,y);
      fog.uniforms.clipPlanes.value.set(camera.near,camera.far);
      const oldGlass=optics.visible,wasAuto=renderer.shadowMap.autoUpdate;
      optics.visible=false;air.visible=false;scene.overrideMaterial=depthMat;
      renderer.shadowMap.autoUpdate=false;renderer.setRenderTarget(depth);
      try{renderer.render(scene,camera);}finally{
        renderer.setRenderTarget(null);scene.overrideMaterial=null;
        renderer.shadowMap.autoUpdate=wasAuto;optics.visible=oldGlass;air.visible=true;
      }
    },
    setTime(seconds){time.value=seconds;dust.position.y=.075*Math.sin(seconds*.51);dust.rotation.y=.019*Math.sin(seconds*.43);}};
}

async function bakeTexture(name,strengths){
  const images=await Promise.all(["day","lamp"].map(source=>new T.ImageLoader().loadAsync("./lightmaps/"+name+"-"+source+".png")));
  const canvas=document.createElement("canvas");canvas.width=images[0].width;canvas.height=images[0].height;
  const ctx=canvas.getContext("2d",{willReadFrequently:true});
  const layers=images.map(img=>{ctx.drawImage(img,0,0);return ctx.getImageData(0,0,canvas.width,canvas.height);});
  const a=layers[0].data,b=layers[1].data;
  for(let i=0;i<a.length;i++) if(i%4!==3) a[i]=Math.min(255,a[i]*strengths.day+b[i]*strengths.lamp);
  ctx.putImageData(layers[0],0,0);
  const texture=new T.CanvasTexture(canvas);texture.colorSpace=T.NoColorSpace;return texture;
}
