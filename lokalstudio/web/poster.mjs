import fs from "node:fs";
import path from "node:path";
import {parseArgs} from "node:util";
import {origin,studioBrowser,studioPage} from "./browser.mjs";

const {values,positionals}=parseArgs({allowPositionals:true,options:{top:{type:"boolean"},front:{type:"boolean"}}});
if(positionals.length<1||positionals.length>2||path.extname(positionals[0]).toLowerCase()!==".glb")
  throw Error("Usage: node poster.mjs model.glb [model.jpg] [--top|--front]");
const [model,dest=model.slice(0,-4)+".jpg"]=positionals;
if(!/\.jpe?g$/i.test(dest))throw Error("Choose an output filename ending in .jpg or .jpeg.");
const browser=await studioBrowser();
try {
  const {page}=await studioPage(browser,{model});
  const q=new URLSearchParams({model:"studio-user-model.glb"});
  if(values.top){q.set("top","1");q.set("target","0,0,0");q.set("radius","3.4");}
  if(values.front)q.set("front","1");
  await page.goto(origin+"/index.html?"+q);
  await page.waitForFunction(()=>window.studioStats||document.querySelector("#state").textContent.includes("nicht verfügbar"));
  const data=await page.evaluate(()=>{window.renderStudioFrame(0);return document.querySelector("canvas").toDataURL("image/jpeg",.92);});
  fs.writeFileSync(dest,Buffer.from(data.slice(data.indexOf(",")+1),"base64"),{flag:"wx"});
  console.log(path.resolve(dest));
}finally{await browser.close();}
