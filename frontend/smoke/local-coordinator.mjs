// Real local API/PostgreSQL + production bundle. MAX Bridge alone is synthetic.
import fs from "node:fs";
import assert from "node:assert/strict";
import { chromium } from "@playwright/test";

const fixture = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const browser = await chromium.launch({ channel: "msedge" });
try {
  const page = await browser.newPage({ viewport: { width: 360, height: 850 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("https://st.max.ru/js/max-web-app.js", (r) =>
    r.fulfill({
      contentType: "text/javascript",
      body:
        "window.WebApp=" +
        JSON.stringify({ initData: fixture.coordinator_init, platform: "web" }),
    }),
  );
  await page.goto("http://127.0.0.1:8000/miniapp/");
  await page.getByLabel("Короткий код", { exact: true }).waitFor();
  await page.getByRole("button", { name: "← Мои записи" }).click();
  await page.getByRole("button", { name: "Вход для координатора →" }).click();
  await page.getByRole("button", { name: /Гончарный мастер-класс/ }).click();
  await page.getByRole("button", { name: "Проверить пропуск" }).click();
  await page
    .getByLabel("Короткий код", { exact: true })
    .fill(fixture.short_code);
  const checked = page.waitForResponse(
    (r) =>
      r.url().includes("/api/check-in/") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Отметить посещение" }).click();
  const admission = await checked;
  assert.ok([200, 201].includes(admission.status()));
  await page
    .getByRole("heading", {
      name:
        admission.status() === 201
          ? "Посещение отмечено"
          : "Пропуск уже использован",
    })
    .waitFor();
  await page.getByRole("button", { name: "← К занятию" }).click();
  await page.getByRole("heading", { name: "Гончарный мастер-класс" }).waitFor();
  assert.match(await page.locator(".stats").innerText(), /Пришли\s+1/i);
  await page.getByRole("button", { name: "← Все занятия" }).click();
  await page
    .getByRole("button", { name: "Создать занятие", exact: true })
    .click();
  await page
    .getByLabel("Название", { exact: true })
    .fill("M9 локальная проверка");
  await page
    .getByLabel("Начало", { exact: true })
    .fill(new Date(Date.now() + 172800000).toISOString().slice(0, 16));
  await page
    .getByLabel("Окончание", { exact: true })
    .fill(new Date(Date.now() + 176400000).toISOString().slice(0, 16));
  const created = page.waitForResponse(
    (r) =>
      r.url().includes("/organizations/") &&
      r.url().endsWith("/sessions") &&
      r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Сохранить черновик" }).click();
  assert.equal((await created).status(), 201);
  await page.getByRole("button", { name: "Опубликовать занятие" }).click();
  await page.getByText("Запись открыта", { exact: true }).waitFor();
  await page
    .getByRole("button", { name: "Отменить занятие", exact: true })
    .click();
  await page.getByRole("alertdialog").waitFor();
  await page.screenshot({
    path: "../docs/m9-live-local-confirm.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Да, отменить занятие" }).click();
  await page.getByText("Отменено", { exact: true }).waitFor();
  assert.deepEqual(errors, []);
  console.log(
    `PASS: actual signed auth, session list/detail, manual check-in${admission.status()}, count1, draft201, publish, explicit cancel; no API mocks or browser errors. NOT real MAX.`,
  );
} finally {
  await browser.close();
}
