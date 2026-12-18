import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {test} from "node:test";
import {origin, root, studioBrowser, studioPage, waitForScene} from "../lokalstudio/web/browser.mjs";

async function tabTo(control) {
  await control.page().keyboard.press("Tab");
  assert.ok(await control.evaluate(element => {
    const style = getComputedStyle(element);
    return element.matches(":focus-visible") && style.outlineStyle === "solid" &&
      parseFloat(style.outlineWidth) >= 2;
  }), "Expected keyboard focus and a visible outline");
}

test("English viewer controls work from the keyboard", async () => {
  const browser = await studioBrowser();
  try {
    const {page} = await studioPage(browser);
    await page.goto(origin + "/index.html");
    await waitForScene(page, 30000);
    assert.equal(await page.locator("html").getAttribute("lang"), "en");
    const angle = page.getByRole("slider", {name:"Camera angle", exact:true});
    await tabTo(angle);
    await page.keyboard.press("ArrowRight");
    assert.equal(await angle.getAttribute("aria-valuetext"), "23 degrees");
    const zoom = page.getByRole("slider", {name:"Zoom", exact:true});
    await tabTo(zoom);
    await page.keyboard.press("ArrowRight");
    assert.equal(await zoom.getAttribute("aria-valuetext"), "105 percent");
    const shot = page.getByRole("combobox", {name:"Camera shot"});
    await tabTo(shot);
    await page.keyboard.press("ArrowDown");
    assert.equal(await shot.locator("option:checked").textContent(), "Close-up");
    const motion = page.getByRole("button", {name:"Play animation"});
    await tabTo(motion);
    for (const [pressed, message] of [["true", "The wheel is turning."], ["false", "The wheel is stationary."]]) {
      await page.keyboard.press("Space");
      assert.equal(await motion.getAttribute("aria-pressed"), pressed);
      assert.equal(await page.locator("#state").textContent(), message);
    }
    const scroll = page.getByRole("button", {name:"Control the camera by scrolling"});
    await tabTo(scroll);
    await page.keyboard.press("Enter");
    assert.equal(await scroll.getAttribute("aria-pressed"), "true");

    await page.goto(origin + "/fiber.html");
    await page.getByText(/^Model ready\./).waitFor();
    assert.equal(await page.locator("html").getAttribute("lang"), "en");
    const rotation = page.getByRole("slider", {name:"Rotation angle", exact:true});
    await tabTo(rotation);
    await page.keyboard.press("ArrowRight");
    assert.equal(await rotation.getAttribute("aria-valuetext"), "16 degrees");
    await page.goto(origin + "/fiber.html?model=missing.glb");
    await page.getByText(/^3D view unavailable\./).waitFor();
    assert.equal(await page.getByRole("slider").count(), 0);
  } finally {
    await browser.close();
  }
});

test("Both viewers explain when WebGL is unavailable", async () => {
  const browser = await studioBrowser({noWebGL:true});
  try {
    const {page} = await studioPage(browser);
    await page.goto(origin + "/index.html?scene=interior");
    await page.getByRole("img", {name:/Reading room with a curtain/}).waitFor();
    await page.getByText("Showing a still image. The interactive 3D view is unavailable.").waitFor();
    await page.goto(origin + "/index.html?model=missing.glb");
    await page.getByText(/^3D view unavailable\./).waitFor();
    assert.equal(await page.getByRole("img").count(), 0);
    await page.goto(origin + "/fiber.html");
    await page.getByText("3D view unavailable. WebGL could not start.").waitFor();
    assert.equal(await page.getByRole("slider").count(), 0);
    await page.route(/\.(?:js|mjs)$/, route => route.abort());
    for (const entry of ["index.html", "fiber.html"]) {
      await page.goto(origin + "/" + entry);
      await page.getByText("The 3D view requires JavaScript and the local viewer files.").waitFor();
    }
  } finally {
    await browser.close();
  }
});

function modelFixture(image) {
  const json = {asset:{version:"2.0"}, scene:0, scenes:[{name:"fixture"}]};
  const data = Buffer.alloc(image ? 92 : 0);
  if (image) {
    [0,0,0, 1,0,0, 0,2,0, 0,0, 1,0, 0,1, 0,2, 2,3,4, 2,4,4]
      .forEach((value,i) => data.writeFloatLE(value, i*4));
    Object.assign(json, {
      buffers:[{byteLength:data.length}],
      bufferViews:[[0,36],[36,24],[60,8],[68,24]]
        .map(([byteOffset,byteLength]) => ({buffer:0,byteOffset,byteLength})),
      accessors:[{componentType:5126,count:3,type:"VEC3",min:[0,0,0],max:[1,2,0]},
        {componentType:5126,count:3,type:"VEC2"},{componentType:5126,count:2,type:"SCALAR",min:[0],max:[2]},
        {componentType:5126,count:2,type:"VEC3"}].map((accessor,bufferView) => ({...accessor,bufferView})),
      nodes:[{mesh:0,translation:[2,3,4]}],
      meshes:[{primitives:[{attributes:{POSITION:0,TEXCOORD_0:1},material:0}]}],
      materials:[{pbrMetallicRoughness:{baseColorTexture:{index:0}}}],
      textures:[{source:0}], images:[{uri:image}],
      animations:[{samplers:[{input:2,output:3}],channels:[{sampler:0,target:{node:0,path:"translation"}}]}]
    });
    json.scenes[0].nodes = [0];
  }
  const text = JSON.stringify(json);
  const chunk = (type, content) => {
    const header = Buffer.alloc(8);
    header.writeUInt32LE(content.length);
    header.write(type,4);
    return Buffer.concat([header,content]);
  };
  const chunks = [chunk("JSON", Buffer.from(text.padEnd(Math.ceil(text.length/4)*4)))];
  if (data.length) chunks.push(chunk("BIN\0",data));
  const header = Buffer.alloc(12);
  header.write("glTF");
  header.writeUInt32LE(2,4);
  header.writeUInt32LE(header.length + chunks.reduce((sum,c) => sum+c.length, 0),8);
  return Buffer.concat([header,...chunks]);
}

