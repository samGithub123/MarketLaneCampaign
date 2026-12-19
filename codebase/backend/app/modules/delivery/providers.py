"""Email providers behind one small interface, so the dispatcher does not care which one is used.

send() returns the provider's message ID when the provider ACCEPTS the message. Acceptance does not mean it
was delivered or read. It raises one of three errors, which decide what the dispatcher may do next.
"""
# Talks to Gmail's mail server
import smtplib
# Checks that the server really is Gmail
import ssl
# Makes pretend message IDs
import uuid
# Builds the email
from email.message import EmailMessage
from email.utils import make_msgid

# The allowlist check, repeated just before a real send
from app.modules.delivery.recipients import destination_problems


class RetryableError(Exception):
    """The provider definitely did NOT take the message: safe to try again."""


class RejectedError(Exception):
    """The provider refused for good (bad address, blocked): never try again."""


class UnknownOutcomeError(Exception):
    """We cannot tell whether it was sent (for example a timeout): never resend automatically."""


class FixtureProvider:
    """A pretend provider for tests and rehearsals. Nothing leaves the computer."""
    name = "fixture"
    # A nominal cost per message, to exercise the budget
    cost_per_send_inr = 0.08

    def __init__(self, outcomes=()):
        # What to do on each call: None = accept, or an exception to raise; accepts when the list runs out
        self.outcomes, self.sent = list(outcomes), []

    def send(self, to: str, subject: str, body: str, idempotency_key: str) -> str:
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if outcome is not None:
            raise outcome
        self.sent.append({"to": to, "subject": subject, "body": body, "key": idempotency_key})
        return f"FIXTURE-{uuid.uuid4().hex[:12]}"


def error_for(code: int) -> Exception:
    # The server answered, so the message was not taken: 4xx is temporary, 5xx is permanent
    return (RetryableError if 400 <= code < 500 else RejectedError)(f"smtp {code}")


class GmailProvider:
    """Real email through Gmail. Gmail reports only that it ACCEPTED a message, never delivery or opening.

    Error texts carry codes only, because the server's own messages can contain the address.
    """
    name = "gmail"
    # A personal Gmail account costs nothing per message
    cost_per_send_inr = 0.0

    def __init__(self, address: str, app_password: str, smtp=smtplib.SMTP_SSL):
        # Google shows app passwords in groups of four; the spaces are not part of it
        self.address, self.password, self.smtp = address, app_password.replace(" ", ""), smtp

    def connect(self):
        # An encrypted connection that verifies the server's certificate, then sign in
        server = self.smtp("smtp.gmail.com", 465, timeout=30, context=ssl.create_default_context())
        server.login(self.address, self.password)
        return server

    def close(self, server) -> None:
        # A problem while hanging up must not change the result of the send
        try:
            server.quit()
        except (smtplib.SMTPException, OSError):
            pass

    def check(self) -> None:
        """Sign in and out again, without sending."""
        try:
            self.close(self.connect())
        except (smtplib.SMTPException, OSError) as problem:
            raise RetryableError(f"could not sign in ({type(problem).__name__}): check GMAIL_ADDRESS and the 16-letter app password")

    def send(self, to: str, subject: str, body: str, idempotency_key: str) -> str:
        # Last line of defence: never contact an address that is made up or not allowlisted
        if destination_problems(to):
            raise RejectedError("destination not allowed")
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = self.address, to, subject
        # Our own ID, so the message can be found again in the mailbox
        message["Message-ID"] = make_msgid(domain="marketlane.local")
        message.set_content(body)
        try:
            server = self.connect()
        except (smtplib.SMTPException, OSError) as problem:
            # Nothing was handed over yet, so trying again is safe
            raise RetryableError(f"could not sign in ({type(problem).__name__})")
        try:
            server.send_message(message)
        except smtplib.SMTPRecipientsRefused as problem:
            raise error_for(next(iter(problem.recipients.values()))[0])
        except smtplib.SMTPResponseException as problem:
            raise error_for(problem.smtp_code)
        except (smtplib.SMTPException, OSError) as problem:
            # The connection broke while sending: Gmail may or may not have it
            raise UnknownOutcomeError(f"connection lost ({type(problem).__name__})")
        finally:
            self.close(server)
        return message["Message-ID"]
