BEGIN;

CREATE ROLE brasaland_app NOLOGIN;

REVOKE ALL ON SCHEMA public, reporting FROM PUBLIC;

GRANT USAGE ON SCHEMA public, reporting TO brasaland_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA public, reporting
TO brasaland_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public, reporting
TO brasaland_app;

CREATE POLICY app_access ON public.async_task_registry
FOR ALL TO brasaland_app USING (true) WITH CHECK (true);

CREATE POLICY app_access ON public.dead_letter_tasks
FOR ALL TO brasaland_app USING (true) WITH CHECK (true);

CREATE POLICY app_access ON public.ingredient_price_records
FOR ALL TO brasaland_app USING (true) WITH CHECK (true);

CREATE POLICY app_access ON public.inventory_thresholds
FOR ALL TO brasaland_app USING (true) WITH CHECK (true);

CREATE POLICY app_access ON public.telemetry_events
FOR ALL TO brasaland_app USING (true) WITH CHECK (true);

COMMIT;
