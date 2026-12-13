from querelle_common.demo import ALICE, BOB, DEMO_USERS


def test_demo_users_have_distinct_ids_and_usernames():
    assert len({user.id for user in DEMO_USERS}) == len(DEMO_USERS)
    assert len({user.username for user in DEMO_USERS}) == len(DEMO_USERS)


def test_google_sub_is_prefixed_with_demo():
    assert ALICE.google_sub == "demo:alice"
    assert BOB.google_sub == "demo:bob"
