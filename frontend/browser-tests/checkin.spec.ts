import { test, expect } from "@playwright/test";

for (const scanner of [false, true])
  test(`manual admission ${scanner ? "after camera denial" : "without scanner"}`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await page.route("https://st.max.ru/js/max-web-app.js", (r) =>
      r.fulfill({
        contentType: "text/javascript",
        body: `window.WebApp={initData:'fixture',platform:'web'${scanner ? ",openCodeReader:()=>Promise.reject(new Error('denied'))" : ""}}`,
      }),
    );
    const id = "11111111-1111-1111-1111-111111111111";
    await page.route("**/api/me/bookings?*", (r) =>
      r.fulfill({
        json: {
          items: [],
          has_more: false,
          auth_mode: "max",
          start_param: "c_" + id.replaceAll("-", ""),
          bot_url: null,
        },
      }),
    );
    let attempts = 0;
    await page.route("**/api/check-in/sessions/*", (r) => {
      if (r.request().method() === "POST") {
        expect(r.request().postDataJSON()).toEqual({
          short_code: "01234-56789",
        });
        attempts++;
        return r.fulfill({
          json: {
            status: attempts === 1 ? "CHECKED_IN" : "ALREADY_CHECKED_IN",
            check_in: { id: "c", checked_at: "2026-10-20T15:00:00Z" },
            booking_status: "CONFIRMED",
            session_status: "FULL",
          },
        });
      }
      return r.fulfill({
        json: {
          id,
          title: "Гончарный мастер-класс",
          starts_at: "2026-10-20T15:00:00Z",
          ends_at: "2026-10-20T16:00:00Z",
          timezone: "Europe/Moscow",
          venue: "Творческий павильон",
          status: "FULL",
          is_demo: true,
        },
      });
    });
    await page.goto("/miniapp/");
    await expect(page.getByText("Гончарный мастер-класс")).toBeVisible();
    if (scanner) {
      await page.getByRole("button", { name: "Сканировать QR" }).click();
      await expect(page.getByRole("alert")).toContainText(
        "Введите короткий код вручную",
      );
    }
    await page.getByLabel("Короткий код", { exact: true }).fill("01234-56789");
    await page.getByRole("button", { name: "Отметить посещение" }).click();
    await expect(
      page.getByRole("heading", { name: "Посещение отмечено" }),
    ).toBeVisible();
    await page.getByLabel("Короткий код", { exact: true }).fill("01234-56789");
    await page.getByRole("button", { name: "Отметить посещение" }).click();
    await expect(
      page.getByRole("heading", { name: "Пропуск уже использован" }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: `../docs/m8-checkin-${scanner ? "denied" : "manual"}.png`,
      fullPage: true,
    });
  });
