import json

import httpx
import pytest
from pydantic import SecretStr


def test_callback_identity_is_clicker_and_deleted_message_is_supported():
    from mesto_est.integrations.max.schemas import parse_update

    event = parse_update(
        {
            "update_type": "message_callback",
            "timestamp": 1000,
            "callback": {
                "timestamp": 999,
                "callback_id": "keyboard-id",
                "payload": "old-button",
                "user": {"user_id": 42, "first_name": "Ignored"},
            },
            "message": None,
        }
    )
    assert event.user_id == 42 and event.callback_id == "keyboard-id"
    assert event.payload == "old-button" and not event.can_edit
    assert "first_name" not in event.model_dump_json()


@pytest.mark.parametrize("user_id", [True, "42", 0, -1, 2**63])
def test_untrusted_identity_types_are_rejected(user_id):
    from mesto_est.integrations.max.schemas import InvalidUpdate, parse_update

    with pytest.raises(InvalidUpdate):
        parse_update(
            {
                "update_type": "bot_started",
                "timestamp": 1,
                "chat_id": 22,
                "user": {"user_id": user_id},
            }
        )


def test_group_messages_unknown_events_and_bot_echo_are_ignored():
    from mesto_est.integrations.max.schemas import parse_update

    assert parse_update({"update_type": "future_event", "timestamp": 1}) is None
    assert (
        parse_update(
            {
                "update_type": "message_created",
                "timestamp": 1,
                "message": {
                    "sender": {"user_id": 42},
                    "recipient": {"chat_type": "chat", "chat_id": 3},
                    "body": {"mid": "m1", "text": "/status"},
                },
            }
        )
        is None
    )
    assert (
        parse_update(
            {
                "update_type": "bot_started",
                "timestamp": 1,
                "chat_id": 22,
                "user": {"user_id": 42, "is_bot": True},
            }
        )
        is None
    )


def test_message_sender_is_actor_and_profile_is_not_retained():
    from mesto_est.integrations.max.schemas import parse_update

    event = parse_update(
        {
            "update_type": "message_created",
            "timestamp": 1,
            "message": {
                "sender": {"user_id": 42, "username": "private-name"},
                "recipient": {"chat_type": "dialog", "user_id": 999},
                "body": {"mid": "m1", "text": "/status", "attachments": [{"private": "data"}]},
            },
        }
    )
    assert event.user_id == 42 and event.payload == "/status"
    assert "private" not in event.model_dump_json()


class NoWait:
    async def acquire(self):
        pass


async def test_max_client_uses_current_host_header_and_documented_keyboard_shape():
    from mesto_est.integrations.max.client import MaxBotClient
    from mesto_est.integrations.max.presentation import Button, Card

    def api(request):
        assert request.url.host == "platform-api2.max.ru"
        assert request.url.path == "/messages" and request.url.params["user_id"] == "42"
        assert request.headers["Authorization"] == "test-token-canary"
        assert "access_token" not in request.url.params
        assert json.loads(request.content) == {
            "text": "Мест нет",
            "attachments": [
                {
                    "type": "inline_keyboard",
                    "payload": {
                        "buttons": [
                            [{"type": "callback", "text": "Встать в очередь", "payload": "test"}]
                        ]
                    },
                }
            ],
        }
        return httpx.Response(200, json={"message": {"body": {"mid": "max-mid-1"}}})

    async with MaxBotClient(
        SecretStr("test-token-canary"), transport=httpx.MockTransport(api), limiter=NoWait()
    ) as client:
        assert (
            await client.send(42, Card("Мест нет", ((Button("Встать в очередь", "test"),),)))
            == "max-mid-1"
        )


async def test_callback_answer_checks_success_and_never_assumes_http200_is_success():
    from mesto_est.integrations.max.client import MaxApiError, MaxBotClient
    from mesto_est.integrations.max.presentation import Card

    def api(request):
        assert request.url.path == "/answers"
        assert request.url.params["callback_id"] == "keyboard-id"
        assert json.loads(request.content) == {
            "message": {"text": "Вы записаны", "attachments": []}
        }
        return httpx.Response(200, json={"success": False, "message": "private-upstream-canary"})

    async with MaxBotClient(
        SecretStr("test-token"), transport=httpx.MockTransport(api), limiter=NoWait()
    ) as client:
        with pytest.raises(MaxApiError) as exc:
            await client.answer("keyboard-id", Card("Вы записаны"))
        assert exc.value.code == "MAX_REJECTED" and not exc.value.retryable
        assert "private-upstream-canary" not in str(exc.value)


@pytest.mark.parametrize("status,retryable", [(401, False), (429, True), (503, True)])
async def test_api_errors_are_classified_without_auto_retry(status, retryable):
    from mesto_est.integrations.max.client import MaxApiError, MaxBotClient
    from mesto_est.integrations.max.presentation import Card

    requests = []

    def api(request):
        requests.append(request)
        return httpx.Response(status, text="secret-response-canary")

    async with MaxBotClient(
        SecretStr("token"), transport=httpx.MockTransport(api), limiter=NoWait()
    ) as client:
        with pytest.raises(MaxApiError) as exc:
            await client.send(42, Card("Статус"))
        assert exc.value.retryable == retryable and len(requests) == 1
        assert "secret-response-canary" not in str(exc.value)


@pytest.mark.parametrize("response", ["invalid-json", {"message": {}}, {"success": False}])
async def test_malformed_success_response_is_not_reported_as_delivered(response, caplog):
    from mesto_est.integrations.max.client import MaxApiError, MaxBotClient
    from mesto_est.integrations.max.presentation import Card

    caplog.set_level("INFO", logger="mesto_est")

    def api(request):
        return (
            httpx.Response(200, json=response)
            if isinstance(response, dict)
            else httpx.Response(200, text=response)
        )

    async with MaxBotClient(
        SecretStr("token"), transport=httpx.MockTransport(api), limiter=NoWait()
    ) as client:
        with pytest.raises(MaxApiError):
            await client.send(42, Card("Статус"))
    assert not any(
        getattr(record, "outcome", None) in {"SUCCESS", "SENT"} for record in caplog.records
    )


async def test_network_timeout_preserves_unknown_outcome_without_automatic_resend():
    from mesto_est.integrations.max.client import MaxApiError, MaxBotClient
    from mesto_est.integrations.max.presentation import Card

    calls = []

    def api(request):
        calls.append(request)
        raise httpx.ReadTimeout("token-canary", request=request)

    async with MaxBotClient(
        SecretStr("token"), transport=httpx.MockTransport(api), limiter=NoWait()
    ) as client:
        with pytest.raises(MaxApiError) as exc:
            await client.send(42, Card("Статус"))
        assert exc.value.retryable and len(calls) == 1
        assert str(exc.value) == "MAX_TRANSPORT_ERROR"
