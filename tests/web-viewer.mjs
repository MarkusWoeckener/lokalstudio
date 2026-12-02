import assert from "node:assert/strict";
import {test} from "node:test";
import {origin, studioBrowser, studioPage, waitForScene} from "../lokalstudio/web/browser.mjs";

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
