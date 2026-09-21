import { render, screen, cleanup } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import jsQR from "jsqr";
import { PassCard, qrMatrix } from "./Pass";
afterEach(cleanup);
test("QR decodes to opaque token alone", () => {
  const token = "a1".repeat(16);
  const m = qrMatrix(token);
  const scale = 6,
    pad = 4,
    n = (m.size + 2 * pad) * scale;
  const data = new Uint8ClampedArray(n * n * 4);
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const row = Math.floor(y / scale) - pad,
        col = Math.floor(x / scale) - pad;
      const black =
        row >= 0 && col >= 0 && row < m.size && col < m.size && m.get(row, col);
      const i = (y * n + x) * 4;
      data[i] = data[i + 1] = data[i + 2] = black ? 0 : 255;
      data[i + 3] = 255;
    }
  expect(jsQR(data, n, n)?.data).toBe(token);
});
test("used pass hides credential even with stale fields", () => {
  render(
    <PassCard
      pass={{
        booking_id: "b",
        status: "USED",
        token: "a".repeat(32),
        short_code: "0123456789",
        booking: {
          id: "b",
          title: "Керамика",
          status: "CANCELLED",
          starts_at: "2026-10-20T15:00:00Z",
          ends_at: "2026-10-20T16:00:00Z",
          timezone: "Europe/Moscow",
          venue: "Павильон",
          address: "Лесная",
          instructions: "Вход справа",
          is_demo: true,
        },
        check_in: { checked_at: "2026-10-20T15:00:00Z" },
      }}
    />,
  );
  expect(screen.getByText("Посещение отмечено")).toBeTruthy();
  expect(screen.getByText("Запись отменена")).toBeTruthy();
  expect(screen.queryByRole("img")).toBeNull();
  expect(screen.queryByText("01234-56789")).toBeNull();
});

test.each(["REVOKED", "CLOSED"] as const)(
  "%s pass never renders stale credentials",
  (status) => {
    render(
      <PassCard
        pass={{
          booking_id: "b",
          status,
          token: "a".repeat(32),
          short_code: "0123456789",
          check_in: null,
          booking: {
            id: "b",
            title: "Керамика",
            status: status === "REVOKED" ? "CANCELLED" : "EXPIRED",
            starts_at: "2026-01-01T10:00:00Z",
            ends_at: "2026-01-01T11:00:00Z",
            timezone: "UTC",
            venue: "Зал",
            address: "",
            instructions: "",
            is_demo: true,
          },
        }}
      />,
    );
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.queryByText("01234-56789")).toBeNull();
  },
);
