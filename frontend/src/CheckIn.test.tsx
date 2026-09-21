import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { CheckInPage } from "./CheckIn";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete window.WebApp;
});
const id = "11111111-1111-1111-1111-111111111111";
test("manual fallback can cancel a hanging scanner", async () => {
  setup(() => new Promise(() => {}));
  await screen.findByText(context.title);
  fireEvent.click(screen.getByRole("button", { name: "Сканировать QR" }));
  fireEvent.click(
    await screen.findByRole("button", { name: "Ввести код вручную" }),
  );
  expect(
    (screen.getByLabelText("Короткий код") as HTMLInputElement).disabled,
  ).toBe(false);
});
const context = {
  id,
  title: "Гончарный мастер-класс",
  starts_at: "2026-10-20T15:00:00Z",
  ends_at: "2026-10-20T16:00:00Z",
  timezone: "Europe/Moscow",
  venue: "Павильон",
  is_demo: true,
  status: "FULL",
};
function setup(scanner?: () => Promise<string>) {
  window.WebApp = { initData: "signed", openCodeReader: scanner };
  const fetcher = vi
    .fn()
    .mockResolvedValue({ ok: true, json: async () => context });
  vi.stubGlobal("fetch", fetcher);
  render(
    <CheckInPage
      credentials={{ kind: "max", value: "signed" }}
      initialSession={id}
    />,
  );
  return fetcher;
}
test("manual fallback without scanner, repeated state comes from backend", async () => {
  const fetcher = setup();
  await screen.findByText(context.title);
  expect(screen.queryByRole("button", { name: "Сканировать QR" })).toBeNull();
  fireEvent.change(screen.getByLabelText("Короткий код"), {
    target: { value: "01234-56789" },
  });
  fetcher.mockResolvedValue({
    ok: true,
    json: async () => ({
      status: "ALREADY_CHECKED_IN",
      message: "Пропуск уже использован",
      check_in: { id: "check1", checked_at: "2026-10-20T15:00:00Z" },
      booking_status: "CONFIRMED",
      session_status: "FULL",
    }),
  });
  fireEvent.click(screen.getByRole("button", { name: "Отметить посещение" }));
  await screen.findByText("Пропуск уже использован");
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({
    short_code: "01234-56789",
  });
});
test("scanner rejection leaves manual fallback usable", async () => {
  const scanner = vi.fn().mockRejectedValue(new Error("private native error"));
  setup(scanner);
  await screen.findByText(context.title);
  fireEvent.click(screen.getByRole("button", { name: "Сканировать QR" }));
  await screen.findByText(/Введите короткий код вручную/);
  expect(scanner).toHaveBeenCalledWith(false);
  expect(screen.getByLabelText("Короткий код")).toBeTruthy();
  expect(screen.queryByText(/private native/)).toBeNull();
});
test("scanner result requires explicit confirmation, never opens URL", async () => {
  const fetcher = setup(async () => "a".repeat(32));
  await screen.findByText(context.title);
  fireEvent.click(screen.getByRole("button", { name: "Сканировать QR" }));
  await screen.findByText("QR распознан");
  expect(fetcher).toHaveBeenCalledTimes(1);
  fetcher.mockResolvedValue({
    ok: true,
    json: async () => ({
      status: "CHECKED_IN",
      message: "Посещение отмечено",
      check_in: { id: "x", checked_at: "2026-10-20T15:00:00Z" },
      booking_status: "CONFIRMED",
      session_status: "FULL",
    }),
  });
  fireEvent.click(
    screen.getByRole("button", { name: "Подтвердить вход по QR" }),
  );
  await screen.findByText("Посещение отмечено");
  expect(JSON.parse(fetcher.mock.calls[1][1].body)).toEqual({
    token: "a".repeat(32),
  });
});
test("foreign organization shows safe denial", async () => {
  const fetcher = setup();
  await screen.findByText(context.title);
  fetcher.mockResolvedValue({ ok: false, status: 403 });
  fireEvent.click(screen.getByRole("button", { name: "Открыть занятие" }));
  await screen.findByText("Нет доступа к этому занятию.");
  expect(screen.queryByLabelText("Короткий код")).toBeNull();
});
