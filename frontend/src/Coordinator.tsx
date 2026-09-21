import { useEffect, useRef, useState } from "react";
import { ApiError, requestApi } from "./api";
import type { Credentials } from "./bridge";
import { CheckInPage } from "./CheckIn";

type Organization = { id: string; name: string };
type Venue = { id: string; name: string; timezone: string };
type Session = {
  id: string;
  title: string;
  status: string;
  capacity: number;
  confirmed: number;
  waitlisted: number;
  active_offers: number;
  offers_accepted: number;
  offers_expired: number;
  checked_in: number;
  starts_at: string;
  ends_at: string;
  timezone: string;
  venue: string;
  instructions: string;
  is_demo: boolean;
};
type Participant = {
  id: string;
  kind: string;
  booking_status: string | null;
  waitlist_status: string | null;
  checked_at: string | null;
};
type Page<T> = { items: T[]; has_more: boolean };
type View =
  | { kind: "list" }
  | { kind: "create" }
  | { kind: "detail"; id: string }
  | { kind: "check"; id: string };
const labels: Record<string, string> = {
  DRAFT: "Черновик",
  OPEN: "Запись открыта",
  FULL: "Мест нет",
  CANCELLED: "Отменено",
  COMPLETED: "Завершено",
  CONFIRMED: "Записан",
  WAITING: "В очереди",
  OFFERED: "Ждём подтверждения",
};
function when(s: Session) {
  return new Intl.DateTimeFormat("ru-RU", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: s.timezone,
  }).format(new Date(s.starts_at));
}
function errorText(e: unknown) {
  return e instanceof ApiError
    ? e.message
    : "Не удалось выполнить запрос. Попробуйте ещё раз.";
}

