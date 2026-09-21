import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { CoordinatorApp } from "./Coordinator";
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
const session = {
  id: "session",
  title: "Керамика",
  status: "OPEN",
  capacity: 4,
  confirmed: 2,
  waitlisted: 3,
  active_offers: 1,
  offers_accepted: 1,
  offers_expired: 2,
  checked_in: 0,
  starts_at: "2026-12-01T10:00:00Z",
  ends_at: "2026-12-01T11:00:00Z",
  timezone: "Europe/Moscow",
  venue: "Зал",
  is_demo: true,
};
test("cancel requires explicit confirmation and reads resulting backend state", async () => {
  let cancelled = false;
  const fetcher = vi.fn(async (path: string, options: RequestInit) => {
    if (path.endsWith("/cancel")) {
      cancelled = true;
      return { ok: true, json: async () => ({ status: "CANCELLED" }) };
    }
    const result = path.endsWith("/organizations")
      ? { items: [{ id: "org", name: "Клуб" }] }
      : path.includes("/organizations/org/sessions")
        ? { items: [session], has_more: false }
        : path.includes("/participants")
          ? { items: [], has_more: false }
          : { ...session, status: cancelled ? "CANCELLED" : "OPEN" };
    void options;
    return { ok: true, json: async () => result };
  });
  vi.stubGlobal("fetch", fetcher);
  render(<CoordinatorApp credentials={{ kind: "max", value: "signed" }} />);
  fireEvent.click(await screen.findByRole("button", { name: /Керамика/ }));
  fireEvent.click(
    await screen.findByRole("button", { name: "Отменить занятие" }),
  );
  expect(
    fetcher.mock.calls.filter(([p]) => p.endsWith("/cancel")),
  ).toHaveLength(0);
  fireEvent.click(screen.getByRole("button", { name: "Оставить занятие" }));
  expect(screen.queryByRole("alertdialog")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Отменить занятие" }));
  fireEvent.click(screen.getByRole("button", { name: "Да, отменить занятие" }));
  await screen.findByText("Отменено");
  const call = fetcher.mock.calls.find(([p]) => p.endsWith("/cancel"))!;
  expect(
    (call[1].headers as Record<string, string>)["Idempotency-Key"],
  ).toMatch(/^[a-f0-9-]{36}$/);
  expect(screen.queryByRole("button", { name: "Отменить занятие" })).toBeNull();
});
test("ordinary user sees no organizations or admin actions", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => ({ items: [] }) })),
  );
  render(<CoordinatorApp credentials={{ kind: "max", value: "signed" }} />);
  await screen.findByText("Нет доступа координатора");
  expect(screen.queryByRole("button", { name: "Создать занятие" })).toBeNull();
});

test("uncertain creation blocks navigation and retries identical payload", async () => {
  const bodies: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, options: RequestInit) => {
      if (options.method === "POST") {
        bodies.push(String(options.body));
        if (bodies.length === 1)
          throw new TypeError("network response lost after commit");
        return { ok: true, json: async () => ({ id: "session" }) };
      }
      const data = path.endsWith("/organizations")
        ? { items: [{ id: "org", name: "Клуб" }] }
        : path.endsWith("/venues")
          ? { items: [{ id: "venue", name: "Зал", timezone: "Europe/Moscow" }] }
          : path.includes("/organizations/")
            ? { items: [], has_more: false }
            : path.includes("/participants")
              ? { items: [], has_more: false }
              : session;
      return { ok: true, json: async () => data };
    }),
  );
  render(<CoordinatorApp credentials={{ kind: "max", value: "signed" }} />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Создать занятие" }),
  );
  fireEvent.change(await screen.findByLabelText("Название"), {
    target: { value: "X" },
  });
  fireEvent.change(screen.getByLabelText("Начало"), {
    target: { value: "2026-12-01T13:00" },
  });
  fireEvent.change(screen.getByLabelText("Окончание"), {
    target: { value: "2026-12-01T14:00" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Сохранить черновик" }));
  await screen.findByRole("alert");
  expect(
    (screen.getByRole("button", { name: "Обновить ↻" }) as HTMLButtonElement)
      .disabled,
  ).toBe(true);
  expect(
    (screen.getByRole("button", { name: "← Все занятия" }) as HTMLButtonElement)
      .disabled,
  ).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Повторить сохранение" }));
  await waitFor(() => expect(bodies).toHaveLength(2));
  expect(bodies[1]).toBe(bodies[0]);
  await screen.findByText("Керамика");
});

test("failed venue fetch never exposes previous organization venues", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => {
      if (path.includes("/b/venues")) throw new Error("DB unavailable");
      const data = path.endsWith("/organizations")
        ? {
            items: [
              { id: "a", name: "A" },
              { id: "b", name: "B" },
            ],
          }
        : path.endsWith("/venues")
          ? {
              items: [
                { id: "venue-a", name: "Private venue A", timezone: "UTC" },
              ],
            }
          : { items: [], has_more: false };
      return { ok: true, json: async () => data };
    }),
  );
  render(<CoordinatorApp credentials={{ kind: "max", value: "signed" }} />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Создать занятие" }),
  );
  await screen.findByText("Private venue A · UTC");
  fireEvent.click(screen.getByRole("button", { name: "← Все занятия" }));
  fireEvent.change(screen.getByLabelText("Организация"), {
    target: { value: "b" },
  });
  fireEvent.click(
    await screen.findByRole("button", { name: "Создать занятие" }),
  );
  await screen.findByRole("alert");
  expect(screen.queryByText("Private venue A · UTC")).toBeNull();
  expect(
    screen.queryByRole("button", { name: "Сохранить черновик" }),
  ).toBeNull();
});
