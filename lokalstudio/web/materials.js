import * as T from "three";

const root=new URL(".",import.meta.url);
let palette;
// Resolves English identifiers and the legacy German ones listed under "aliases".
export async function materialCatalog() {
  palette ??= fetch(new URL("materials.json",root)).then(r=>{
    if(!r.ok)throw Error("Material catalog is missing.");return r.json();
  }).then(specs=>{
    const aliases=Object.create(null);
    for(const [name,s] of Object.entries(specs))for(const old of s.aliases??[])aliases[old]=name;
    return {specs,aliases};
  }).catch(e=>{palette=null;throw e;});
  return palette;
}
export async function makeMaterials(names) {
  const {specs,aliases}=await materialCatalog(),loader=new T.TextureLoader();
  const result={};
  await Promise.all([...new Set(names)].map(async requested=>{
    const name=Object.hasOwn(specs,requested)?requested:aliases[requested];
    if(!name)throw Error("Unknown material: "+requested);
    const s=specs[name];
    async function texture(kind,srgb=false){
      const t=await loader.loadAsync(new URL("material-maps/"+name+"-"+kind+".png",root).href);
      if(srgb)t.colorSpace=T.SRGBColorSpace;
      t.wrapS=t.wrapT=T.RepeatWrapping;
      return t;
    }
    const [map,orm,normalMap,emissiveMap]=await Promise.all([texture("color",true),texture("orm"),texture("normal"),
      s.emission?texture("emission",true):null]);
    const m=new T.MeshPhysicalMaterial({map,roughness:1,roughnessMap:orm,metalness:1,metalnessMap:orm,
      normalMap,clearcoat:s.clearcoat||0,transmission:s.transmission||0,ior:s.ior||1.5,
      emissive:s.emission?0xffffff:0,emissiveIntensity:s.emission||0,emissiveMap,
      side:["fabric","leaf"].includes(s.pattern)?T.DoubleSide:T.FrontSide});
    m.name="Lokalstudio · "+name;result[requested]=m;
  }));
  return result;
}
