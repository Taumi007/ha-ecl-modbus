// Screenshots and a click test of the panel with the data of tests/test_panel.py.
//   UI_DUMP=1 pytest -q tests/test_panel.py
//   python3 -m http.server 8765 --bind 127.0.0.1   (repository root)
//   node tests/ui/shot.js [out-dir]                (Playwright, Chromium)
// Icons show when @mdi/js/mdi.js is copied to tests/ui/mdi.js.
const assert = require("node:assert");
const { chromium, devices } = require("playwright");

const BASE = "http://127.0.0.1:8765/tests/ui/index.html";
const out = process.argv[2] ?? ".";
const tabs = ["overview", "heating", "hot_water", "supply", "mixer", "backup", "registers"];

async function run(browser, name, options, query) {
  const page = await (await browser.newContext(options)).newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.stack));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(BASE + query);
  await page.waitForSelector(".tile");
  const shot = (what) => page.screenshot({ path: `${out}/${name}-${what}.png` });
  const button = (label) => page.getByRole("button", { name: label, exact: true });
  const services = () => page.evaluate(() => window.calls.filter(Array.isArray));

  for (const tab of tabs) {
    await page.evaluate((key) => panel.setTab(key), tab);
    await page.waitForTimeout(250);
    if (tab === "mixer") {
      await button("Messung starten").click();
      await page.waitForTimeout(250);
    }
    await shot(tab);
    const wide = await page.evaluate(() => { const v = panel.shadowRoot.querySelector(".view"); return v.scrollWidth - v.clientWidth; });
    if (wide > 0) errors.push(`${tab} is ${wide}px too wide`);
    const small = await page.evaluate(() => [...panel.shadowRoot.querySelectorAll("header button, .chip.act, .icon-btn, .segment button")]
      .filter((b) => b.offsetParent && !b.closest(".sheet") && (b.offsetHeight < 44 || b.offsetWidth < 44)).map((b) => `${b.title || b.textContent} ${b.offsetWidth}x${b.offsetHeight}`));
    if (small.length) errors.push(`${tab}: too small to touch: ${small}`);
  }

  // A tap prepares a change, only the confirmation writes it.
  await page.evaluate(() => panel.setTab("heating"));
  await button("Komfort Temperatur +").click();
  await button("Komfort Temperatur +").click();
  await shot("draft");
  assert.deepEqual(await services(), []);
  await page.evaluate(() => { window.failService = true; });
  await button("An Regler schreiben").click();
  await page.getByText("Der Regler antwortet nicht").waitFor();
  await page.evaluate(() => { window.failService = false; window.calls = []; });
  await button("An Regler schreiben").click();
  await page.waitForTimeout(400);
  assert.equal((await services()).length, 1);
  assert.equal((await services())[0][2].value, 22);
  assert.equal(await page.locator(".draft-bar").count(), 0);
  await button("Frostschutz").click();
  await button("Verwerfen").click();
  assert.equal((await services()).length, 1);

  // A catalog parameter: sheet, question, write.
  await page.getByRole("button", { name: /^Ändern: / }).last().click();
  await page.waitForTimeout(300);
  await shot("sheet");
  await button("+").click();
  await button("Ändern").click();
  await shot("confirm");
  assert.equal((await services()).length, 1);
  await page.locator(".sheet").getByRole("button", { name: "An Regler schreiben" }).click();
  await page.waitForTimeout(400);
  assert.equal((await services()).length, 2);
  assert.equal(await page.locator(".sheet.open").count(), 0);

  // The mixer's editor uses the same sheet.
  await page.evaluate(() => panel.setTab("mixer"));
  await page.getByRole("button", { name: /^Ändern: / }).first().click();
  await button("+").click();
  await button("Ändern").click();
  await page.waitForTimeout(300);
  await shot("mixer-confirm");
  await button("Abbrechen").click();

  console.log(name, JSON.stringify(await services()), "errors:", errors);
  return errors.length;
}

(async () => {
  const browser = await chromium.launch();
  const failed = await Promise.all([
    run(browser, "desktop", { viewport: { width: 1280, height: 860 } }, ""),
    run(browser, "dark", { viewport: { width: 1280, height: 860 } }, "?dark"),
    run(browser, "phone", { ...devices["iPhone 14"] }, "?narrow"),
    run(browser, "small", { ...devices["iPhone SE (3rd gen)"] }, "?narrow&dark"),
  ]);
  await browser.close();
  process.exitCode = failed.some(Boolean) ? 1 : 0;
})();
