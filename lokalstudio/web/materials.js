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
// Recipe materials load the small WebP set in material-maps/web by default. Pass {fullMaps:true}, or open
// the viewer with ?maps=full, to load the full-size PNGs that Blender uses.
const fullByDefault=new URLSearchParams(globalThis.location?.search??"").get("maps")==="full";
export async function makeMaterials(names,{fullMaps=fullByDefault}={}) {
  const {specs,aliases}=await materialCatalog(),loader=new T.TextureLoader();
  const result={};
  await Promise.all([...new Set(names)].map(async requested=>{
    const name=Object.hasOwn(specs,requested)?requested:aliases[requested];
    if(!name)throw Error("Unknown material: "+requested);
    const s=specs[name];
    async function texture(kind,srgb=false){
      const file=s.recipe&&!fullMaps?"web/"+name+"-"+kind+".webp":name+"-"+kind+".png";
      const t=await loader.loadAsync(new URL("material-maps/"+file,root).href);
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
// Loads a material folder written by `run_tool.py material-recipe build`. One texture repeat covers the
// recipe's tile size when metersPerUv says how many meters one UV unit spans; without it, one per UV unit.
export async function loadRecipeMaterial(folder,{metersPerUv}={}) {
  const base=new URL(String(folder).replace(/\/?$/,"/"),globalThis.document?.baseURI??root);
  const r=await fetch(new URL("material.json",base));
  if(!r.ok)throw Error("material.json is missing in "+base);
  const spec=await r.json(),loader=new T.TextureLoader(),repeat=metersPerUv?metersPerUv/spec.tile_size_m:1;
  async function texture(kind,srgb=false){
    const t=await loader.loadAsync(new URL(spec.maps[kind],base).href);
    if(srgb)t.colorSpace=T.SRGBColorSpace;
    t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(repeat,repeat);
    return t;
  }
  const glow=spec.emission>0&&spec.maps.emission;
  const [map,orm,normalMap,emissiveMap]=await Promise.all([texture("color",true),texture("orm"),texture("normal"),
    glow?texture("emission",true):null]);
  const m=new T.MeshStandardMaterial({map,roughness:1,roughnessMap:orm,metalness:1,metalnessMap:orm,
    aoMap:orm,normalMap,emissive:glow?0xffffff:0,emissiveIntensity:spec.emission||0,emissiveMap,
    side:spec.recipe?.structure==="weave"?T.DoubleSide:T.FrontSide});
  m.name="Lokalstudio · "+spec.name;m.userData.tileSizeM=spec.tile_size_m;
  return m;
}
