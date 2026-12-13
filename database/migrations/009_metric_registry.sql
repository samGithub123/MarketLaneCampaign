-- The metrics every experiment is judged by, registered before any outcome exists.
CREATE TABLE experiment.metric_registry (
    metric_id     text PRIMARY KEY,
    role          text NOT NULL CHECK (role IN ('PRIMARY', 'COMPANION', 'GUARDRAIL')),
    definition    text NOT NULL,
    registered_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO experiment.metric_registry (metric_id, role, definition) VALUES
('retained_contribution_per_customer', 'PRIMARY',
 'Sum of order contribution (list value - discount - refund - COGS + recovered COGS - fulfilment - return handling) minus contact costs, divided by all randomized eligible assignments.'),
('retained_purchase_per_customer', 'COMPANION',
 'Share of all randomized eligible assignments with a purchase that is not refunded by maturity.'),
('contribution_guardrail', 'GUARDRAIL',
 'No rollout when treatment contribution per customer is not supported as better than control, even if clicks are higher.');

-- A registered metric cannot be edited afterwards.
CREATE TRIGGER trg_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON experiment.metric_registry
FOR EACH STATEMENT EXECUTE FUNCTION public.reject_change();
