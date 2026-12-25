// Run with Node + playwright. No requests to tile servers are needed.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { pathToFileURL } = require("node:url");
(async () => {
  const browser = await chromium.launch(
    process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : {},
  );
  try {
    const page = await browser.newPage({
      viewport: { width: 1360, height: 910 },
    });
    const errors = [];
    page.on("pageerror", (e) => {
      errors.push(e.message);
      console.error(e.message);
    });
    page.setDefaultTimeout(5000);
    await page.route("https://tile.openstreetmap.org/**", (r) => r.abort());
    await page.goto(
      process.argv[2] || pathToFileURL(path.resolve("docs/index.html")).href,
    );
    const shot = async (n) => {
      if (process.env.SHOTS)
        await page.screenshot({
          path: path.join(process.env.SHOTS, n + ".png"),
        });
    };
    const count = async () => page.evaluate(() => rows.length);
    const size = async () => page.evaluate(() => D.objects.length);
    assert.equal(await count(), await size());
    await shot("desktop");
    for (const index of ["0", "1"]) {
      await page.selectOption("#snapshot", index);
      for (const i of [1, 2, 3, 0]) {
        await page.locator(".tabs button").nth(i).click();
        await page.click("#reset");
        let expected = await page.evaluate(
          (i) =>
            i === 3
              ? sample.summary.matched
              : i
                ? sample.summary.n
                : D.objects.length,
          i,
        );
        assert.equal(await count(), expected);
        if (i === 3) await shot("links");
        await page.selectOption("#city", "Казань");
        assert.equal(
          await count(),
          await page.evaluate(
            (i) =>
              i === 3
                ? sample.cities["Казань"].matched
                : i
                  ? sample.cities["Казань"].n
                  : D.zones["Казань"].n,
            i,
          ),
        );
        await page.locator("#layers input").first().uncheck();
        await page.click("#reset");
        assert.equal(await count(), expected);
      }
      await page.fill("#query", "магнит");
      assert.ok((await count()) > 0);
      await page.click("#total");
      await page.locator("#list button").first().click();
      assert.ok(
        (await page.innerText(".leaflet-popup-content"))
          .toLowerCase()
          .includes("магнит"),
      );
      await page.click("#total");
      await page.fill("#query", "zzzничего123456");
      assert.equal(await count(), 0);
      await page.click("#reset");
      await page.locator("#examples button").first().click();
      assert.ok(
        (await page.innerText(".leaflet-popup-content")).includes("проверки"),
      );
      await page.locator(".tabs button").nth(1).click();
      await page.selectOption("#profession", "Торговля");
      assert.ok(
        await page.evaluate(
          () => rows.length > 0 && rows.every((x) => x.category === "Торговля"),
        ),
      );
      await page.locator(".tabs button").nth(0).click();
      await page.click("#reset");
    }
    await page.selectOption("#snapshot", "0");
    for (const width of [390, 320, 768, 1024]) {
      await page.setViewportSize({ width, height: 860 });
      await page.reload();
      await page.waitForTimeout(180);
      await page.locator("#canvas").scrollIntoViewIfNeeded();
      const widths = await page.evaluate(() => [
        document.body.scrollWidth,
        document.querySelector(".leaflet-control-zoom").getBoundingClientRect()
          .right,
        document.getElementById("map").getBoundingClientRect().right,
      ]);
      console.log(width, widths);
      assert.ok(widths.every((x) => x <= width));
      if (width === 320) await shot("small");
    }
    assert.deepEqual(errors, []);
    console.log("OK: both samples, 4 views, filters, cards and 4 breakpoints");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
