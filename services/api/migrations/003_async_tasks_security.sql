BEGIN;

-- Proteger el registro de fallos definitivos.
ALTER TABLE public.dead_letter_tasks
    ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES
    ON TABLE public.dead_letter_tasks
    FROM PUBLIC, anon, authenticated, service_role;

-- Registrar la propiedad de las tareas asincronas.
CREATE TABLE public.async_task_registry (
    task_id UUID PRIMARY KEY,
    owner_id VARCHAR(128) NOT NULL,
    task_name VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_async_task_registry_owner_id
    ON public.async_task_registry (owner_id);

-- Impedir el acceso directo desde los roles publicos.
ALTER TABLE public.async_task_registry
    ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES
    ON TABLE public.async_task_registry
    FROM PUBLIC, anon, authenticated, service_role;

COMMIT;