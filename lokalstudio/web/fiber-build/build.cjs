const path=require("node:path");
const esbuild=require("esbuild");
const web=path.resolve(__dirname,"..");
esbuild.build({
  entryPoints:[path.join(web,"FiberModel.jsx")],bundle:true,format:"esm",minify:true,
  legalComments:"eof",external:["three"],
  plugins:[{
    name:"shared-model-loader",
    setup(build) {
      build.onResolve({filter:/^\.\/studio-model\.js$/}, () => ({path:"../studio-model.js",external:true}));
    }
  }],
  nodePaths:[path.join(__dirname,"node_modules")],
  define:{"process.env.NODE_ENV":JSON.stringify("production")},
  outfile:path.join(web,"vendor","fiber-viewer.mjs")
}).catch(() => {process.exitCode=1;});
