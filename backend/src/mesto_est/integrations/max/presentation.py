from dataclasses import dataclass
from zoneinfo import ZoneInfo

from mesto_est.integrations.max.callbacks import encode


@dataclass(frozen=True)
class Button:
    text: str
    payload: str


@dataclass(frozen=True)
class Card:
    text: str
    buttons: tuple[tuple[Button, ...], ...] = ()

    def body(self) -> dict:
        if not 1 <= len(self.text) <= 4000:
            raise ValueError("Invalid message length")
        if len(self.buttons) > 30 or any(not 1 <= len(row) <= 7 for row in self.buttons):
            raise ValueError("Invalid keyboard layout")
        keyboard = [
            [{"type": "callback", "text": b.text, "payload": b.payload} for b in row]
            for row in self.buttons
        ]
        return {
            "text": self.text,
            "attachments": [{"type": "inline_keyboard", "payload": {"buttons": keyboard}}]
            if keyboard
            else [],
        }


def action_button(text, action, resource_id):
    return Button(text, encode(action, resource_id))


MESSAGES = {
    "AVAILABLE": "Есть свободные места.",
    "FULL": "Мест нет",
    "CLOSED": "Запись на занятие закрыта.",
    "SESSION_CANCELLED": "Занятие отменено.",
    "SESSION_COMPLETED": "Занятие завершено.",
    "BOOKING_CONFIRMED": "Вы записаны. Участие подтверждено.",
    "BOOKING_CANCELLED": "Эта запись отменена.",
    "WAITLIST_WAITING": "Вы в очереди.\nЭто пока НЕ запись.",
    "WAITLIST_LEFT": "Эта запись в очереди закрыта. Для нового участия откройте статус занятия.",
    "WAITLIST_FULFILLED": "Эта очередь завершена. Откройте актуальный статус.",
    "OFFER_EXPIRED": "Время подтверждения закончилось. Можно снова встать в очередь.",
    "OFFER_DECLINED": "Вы отказались от предложенного места.",
    "OFFER_CANCELLED": "Предложение отменено.",
}


def render(view):
    buttons = []
    if view.state == "OFFERED":
        deadline = view.deadline.astimezone(ZoneInfo(view.timezone)).strftime("%H:%M")
        text = (
            "Вы в очереди.\nЭто пока НЕ запись.\nМесто освободилось.\n"
            f"Подтвердите участие до {deadline} ({view.timezone})."
        )
        buttons.append(
            (
                action_button("Подтверждаю", "accept", view.offer_id),
                action_button("Не смогу", "decline", view.offer_id),
            )
        )
    else:
        text = MESSAGES[view.state]
    if view.can_book:
        buttons.append((action_button("Записаться", "book", view.session_id),))
    if view.can_join and not view.can_book:
        buttons.append((action_button("Встать в очередь", "join", view.session_id),))
    if view.can_cancel:
        buttons.append((action_button("Не смогу прийти", "cancel", view.resource_id),))
    if view.state == "WAITLIST_WAITING":
        buttons.append((action_button("Выйти из очереди", "leave", view.resource_id),))
    buttons.append((action_button("Статус", "status", view.session_id),))
    return Card(
        f"{view.title}\n{when(view)} ({view.timezone})\n{view.venue}\n{text}", tuple(buttons)
    )


def when(view):
    return view.starts_at.astimezone(ZoneInfo(view.timezone)).strftime("%d.%m.%Y %H:%M")


def render_list(views):
    """Bounded overview; full details and actions are in individual session cards."""
    lines, buttons = [], []
    for index, view in enumerate(views[:10], 1):
        title = view.title if len(view.title) <= 80 else view.title[:79] + "…"
        venue = view.venue if len(view.venue) <= 60 else view.venue[:59] + "…"
        state = (
            "Есть предложение — откройте занятие для подтверждения."
            if view.state == "OFFERED"
            else MESSAGES[view.state]
        )
        lines.append(f"{index}. {title}\n{when(view)} ({view.timezone}) · {venue}\n{state}")
        buttons.append(
            (
                action_button(
                    f"{index}. {view.title[:40]} · {when(view)}", "status", view.session_id
                ),
            )
        )
    return Card("Мой статус (до 10 последних занятий):\n\n" + "\n\n".join(lines), tuple(buttons))


ERRORS = {
    "NOT_FOUND": "Объект не найден или недоступен.",
    "FORBIDDEN": "Это действие недоступно.",
    "AUTHENTICATION_REQUIRED": "Не удалось подтвердить пользователя.",
    "SESSION_CLOSED": "Участие в этом занятии закрыто.",
    "WAITLIST_DISABLED": "Очередь для этого занятия отключена.",
    "WAITLIST_ACTIVE": "Вы уже участвуете в очереди. Откройте «Статус».",
    "OFFER_EXPIRED": "Время подтверждения закончилось. Откройте «Статус».",
    "OFFER_NOT_ACTIVE": "Предложение больше не активно. Откройте «Статус».",
    "IDEMPOTENCY_CONFLICT": "Кнопка устарела. Откройте «Статус» и используйте новую кнопку.",
    "ALREADY_CHECKED_IN": "Посещение уже отмечено. Отмена недоступна.",
}


def domain_error(code):
    return Card(ERRORS.get(code, "Не удалось выполнить действие. Откройте «Статус»."))
