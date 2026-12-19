"""The recipient registry: allowlist, synthetic addresses (SC16), one person per address (SC17), final opt-out (SC15)."""
# The test framework
import pytest
# text() marks a string as SQL
from sqlalchemy import text
# The error raised when the database refuses something
from sqlalchemy.exc import DBAPIError

# Gives each test empty tables
from tests.conftest import clean_slate
# The code being tested
from app.core.config import settings
from app.db.session import engine
from app.modules.campaign_flow import FlowError
from app.modules.delivery import recipients

# Addresses on a reserved demonstration domain; they are never sent to because no provider is involved here
FRIEND = "peer.one@gmail.com"
OTHER = "peer@college.edu"


@pytest.fixture
def conn(monkeypatch):
    """Everything is rolled back, and the allowlist holds two made-up peers."""
    monkeypatch.setattr(settings, "live_recipient_allowlist", f"{FRIEND}, {OTHER}")
    with engine.connect() as connection:
        transaction = connection.begin()
        clean_slate(connection)
        yield connection
        transaction.rollback()


def register(conn, address=FRIEND, cluster=1, alias="Peer 1"):
    return recipients.register(conn, alias, address, cluster, "manager", "trc_test")


def reasons(call):
    with pytest.raises(FlowError) as error:
        call()
    return error.value.reasons


@pytest.mark.parametrize("address", ["shopper0001@marketlane.test", "TEST_PUSH_CU000001", "a@b.example"])
def test_sc16_synthetic_addresses_are_refused(conn, address):
    assert recipients.destination_problems(address) == ["SYNTHETIC_ADDRESS"]
    assert reasons(lambda: register(conn, address)) == ["SYNTHETIC_ADDRESS"]


def test_the_database_refuses_a_synthetic_address_too(conn):
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("INSERT INTO delivery.recipients (recipient_id, alias, destination, destination_hash, registered_by, trace_id) "
                              "VALUES ('R', 'x', 'x@shop.test', 'h', 'm', 't')"))


def test_only_allowlisted_addresses_are_accepted(conn):
    assert reasons(lambda: register(conn, "stranger@gmail.com")) == ["NOT_ALLOWLISTED"]
    assert reasons(lambda: register(conn, "not an address")) == ["INVALID_ADDRESS"]


def test_sc17_two_spellings_of_one_mailbox_are_one_person(conn):
    first = register(conn, FRIEND, 1)
    second = register(conn, "PeerOne+shop@googlemail.com", 4, "Peer 1 again")
    assert second["recipient_id"] == first["recipient_id"] and second["new_person"] is False
    [person] = recipients.list_recipients(conn)
    assert person["personas"] == [1, 4]


def test_addresses_are_masked_in_listings(conn):
    register(conn)
    [person] = recipients.list_recipients(conn)
    assert person["destination"] == "p***@gmail.com" and FRIEND not in str(person)


def test_nothing_may_be_sent_before_confirmation_or_after_opt_out(conn):
    who = register(conn)["recipient_id"]
    assert recipients.send_problems(conn, who) == ["NOT_CONFIRMED"]
    recipients.set_consent(conn, who, "OPTED_IN", "confirmation link", "trc_test")
    assert recipients.send_problems(conn, who) == []
    recipients.set_consent(conn, who, "OPTED_OUT", "opt-out link", "trc_test")
    assert recipients.send_problems(conn, who) == ["OPTED_OUT"]
    # Opting out is final, in the code and in the database
    assert reasons(lambda: recipients.set_consent(conn, who, "OPTED_IN", "again", "t")) == ["OPTED_OUT"]
    with pytest.raises(DBAPIError):
        with conn.begin_nested():
            conn.execute(text("UPDATE delivery.recipients SET consent_status = 'OPTED_IN'"))
    history = conn.execute(text("SELECT status FROM delivery.consent_log ORDER BY log_id")).scalars().all()
    assert history == ["PENDING", "OPTED_IN", "OPTED_OUT"]


def test_removing_from_the_allowlist_blocks_sending(conn, monkeypatch):
    who = register(conn)["recipient_id"]
    recipients.set_consent(conn, who, "OPTED_IN", "confirmation link", "trc_test")
    monkeypatch.setattr(settings, "live_recipient_allowlist", "")
    assert recipients.send_problems(conn, who) == ["NOT_ALLOWLISTED"]
