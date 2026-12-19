-- Phase 7 step 1: the registry of real, consenting test recipients. Kept apart from the synthetic customers.
-- Real addresses live only in this database: never in source files, evidence or git.

-- One row per physical person/address. The same address can never be registered twice.
CREATE TABLE delivery.recipients (
    recipient_id     text PRIMARY KEY,
    alias            text        NOT NULL,                     -- the name used in screens and evidence
    channel          text        NOT NULL DEFAULT 'EMAIL' CHECK (channel = 'EMAIL'),
    destination      text        NOT NULL,                     -- the real address, needed to send
    destination_hash text        NOT NULL UNIQUE,              -- SHA-256 of the normalised address (one person, one row)
    consent_status   text        NOT NULL DEFAULT 'PENDING' CHECK (consent_status IN ('PENDING', 'OPTED_IN', 'OPTED_OUT')),
    mode             audit.mode  NOT NULL DEFAULT 'LIVE_TEST' CHECK (mode = 'LIVE_TEST'),
    registered_by    text        NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    trace_id         text        NOT NULL,
    -- Made-up addresses can never be stored, so they can never be sent to (SC16)
    CHECK (destination !~* '@.*\.(test|example|invalid|localhost)$' AND destination !~* '^TEST_PUSH_')
);

-- Which shopping persona (customer group) a person stands in for. One person may have several; limits stay per person (SC17).
CREATE TABLE delivery.personas (
    recipient_id text    NOT NULL REFERENCES delivery.recipients,
    cluster_id   integer NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (recipient_id, cluster_id)
);

-- Every change of consent, kept for good.
CREATE TABLE delivery.consent_log (
    log_id       bigserial PRIMARY KEY,
    recipient_id text        NOT NULL REFERENCES delivery.recipients,
    status       text        NOT NULL CHECK (status IN ('PENDING', 'OPTED_IN', 'OPTED_OUT')),
    how          text        NOT NULL,                         -- for example: registered, confirmation link, opt-out link
    changed_at   timestamptz NOT NULL DEFAULT now(),
    trace_id     text        NOT NULL
);
CREATE TRIGGER trg_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON delivery.consent_log
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();

-- Rules for a recipient row: opting out is final, and the address never changes.
CREATE FUNCTION delivery.guard_recipient() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.consent_status = 'OPTED_OUT' AND NEW.consent_status <> 'OPTED_OUT' THEN
        RAISE EXCEPTION 'recipient % opted out: it cannot be switched back on', OLD.recipient_id;
    END IF;
    IF NEW.destination <> OLD.destination OR NEW.destination_hash <> OLD.destination_hash THEN
        RAISE EXCEPTION 'the address of recipient % cannot be changed', OLD.recipient_id;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_recipient BEFORE UPDATE ON delivery.recipients
FOR EACH ROW EXECUTE FUNCTION delivery.guard_recipient();

-- A send always goes to a registered person.
ALTER TABLE delivery.sends ADD CONSTRAINT fk_sends_recipient FOREIGN KEY (recipient_id) REFERENCES delivery.recipients;
