import * as T from "three";

const root=new URL(".",import.meta.url);
let palette;
export async function makeMaterials(names) {
  palette ??= fetch(new URL("werkstoffe.json",root)).then(r=>{
    if(!r.ok)throw Error("Werkstoffkatalog fehlt.");return r.json();
  }).catch(e=>{palette=null;throw e;});
  const specs=await palette,loader=new T.TextureLoader();
  const result={};
  await Promise.all([...new Set(names)].map(async name=>{
    if(!Object.hasOwn(specs,name))throw Error("Unbekannter Werkstoff: "+name);
    const s=specs[name];
    async function texture(kind,srgb=false){
      const t=await loader.loadAsync(new URL("werkstoffkarten/"+name+"-"+kind+".png",root).href);
      if(srgb)t.colorSpace=T.SRGBColorSpace;
      t.wrapS=t.wrapT=T.RepeatWrapping;
      return t;
    }
    const [map,orm,normalMap,emissiveMap]=await Promise.all([texture("farbe",true),texture("orm"),texture("normal"),
      s.emission?texture("licht",true):null]);
    const m=new T.MeshPhysicalMaterial({map,roughness:1,roughnessMap:orm,metalness:1,metalnessMap:orm,
      normalMap,clearcoat:s.klarlack||0,transmission:s.transmission||0,ior:s.ior||1.5,
      emissive:s.emission?0xffffff:0,emissiveIntensity:s.emission||0,emissiveMap,
      side:["gewebe","blatt"].includes(s.muster)?T.DoubleSide:T.FrontSide});
    m.name="Lokalstudio · "+name;result[name]=m;
  }));
  return result;
}
