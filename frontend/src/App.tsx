import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  read,
  requestApi,
  type Booking,
  type BookingList,
  type PassShell,
} from "./api";
import {
  devAllowed,
  launch,
  openBot,
  platform,
  type Credentials,
} from "./bridge";

import { PassCard } from "./Pass";
import { CheckInPage } from "./CheckIn";
import { CoordinatorApp } from "./Coordinator";

type Page = { kind: "list" } | { kind: "detail" | "pass"; id: string };
const labels = {
  CONFIRMED: "Вы записаны",
  CANCELLED: "Отменена",
  EXPIRED: "Завершена",
};
function date(booking: Booking) {
  try {
    return new Intl.DateTimeFormat("ru-RU", {
      day: "numeric",
      month: "long",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: booking.timezone,
    }).format(new Date(booking.starts_at));
  } catch {
    return "Уточните время в чате";
  }
}
export function App() {
  const [credentials, setCredentials] = useState<Credentials | null>(launch);
  const [coordinator, setCoordinator] = useState<string | null>(null);
  const [coordinatorLocked, setCoordinatorLocked] = useState(false);
  const [secret, setSecret] = useState("");
  const [page, setPage] = useState<Page>({ kind: "list" });
  const [list, setList] = useState<BookingList | null>(null);
  const [booking, setBooking] = useState<Booking | null>(null);
  const [pass, setPass] = useState<PassShell | null>(null);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const launchHandled = useRef(false);
  const repairRequest = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      repairRequest.current?.abort();
      repairRequest.current = null;
    },
    [credentials, page, coordinator],
  );
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!credentials || coordinator !== null) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setBooking(null);
    setPass(null);
    const path =
      page.kind === "list"
        ? `bookings?offset=${offset}`
        : `bookings/${encodeURIComponent(page.id)}${page.kind === "pass" ? "/pass" : ""}`;
    read<BookingList | Booking | PassShell>(
      path,
      credentials,
      controller.signal,
    )
      .then((data) => {
        if (controller.signal.aborted) return;
        if (page.kind === "list") {
          const result = data as BookingList;
          setList(result);
          if (!launchHandled.current) {
            launchHandled.current = true;
            const match = /^b_([0-9a-f]{32})$/.exec(result.start_param ?? "");
            if (match) setPage({ kind: "detail", id: match[1] });
            const checkin = /^c_([0-9a-f]{32})$/.exec(result.start_param ?? "");
            if (checkin) setCoordinator(checkin[1]);
          }
        } else if (page.kind === "detail") setBooking(data as Booking);
        else setPass(data as PassShell);
      })
      .catch((reason) => {
        if (controller.signal.aborted) return;
        setError(reason instanceof ApiError ? reason : new ApiError(0));
        setList(null);
        setBooking(null);
        setPass(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [credentials, page, revision, offset, coordinator]);
  useEffect(() => {
    heading.current?.focus();
  }, [page]);
  useEffect(() => {
    if (page.kind !== "pass" || coordinator !== null) return;
    const refresh = () => {
      if (!document.hidden) setRevision((x) => x + 1);
    };
    const timer = setInterval(refresh, 15000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [page, coordinator]);
  async function repairPass() {
    if (!credentials || page.kind !== "pass") return;
    repairRequest.current?.abort();
    const controller = new AbortController();
    repairRequest.current = controller;
    setLoading(true);
    setError(null);
    try {
      await requestApi(
        "/api/me/bookings/" + page.id + "/pass",
        credentials,
        controller.signal,
        {},
      );
      if (!controller.signal.aborted) setRevision((x) => x + 1);
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(e instanceof ApiError ? e : new ApiError(0));
      setLoading(false);
    }
  }
  const goList = () => {
    setOffset(0);
    setPage({ kind: "list" });
  };
  const bot = list?.bot_url;
  return (
    <div className="shell" data-platform={platform()}>
      <header className="brand">
        <span className="brand-mark" aria-hidden="true">
          м.
        </span>
        <span>
          Место есть<span className="brand-caption">Ваши планы — рядом</span>
        </span>
        <span className="max-label">В MAX</span>
      </header>
      {credentials?.kind === "dev" && (
        <aside className="dev-banner">
          DEV · локальный тестовый вход. Данные тестовой базы.
        </aside>
      )}
      <main>
        {!credentials ? (
          <section className="surface welcome">
            <span className="eyebrow">ВАШ ЛИЧНЫЙ РАЗДЕЛ</span>
            <h1>Откройте в MAX</h1>
            <p>
              Перейдите в чат бота «Место есть» и нажмите кнопку открытия
              приложения. Здесь будут ваши записи и пропуска.
            </p>
            {devAllowed() && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setCredentials({ kind: "dev", value: secret });
                  setSecret("");
                }}
              >
                <label htmlFor="dev-secret">
                  DEV · секрет локального сервера
                </label>
                <input
                  id="dev-secret"
                  type="password"
                  autoComplete="off"
                  value={secret}
                  onChange={(e) => setSecret(e.target.value)}
                  required
                />
                <button>Войти в тестовый режим</button>
              </form>
            )}
          </section>
        ) : coordinator !== null ? (
          <>
            <nav>
              <button
                className="text-button"
                onClick={() => setCoordinator(null)}
                disabled={coordinatorLocked}
              >
                ← Мои записи
              </button>
            </nav>
            {coordinator === "" ? (
              <CoordinatorApp
                credentials={credentials}
                onNavigationLock={setCoordinatorLocked}
              />
            ) : (
              <>
                <h1>Проверка пропуска</h1>
                <CheckInPage
                  credentials={credentials}
                  initialSession={coordinator}
                />
              </>
            )}
          </>
        ) : (
          <>
            <nav>
              {page.kind !== "list" ? (
                <button
                  className="text-button"
                  onClick={
                    page.kind === "pass"
                      ? () => setPage({ kind: "detail", id: page.id })
                      : goList
                  }
                >
                  ← {page.kind === "pass" ? "К записи" : "Все записи"}
                </button>
              ) : (
                <span className="eyebrow">ЛИЧНЫЙ РАЗДЕЛ</span>
              )}
              <button
                className="text-button"
                disabled={loading || error?.status === 401}
                onClick={() => setRevision((x) => x + 1)}
              >
                Обновить ↻
              </button>
            </nav>
            <h1 tabIndex={-1} ref={heading}>
              {page.kind === "list"
                ? "Мои записи"
                : page.kind === "pass"
                  ? "Мой пропуск"
                  : "Всё о записи"}
            </h1>
            {page.kind === "list" && (
              <p className="lead">Планы, для которых уже есть место.</p>
            )}
            {loading && (
              <section className="surface state" role="status">
                <span className="spinner" aria-hidden="true" />
                Загружаем ваши данные…
              </section>
            )}
            {error && (
              <section className="surface state" role="alert">
                <h2>
                  {error.status === 401
                    ? "Откройте приложение заново"
                    : "Не получилось загрузить"}
                </h2>
                <p>{error.message}</p>
                {error.status !== 401 && (
                  <button onClick={() => setRevision((x) => x + 1)}>
                    Повторить
                  </button>
                )}
              </section>
            )}
            {!loading && !error && page.kind === "list" && list && (
              <>
                {!list.items.length ? (
                  <section className="surface state">
                    <span className="empty-symbol" aria-hidden="true">
                      ＋
                    </span>
                    <h2>Пока нет записей</h2>
                    <p>
                      Подтвердите участие в чате бота — запись появится здесь.
                      Место в очереди пока не считается записью.
                    </p>
                  </section>
                ) : (
                  <div className="booking-grid">
                    {list.items.map((item) => (
                      <button
                        className="booking-card"
                        key={item.id}
                        onClick={() => setPage({ kind: "detail", id: item.id })}
                      >
                        <span className={`badge ${item.status.toLowerCase()}`}>
                          {labels[item.status]}
                        </span>
                        {item.is_demo && <span className="demo">ДЕМО</span>}
                        <h2>{item.title}</h2>
                        <div className="date">{date(item)}</div>
                        <p>{item.venue}</p>
                        <span className="card-link">
                          Открыть запись <span aria-hidden="true">↗</span>
                        </span>
                      </button>
                    ))}
                  </div>
                )}
                {(offset > 0 || list.has_more) && (
                  <nav aria-label="Страницы записей">
                    <button
                      disabled={offset === 0}
                      onClick={() => setOffset((x) => Math.max(0, x - 20))}
                    >
                      Предыдущие
                    </button>
                    <button
                      disabled={!list.has_more}
                      onClick={() => setOffset((x) => x + 20)}
                    >
                      Следующие
                    </button>
                  </nav>
                )}
              </>
            )}
            {!loading && !error && booking && (
              <section className="surface detail">
                <span className={`badge ${booking.status.toLowerCase()}`}>
                  {labels[booking.status]}
                </span>
                {booking.is_demo && <span className="demo">ДЕМО</span>}
                <h2>{booking.title}</h2>
                <dl>
                  <dt>Когда</dt>
                  <dd>
                    {date(booking)}
                    <small>Время места проведения · {booking.timezone}</small>
                  </dd>
                  <dt>Где</dt>
                  <dd>
                    {booking.venue}
                    <small>{booking.address}</small>
                  </dd>
                </dl>
                {booking.instructions && (
                  <div className="instructions">
                    <h3>Перед встречей</h3>
                    <p>{booking.instructions}</p>
                  </div>
                )}
                {booking.status === "CANCELLED" ? (
                  <p>Эта запись отменена. Участие по ней недоступно.</p>
                ) : booking.status === "EXPIRED" ? (
                  <p>Занятие завершилось. Запись сохранена в истории.</p>
                ) : (
                  <p className="confirmation">
                    Место подтверждено и закреплено за вами.
                  </p>
                )}
                <button
                  onClick={() => setPage({ kind: "pass", id: booking.id })}
                >
                  Мой пропуск
                </button>
              </section>
            )}
            {!loading && !error && pass && (
              <>
                <PassCard pass={pass} />
                {pass.status === "NOT_ISSUED" && (
                  <button onClick={() => void repairPass()}>
                    Получить пропуск
                  </button>
                )}
              </>
            )}
            {page.kind === "list" && error?.status !== 401 && (
              <div className="chat-note">
                <button
                  className="text-button"
                  onClick={() => setCoordinator("")}
                >
                  Вход для координатора →
                </button>
              </div>
            )}
            {bot && (
              <div className="chat-note">
                <p>Очередь, подтверждение и отмена — в чате бота.</p>
                <button className="secondary" onClick={() => openBot(bot)}>
                  Открыть чат в MAX ↗
                </button>
              </div>
            )}
          </>
        )}
      </main>
      <footer>
        Место есть <span>Планы становятся встречами</span>
      </footer>
    </div>
  );
}