test("Both offline viewers validate model resources and place the same GLB for their controls", async () => {
  const browser = await studioBrowser();
  try {
    const {page,external} = await studioPage(browser);
    const png = await readFile(`${root}/floor-indirect.png`);
    const fixtures = new Map([
      ["valid.glb",modelFixture(`data:image/png;base64,${png.toString("base64")}`)],
      ["empty.glb",modelFixture()],
      ["missing-resource.glb",modelFixture("missing-image.png")],
      ["external-resource.glb",modelFixture("https://example.invalid/albedo.png")]
    ]);
    await page.route(url => url.pathname.endsWith(".glb"), route => route.fulfill({
      contentType:"model/gltf-binary", body:fixtures.get(new URL(route.request().url()).pathname.slice(1))
    }));
    // Read the fixture's source and placed bounds from each entry point's real render.
    await page.route("**/observe-model.js", route => route.fulfill({contentType:"text/javascript",body:`
      import {Box3,Scene,Vector3} from "three";
      Scene.prototype.onBeforeRender = function () {
        const fixture = this.getObjectByName("fixture");
        if (!fixture) return;
        const source = new Box3().setFromObject(fixture.clone());
        const placed = new Box3().setFromObject(fixture);
        window.modelPlacement = {
          source:[source.min.toArray(),source.max.toArray()], minY:placed.min.y,
          center:placed.getCenter(new Vector3()).toArray(), width:placed.max.x-placed.min.x
        };
      };
    `}));
    await page.route(/\/(?:index|fiber)\.html\?model=valid\.glb$/, async route => {
      const {pathname} = new URL(route.request().url());
      const html = await readFile(root+pathname,"utf8");
      await route.fulfill({contentType:"text/html",body:html.replace("<main>",
        '<script type="module" src="./observe-model.js"></script><main>')});
    });

    for (const entry of ["index.html","fiber.html"]) {
      const fiber = entry === "fiber.html";
      const open = model => page.goto(`${origin}/${entry}?model=${model}`);
      await open("valid.glb");
      await page.getByText(fiber ? /^Model ready\./ : "Model loaded.").waitFor();
      await page.waitForFunction(() => window.modelPlacement);
      const placement = await page.evaluate(() => window.modelPlacement);
      assert.deepEqual(placement.source, [[2,3,4],[3,5,4]]);
      assert.ok(Math.abs(placement.center[0]) < 1e-6 && Math.abs(placement.center[2]) < 1e-6);
      if (fiber) {
        assert.ok(Math.abs(placement.center[1]) < 1e-6);
        await page.getByRole("slider", {name:"Rotation angle"}).press("End");
        await page.waitForFunction(() => window.modelPlacement.width < .3);
        const {center} = await page.evaluate(() => window.modelPlacement);
        assert.ok(center.every(value => Math.abs(value) < 1e-6));
      } else {
        assert.ok(Math.abs(placement.minY) < 1e-6);
        assert.equal(await page.getByRole("button", {name:"Play animation"}).isEnabled(), true);
        await page.evaluate(() => window.renderStudioFrame(1));
        assert.ok(Math.abs((await page.evaluate(() => window.modelPlacement.minY)) - .675) < 1e-6);
      }

      for (const [model,message] of [["empty.glb",/no renderable geometry/],
        ["missing-resource.glb",/Could not load a GLB resource/],
        ["external-resource.glb",/references an external resource/]]) {
        await open(model);
        const status = page.getByRole("status").filter({hasText:/^(3D view unavailable|Model ready|Model loaded)\./});
        await status.waitFor({timeout:8000});
        const result = await status.textContent();
        assert.match(result, /^3D view unavailable\./, `${entry}: ${model}`);
        assert.match(result, message);
        assert.equal(await page.getByRole("img").count(), 0);
      }
    }
    assert.deepEqual([...external], []);
  } finally {
    await browser.close();
  }
});

test("The workshop scene loads the small web maps unless full maps are requested", async () => {
  const browser = await studioBrowser();
  try {
    for (const [query, ending, limit] of [["", ".webp", 2], ["&maps=full", ".png", Infinity]]) {
      const {page, bytes} = await studioPage(browser);
      const maps = [];
      page.on("request", request => request.url().includes("/material-maps/") && maps.push(request.url()));
      await page.goto(origin + "/index.html?scene=workshop" + query);
      await waitForScene(page, 60000);
      assert.ok(maps.length > 0);
      assert.ok(maps.every(url => url.endsWith(ending)), maps.join("\n"));
      assert.equal(maps.some(url => url.includes("/material-maps/web/")), ending === ".webp");
      assert.ok(bytes() / 1e6 < limit, `${bytes()} bytes`);
      await page.close();
    }
  } finally {
    await browser.close();
  }
});
