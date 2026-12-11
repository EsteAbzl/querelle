from uuid import uuid4

import pytest

from querelle_common.events.topics import server_id_from_topic, server_topic


def test_server_topic_accepte_uuid_et_str():
    sid = uuid4()
    assert server_topic(sid) == f"server:{sid}"
    assert server_topic(str(sid)) == f"server:{sid}"


def test_server_topic_refuse_id_vide():
    with pytest.raises(ValueError):
        server_topic("")


def test_aller_retour_server_id():
    sid = str(uuid4())
    assert server_id_from_topic(server_topic(sid)) == sid


@pytest.mark.parametrize("topic", ["community", "server:", "autre:123"])
def test_server_id_from_topic_hors_serveur(topic):
    assert server_id_from_topic(topic) is None
