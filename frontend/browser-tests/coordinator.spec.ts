import { test, expect } from "@playwright/test";

for (const width of [360, 1280])
  test(`coordinator create publish check-in cancel at ${width}`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.route("https://st.max.ru/js/max-web-app.js", (r) =>
      r.fulfill({
        contentType: "text/javascript",
        body: "window.WebApp={initData:'fixture',platform:'web'}",
      }),
    );
    const session = {
      id: "11111111-1111-1111-1111-111111111111",
      title: "Керамика",
      status: "DRAFT",
      capacity: 10,
      confirmed: 0,
      waitlisted: 0,
      active_offers: 0,
      offers_accepted: 0,
      offers_expired: 0,
      checked_in: 0,
      starts_at: "2026-12-01T10:00:00Z",
      ends_at: "2026-12-01T11:00:00Z",
      timezone: "Europe/Moscow",
      venue: "Павильон",
      instructions: "Вход справа",
      is_demo: true,
    };
    let created = false,
      cancels = 0;
    await page.route("**/api/**", async (r) => {
      const path = new URL(r.request().url()).pathname;
      let data: unknown;
      if (path === "/api/me/bookings")
        data = {
          items: [],
          has_more: false,
          auth_mode: "max",
          start_param: null,
          bot_url: null,
        };
      else if (path === "/api/admin/organizations")
        data = { items: [{ id: "org", name: "Творческий клуб" }] };
      else if (path.endsWith("/venues"))
        data = {
          items: [{ id: "venue", name: "Павильон", timezone: "Europe/Moscow" }],
        };
      else if (path === "/api/admin/organizations/org/sessions") {
        if (r.request().method() === "POST") {
          const input = r.request().postDataJSON();
          expect(input).not.toHaveProperty("organization_id");
          expect(input).not.toHaveProperty("user_id");
          session.id = input.id;
          created = true;
          data = { id: session.id, status: "DRAFT" };
        } else data = { items: created ? [session] : [], has_more: false };
      } else if (path.endsWith("/publish")) {
        session.status = "OPEN";
        data = { id: session.id, status: "OPEN" };
      } else if (path.endsWith("/cancel")) {
        expect(r.request().headers()["idempotency-key"]).toBeTruthy();
        cancels++;
        session.status = "CANCELLED";
        data = { status: "CANCELLED" };
      } else if (path.endsWith("/participants"))
        data = { items: [], has_more: false };
      else if (path.startsWith("/api/check-in/")) data = session;
      else if (path === `/api/admin/sessions/${session.id}`) data = session;
      else throw Error(`Unexpected fixture request ${path}`);
      await r.fulfill({ json: data });
    });
    await page.goto("/miniapp/");
    await page.getByRole("button", { name: "Вход для координатора →" }).click();
    await page
      .getByRole("button", { name: "Создать занятие", exact: true })
      .click();
    await page.getByLabel("Название", { exact: true }).fill("Керамика");
    await page.getByLabel("Начало", { exact: true }).fill("2026-12-01T13:00");
    await page
      .getByLabel("Окончание", { exact: true })
      .fill("2026-12-01T14:00");
    await page.getByLabel("Инструкция участнику").fill("Вход справа");
    await page.screenshot({
      path: `../docs/m9-create-${width}.png`,
      fullPage: true,
    });
    await page.getByRole("button", { name: "Сохранить черновик" }).click();
    await expect(page.getByText("Черновик", { exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Опубликовать занятие" }).click();
    await expect(
      page.getByText("Запись открыта", { exact: true }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Проверить пропуск" }).click();
    await expect(
      page.getByLabel("Короткий код", { exact: true }),
    ).toBeVisible();
    await page.getByRole("button", { name: "← К занятию" }).click();
    await page
      .getByRole("button", { name: "Отменить занятие", exact: true })
      .click();
    await expect(page.getByRole("alertdialog")).toBeVisible();
    expect(cancels).toBe(0);
    await page.getByRole("button", { name: "Оставить занятие" }).click();
    expect(cancels).toBe(0);
    await page
      .getByRole("button", { name: "Отменить занятие", exact: true })
      .click();
    await page.screenshot({
      path: `../docs/m9-confirm-${width}.png`,
      fullPage: true,
    });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.getByRole("button", { name: "Да, отменить занятие" }).click();
    await expect(page.getByText("Отменено", { exact: true })).toBeVisible();
    expect(cancels).toBe(1);
  });
