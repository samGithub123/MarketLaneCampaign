"""The Gmail provider against a pretend mail server: nothing is really sent."""
# The errors Gmail can raise
import smtplib
# Certificate settings
import ssl

# The test framework
import pytest

# The code being tested
from app.core.config import settings
from app.modules.delivery.providers import GmailProvider, RejectedError, RetryableError, UnknownOutcomeError

PEER = "peer.one@gmail.com"


@pytest.fixture(autouse=True)
def allow_peer(monkeypatch):
    monkeypatch.setattr(settings, "live_recipient_allowlist", PEER)


def server(login_error=None, send_error=None, sent=None):
    """A stand-in for smtplib.SMTP_SSL that fails where asked."""
    class Server:
        def __init__(self, host, port, timeout, context):
            # The certificate must be checked before the password is sent
            assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED

        def login(self, address, password):
            assert " " not in password
            if login_error:
                raise login_error

        def send_message(self, message):
            if send_error:
                raise send_error
            sent.append(message)

        def quit(self):
            pass
    return Server


def send(to=PEER, **kwargs):
    return GmailProvider("sender@gmail.com", "abcd efgh", server(**kwargs)).send(to, "Subject", "Body", "key")


def test_an_accepted_message_returns_its_id():
    sent = []
    message_id = send(sent=sent)
    assert sent[0]["To"] == PEER and sent[0]["Message-ID"] == message_id


@pytest.mark.parametrize("problem, expected", [
    ({"login_error": smtplib.SMTPAuthenticationError(535, b"bad")}, RetryableError),
    ({"send_error": smtplib.SMTPDataError(451, b"later")}, RetryableError),
    ({"send_error": smtplib.SMTPRecipientsRefused({PEER: (550, b"no " + PEER.encode())})}, RejectedError),
    ({"send_error": smtplib.SMTPServerDisconnected("gone")}, UnknownOutcomeError),
    ({"send_error": TimeoutError("slow")}, UnknownOutcomeError),
])
def test_failures_are_classified_and_never_name_the_address(problem, expected):
    with pytest.raises(expected) as error:
        send(**problem)
    assert PEER not in str(error.value)


def test_sc16_a_synthetic_or_unlisted_address_is_refused_before_connecting():
    for to in ("user001@example.test", "stranger@gmail.com"):
        with pytest.raises(RejectedError):
            send(to, login_error=AssertionError("must not connect"))
