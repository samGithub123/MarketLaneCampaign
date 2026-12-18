-- Phase 3 step 4: the people who can sign in. Passwords are stored only as salted hashes.
CREATE TABLE public.app_users (
    username      text PRIMARY KEY,
    role          text        NOT NULL CHECK (role IN ('viewer', 'analyst', 'manager', 'approver')),
    password_hash text        NOT NULL,            -- never the password itself
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
