import path from "node:path";
import {parseArgs} from "node:util";
import fs from "node:fs";
import {origin,studioBrowser,studioPage} from "./browser.mjs";

const {values,positionals}=parseArgs({allowPositionals:true,options:Object.fromEntries(
  Object.entries({transferMiB:"32",geometryMiB:"64",textureMiB:"128",triangles:"1000000",p95Ms:"500",readyMs:"10000",output:""}).map(([k,v])=>[k,{type:"string",default:v}]))});
if(!positionals.length)throw Error("Aufruf: node budget.mjs [--transferMiB 32 --geometryMiB 64 --textureMiB 128 --triangles 1000000 --readyMs 10000 --p95Ms 500 --output report.json] MODELLE.glb …");
const limits=Object.fromEntries(Object.entries(values).filter(([k])=>k!=="output").map(([k,v])=>[k,Number(v)]));
if(Object.values(limits).some(n=>!Number.isFinite(n)||n<=0))throw Error("Grenzwerte müssen positiv sein.");
const browser=await studioBrowser();
const models=[];
try{
  for(const model of positionals){
    const {page,bytes,external}=await studioPage(browser,{model});
    try{
      await page.goto(origin+"/index.html?model=studio-user-model.glb");
      await page.waitForFunction(()=>window.studioStats||document.querySelector("#state").textContent.includes("nicht verfügbar"));
      const stats=await page.evaluate(()=>({...window.studioStats,...window.studioBenchmark()}));
      const observed={transferMiB:bytes()/2**20,geometryMiB:stats.geometryBytes/2**20,textureMiB:stats.textureBytesRGBA/2**20,
        triangles:stats.triangles,p95Ms:stats.p95Ms,readyMs:stats.readyMs};
      const exceeded=Object.keys(limits).filter(k=>observed[k]>limits[k]);
      models.push({file:path.basename(model),modelBytes:fs.statSync(model).size,observed,exceeded,external:[...external]});
    } finally {await page.close();}
  }
}finally{await browser.close();}
const report=JSON.stringify({limits,models},null,2);
if(values.output)fs.writeFileSync(values.output,report);
console.log(report);
if(models.some(m=>m.exceeded.length||m.external.length))process.exitCode=1;
