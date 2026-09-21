import QRCode from "qrcode";
import type { PassShell } from "./api";

export function qrMatrix(token: string) {
  if (!/^[0-9a-f]{32}$/.test(token)) throw new Error("Invalid pass");
  return QRCode.create(token, { errorCorrectionLevel: "M" }).modules;
}
function PassQR({ token }: { token: string }) {
  const matrix = qrMatrix(token);
  let path = "";
  for (let row = 0; row < matrix.size; row++)
    for (let col = 0; col < matrix.size; col++)
      if (matrix.get(row, col)) path += `M${col + 4} ${row + 4}h1v1h-1z`;
  return (
    <svg
      className="pass-qr"
      role="img"
      aria-label="QR-код пропуска"
      viewBox={`0 0 ${matrix.size + 8} ${matrix.size + 8}`}
      shapeRendering="crispEdges"
    >
      <rect width="100%" height="100%" fill="white" />
      <path d={path} fill="black" />
    </svg>
  );
}
export function eventDate(value: string, timezone: string) {
  try {
    return new Intl.DateTimeFormat("ru-RU", {
      day: "numeric",
      month: "long",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: timezone,
    }).format(new Date(value));
  } catch {
    return "Уточните время занятия";
  }
}
export function PassCard({ pass }: { pass: PassShell }) {
  const b = pass.booking;
  const labels = {
    VALID: "Пропуск на занятие",
    NOT_ISSUED: "Пропуск ещё не выдан",
    USED: "Посещение отмечено",
    REVOKED: "Пропуск отозван",
    CLOSED: "Пропуск недействителен",
  };
  const valid =
    pass.status === "VALID" &&
    b.status === "CONFIRMED" &&
    /^[0-9a-f]{32}$/.test(pass.token ?? "") &&
    /^[0-9A-HJKMNP-TV-Z]{10}$/.test(pass.short_code ?? "");
  return (
    <section className="surface pass-card">
      <div className="pass-top">
        <span className="eyebrow">ВАШ ПРОПУСК</span>
        {b.is_demo && <span className="demo">DEMO · данные тестовые</span>}
      </div>
      <h2>{b.title}</h2>
      <p className="date">{eventDate(b.starts_at, b.timezone)}</p>
      <p>
        {b.venue}
        <small>{b.address}</small>
      </p>
      <span className={`badge ${b.status.toLowerCase()}`}>
        {b.status === "CONFIRMED"
          ? "CONFIRMED · Запись подтверждена"
          : b.status === "CANCELLED"
            ? "Запись отменена"
            : "Занятие завершено"}
      </span>
      <h3 className="pass-state">{labels[pass.status]}</h3>
      {valid ? (
        <>
          <PassQR token={pass.token!} />
          <p className="muted">Покажите QR координатору или назовите код</p>
          <p className="short-code" aria-label="Короткий код пропуска">
            {pass.short_code!.slice(0, 5)}-{pass.short_code!.slice(5)}
          </p>
        </>
      ) : (
        <p className="muted">Электронный вход по этому экрану недоступен.</p>
      )}
      {pass.check_in && (
        <p>Отмечено: {eventDate(pass.check_in.checked_at, b.timezone)}</p>
      )}
      {b.instructions && (
        <div className="instructions">
          <h3>Перед встречей</h3>
          <p>{b.instructions}</p>
        </div>
      )}
      <p className="muted">
        Время места проведения · {b.timezone}. Статус проверяется на входе.
      </p>
    </section>
  );
}
