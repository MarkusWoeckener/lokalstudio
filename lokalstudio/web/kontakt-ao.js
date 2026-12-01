import * as T from "three";

// Bake short-range hemisphere visibility in a receiver's existing, non-overlapping UV chart.
// Ray hits use actual world-space triangles; no light or camera enters the calculation.
export function bakeContactAO(receiver, candidates, {resolution=48, samples=24, radius=.45}={}) {
  if (!Number.isInteger(resolution) || resolution<4 || resolution>512 ||
      !Number.isInteger(samples) || samples<4 || samples>256 || !(Number.isFinite(radius)&&radius>0))
    throw new Error("Kontakt-AO benötigt eine positive Reichweite, 4–256 Strahlen und 4–512 Texel.");
  if (Array.isArray(receiver.material) || !("aoMap" in receiver.material))
    throw new Error("Der Empfänger benötigt ein einzelnes Material mit AO-Eingang.");
  receiver.updateWorldMatrix(true,false);
  const geometry=receiver.geometry, uv=geometry.attributes.uv, pos=geometry.attributes.position;
  if (!uv || !geometry.attributes.normal) throw new Error("UV- und Normalenattribute am AO-Empfänger fehlen.");
  const boxes=[...new Set([receiver,...candidates])].filter(o=>o.isMesh).map(mesh=>{
    mesh.updateWorldMatrix(true,false);
    return {mesh, box:new T.Box3().setFromObject(mesh).expandByScalar(radius)};
  });
  const localDirections=[];
  for (let j=0;j<samples;j++) {
    const r=Math.sqrt((j+.5)/samples), phi=j*Math.PI*(3-Math.sqrt(5));
    localDirections.push([r*Math.cos(phi),r*Math.sin(phi),Math.sqrt(1-r*r)]);
  }
  const pixels=new Uint8Array(resolution*resolution*4).fill(255);
  const taken=new Uint8Array(resolution*resolution);
  const raycaster=new T.Raycaster();raycaster.near=.00001;raycaster.far=radius;
  const normalMatrix=new T.Matrix3().getNormalMatrix(receiver.matrixWorld);
  const normal=new T.Vector3(),point=new T.Vector3(),tangent=new T.Vector3(),bitangent=new T.Vector3();
  const hits=[];
  let min=255,covered=0;
  const uvAt=i=>new T.Vector2().fromBufferAttribute(uv,i);
  const pAt=i=>new T.Vector3().fromBufferAttribute(pos,i).applyMatrix4(receiver.matrixWorld);
  const nAt=i=>new T.Vector3().fromBufferAttribute(geometry.attributes.normal,i).applyMatrix3(normalMatrix).normalize();
  const side=resolution;
  for (let k=0;k<(geometry.index?.count??pos.count);k+=3) {
    const ids=[k,k+1,k+2].map(i=>geometry.index?geometry.index.getX(i):i);
    const [a,b,c]=ids.map(uvAt), positions=ids.map(pAt), normals=ids.map(nAt);
    const determinant=(b.y-c.y)*(a.x-c.x)+(c.x-b.x)*(a.y-c.y);
    if(Math.abs(determinant)<1e-10)continue;
    const lower=(...v)=>Math.max(0,Math.floor(Math.min(...v)*side));
    const upper=(...v)=>Math.min(side-1,Math.ceil(Math.max(...v)*side));
    for(let y=lower(a.y,b.y,c.y);y<=upper(a.y,b.y,c.y);y++)for(let x=lower(a.x,b.x,c.x);x<=upper(a.x,b.x,c.x);x++){
      const idx=y*side+x;if(taken[idx])continue;
      const u=(x+.5)/side-c.x,v=(y+.5)/side-c.y;
      const wa=((b.y-c.y)*u+(c.x-b.x)*v)/determinant, wb=((c.y-a.y)*u+(a.x-c.x)*v)/determinant;
      const weights=[wa,wb,1-wa-wb];if(weights.some(w=>w < -1e-7))continue;
      taken[idx]=1;covered++;
      point.set(0,0,0);normal.set(0,0,0);
      for(let j=0;j<3;j++){point.addScaledVector(positions[j],weights[j]);normal.addScaledVector(normals[j],weights[j]);}
      normal.normalize();
      const nearby=boxes.filter(entry=>entry.box.containsPoint(point)).map(entry=>entry.mesh);
      if(!nearby.length)continue;
      tangent.set(Math.abs(normal.z)>.9?1:0,0,Math.abs(normal.z)>.9?0:1).cross(normal).normalize();
      bitangent.crossVectors(normal,tangent);
      raycaster.ray.origin.copy(point).addScaledVector(normal,radius*.0001);
      let blocked=0;
      for(const [dx,dy,dz] of localDirections){
        raycaster.ray.direction.copy(tangent).multiplyScalar(dx).addScaledVector(bitangent,dy).addScaledVector(normal,dz);
        hits.length=0;
        raycaster.intersectObjects(nearby,false,hits);
        if(hits.length)blocked+=1-hits[0].distance/radius;
      }
      const value=Math.round(255*(1-blocked/samples));min=Math.min(min,value);
      pixels[idx*4]=pixels[idx*4+1]=pixels[idx*4+2]=value;
    }
  }
  if(!covered)throw new Error("UV-Flächen belegen keine Texel im Einheitsquadrat.");
  const map=new T.DataTexture(pixels,side,side);
  map.magFilter=T.LinearFilter;map.minFilter=T.LinearFilter;map.needsUpdate=true;
  // A receiver must own its AO material, even when several parts share their base PBR.
  if(receiver.material.aoMap?.userData.contactReceiver===receiver.uuid) receiver.material.aoMap.dispose();
  else receiver.material=receiver.material.clone();
  map.userData.contactReceiver=receiver.uuid;
  receiver.material.aoMap=map;receiver.material.needsUpdate=true;
  return {resolution,samples,radius,covered,min};
}
