from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from querelle_common.events.envelope import Event, InvalidEvent
from querelle_common.logs import request_id_var


def test_aller_retour_json():
    event = Event(type="message.created", data={"id": str(uuid4()), "content": "salut"})
    assert Event.from_json(event.to_json()) == event


def test_valeurs_par_defaut():
    event = Event(type="message.created")
    assert event.version == 1
    assert event.data == {}
    assert event.occurred_at.tzinfo is not None


def test_id_unique():
    assert Event(type="a").id != Event(type="a").id


def test_occurred_at_converti_en_utc():
    paris = timezone(timedelta(hours=1))
    event = Event(type="a", occurred_at=datetime(2026, 12, 15, 20, 0, tzinfo=paris))
    assert event.occurred_at == datetime(2026, 12, 15, 19, 0, tzinfo=timezone.utc)
    assert event.occurred_at.utcoffset() == timedelta(0)


def test_version_absente_vaut_1():
    raw = '{"type": "a", "id": "%s", "occurred_at": "2026-12-15T19:00:00Z", "data": {}}' % uuid4()
    assert Event.from_json(raw).version == 1


def test_json_invalide():
    with pytest.raises(InvalidEvent):
        Event.from_json("ceci n'est pas du json")


def test_type_manquant():
    with pytest.raises(InvalidEvent):
        Event.from_json('{"data": {}}')


def test_date_sans_fuseau_refusee():
    with pytest.raises(InvalidEvent):
        Event.from_json('{"type": "a", "occurred_at": "2026-12-15T19:00:00"}')


def test_request_id_repris_de_la_requete_en_cours():
    token = request_id_var.set("req-1")
    try:
        event = Event(type="a")
    finally:
        request_id_var.reset(token)
    assert event.request_id == "req-1"
    assert Event.from_json(event.to_json()).request_id == "req-1"


def test_request_id_absent_hors_requete():
    assert Event(type="a").request_id is None


def test_evenement_sans_request_id_reste_valide():
    raw = '{"type": "a", "occurred_at": "2026-12-15T19:00:00Z"}'
    assert Event.from_json(raw).request_id is None
