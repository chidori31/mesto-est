from sqlalchemy.exc import SQLAlchemyError

from mesto_est.integrations.max.callbacks import InvalidButton, decode, start_session
from mesto_est.integrations.max.client import MaxApiError
from mesto_est.integrations.max.ports import BotTransport, ParticipationGateway
from mesto_est.integrations.max.presentation import Card, domain_error, render, render_list
from mesto_est.logging import log_event
from mesto_est.participation.contracts import Action, Command, DomainError

MUTATIONS = {
    "book": Action.BOOK_SESSION,
    "join": Action.JOIN_WAITLIST,
    "leave": Action.LEAVE_WAITLIST,
    "accept": Action.ACCEPT_OFFER,
    "decline": Action.DECLINE_OFFER,
    "cancel": Action.CANCEL_BOOKING,
}


class BackendUnavailable(Exception):
    def __init__(self):
        super().__init__("BACKEND_UNAVAILABLE")


class BotHandler:
    """Routes transport actions. All mutation rules are owned by the domain service."""

    def __init__(self, gateway: ParticipationGateway, transport: BotTransport):
        self.gateway, self.transport = gateway, transport

    async def handle(self, event):
        try:
            card = await self.prepare(event)
        except (SQLAlchemyError, OSError, TimeoutError):
            log_event("max_backend_failed")
            await self._reply(
                event,
                Card(
                    "Не удалось проверить результат. Отправьте /status или повторите действие."
                    " Не считайте участие подтверждённым без статуса записи."
                ),
            )
            raise BackendUnavailable from None
        if card is not None:
            await self._reply(event, card)

    async def prepare(self, event):
        """Prepare a response without network IO; suitable for a caller-owned inbox UoW."""
        try:
            return await self._route(event)
        except InvalidButton:
            return Card(
                "Кнопка или ссылка устарела. Отправьте /status или откройте новую ссылку занятия."
            )
        except DomainError as exc:
            return domain_error(exc.code)

    async def _route(self, event):
        if event.kind == "bot_stopped":
            await self.gateway.stop(event.user_id)
            return None
        actor = await self.gateway.actor(event.user_id, started=event.kind == "bot_started")
        if event.kind == "message_callback":
            button = decode(event.payload)
            if button.action == "status":
                return render(await self.gateway.session(actor, button.resource_id))
            result = await self.gateway.execute(
                Command(MUTATIONS[button.action], actor, button.resource_id, button.command_id)
            )
            view = await self.gateway.resource(actor, result.resource_type, result.resource_id)
            card = render(view)
            if result.code == "NO_CAPACITY":
                card = Card("Запись не создана.\n" + card.text, card.buttons)
            return card
        text = event.payload or ""
        if event.kind == "bot_started" and text:
            return render(await self.gateway.session(actor, start_session(text)))
        if text.startswith("/start "):
            return render(await self.gateway.session(actor, start_session(text[7:].strip())))
        if event.kind == "bot_started" or text.strip().lower() in {
            "/start",
            "/status",
            "/my",
            "статус",
        }:
            views = await self.gateway.mine(actor)
            if not views:
                return Card(
                    "У вас пока нет записей или очередей. Откройте ссылку конкретного занятия."
                )
            return render_list(views)
        return Card("Отправьте /status, чтобы узнать свой статус, или откройте ссылку занятия.")

    async def _reply(self, event, card):
        if event.callback_id and event.can_edit:
            try:
                await self.transport.answer(event.callback_id, card)
                return
            except MaxApiError as exc:
                if exc.retryable or (
                    exc.code != "MAX_REJECTED" and exc.status not in {400, 404, 405}
                ):
                    raise
        await self.transport.send(event.user_id, card)