export function CoordinatorApp({
  credentials,
  onNavigationLock,
}: {
  credentials: Credentials;
  onNavigationLock?: (locked: boolean) => void;
}) {
  const [organizations, setOrganizations] = useState<Organization[] | null>(
    null,
  );
  const [org, setOrg] = useState("");
  const [view, setView] = useState<View>({ kind: "list" });
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [list, setList] = useState<Page<Session> | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [people, setPeople] = useState<Page<Participant> | null>(null);
  const [venues, setVenues] = useState<Venue[] | null>(null);
  const [dataLoading, setLoading] = useState(false);
  const [orgLoading, setOrgLoading] = useState(true);
  const loading = dataLoading || orgLoading;
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    onNavigationLock?.(busy);
  }, [busy, onNavigationLock]);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState(false);
  const cancelKey = useRef(crypto.randomUUID());
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    const c = new AbortController();
    setOrgLoading(true);
    setError("");
    requestApi<{ items: Organization[] }>(
      "/api/admin/organizations",
      credentials,
      c.signal,
    )
      .then((r) => {
        if (!c.signal.aborted) {
          setOrganizations(r.items);
          setOrg((previous) =>
            r.items.some((o) => o.id === previous)
              ? previous
              : (r.items[0]?.id ?? ""),
          );
        }
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      })
      .finally(() => {
        if (!c.signal.aborted) setOrgLoading(false);
      });
    return () => c.abort();
  }, [credentials, revision]);
  useEffect(() => {
    if (!org || view.kind === "check") return;
    const c = new AbortController();
    setLoading(true);
    setError("");
    setSession(null);
    setPeople(null);
    setList(null);
    setVenues(null);
    const get = <T,>(path: string) =>
      requestApi<T>(path, credentials, c.signal);
    const task =
      view.kind === "list"
        ? get<Page<Session>>(
            `/api/admin/organizations/${org}/sessions?offset=${offset}`,
          ).then((r) => {
            if (!c.signal.aborted) setList(r);
          })
        : view.kind === "create"
          ? get<{ items: Venue[] }>(
              `/api/admin/organizations/${org}/venues`,
            ).then((r) => {
              if (!c.signal.aborted) setVenues(r.items);
            })
          : Promise.all([
              get<Session>(`/api/admin/sessions/${view.id}`),
              get<Page<Participant>>(
                `/api/admin/sessions/${view.id}/participants?offset=${offset}`,
              ),
            ]).then(([s, p]) => {
              if (!c.signal.aborted) {
                setSession(s);
                setPeople(p);
              }
            });
    task
      .catch((e) => {
        if (!c.signal.aborted) setError(errorText(e));
      })
      .finally(() => {
        if (!c.signal.aborted) setLoading(false);
      });
    return () => c.abort();
  }, [org, view, offset, revision, credentials]);
  function go(next: View) {
    setView(next);
    setOffset(0);
    setConfirm(false);
    setError("");
    cancelKey.current = crypto.randomUUID();
  }
  async function mutate(action: "publish" | "cancel") {
    if (view.kind !== "detail" || busy) return;
    setBusy(true);
    setError("");
    try {
      await requestApi(
        `/api/admin/sessions/${view.id}/${action}`,
        credentials,
        new AbortController().signal,
        {},
        action === "cancel"
          ? { "Idempotency-Key": cancelKey.current }
          : undefined,
      );
      if (alive.current) {
        setConfirm(false);
        setRevision((x) => x + 1);
      }
    } catch (e) {
      if (alive.current) setError(errorText(e));
    } finally {
      if (alive.current) setBusy(false);
    }
  }
  const currentPage = view.kind === "list" ? list : people;
  return (
    <section className="coordinator">
      <h1>Координатор</h1>
      {organizations?.length === 0 && (
        <section className="surface">
          <h2>Нет доступа координатора</h2>
          <p>Обратитесь к ответственному за вашу организацию.</p>
        </section>
      )}
      {!!organizations?.length && (
        <nav>
          <label>
            Организация{" "}
            <select
              disabled={busy}
              value={org}
              onChange={(e) => {
                setOrg(e.target.value);
                go({ kind: "list" });
              }}
            >
              {organizations.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </label>
          <button
            className="text-button"
            disabled={busy}
            onClick={() => {
              setRevision((x) => x + 1);
            }}
          >
            Обновить ↻
          </button>
        </nav>
      )}
      {view.kind !== "list" && (
        <button
          className="text-button"
          disabled={busy}
          onClick={() => go({ kind: "list" })}
        >
          ← Все занятия
        </button>
      )}
      {error && (
        <p className="error-note" role="alert">
          {error}{" "}
          <button disabled={busy} onClick={() => setRevision((x) => x + 1)}>
            Обновить данные
          </button>
        </p>
      )}
      {loading && view.kind !== "check" && <p role="status">Загружаем…</p>}
      {!loading && org && view.kind === "list" && list && (
        <>
          <button onClick={() => go({ kind: "create" })}>
            Создать занятие
          </button>
          {!list.items.length && (
            <p className="surface">Занятий пока нет. Создайте первое.</p>
          )}
          <div className="booking-grid">
            {list.items.map((s) => (
              <button
                className="booking-card"
                key={s.id}
                onClick={() => go({ kind: "detail", id: s.id })}
              >
                <span className="badge">{labels[s.status]}</span>
                {s.is_demo && <span className="demo">ДЕМО</span>}
                <h2>{s.title}</h2>
                <p>{when(s)}</p>
                <p>{s.venue}</p>
                <small>
                  Записаны {s.confirmed} / {s.capacity} · Очередь {s.waitlisted}{" "}
                  · Предложения {s.active_offers}
                </small>
              </button>
            ))}
          </div>
        </>
      )}
      {!loading &&
        !error &&
        org &&
        view.kind === "create" &&
        venues !== null && (
          <CreateSession
            key={org}
            credentials={credentials}
            organization={org}
            venues={venues}
            onPending={setBusy}
            onCreated={(id) => go({ kind: "detail", id })}
          />
        )}
      {!loading && view.kind === "detail" && session && (
        <section className="surface detail">
          {session.is_demo && <span className="demo">ДЕМО</span>}
          <span className="badge">{labels[session.status]}</span>
          <h2>{session.title}</h2>
          <p>
            {when(session)} · {session.timezone}
          </p>
          <p>{session.venue}</p>
          <p>{session.instructions}</p>
          <dl className="stats">
            {Object.entries({
              Вместимость: session.capacity,
              Записаны: session.confirmed,
              "В очереди": session.waitlisted,
              "Активные предложения": session.active_offers,
              "Принято предложений": session.offers_accepted,
              "Истекло предложений": session.offers_expired,
              Пришли: session.checked_in,
            }).map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <p>
            <small>
              Очередь включает ожидающих подтверждения. Активное предложение
              резервирует место до обработки истечения.
            </small>
          </p>
          <div className="actions">
            {session.status === "DRAFT" && (
              <button disabled={busy} onClick={() => void mutate("publish")}>
                Опубликовать занятие
              </button>
            )}
            {["OPEN", "FULL"].includes(session.status) && (
              <button
                disabled={busy}
                onClick={() => go({ kind: "check", id: session.id })}
              >
                Проверить пропуск
              </button>
            )}
            {["DRAFT", "OPEN", "FULL"].includes(session.status) && !confirm && (
              <button
                className="danger"
                disabled={busy}
                onClick={() => setConfirm(true)}
              >
                Отменить занятие
              </button>
            )}
          </div>
          {confirm && (
            <section
              className="cancel-confirm"
              role="alertdialog"
              aria-modal="false"
              aria-labelledby="cancel-title"
              aria-describedby="cancel-description"
            >
              <h3 id="cancel-title">Отменить «{session.title}»?</h3>
              <p id="cancel-description">
                Все записи и предложения будут отменены, пропуска станут
                недействительны. Вернуть занятие нельзя.
              </p>
              <div className="actions">
                <button
                  autoFocus
                  className="secondary"
                  disabled={busy}
                  onClick={() => setConfirm(false)}
                >
                  Оставить занятие
                </button>
                <button
                  className="danger"
                  disabled={busy}
                  onClick={() => void mutate("cancel")}
                >
                  Да, отменить занятие
                </button>
              </div>
            </section>
          )}
          <h3>Участие</h3>
          <p>
            <small>
              Записи и активная очередь без персональных данных. Отменённые
              записи сохранены в истории.
            </small>
          </p>
          {!people?.items.length && <p>Участников пока нет.</p>}
          <ul className="participants">
            {people?.items.map((p, i) => (
              <li key={p.id}>
                <span>
                  {p.kind === "booking" ? "Запись" : "Очередь"} {offset + i + 1}
                </span>
                <strong>
                  {p.checked_at
                    ? "Посещение отмечено"
                    : labels[p.booking_status ?? p.waitlist_status ?? ""]}
                </strong>
              </li>
            ))}
          </ul>
        </section>
      )}
      {!loading &&
        (view.kind === "list" || view.kind === "detail") &&
        currentPage &&
        (offset > 0 || currentPage.has_more) && (
          <nav aria-label="Страницы">
            <button
              disabled={!offset || busy}
              onClick={() => setOffset((x) => Math.max(0, x - 20))}
            >
              Предыдущие
            </button>
            <button
              disabled={!currentPage.has_more || busy}
              onClick={() => setOffset((x) => x + 20)}
            >
              Следующие
            </button>
          </nav>
        )}
      {view.kind === "check" && (
        <>
          <button
            className="text-button"
            onClick={() => go({ kind: "detail", id: view.id })}
          >
            ← К занятию
          </button>
          <h2>Проверка пропуска</h2>
          <CheckInPage credentials={credentials} initialSession={view.id} />
        </>
      )}
    </section>
  );
}

function CreateSession({
  credentials,
  organization,
  venues,
  onCreated,
  onPending,
}: {
  credentials: Credentials;
  organization: string;
  venues: Venue[];
  onCreated: (id: string) => void;
  onPending: (pending: boolean) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<Record<string, unknown> | null>(null);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  return (
    <form
      className="surface session-form"
      onSubmit={async (e) => {
        e.preventDefault();
        if (busy) return;
        const fields = new FormData(e.currentTarget);
        setBusy(true);
        setError("");
        try {
          const payload = pending.current ?? {
            id: crypto.randomUUID(),
            title: fields.get("title"),
            venue_id: fields.get("venue"),
            capacity: Number(fields.get("capacity")),
            starts_at: new Date(String(fields.get("start"))).toISOString(),
            ends_at: new Date(String(fields.get("end"))).toISOString(),
            instructions: fields.get("instructions"),
            waitlist_enabled: fields.has("waitlist"),
          };
          pending.current = payload;
          onPending(true);
          const result = await requestApi<{ id: string }>(
            `/api/admin/organizations/${organization}/sessions`,
            credentials,
            new AbortController().signal,
            payload,
          );
          if (alive.current) {
            onPending(false);
            onCreated(result.id);
          }
        } catch (e) {
          if (alive.current) {
            setError(errorText(e));
            if (e instanceof ApiError && e.status >= 400 && e.status < 500) {
              pending.current = null;
              onPending(false);
            }
          }
        } finally {
          if (alive.current) setBusy(false);
        }
      }}
    >
      <h2>Новое занятие</h2>
      <p>Сначала сохраним черновик. Запись откроется после публикации.</p>
      {!venues.length ? (
        <p>
          Нет настроенных площадок. Обратитесь к ответственному за организацию.
        </p>
      ) : (
        <>
          <fieldset disabled={busy || !!pending.current}>
            <label>
              Название
              <input name="title" required maxLength={200} />
            </label>
            <label>
              Площадка
              <select name="venue">
                {venues.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} · {v.timezone}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Вместимость
              <input
                name="capacity"
                type="number"
                min={1}
                max={10000}
                step={1}
                required
                defaultValue={10}
              />
            </label>
            <p>
              <small>
                Ввод времени: {Intl.DateTimeFormat().resolvedOptions().timeZone}{" "}
                (часовой пояс устройства).
              </small>
            </p>
            <label>
              Начало
              <input name="start" type="datetime-local" required />
            </label>
            <label>
              Окончание
              <input name="end" type="datetime-local" required />
            </label>
            <label>
              Инструкция участнику
              <textarea name="instructions" maxLength={2000} />
            </label>
            <label className="checkbox">
              <input type="checkbox" name="waitlist" defaultChecked /> Разрешить
              очередь
            </label>
          </fieldset>
          {error && (
            <p role="alert" className="error-note">
              {error}
              {pending.current &&
                " Результат запроса неизвестен. Повтор отправит те же данные без создания второго занятия."}
            </p>
          )}
          <button disabled={busy}>
            {pending.current ? "Повторить сохранение" : "Сохранить черновик"}
          </button>
        </>
      )}
    </form>
  );
}
