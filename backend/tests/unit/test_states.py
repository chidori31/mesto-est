import importlib

import pytest


@pytest.mark.parametrize(
    "kind,edges",
    [
        ("BookingStatus", {("CONFIRMED", "CANCELLED")}),
        (
            "WaitlistStatus",
            {
                ("WAITING", "OFFERED"),
                ("WAITING", "LEFT"),
                ("OFFERED", "FULFILLED"),
                ("OFFERED", "LEFT"),
            },
        ),
        (
            "OfferStatus",
            {
                ("ACTIVE", "ACCEPTED"),
                ("ACTIVE", "DECLINED"),
                ("ACTIVE", "EXPIRED"),
                ("ACTIVE", "CANCELLED"),
            },
        ),
        (
            "SessionStatus",
            {
                ("DRAFT", "OPEN"),
                ("DRAFT", "CANCELLED"),
                ("OPEN", "FULL"),
                ("FULL", "OPEN"),
                ("OPEN", "CANCELLED"),
                ("FULL", "CANCELLED"),
                ("OPEN", "COMPLETED"),
                ("FULL", "COMPLETED"),
            },
        ),
    ],
)
def test_only_architecture_edges_are_allowed(kind, edges):
    states = importlib.import_module("mesto_est.participation.states")
    enum = getattr(states, kind)
    assert {value.value for value in enum} == {node for edge in edges for node in edge}
    for source in enum:
        for target in enum:
            if (source.value, target.value) in edges:
                assert states.transition(source, target) is target
            else:
                with pytest.raises(states.InvalidTransition):
                    states.transition(source, target)


def test_states_of_different_aggregates_cannot_be_mixed():
    states = importlib.import_module("mesto_est.participation.states")
    with pytest.raises(states.InvalidTransition):
        states.transition(states.BookingStatus.CONFIRMED, states.OfferStatus.CANCELLED)
