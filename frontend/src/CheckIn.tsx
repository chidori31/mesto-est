import { useEffect, useRef, useState } from "react";
import { ApiError, requestApi } from "./api";
import type { Credentials } from "./bridge";
import { eventDate } from "./Pass";

type Context = {
  id: string;
  title: string;
  starts_at: string;
  ends_at: string;
  timezone: string;
  venue: string;
  is_demo: boolean;
  status: string;
};
type Result = {
  status: "CHECKED_IN" | "ALREADY_CHECKED_IN";
  message: string;
  check_in: { id: string; checked_at: string };
  booking_status: string;
  session_status: string;
};
export function CheckInPage({
  credentials,
  initialSession = "",
}: {
  credentials: Credentials;
  initialSession?: string;
}) {
  const [session, setSession] = useState(initialSession);
  const [context, setContext] = useState<Context | null>(null);
  const [code, setCode] = useState("");
  const [token, setToken] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  const scanVersion = useRef(0);
  const [scanning, setScanning] = useState(false);
  async function load(id: string) {
    controller.current?.abort();
    const c = new AbortController();
    controller.current = c;
    setContext(null);
    setResult(null);
    setToken(null);
    setCode("");
    setError("");
    setBusy(true);
    try {
      const data = await requestApi<Context>(
        "/api/check-in/sessions/" + encodeURIComponent(id.trim()),
        credentials,
        c.signal,
      );
      if (!c.signal.aborted) setContext(data);
    } catch (e) {
      if (!c.signal.aborted)
        setError(
          e instanceof ApiError ? e.message : "Не удалось загрузить занятие.",
        );
    } finally {
      if (!c.signal.aborted) setBusy(false);
    }
  }
  useEffect(() => {
    mounted.current = true;
    if (initialSession) void load(initialSession);
    return () => {
      mounted.current = false;
      controller.current?.abort();
    };
  }, []); // Initial signed route hint only.
  async function submit(body: { token: string } | { short_code: string }) {
    if (!context || busy) return;
    const c = new AbortController();
    controller.current = c;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const data = await requestApi<Result>(
        "/api/check-in/sessions/" + context.id,
        credentials,
        c.signal,
        body,
      );
      if (!c.signal.aborted) {
        setResult(data);
        setCode("");
        setToken(null);
      }
    } catch (e) {
      if (!c.signal.aborted)
        setError(
          e instanceof ApiError
            ? e.message
            : "Ответ не получен. Повторите запрос: повторный вход не создаст вторую отметку.",
        );
    } finally {
      if (!c.signal.aborted) setBusy(false);
    }
  }
  function cancelScan() {
    scanVersion.current++;
    setScanning(false);
    setBusy(false);
  }
  async function scan() {
    if (busy) return;
    const version = ++scanVersion.current;
    setBusy(true);
    setScanning(true);
    setError("");
    setResult(null);
    setToken(null);
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      const data = await Promise.race([
        window.WebApp!.openCodeReader!(false),
        new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error()), 15000);
        }),
      ]);
      if (!mounted.current || version !== scanVersion.current) return;
      if (typeof data !== "string" || !/^[0-9a-f]{32}$/.test(data))
        throw new Error();
      setToken(data);
      setCode("");
    } catch {
      if (mounted.current && version === scanVersion.current)
        setError("Не удалось прочитать QR. Введите короткий код вручную.");
    } finally {
      clearTimeout(timer);
      if (mounted.current && version === scanVersion.current) {
        setBusy(false);
        setScanning(false);
      }
    }
  }
  return (
    <div className="checkin">
      <p className="lead">
        Вход на конкретное занятие. Доступ проверяет сервер.
      </p>
      <form
        className="surface session-picker"
        onSubmit={(e) => {
          e.preventDefault();
          void load(session);
        }}
      >
        <label htmlFor="session-id">ID занятия</label>
        <input
          id="session-id"
          value={session}
          onChange={(e) => {
            setSession(e.target.value);
            setContext(null);
            setResult(null);
            setToken(null);
          }}
          disabled={busy}
          required
          autoComplete="off"
        />
        <button disabled={busy}>Открыть занятие</button>
      </form>
      {busy && <p role="status">Обрабатываем запрос…</p>}
      {error && (
        <p className="error-note" role="alert">
          {error}
        </p>
      )}
      {context && (
        <section className="surface detail">
          <span className="eyebrow">КОНТРОЛЬ ВХОДА</span>
          {context.is_demo && (
            <span className="demo">DEMO · данные тестовые</span>
          )}
          <h2>{context.title}</h2>
          <p>{eventDate(context.starts_at, context.timezone)}</p>
          <p>{context.venue}</p>
          <p className="muted">
            Отметка разрешена с публикации до завершения занятия.
          </p>
          {["CANCELLED", "COMPLETED", "DRAFT"].includes(context.status) ? (
            <p>Занятие закрыто для входа.</p>
          ) : (
            <>
              {typeof window.WebApp?.openCodeReader === "function" && (
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => void scan()}
                >
                  Сканировать QR
                </button>
              )}
              {scanning && (
                <button className="text-button" onClick={cancelScan}>
                  Ввести код вручную
                </button>
              )}
              {token && (
                <div className="scan-confirm">
                  <p>QR распознан</p>
                  <button
                    disabled={busy}
                    onClick={() => void submit({ token })}
                  >
                    Подтвердить вход по QR
                  </button>
                </div>
              )}
              <form
                className="manual-entry"
                onSubmit={(e) => {
                  e.preventDefault();
                  void submit({ short_code: code.trim() });
                }}
              >
                <label htmlFor="short-code">Короткий код</label>
                <input
                  id="short-code"
                  autoComplete="off"
                  autoCapitalize="characters"
                  spellCheck={false}
                  maxLength={11}
                  value={code}
                  onChange={(e) => {
                    setCode(e.target.value);
                    setToken(null);
                    setResult(null);
                  }}
                  disabled={busy}
                  placeholder="XXXXX-XXXXX"
                  required
                />
                <button disabled={busy}>Отметить посещение</button>
              </form>
            </>
          )}
          {result && (
            <div className="checkin-result" role="status">
              <h3>
                {result.status === "ALREADY_CHECKED_IN"
                  ? "Пропуск уже использован"
                  : "Посещение отмечено"}
              </h3>
              <p>{eventDate(result.check_in.checked_at, context.timezone)}</p>
              {result.session_status === "CANCELLED" && (
                <p>Занятие отменено; показана ранее сохранённая отметка.</p>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
