const path=require("node:path");
const esbuild=require("esbuild");
const web=path.resolve(__dirname,"..");
esbuild.buildSync({
  entryPoints:[path.join(web,"FiberModel.jsx")],bundle:true,format:"esm",minify:true,
  legalComments:"eof",external:["three"],nodePaths:[path.join(__dirname,"node_modules")],
  define:{"process.env.NODE_ENV":JSON.stringify("production")},
  outfile:path.join(web,"vendor","fiber-viewer.mjs")
});
