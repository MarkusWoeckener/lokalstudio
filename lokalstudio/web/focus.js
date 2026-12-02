import * as T from "three";

// Metric target for checking the optical model. At camera Z=.35 m the two focus planes
// lie .26 m and .43 m from the sensor. Angular pitch is equal at the centre of the image.
export function focusChart(scene){
  const size=256;
  const data=new Uint8Array(size*size*4);
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){
    const i=(y*size+x)*4,v=(Math.floor(x/8)+Math.floor(y/8))%2?232:24;
    data.set([v,v,v,255],i);
  }
  const tex=new T.DataTexture(data,size,size);tex.magFilter=T.NearestFilter;tex.needsUpdate=true;
  for (const [side,distance] of [[-1,.26],[1,.43]]){
    const card=new T.Mesh(new T.PlaneGeometry(.28*distance,.28*distance),new T.MeshBasicMaterial({map:tex}));
    card.position.set(side*.17*distance,1.25,.35-distance);scene.add(card);
  }
  return {info:"Focus test with two test charts.",animated:false,setTime(){}};
}
