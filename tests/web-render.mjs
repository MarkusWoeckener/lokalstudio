import assert from "node:assert/strict";
import {execFile} from "node:child_process";
import {mkdtemp, readFile, readdir, rm, stat, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import path from "node:path";
import {test} from "node:test";
import {fileURLToPath} from "node:url";
import {promisify} from "node:util";
import {exportBrowser, origin, studioPage, waitForScene} from "../lokalstudio/web/browser.mjs";

const renderPath = fileURLToPath(new URL("../lokalstudio/web/render.mjs", import.meta.url));
const render = (...args) => promisify(execFile)(process.execPath, [renderPath, ...args]);

test("The exporter rejects an unknown scene before creating the output directory", async () => {
  const tmp = await mkdtemp(path.join(tmpdir(), "lokalstudio-scene-"));
  try {
    const folder = path.join(tmp, "output");
    await assert.rejects(render(folder, "1", "24", "wide", "--scene", "interoir"),
      {stderr: /Unknown scene.*interoir.*wheel, interior, workshop, focus/});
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

// Antialiased edges and rounding differ between renderers. Shapes, colors and light must not.
const ACCEPTED = {meanDifference:1, changedPercent:1};  // Out of 255, and pixels that differ by more than 16.

async function pictures(choice, scenes) {
  const {browser, renderer} = await exportBrowser(choice);
  try {
    const images = {};
    for (const scene of scenes) {
      const {page} = await studioPage(browser);
      await page.goto(origin + "/index.html?scene=" + scene);
      await waitForScene(page, 60_000);
      images[scene] = await page.evaluate(() => window.renderStudioFrame(0.2, undefined, "wide"));
      await page.close();
    }
    return {images, renderer};
  } finally {
    await browser.close();
  }
}

async function difference(page, first, second) {
  return page.evaluate(async urls => {
    const [a, b] = await Promise.all(urls.map(async url => {
      const image = new Image();
      image.src = url;
      await image.decode();
      const canvas = new OffscreenCanvas(image.width, image.height), context = canvas.getContext("2d");
      context.drawImage(image, 0, 0);
      return context.getImageData(0, 0, image.width, image.height).data;
    }));
    let sum = 0, changed = 0;
    for (let p = 0; p < a.length; p += 4) {
      const steps = [0, 1, 2].map(c => Math.abs(a[p+c] - b[p+c]));
      sum += steps[0] + steps[1] + steps[2];
      if (Math.max(...steps) > 16) changed++;
    }
    return {meanDifference:sum / (a.length * .75), changedPercent:100 * changed / (a.length / 4)};
  }, [first, second]);
}

test("Graphics card and software exports show the same image", async t => {
  const scenes = ["wheel", "interior", "workshop", "focus"];
  const automatic = await pictures("auto", scenes);
  if (automatic.renderer.type !== "hardware") return t.skip(automatic.renderer.reason);
  const software = await pictures("software", scenes);
  const {browser} = await exportBrowser("software");
  try {
    const page = await browser.newPage();
    for (const scene of scenes) {
      const measured = await difference(page, automatic.images[scene], software.images[scene]);
      t.diagnostic(`${scene}: ${JSON.stringify(measured)}`);
      for (const [key, limit] of Object.entries(ACCEPTED)) assert.ok(measured[key] <= limit, `${scene} ${key}`);
    }
  } finally {
    await browser.close();
  }
});

test("Software exports are reproducible", async () => {
  const first = await pictures("software", ["wheel"]), second = await pictures("software", ["wheel"]);
  assert.equal(first.renderer.type, "software");
  assert.equal(first.images.wheel, second.images.wheel);
});

test("The export falls back to software without a usable graphics card", async () => {
  for (const args of [["--disable-gpu"], ["--disable-webgl"]]) {
    const {browser, renderer} = await exportBrowser("auto", args);
    await browser.close();
    assert.equal(renderer.type, "software");
    assert.match(renderer.reason, /no (usable graphics card|WebGL 2)/);
    await assert.rejects(exportBrowser("hardware", args), /--renderer software or auto/);
  }
  await assert.rejects(exportBrowser("metal"), /Unknown renderer.*auto, hardware, software/);
});

test("A sequence continues with its first renderer", async () => {
  const tmp = await mkdtemp(path.join(tmpdir(), "lokalstudio-renderer-"));
  try {
    const folder = path.join(tmp, "output");
    await render(folder, "1", "24", "wide", "--renderer", "software");
    const {stdout} = await render(folder, "2", "24", "wide", "--resume");
    assert.match(stdout, /Renderer: software/);
    const metrics = JSON.parse(await readFile(path.join(folder, "metrics.json")));
    assert.equal(metrics.renderer.type, "software");
  } finally {
    await rm(tmp, {recursive:true, force:true});
  }
});
