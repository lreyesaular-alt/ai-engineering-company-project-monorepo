-- BrasaLand
-- Migration 002: Inventory waste valuation

BEGIN;

ALTER TABLE public.ingredient_exits
    ADD COLUMN IF NOT EXISTS unit_cost DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS currency VARCHAR,
    ADD COLUMN IF NOT EXISTS cost_reference VARCHAR;

ALTER TABLE public.ingredient_exits
    ADD CONSTRAINT ck_ingredient_exit_unit_cost
    CHECK (
        unit_cost IS NULL
        OR (
            unit_cost > 0
            AND unit_cost < 'Infinity'::DOUBLE PRECISION
        )
    ),

    ADD CONSTRAINT ck_ingredient_exit_currency
    CHECK (
        currency IS NULL
        OR currency IN ('COP', 'USD')
    ),

    ADD CONSTRAINT ck_ingredient_exit_cost_reference
    CHECK (
        cost_reference IS NULL
        OR (
            LENGTH(TRIM(cost_reference)) > 0
            AND LENGTH(cost_reference) <= 255
        )
    ),

    ADD CONSTRAINT ck_ingredient_exit_valuation
    CHECK (
        (
            unit_cost IS NULL
            AND currency IS NULL
            AND cost_reference IS NULL
        )
        OR (
            reason = 'waste'
            AND unit_cost IS NOT NULL
            AND currency IS NOT NULL
            AND cost_reference IS NOT NULL
        )
    );

COMMIT;