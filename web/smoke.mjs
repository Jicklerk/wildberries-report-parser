/** Exercise the deployed browser interface on a local fixture server in CI. */
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {chromium} from "playwright-core";

const browser = await chromium.launch({
  executablePath: process.env.CHROME_BIN || "/usr/bin/google-chrome", headless: true,
});
try {
  const context = await browser.newContext({viewport: {width: 375, height: 812}});
  const requests = [];
  context.on("request", req => requests.push({method:req.method(), url:req.url()}));
  const page = await context.newPage();
  const base = "http://127.0.0.1:8011/";
  await page.goto(base);
  const text = id => page.locator("#" + id).innerText();
  const amount = async () => (await text("total")).replace(/\s/g, "");
  assert.equal(await amount(), "3939,00₽");
  assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  assert.match(await text("pricing"),/Все функции бесплатны/);
  assert.equal(await page.getAttribute("#other-market","href"),"https://jicklerk.github.io/ozon-report-parser/");
  await page.click("#see-example");
  await page.waitForSelector("#story:visible");
  assert.equal(await page.inputValue("#by"),"article");
  assert.equal(await page.getAttribute("#public-example","href"),"https://jicklerk.github.io/wildberries-report-parser/#example");
  assert.match(await page.locator("tr.returned").innerText(),/CUP-02.*−151,00/s);
  assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  await page.selectOption("#by","category");
  assert(await page.locator("#story").isHidden());
  await page.locator("#file").setInputFiles("_site/example.xlsx");
  await page.waitForSelector("#reset:visible");
  await page.waitForSelector("#result:visible");
  assert.equal(await amount(), "3939,00₽");
  assert.match(await text("match"), /совпадает/);
  await page.fill("#expected","3 939,00");
  assert.match(await text("delta"), /совпадают/);
  await page.fill("#expected","3939.01");
  assert.match(await text("delta"), /меньше на 0,01/);
  const initial = requests.length;
  await page.selectOption("#by", "article");
  await page.waitForFunction(() => document.getElementById("key").textContent === "Артикул");
  assert.match(await text("groups"), /Без значения/);
  assert(await page.locator("#story").isHidden());
  assert(await page.locator("#see-example").isHidden());
  assert(await page.locator("#after-file").isVisible());
  assert.equal(await page.locator("tr.returned").count(),0);
  const download = page.waitForEvent("download");
  await page.click("#save");
  const path = await (await download).path();
  assert.match(await readFile(path,"utf-8"),/TEA-01;5;4600.00;-240.00;4360.00/);
  assert.equal(requests.length, initial);
  await page.click("#reset");
  await page.locator("#file").setInputFiles({
    name:"synthetic-sample.csv", mimeType:"text/csv",
    buffer: Buffer.from("Дата продажи;Тип документа;Обоснование для оплаты;К перечислению продавцу за реализованный товар;Итого к оплате\n01.01.2026;Продажа;Продажа;10,50;\nИтого;;;;15\n"),
  });
  await page.waitForSelector("#status.error");
  assert(await page.locator("#result").isHidden());
  assert.match(await text("status"), /не совпадает/);
  for (const {method, url} of requests) {
    assert.equal(method, "GET");
    assert(url.startsWith(base) && !url.includes("synthetic-sample") && !url.includes("?"));
  }
  console.log("Verified XLSX, grouping, CSV export, invalid footer and local requests in Chrome.");
} finally {
  await browser.close();
}
