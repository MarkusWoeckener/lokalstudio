import fs from "node:fs";
import path from "node:path";
import {parseArgs} from "node:util";
import {createHash} from "node:crypto";
import net from "node:net";
import os from "node:os";
import {exportBrowser,origin,root,studioPage,waitForScene} from "./browser.mjs";
const opticalKeys=["focal","fstop","focus","focusEnd","pullSeconds","radius","target"];
const {values, positionals} = parseArgs({allowPositionals:true, options:{
  plan:{type:"string"}, help:{type:"boolean"}, renderer:{type:"string"}, bauplan:{type:"string"},
  ...Object.fromEntries(opticalKeys.map(k=>[k,{type:"string"}])), scene:{type:"string",default:"wheel"}, light:{type:"string",default:"baked"}, omit:{type:"string",default:""}, profile:{type:"boolean"}, layout:{type:"string"}, front:{type:"boolean"}, top:{type:"boolean"}, resume:{type:"boolean"}, modelBudgetMB:{type:"string"}, density:{type:"string"}, edge:{type:"string"}, glow:{type:"string"}, scale:{type:"string"}, steps:{type:"string"}, distance:{type:"string"}, day:{type:"string"}, lamp:{type:"string"}, samples:{type:"string",default:"1"}, shutter:{type:"string",default:"0.5"}, aperture:{type:"string",default:"0"}
}});
const [folder, frameCount = "1", rate = "24", requestedShot = "wide", model] = positionals;
const usage = "Usage: node render.mjs OUTPUT_DIRECTORY [FRAME_COUNT] [FRAMES_PER_SECOND] [wide|detail|tracking|sequence] [MODEL.glb] [--plan FILE] [--scene wheel|workshop|interior|focus] [--samples 1..16 --shutter 0..1 --aperture 0..0.25] [--renderer auto|hardware|software]";
if (values.help) {
  console.log(usage);
  console.log("Legacy aliases: --bauplan for --plan, werkstatt for workshop, fahrt for tracking.");
  process.exit(0);
}
if (values.plan && values.bauplan && values.plan !== values.bauplan) throw Error("Conflicting --plan and --bauplan paths.");
const layoutFile = values.plan ?? values.bauplan;
const shot = requestedShot === "fahrt" ? "tracking" : requestedShot;
if (values.scene === "werkstatt") values.scene = "workshop";
const builtInScenes = ["wheel", "interior", "workshop", "focus"];
if (!model && !layoutFile && !builtInScenes.includes(values.scene)) {
  throw Error(`Unknown scene ${JSON.stringify(values.scene)}. Valid scenes: ${builtInScenes.join(", ")}.`);
}
const scene = model ? "model" : layoutFile ? "plan" : values.scene;
if(layoutFile && (model || !fs.statSync(layoutFile).isFile()))throw Error("Pass the building plan as a separate JSON file without a GLB.");
const count = Number(frameCount);
const fps = Number(rate);
const samples = Number(values.samples), shutter = Number(values.shutter), aperture = values.fstop ? Number(values.focal||46)/(2000*Number(values.fstop)) : Number(values.aperture);
if (opticalKeys.filter(k=>k!=="target").some(k=>values[k] && !(Number(values[k])>0 && Number.isFinite(Number(values[k])))) || (values.target && !/^-?[\d.]+,-?[\d.]+,-?[\d.]+$/.test(values.target)) || !folder || !Number.isSafeInteger(count) || count < 1 || !Number.isFinite(fps) || fps <= 0 ||
    !Number.isInteger(samples) || samples < 1 || samples > 16 || !(shutter >= 0 && shutter <= 1) ||
    !(aperture >= 0 && aperture <= 0.25) || positionals.length > 5 ||
    !["wide","detail","tracking","sequence"].includes(shot) || (model && (path.extname(model).toLowerCase() !== ".glb" || !fs.statSync(model).isFile()))) {
  console.error(usage);
  process.exit(2);
}
const hash = data => createHash("sha256").update(data).digest("hex");
const sourceHash=createHash("sha256");
function hashFile(name){
  sourceHash.update(name);sourceHash.update(fs.readFileSync(path.join(root,name)));
}
for(const file of ["index.html","scene.js","world.js","studio-model.js","interior.js","focus.js","floor-indirect.png","render.mjs","vendor/three.module.min.js","vendor/three.core.min.js","vendor/loaders/GLTFLoader.js","vendor/utils/BufferGeometryUtils.js"])hashFile(file);
if(scene==="interior" || scene==="workshop" || scene==="plan"){
  for(const file of ["bauteile.js","kontakt-ao.js","materials.js"])hashFile(file);
}
if(scene==="workshop" || scene==="plan"){
  if(layoutFile)sourceHash.update(fs.readFileSync(layoutFile));else hashFile("werkstatt.json");
  hashFile("materials.json");for(const file of fs.readdirSync(path.join(root,"material-maps"),{recursive:true}).sort()){const name="material-maps/"+file.replaceAll("\\","/");if(fs.statSync(path.join(root,name)).isFile())hashFile(name);}
}
if(scene==="interior"&&values.light!=="live")for(const file of fs.readdirSync(path.join(root,"lightmaps")).sort())hashFile("lightmaps/"+file);
const params={optics:Object.fromEntries(opticalKeys.filter(k=>values[k]).map(k=>[k,values[k]])),model:model?hash(fs.readFileSync(model)):null,source:sourceHash.digest("hex"),shot,fps,samples,shutter,aperture,
  scene,light:values.light,omit:values.omit,front:!!values.front,top:!!values.top,density:values.density,edge:values.edge,glow:values.glow,scale:values.scale,steps:values.steps,distance:values.distance,day:values.day,lamp:values.lamp};
