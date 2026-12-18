import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {createRequire} from "node:module";

export const root=path.dirname(fileURLToPath(import.meta.url));
export const origin="http://studio.invalid";
const SOFTWARE=["--use-angle=swiftshader","--enable-unsafe-swiftshader"];
// Chromium picks the graphics backend of the operating system.
const HARDWARE=["--enable-gpu","--ignore-gpu-blocklist"];
export const renderers=["auto","hardware","software"];

// Software rendering gives the same pixels on every machine. Exports use exportBrowser instead.
export async function studioBrowser(options={}){
  return launch([...SOFTWARE,...(options.noWebGL?["--disable-webgl"]:[])]);
}

async function launch(args){
  const require=createRequire(import.meta.url);
  const {chromium}=require(process.env.STUDIO_PLAYWRIGHT||"playwright-core");
  const executablePath=process.env.STUDIO_CHROMIUM||[
    path.join(process.env.ProgramFiles||"","Google/Chrome/Application/chrome.exe"),
    path.join(process.env["ProgramFiles(x86)"]||"","Microsoft/Edge/Application/msedge.exe"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome","/usr/bin/chromium","/usr/bin/chromium-browser","/usr/bin/microsoft-edge"
  ].find(fs.existsSync);
  return chromium.launch({executablePath,headless:true,args:["--disable-background-networking",...args]});
}

// Runs in the page. Shades half of a square with the precision the viewer needs and checks the pixels.
function testWebGL(){
  const canvas=document.createElement("canvas");canvas.width=canvas.height=64;
  const gl=canvas.getContext("webgl2",{antialias:true});
  if(!gl)return {name:null,passed:false};
  const info=gl.getExtension("WEBGL_debug_renderer_info");
  const name=gl.getParameter(info?info.UNMASKED_RENDERER_WEBGL:gl.RENDERER);
  const program=gl.createProgram();
  for(const [type,source] of [
    [gl.VERTEX_SHADER,"#version 300 es\nin vec2 p;out vec2 q;void main(){q=p;gl_Position=vec4(p,0,1);}"],
    [gl.FRAGMENT_SHADER,"#version 300 es\nprecision highp float;in vec2 q;out vec4 c;void main(){c=vec4(q*.5+.5,pow(.5,2.),1);}"]
  ]){const shader=gl.createShader(type);gl.shaderSource(shader,source);gl.compileShader(shader);gl.attachShader(program,shader);}
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))return {name,passed:false};
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1]),gl.STATIC_DRAW);
  const position=gl.getAttribLocation(program,"p");
  gl.enableVertexAttribArray(position);gl.vertexAttribPointer(position,2,gl.FLOAT,false,0,0);
  gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT);gl.drawArrays(gl.TRIANGLES,0,3);
  const near=(x,y,expected)=>{
    const pixel=new Uint8Array(4);gl.readPixels(x,y,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
    return expected.every((value,i)=>Math.abs(pixel[i]-value)<=3);
  };
  const passed=near(16,16,[66,66,64,255])&&near(40,8,[161,34,64,255])&&near(56,56,[0,0,0,255]);
  return {name,passed:passed&&gl.getError()===gl.NO_ERROR&&!gl.isContextLost()};
}

const isSoftware=name=>/swiftshader|llvmpipe|softpipe|lavapipe|basic render|software/i.test(name);

async function tested(args){
  const browser=await launch(args);
  try{
    const page=await browser.newPage();
    const result=await page.evaluate(testWebGL);
    await page.close();
    return {browser,...result};
  }catch(error){
    await browser.close();
    throw error;
  }
}

/** Launch the browser for an export and name the WebGL renderer it uses. */
export async function exportBrowser(choice=process.env.STUDIO_RENDERER||"auto",hardware=HARDWARE){
  if(!renderers.includes(choice))throw Error(`Unknown renderer ${JSON.stringify(choice)}. Use ${renderers.join(", ")}.`);
  let reason="Requested.";
  if(choice!=="software"){
    let found;
    try{found=await tested(hardware);}
    catch(error){reason="The browser failed the graphics card test: "+String(error.message).split("\n")[0];}
    if(found){
      if(found.passed&&!isSoftware(found.name))
        return {browser:found.browser,renderer:{type:"hardware",name:found.name,reason:choice==="auto"?"Passed the test image.":reason}};
      await found.browser.close();
      reason=!found.name?"The browser offered no WebGL 2 on a graphics card.":
        isSoftware(found.name)?"The browser found no usable graphics card.":"The graphics card failed the test image: "+found.name;
    }
    if(choice==="hardware")throw Error(reason+" Use --renderer software or auto.");
  }
  const {browser,name}=await tested(SOFTWARE);
  return {browser,renderer:{type:"software",name,reason}};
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
