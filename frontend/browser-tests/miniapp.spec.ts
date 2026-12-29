import { test, expect, type Page } from "@playwright/test";

async function expectNoHorizontalScroll(page: Page) {
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(width).toBeLessThanOrEqual(page.viewportSize()!.width);
}

for (const width of [320, 360, 1280]) {
  test(`MAX bridge contract fixture, ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    // Browser fixture, not a real MAX client or authentication smoke.
    await page.route("https://st.max.ru/js/max-web-app.js", (route) =>
      route.fulfill({
        contentType: "text/javascript",
        body: 'window.WebApp={initData:"fixture",platform:"web"}',
      }),
    );
    const item = {
      id: "11111111-1111-1111-1111-111111111111",
      title: "Керамика: первая чашка",
      status: "CONFIRMED",
      starts_at: "2026-10-20T15:00:00Z",
      ends_at: "2026-10-20T16:00:00Z",
      timezone: "Europe/Moscow",
      venue: width === 320 ? "Мастерская".repeat(7) : "Мастерская на Лесной",
      address: width === 320 ? "Павильон".repeat(10) : "Лесная, 4",
      instructions: "Приходите за 10 минут до начала.",
      is_demo: true,
    };
    await page.route("**/api/me/**", (route) => {
      expect(route.request().headers()["x-max-init-data"]).toBe("fixture");
      const url = route.request().url();
      return route.fulfill({
        json: url.endsWith("/pass")
          ? {
              booking_id: item.id,
              status: "VALID",
              booking: item,
              token: "a".repeat(32),
              short_code: "0123456789",
              check_in: null,
            }
          : url.includes("offset=")
            ? {
                items: [item],
                has_more: width === 320,
                auth_mode: "max",
                start_param: null,
                bot_url: "https://max.ru/example_bot",
              }
            : item,
      });
    });
    await page.goto("/miniapp/");
    await expect(page.getByText(item.title)).toBeVisible();
    await expect(page.getByText(item.venue)).toBeVisible();
    await expectNoHorizontalScroll(page);
    if (width !== 320) {
      await page.screenshot({
        path: `../docs/m8-list-${width}.png`,
        fullPage: true,
      });
    }
    await page.getByText(item.title).click();
    await expect(page.getByText(item.instructions)).toBeVisible();
    await expect(page.getByText(item.address)).toBeVisible();
    await expectNoHorizontalScroll(page);
    await page.getByRole("button", { name: "Мой пропуск" }).click();
    await expect(page.getByText("Пропуск на занятие")).toBeVisible();
    await expect(page.getByText(item.address)).toBeVisible();
    await expectNoHorizontalScroll(page);
    if (width !== 320) {
      await page.screenshot({
        path: `../docs/m8-pass-${width}.png`,
        fullPage: true,
      });
    }
    await page.getByRole("button", { name: "К записи", exact: false }).click();
    await expect(page.getByText(item.instructions)).toBeVisible();
    expect(errors).toEqual([]);
  });
}
test("production-like browser without MAX cannot enter", async ({ page }) => {
  await page.route("https://st.max.ru/js/max-web-app.js", (r) =>
    r.fulfill({ body: "" }),
  );
  await page.goto("/miniapp/");
  await expect(
    page.getByRole("heading", { name: "Откройте в MAX" }),
  ).toBeVisible();
  await expect(page.getByLabel("DEV · секрет локального сервера")).toHaveCount(
    0,
  );
});