const signature=hash(JSON.stringify(params));
const manifest=path.join(folder,"render.json");
function atomic(file,data){const tmp=file+"."+process.pid+".tmp";fs.writeFileSync(tmp,data);fs.renameSync(tmp,file);}
fs.mkdirSync(folder,{recursive:true});
// The OS releases this lock if a Windows/Linux worker crashes or is interrupted.
const lockId=hash(fs.realpathSync(folder)).slice(0,24);
const lockAddress=process.platform==="win32"?"\\\\.\\pipe\\lokalstudio-render-"+lockId:
  process.platform==="linux"?"\0lokalstudio-render-"+lockId:path.join(os.tmpdir(),"lokalstudio-render-"+lockId+".sock");
const lock=net.createServer();
await new Promise((resolve,reject)=>lock.once("error",reject).listen(lockAddress,resolve));
let browser;
try {
  let state={signature,params,frames:{}};
  const existingFiles=fs.readdirSync(folder);
  if(existingFiles.length){
    if(!values.resume||!fs.existsSync(manifest))throw Error("Choose an empty output directory for new frames. To continue, use --resume with an existing render.json.");
    state=JSON.parse(fs.readFileSync(manifest));
    let existingCount=0;
    for (const name of [...existingFiles,...Object.keys(state.frames)]) {
      const frame=/^(\d{6,})\.png$/i.exec(name);
      if (frame) existingCount=Math.max(existingCount,Number(frame[1])+1);
    }
    if (existingCount>count) {
      throw Error(`Cannot resume to ${count} frames. The existing sequence reaches frame ${existingCount} (counting from 1). Choose a new output directory to shorten it.`);
    }
    if(state.signature!==signature)throw Error("Sources or settings differ from the render manifest.");
  }
  // One sequence keeps one renderer, because edges and shading differ slightly between them.
  const used=state.renderer;
  const opened=await exportBrowser(values.renderer??used?.type);
  browser=opened.browser;
  const {renderer}=opened;
  if(used&&(used.type!==renderer.type||used.name!==renderer.name))
    throw Error(`This sequence was rendered with ${used.name} (${used.type}), not ${renderer.name} (${renderer.type}). Choose a new output directory.`);
  state.renderer={type:renderer.type,name:renderer.name};
  const {page,bytes,external}=await studioPage(browser,{model,plan:layoutFile});
  const query=new URLSearchParams({scene,light:values.light,omit:values.omit});
  for(const key of ["steps","distance","day","lamp","density","edge","glow","scale",...opticalKeys])if(values[key])query.set(key,values[key]);
  if(model)query.set("model","studio-user-model.glb");
  if(layoutFile)query.set("plan","studio-bauplan.json");
  if(values.top)query.set("top","1");
  if(values.front)query.set("front","1");
  await page.goto(origin+"/index.html?"+query);
  await waitForScene(page, 60_000);
  const stats = await page.evaluate(() => window.studioStats);
  Object.assign(stats,{transferBytes:bytes(),externalOrigins:[...external]});
  if(values.layout){
    const layout=await page.evaluate(()=>window.studioBakeScene());
    fs.writeFileSync(values.layout,JSON.stringify(layout));
  }
  if(values.profile)stats.groups=await page.evaluate(()=>window.studioProfile());
  if(values.modelBudgetMB&&stats.transferBytes>Number(values.modelBudgetMB)*1024**2)throw Error("Transfer budget exceeded (bytes): "+stats.transferBytes);
  const timings = [];
  atomic(manifest,JSON.stringify(state,null,2));
  for (let n = 0; n < count; n++) {
    const name=String(n).padStart(6,"0")+".png";
    const target=path.join(folder,name);
    if(fs.existsSync(target)&&state.frames[name]===hash(fs.readFileSync(target)))continue;
    const before = performance.now();
    const data = await page.evaluate(([seconds,shot,options]) => window.renderStudioFrame(seconds, undefined, shot, options),
      [n / fps, shot, {samples, shutterSeconds:shutter/fps, aperture}]);
    const png = Buffer.from(data.slice(data.indexOf(",") + 1), "base64");
    atomic(target,png);
    state.frames[name]=hash(png);
    atomic(manifest,JSON.stringify(state,null,2));
    timings.push(performance.now() - before);
  }
  timings.sort((a,b) => a-b);
  const percentile = p => Math.round(timings[Math.ceil(p * timings.length) - 1]);
  console.log(count + " frames, "+stats.width+" × "+stats.height+", " + fps + " fps: " + path.resolve(folder));
  console.log(`Renderer: ${renderer.type}, ${renderer.name}. ${renderer.reason}`);
  const report={...stats,renderer,rendered:timings.length,reused:count-timings.length,exportMedianMs:percentile(.5)||null,exportP95Ms:percentile(.95)||null};
  atomic(path.join(folder,"metrics.json"),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
} finally {
  try{if(browser)await browser.close();}finally{await new Promise(resolve=>lock.close(resolve));}
}
