import {
  cleanup,
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete window.WebApp;
});
const booking = {
  id: "123",
  title: "Керамика: первая чашка",
  status: "CONFIRMED",
  starts_at: "2026-10-20T15:00:00Z",
  ends_at: "2026-10-20T16:00:00Z",
  timezone: "Europe/Moscow",
  venue: "Мастерская",
  address: "Лесная, 4",
  instructions: "Приходите за 10 минут",
  is_demo: false,
};
function mock(items: unknown[] = []) {
  window.WebApp = { initData: "signed-data", platform: "web" };
  const fetcher = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      items,
      has_more: false,
      auth_mode: "max",
      bot_url: null,
      start_param: null,
    }),
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
test("outside MAX fails closed even if a platform exists", () => {
  window.WebApp = { platform: "web" };
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  render(<App />);
  expect(screen.getByText("Откройте в MAX")).toBeTruthy();
  expect(fetcher).not.toHaveBeenCalled();
});
test("loading then empty, signed header only", async () => {
  const fetcher = mock();
  render(<App />);
  expect(screen.getByRole("status").textContent).toContain("Загружаем");
  await screen.findByText("Пока нет записей");
  expect(fetcher.mock.calls[0][1].headers).toEqual({
    "X-Max-Init-Data": "signed-data",
  });
});
test("detail and legacy pass issuance entry", async () => {
  const fetcher = mock([booking]);
  render(<App />);
  const card = await screen.findByText(booking.title);
  fetcher.mockResolvedValue({ ok: true, json: async () => booking });
  fireEvent.click(card);
  await waitFor(() => expect(fetcher.mock.calls.length).toBeGreaterThan(1));
  await screen.findByText(booking.instructions);
  fetcher.mockResolvedValue({
    ok: true,
    json: async () => ({
      booking_id: "123",
      status: "NOT_ISSUED",
      booking,
      token: null,
      short_code: null,
      check_in: null,
    }),
  });
  fireEvent.click(screen.getByText("Мой пропуск"));
  await screen.findByText("Пропуск ещё не выдан");
  expect(screen.getByText("Получить пропуск")).toBeTruthy();
});
test.each(["CANCELLED", "EXPIRED"])("shows %s from backend", async (status) => {
  mock([{ ...booking, status }]);
  render(<App />);
  expect(
    await screen.findByText(status === "CANCELLED" ? "Отменена" : "Завершена"),
  ).toBeTruthy();
});
test("401 clears content and does not display raw errors", async () => {
  const f = mock();
  f.mockResolvedValue({ ok: false, status: 401 });
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Время входа истекло",
  );
  expect(screen.queryByText("Повторить")).toBeNull();
});
test("network failure has safe retry UX", async () => {
  const f = mock();
  f.mockRejectedValue(new Error("private SQL traceback"));
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).not.toContain("SQL");
  expect(screen.getByText("Повторить")).toBeTruthy();
});

test("late pass issuance failure cannot replace the page after navigation", async () => {
  const f = mock([booking]);
  let rejectPost: (e: unknown) => void = () => {};
  f.mockImplementation((path: string, options: RequestInit) => {
    if (options.method === "POST")
      return new Promise((_resolve, reject) => {
        rejectPost = reject;
      });
    const data = path.includes("?")
      ? { items: [booking], has_more: false, auth_mode: "max", bot_url: null }
      : path.endsWith("/pass")
        ? {
            status: "NOT_ISSUED",
            booking,
            token: null,
            short_code: null,
            check_in: null,
          }
        : booking;
    return Promise.resolve({ ok: true, json: async () => data });
  });
  render(<App />);
  fireEvent.click(
    await screen.findByRole("button", { name: /Керамика: первая чашка/ }),
  );
  fireEvent.click(await screen.findByRole("button", { name: "Мой пропуск" }));
  fireEvent.click(
    await screen.findByRole("button", { name: "Получить пропуск" }),
  );
  fireEvent.click(screen.getByRole("button", { name: "← К записи" }));
  await screen.findByRole("button", { name: "Мой пропуск" });
  await act(async () => {
    rejectPost(new Error("old request failed"));
  });
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByRole("button", { name: "Мой пропуск" })).toBeTruthy();
});

test("backend unavailable can recover without optimistic booking data", async () => {
  const f = mock();
  f.mockResolvedValue({
    ok: false,
    status: 503,
    json: async () => ({ error: { code: "BACKEND_UNAVAILABLE" } }),
  });
  render(<App />);
  await screen.findByRole("alert");
  expect(screen.queryByText(booking.title)).toBeNull();
  f.mockResolvedValue({
    ok: true,
    json: async () => ({
      items: [booking],
      has_more: false,
      auth_mode: "max",
      bot_url: null,
    }),
  });
  fireEvent.click(screen.getByRole("button", { name: "Повторить" }));
  await screen.findByText(booking.title);
  expect(screen.queryByRole("alert")).toBeNull();
});

test("expired authorization hides an already displayed pass", async () => {
  const f = mock();
  f.mockImplementation((path: string) =>
    Promise.resolve({
      ok: true,
      json: async () =>
        path.includes("?")
          ? {
              items: [booking],
              has_more: false,
              auth_mode: "max",
              bot_url: null,
            }
          : path.endsWith("/pass")
            ? {
                booking_id: booking.id,
                booking,
                status: "VALID",
                token: "a".repeat(32),
                short_code: "0123456789",
                check_in: null,
              }
            : booking,
    }),
  );
  render(<App />);
  fireEvent.click(
    await screen.findByRole("button", { name: /Керамика: первая чашка/ }),
  );
  fireEvent.click(await screen.findByRole("button", { name: "Мой пропуск" }));
  await screen.findByRole("img", { name: "QR-код пропуска" });
  f.mockResolvedValue({
    ok: false,
    status: 401,
    json: async () => ({ error: { code: "AUTH_EXPIRED" } }),
  });
  fireEvent.click(screen.getByRole("button", { name: "Обновить ↻" }));
  await screen.findByRole("alert");
  expect(screen.queryByRole("img", { name: "QR-код пропуска" })).toBeNull();
  expect(screen.queryByText("01234-56789")).toBeNull();
});
