--
-- PostgreSQL database dump
--

\restrict tQBKfpIzLgvq1dLGStc1SN4NaLvCzuongzZkf2SZ5OXUhHsrINjmg7ngSeFSrva

-- Dumped from database version 17.12
-- Dumped by pg_dump version 17.12

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: public; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA IF NOT EXISTS public;


--
-- Name: SCHEMA public; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA public IS 'standard public schema';


--
-- Name: reporting; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA reporting;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: async_task_registry; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.async_task_registry (
    task_id uuid NOT NULL,
    owner_id character varying(128) NOT NULL,
    task_name character varying(150) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: dead_letter_tasks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.dead_letter_tasks (
    id integer NOT NULL,
    task_id character varying NOT NULL,
    task_name character varying NOT NULL,
    retry_count integer NOT NULL,
    error text NOT NULL,
    failed_at timestamp with time zone NOT NULL
);


--
-- Name: dead_letter_tasks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.dead_letter_tasks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: dead_letter_tasks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.dead_letter_tasks_id_seq OWNED BY public.dead_letter_tasks.id;


--
-- Name: incidents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.incidents (
    id integer NOT NULL,
    location_id character varying NOT NULL,
    category character varying NOT NULL,
    description character varying NOT NULL,
    reporter_id character varying NOT NULL,
    status character varying NOT NULL,
    satisfaction_score double precision,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: incidents_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.incidents_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: incidents_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.incidents_id_seq OWNED BY public.incidents.id;


--
-- Name: ingredient_entries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ingredient_entries (
    id integer NOT NULL,
    ingredient_id integer NOT NULL,
    quantity double precision NOT NULL,
    supplier_name character varying NOT NULL,
    location_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    user_uuid character varying NOT NULL,
    supplier_id character varying,
    unit_price double precision,
    currency character varying
);


--
-- Name: ingredient_entries_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.ingredient_entries_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ingredient_entries_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.ingredient_entries_id_seq OWNED BY public.ingredient_entries.id;


--
-- Name: ingredient_exits; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ingredient_exits (
    id integer NOT NULL,
    ingredient_id integer NOT NULL,
    quantity double precision NOT NULL,
    reason character varying NOT NULL,
    location_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    user_uuid character varying NOT NULL,
    waste_reason character varying,
    unit_cost double precision,
    currency character varying,
    cost_reference character varying,
    CONSTRAINT ck_ingredient_exit_cost_reference CHECK (((cost_reference IS NULL) OR ((length(TRIM(BOTH FROM cost_reference)) > 0) AND (length((cost_reference)::text) <= 255)))),
    CONSTRAINT ck_ingredient_exit_currency CHECK (((currency IS NULL) OR ((currency)::text = ANY (ARRAY[('COP'::character varying)::text, ('USD'::character varying)::text])))),
    CONSTRAINT ck_ingredient_exit_unit_cost CHECK (((unit_cost IS NULL) OR ((unit_cost > (0)::double precision) AND (unit_cost < 'Infinity'::double precision)))),
    CONSTRAINT ck_ingredient_exit_valuation CHECK ((((unit_cost IS NULL) AND (currency IS NULL) AND (cost_reference IS NULL)) OR (((reason)::text = 'waste'::text) AND (unit_cost IS NOT NULL) AND (currency IS NOT NULL) AND (cost_reference IS NOT NULL))))
);


--
-- Name: ingredient_exits_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.ingredient_exits_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ingredient_exits_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.ingredient_exits_id_seq OWNED BY public.ingredient_exits.id;


--
-- Name: ingredient_price_records; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ingredient_price_records (
    id integer NOT NULL,
    ingredient_id integer NOT NULL,
    supplier_id character varying NOT NULL,
    unit_price double precision NOT NULL,
    currency character varying NOT NULL,
    location_id integer NOT NULL,
    created_at timestamp without time zone DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'::text) NOT NULL,
    CONSTRAINT ck_ingredient_price_currency CHECK (((currency)::text = ANY (ARRAY[('COP'::character varying)::text, ('USD'::character varying)::text]))),
    CONSTRAINT ck_ingredient_price_location CHECK (((location_id >= 1) AND (location_id <= 14))),
    CONSTRAINT ck_ingredient_price_positive CHECK (((unit_price > (0)::double precision) AND (unit_price < 'Infinity'::double precision)))
);


--
-- Name: ingredient_price_records_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.ingredient_price_records ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.ingredient_price_records_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: ingredients; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ingredients (
    id integer NOT NULL,
    name character varying NOT NULL,
    sku character varying NOT NULL,
    unit character varying NOT NULL,
    category character varying NOT NULL,
    country character varying NOT NULL
);


--
-- Name: ingredients_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.ingredients_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ingredients_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.ingredients_id_seq OWNED BY public.ingredients.id;


--
-- Name: inventory_thresholds; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.inventory_thresholds (
    id integer NOT NULL,
    ingredient_id integer NOT NULL,
    location_id integer NOT NULL,
    threshold_quantity double precision NOT NULL,
    CONSTRAINT ck_inventory_threshold_location CHECK (((location_id >= 1) AND (location_id <= 14))),
    CONSTRAINT ck_inventory_threshold_quantity CHECK ((threshold_quantity >= (0)::double precision))
);


--
-- Name: inventory_thresholds_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

ALTER TABLE public.inventory_thresholds ALTER COLUMN id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME public.inventory_thresholds_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: telemetry_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.telemetry_events (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    "timestamp" timestamp with time zone NOT NULL,
    service text NOT NULL,
    event_type text NOT NULL,
    level text DEFAULT 'info'::text,
    value numeric,
    message text,
    tags jsonb DEFAULT '{}'::jsonb
);


--
-- Name: pipeline_runs; Type: TABLE; Schema: reporting; Owner: -
--

CREATE TABLE reporting.pipeline_runs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    pipeline_name text NOT NULL,
    week_start date NOT NULL,
    status text NOT NULL,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone,
    rows_processed integer DEFAULT 0 NOT NULL,
    error_message text,
    CONSTRAINT pipeline_runs_status_check CHECK ((status = ANY (ARRAY['running'::text, 'completed'::text, 'failed'::text])))
);


--
-- Name: weekly_location_performance; Type: TABLE; Schema: reporting; Owner: -
--

CREATE TABLE reporting.weekly_location_performance (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    location_id text NOT NULL,
    country text NOT NULL,
    week_start date NOT NULL,
    total_purchase_cost numeric DEFAULT 0 NOT NULL,
    total_waste_cost numeric DEFAULT 0 NOT NULL,
    waste_ratio numeric DEFAULT 0 NOT NULL,
    stockout_events_count integer DEFAULT 0 NOT NULL,
    price_alert_events_count integer DEFAULT 0 NOT NULL,
    currency text NOT NULL,
    computed_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: dead_letter_tasks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dead_letter_tasks ALTER COLUMN id SET DEFAULT nextval('public.dead_letter_tasks_id_seq'::regclass);


--
-- Name: incidents id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.incidents ALTER COLUMN id SET DEFAULT nextval('public.incidents_id_seq'::regclass);


--
-- Name: ingredient_entries id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_entries ALTER COLUMN id SET DEFAULT nextval('public.ingredient_entries_id_seq'::regclass);


--
-- Name: ingredient_exits id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_exits ALTER COLUMN id SET DEFAULT nextval('public.ingredient_exits_id_seq'::regclass);


--
-- Name: ingredients id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredients ALTER COLUMN id SET DEFAULT nextval('public.ingredients_id_seq'::regclass);


--
-- Name: async_task_registry async_task_registry_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.async_task_registry
    ADD CONSTRAINT async_task_registry_pkey PRIMARY KEY (task_id);


--
-- Name: dead_letter_tasks dead_letter_tasks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.dead_letter_tasks
    ADD CONSTRAINT dead_letter_tasks_pkey PRIMARY KEY (id);


--
-- Name: incidents incidents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.incidents
    ADD CONSTRAINT incidents_pkey PRIMARY KEY (id);


--
-- Name: ingredient_entries ingredient_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_entries
    ADD CONSTRAINT ingredient_entries_pkey PRIMARY KEY (id);


--
-- Name: ingredient_exits ingredient_exits_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_exits
    ADD CONSTRAINT ingredient_exits_pkey PRIMARY KEY (id);


--
-- Name: ingredient_price_records ingredient_price_records_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_price_records
    ADD CONSTRAINT ingredient_price_records_pkey PRIMARY KEY (id);


--
-- Name: ingredients ingredients_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredients
    ADD CONSTRAINT ingredients_pkey PRIMARY KEY (id);


--
-- Name: inventory_thresholds inventory_thresholds_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inventory_thresholds
    ADD CONSTRAINT inventory_thresholds_pkey PRIMARY KEY (id);


--
-- Name: telemetry_events telemetry_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.telemetry_events
    ADD CONSTRAINT telemetry_events_pkey PRIMARY KEY (id);


--
-- Name: inventory_thresholds uq_inventory_threshold_location; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inventory_thresholds
    ADD CONSTRAINT uq_inventory_threshold_location UNIQUE (ingredient_id, location_id);


--
-- Name: pipeline_runs pipeline_runs_pkey; Type: CONSTRAINT; Schema: reporting; Owner: -
--

ALTER TABLE ONLY reporting.pipeline_runs
    ADD CONSTRAINT pipeline_runs_pkey PRIMARY KEY (id);


--
-- Name: weekly_location_performance weekly_location_performance_location_id_week_start_key; Type: CONSTRAINT; Schema: reporting; Owner: -
--

ALTER TABLE ONLY reporting.weekly_location_performance
    ADD CONSTRAINT weekly_location_performance_location_id_week_start_key UNIQUE (location_id, week_start);


--
-- Name: weekly_location_performance weekly_location_performance_pkey; Type: CONSTRAINT; Schema: reporting; Owner: -
--

ALTER TABLE ONLY reporting.weekly_location_performance
    ADD CONSTRAINT weekly_location_performance_pkey PRIMARY KEY (id);


--
-- Name: idx_telemetry_events_event_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_telemetry_events_event_type ON public.telemetry_events USING btree (event_type);


--
-- Name: idx_telemetry_events_tags; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_telemetry_events_tags ON public.telemetry_events USING gin (tags);


--
-- Name: idx_telemetry_events_timestamp; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_telemetry_events_timestamp ON public.telemetry_events USING btree ("timestamp");


--
-- Name: ix_async_task_registry_owner_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_async_task_registry_owner_id ON public.async_task_registry USING btree (owner_id);


--
-- Name: ix_dead_letter_tasks_task_id; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_dead_letter_tasks_task_id ON public.dead_letter_tasks USING btree (task_id);


--
-- Name: ix_ingredient_price_lookup; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ingredient_price_lookup ON public.ingredient_price_records USING btree (ingredient_id, supplier_id, location_id, currency, created_at DESC);


--
-- Name: ix_ingredients_sku; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_ingredients_sku ON public.ingredients USING btree (sku);


--
-- Name: ix_inventory_thresholds_location_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_inventory_thresholds_location_id ON public.inventory_thresholds USING btree (location_id);


--
-- Name: ingredient_entries ingredient_entries_ingredient_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_entries
    ADD CONSTRAINT ingredient_entries_ingredient_id_fkey FOREIGN KEY (ingredient_id) REFERENCES public.ingredients(id);


--
-- Name: ingredient_exits ingredient_exits_ingredient_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_exits
    ADD CONSTRAINT ingredient_exits_ingredient_id_fkey FOREIGN KEY (ingredient_id) REFERENCES public.ingredients(id);


--
-- Name: ingredient_price_records ingredient_price_records_ingredient_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ingredient_price_records
    ADD CONSTRAINT ingredient_price_records_ingredient_id_fkey FOREIGN KEY (ingredient_id) REFERENCES public.ingredients(id);


--
-- Name: inventory_thresholds inventory_thresholds_ingredient_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.inventory_thresholds
    ADD CONSTRAINT inventory_thresholds_ingredient_id_fkey FOREIGN KEY (ingredient_id) REFERENCES public.ingredients(id);


--
-- Name: async_task_registry; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.async_task_registry ENABLE ROW LEVEL SECURITY;

--
-- Name: dead_letter_tasks; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.dead_letter_tasks ENABLE ROW LEVEL SECURITY;

--
-- Name: ingredient_price_records; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.ingredient_price_records ENABLE ROW LEVEL SECURITY;

--
-- Name: inventory_thresholds; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.inventory_thresholds ENABLE ROW LEVEL SECURITY;

--
-- Name: telemetry_events; Type: ROW SECURITY; Schema: public; Owner: -
--

ALTER TABLE public.telemetry_events ENABLE ROW LEVEL SECURITY;

--
-- PostgreSQL database dump complete
--

\unrestrict tQBKfpIzLgvq1dLGStc1SN4NaLvCzuongzZkf2SZ5OXUhHsrINjmg7ngSeFSrva

