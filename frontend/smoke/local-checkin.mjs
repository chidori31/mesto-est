// Local real-backend integration smoke. Only the MAX Bridge is a fixture.
import fs from "node:fs";
import assert from "node:assert/strict";
import { chromium } from "@playwright/test";
import jsQR from "jsqr";

const fixture = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const browser = await chromium.launch({ channel: "msedge" });
const errors = [];
try {
  const owner = await browser.newPage({
    viewport: { width: 360, height: 800 },
  });
  const coordinator = await browser.newPage({
    viewport: { width: 1280, height: 900 },
  });
  for (const [page, init] of [
    [owner, fixture.owner_init],
    [coordinator, fixture.coordinator_init],
  ]) {
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("https://st.max.ru/js/max-web-app.js", (r) =>
      r.fulfill({
        contentType: "text/javascript",
        body:
          "window.WebApp=" +
          JSON.stringify({ initData: init, platform: "web" }),
      }),
    );
    await page.goto("http://127.0.0.1:8000/miniapp/");
  }
  await owner.getByRole("button", { name: "Мой пропуск" }).click();
  await owner.getByRole("img", { name: "QR-код пропуска" }).waitFor();
  const pixels = await owner
    .getByRole("img", { name: "QR-код пропуска" })
    .evaluate(async (svg) => {
      const image = new Image();
      image.src =
        "data:image/svg+xml;charset=utf-8," +
        encodeURIComponent(new XMLSerializer().serializeToString(svg));
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 296;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(image, 0, 0, 296, 296);
      return [...ctx.getImageData(0, 0, 296, 296).data];
    });
  assert.equal(
    jsQR(Uint8ClampedArray.from(pixels), 296, 296)?.data,
    fixture.token,
  );
  await owner.screenshot({
    path: "../docs/m8-live-local-pass.png",
    fullPage: true,
  });
  assert.equal(
    await coordinator.getByRole("button", { name: "Сканировать QR" }).count(),
    0,
  );
  await coordinator
    .getByLabel("Короткий код", { exact: true })
    .fill(fixture.short_code);
  const firstResponse = coordinator.waitForResponse(
    (r) =>
      r.url().includes("/api/check-in/") && r.request().method() === "POST",
  );
  await coordinator.getByRole("button", { name: "Отметить посещение" }).click();
  const first = await firstResponse;
  assert.equal(first.status(), 201);
  const firstData = await first.json();
  await coordinator
    .getByRole("heading", { name: "Посещение отмечено" })
    .waitFor();
  await coordinator
    .getByLabel("Короткий код", { exact: true })
    .fill(fixture.short_code);
  const againResponse = coordinator.waitForResponse(
    (r) =>
      r.url().includes("/api/check-in/") && r.request().method() === "POST",
  );
  await coordinator.getByRole("button", { name: "Отметить посещение" }).click();
  const again = await againResponse;
  assert.equal(again.status(), 200);
  const againData = await again.json();
  assert.deepEqual(againData.check_in, firstData.check_in);
  await coordinator
    .getByRole("heading", { name: "Пропуск уже использован" })
    .waitFor();
  await coordinator.screenshot({
    path: "../docs/m8-live-local-checkin.png",
    fullPage: true,
  });
  await owner.getByRole("button", { name: /Обновить/ }).click();
  await owner.getByRole("heading", { name: "Посещение отмечено" }).waitFor();
  assert.equal(
    await owner.getByRole("img", { name: "QR-код пропуска" }).count(),
    0,
  );
  assert.deepEqual(errors, []);
  console.log(
    "PASS: real backend signed-auth owner QR decodes; manual check-in201; repeat200 same state; used QR hidden. MAX client NOT RUN.",
  );
} finally {
  await browser.close();
}
