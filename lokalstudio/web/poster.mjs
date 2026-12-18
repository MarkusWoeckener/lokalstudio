import fs from "node:fs";
import path from "node:path";
import {parseArgs} from "node:util";
import {exportBrowser,origin,studioPage,waitForScene} from "./browser.mjs";

const {values,positionals}=parseArgs({allowPositionals:true,options:{top:{type:"boolean"},front:{type:"boolean"},renderer:{type:"string"}}});
if(positionals.length<1||positionals.length>2||path.extname(positionals[0]).toLowerCase()!==".glb")
  throw Error("Usage: node poster.mjs model.glb [model.jpg] [--top|--front] [--renderer auto|hardware|software]");
const [model,dest=model.slice(0,-4)+".jpg"]=positionals;
if(!/\.jpe?g$/i.test(dest))throw Error("Choose an output filename ending in .jpg or .jpeg.");
const {browser,renderer}=await exportBrowser(values.renderer);
try {
  const {page}=await studioPage(browser,{model});
  const q=new URLSearchParams({model:"studio-user-model.glb"});
  if(values.top){q.set("top","1");q.set("target","0,0,0");q.set("radius","3.4");}
  if(values.front)q.set("front","1");
  await page.goto(origin+"/index.html?"+q);
  await waitForScene(page);
  const data=await page.evaluate(()=>{window.renderStudioFrame(0);return document.querySelector("canvas").toDataURL("image/jpeg",.92);});
  fs.writeFileSync(dest,Buffer.from(data.slice(data.indexOf(",")+1),"base64"),{flag:"wx"});
  console.log(path.resolve(dest));
  console.log(`Renderer: ${renderer.type}, ${renderer.name}. ${renderer.reason}`);
}finally{await browser.close();}
