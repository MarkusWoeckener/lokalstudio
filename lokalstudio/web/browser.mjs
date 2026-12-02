import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {createRequire} from "node:module";

export const root=path.dirname(fileURLToPath(import.meta.url));
export const origin="http://studio.invalid";
export async function studioBrowser(options={}){
  const require=createRequire(import.meta.url);
  const {chromium}=require(process.env.STUDIO_PLAYWRIGHT||"playwright-core");
  const executablePath=process.env.STUDIO_CHROMIUM||[
    path.join(process.env.ProgramFiles||"","Google/Chrome/Application/chrome.exe"),
    path.join(process.env["ProgramFiles(x86)"]||"","Microsoft/Edge/Application/msedge.exe")
  ].find(fs.existsSync);
  return chromium.launch({executablePath,headless:true,args:["--use-angle=swiftshader","--enable-unsafe-swiftshader",
    "--disable-background-networking",...(options.noWebGL?["--disable-webgl"]:[])]});
}

export async function waitForScene(page, timeout) {
  await page.waitForFunction(() => window.studioStats || document.querySelector("#state").hasAttribute("data-error"), undefined, {timeout});
  const error = await page.locator("#state").getAttribute("data-error");
  if (error !== null) throw new Error("Could not initialize the 3D scene: " + error);
}

export async function studioPage(browser,{model,poster,plan,viewport={width:960,height:540},hasTouch=false}={}){
  const page=await browser.newPage({viewport,hasTouch,reducedMotion:"reduce"});
  const paths=new Set(),external=new Set();
  const types={".html":"text/html; charset=utf-8",".js":"text/javascript",".mjs":"text/javascript",
    ".png":"image/png",".jpg":"image/jpeg",".json":"application/json",".glb":"model/gltf-binary"};
  await page.route("**/*",async route=>{
    const url=new URL(route.request().url());
    if(url.origin!==origin){external.add(url.origin);return route.abort();}
    let target;
    if(plan&&url.pathname==="/studio-bauplan.json")target=path.resolve(plan);
    else if(model&&url.pathname==="/studio-user-model.glb")target=path.resolve(model);
    else if(poster&&url.pathname==="/studio-user-model.jpg")target=path.resolve(poster);
    else{
      const p=path.resolve(root,"."+decodeURIComponent(url.pathname));
      if(!fs.existsSync(p))return route.fulfill({status:404});
      target=fs.realpathSync(p);
      const relative=path.relative(fs.realpathSync(root),target);
      if(relative.startsWith("..")||path.isAbsolute(relative)||!fs.statSync(target).isFile())return route.abort();
    }
    paths.add(target);
    return route.fulfill({path:target,contentType:types[path.extname(target)]||"application/octet-stream"});
  });
  return {page,external,bytes:()=>[...paths].reduce((sum,p)=>sum+fs.statSync(p).size,0)};
}
