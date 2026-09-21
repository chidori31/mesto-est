import type { Credentials } from "./bridge";
export type Booking = {
  id: string;
  title: string;
  status: "CONFIRMED" | "CANCELLED" | "EXPIRED";
  starts_at: string;
  ends_at: string;
  timezone: string;
  venue: string;
  address: string;
  instructions: string;
  is_demo: boolean;
};
export type BookingList = {
  items: Booking[];
  has_more: boolean;
  auth_mode: "max" | "dev";
  start_param: string | null;
  bot_url: string | null;
};
export type PassShell = {
  booking_id: string;
  status: "NOT_ISSUED" | "VALID" | "REVOKED" | "CLOSED" | "USED";
  booking: Booking;
  token: string | null;
  short_code: string | null;
  check_in: { checked_at: string } | null;
};
export class ApiError extends Error {
  constructor(
    public status: number,
    code?: string,
  ) {
    const messages: Record<string, string> = {
      PASS_NOT_FOUND: "Пропуск не найден. Проверьте код.",
      PASS_WRONG_SESSION: "Пропуск относится к другому занятию.",
      PASS_INVALID: "Пропуск недействителен. Проверьте состояние записи.",
      INVALID_PASS_INPUT: "Проверьте формат кода.",
      CHECKIN_RATE_LIMIT: "Слишком много попыток. Подождите минуту.",
      INVALID_SESSION_TIME:
        "Начало должно быть в будущем, окончание — после начала.",
      INVALID_REQUEST: "Проверьте заполнение полей и время занятия.",
      SESSION_CLOSED: "Занятие уже закрыто. Обновите данные.",
      IDEMPOTENCY_CONFLICT:
        "Этот запрос уже выполнен с другими данными. Обновите список занятий.",
    };
    super(
      messages[code ?? ""] ??
        (status === 401
          ? "Время входа истекло. Закройте приложение и откройте его заново из MAX."
          : status === 403
            ? "Нет доступа к этому занятию."
            : status === 404
              ? "Запись не найдена или недоступна."
              : "Не удалось выполнить запрос. Попробуйте ещё раз."),
    );
  }
}
export async function read<T>(
  path: string,
  credentials: Credentials,
  signal: AbortSignal,
): Promise<T> {
  return requestApi<T>("/api/me/" + path, credentials, signal);
}
export async function requestApi<T>(
  path: string,
  credentials: Credentials,
  signal: AbortSignal,
  body?: object,
  headers?: Record<string, string>,
): Promise<T> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) abort();
  const timeout = setTimeout(abort, 15000);
  try {
    const response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      body: body === undefined ? undefined : JSON.stringify(body),
      headers: {
        ...headers,
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        [credentials.kind === "max" ? "X-Max-Init-Data" : "X-Dev-Auth"]:
          credentials.value,
      },
      signal: controller.signal,
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
    });
    if (!response.ok) {
      let code: string | undefined;
      try {
        code = (await response.json()).error?.code;
      } catch {
        /* No raw error body shown. */
      }
      throw new ApiError(response.status, code);
    }
    return (await response.json()) as T;
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}
