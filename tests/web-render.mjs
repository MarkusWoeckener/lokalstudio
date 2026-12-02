import assert from "node:assert/strict";
import {execFile} from "node:child_process";
import {mkdtemp, readFile, readdir, rm, stat, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import path from "node:path";
import {test} from "node:test";
import {fileURLToPath} from "node:url";
import {promisify} from "node:util";

const renderPath = fileURLToPath(new URL("../lokalstudio/web/render.mjs", import.meta.url));
const render = (...args) => promisify(execFile)(process.execPath, [renderPath, ...args]);

test("The exporter rejects an unknown scene before creating the output directory", async () => {
  const tmp = await mkdtemp(path.join(tmpdir(), "lokalstudio-scene-"));
  try {
    const folder = path.join(tmp, "output");
    await assert.rejects(render(folder, "1", "24", "wide", "--scene", "interoir"),
      {stderr: /Unknown scene.*interoir.*wheel, interior, werkstatt, focus/});
    assert.deepEqual(await readdir(tmp), []);
  } finally {
    await rm(tmp, {recursive:true, force:true});
  }
});

test("The interior export repairs a damaged frame, extends 48 to 72, and rejects shortening", async () => {
  const folder = await mkdtemp(path.join(tmpdir(), "lokalstudio-resume-"));
  const run = (count, ...options) => render(folder, String(count), "24", "fahrt",
    "--scene", "interior", "--scale", ".25", ...options);
  const manifestPath = path.join(folder, "render.json");
  const metricsPath = path.join(folder, "metrics.json");
  const damagedPath = path.join(folder, "000023.png");
  const pngNames = count => Array.from({length:count}, (_, index) => String(index).padStart(6, "0")+".png");
  try {
    await run(48);
    const manifest = JSON.parse(await readFile(manifestPath));
    assert.equal(manifest.params.scene, "interior");
    assert.deepEqual(Object.keys(manifest.frames), pngNames(48));
    const original = await readFile(damagedPath);
    await writeFile(damagedPath, "damaged");
    const {stdout} = await run(72, "--resume");
    assert.match(stdout, /^72 frames,/);
    const pngs = (await readdir(folder)).filter(name => name.endsWith(".png"));
    assert.deepEqual(pngs, pngNames(72));
    assert.deepEqual(await readFile(damagedPath), original);
    const metrics = JSON.parse(await readFile(metricsPath));
    assert.equal(metrics.rendered, 25);
    assert.equal(metrics.reused, 47);
    const snapshot = () => Promise.all([...pngs.map(name => path.join(folder, name)), manifestPath, metricsPath]
      .map(async file => ({content:await readFile(file), modified:(await stat(file)).mtimeMs})));
    const before = await snapshot();
    await assert.rejects(run(48, "--resume"), {stderr: /Cannot resume to 48 frames.*72/});
    assert.deepEqual(await snapshot(), before);
  } finally {
    await rm(folder, {recursive:true, force:true});
  }
});
