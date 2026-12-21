
# Brasaland - Reporte técnico de telemetría

Última actualización: 21 de diciembre de 2026.

## 1. Objetivo

Este reporte permite analizar la salud técnica y operativa de la aplicación Brasaland a partir de los eventos almacenados en `public.telemetry_events` de Supabase.

Complementa el documento `telemetry-plan.md`. No sustituye las métricas de negocio ni modifica el inventario.

## 2. Endpoint

GET /telemetry/report

El endpoint requiere autenticación mediante un token JWT válido de un usuario activo.

Parámetros opcionales:

- `start_date`: fecha o fecha y hora ISO 8601.
- `end_date`: fecha o fecha y hora ISO 8601.

Si no se proporcionan fechas, se utiliza una ventana de los últimos siete días.

Cuando no se proporciona la fecha final, se utiliza la hora UTC actual redondeada al minuto.

Las fechas sin zona horaria se interpretan como UTC.

El intervalo máximo permitido es de 90 días.

No se permiten fechas finales futuras ni intervalos cuyo inicio sea igual o posterior al final.

La respuesta tiene la estructura:

- `period.from`: inicio del intervalo.
- `period.to`: fin del intervalo.
- `metrics`: métricas técnicas calculadas.

El intervalo es semiabierto: incluye eventos con `timestamp >= start_date` y excluye eventos con `timestamp >= end_date`.

## 3. Métricas implementadas

### 3.1. events_per_day

Pregunta: ¿Cómo evoluciona el volumen de eventos registrados por día?

Agrupa los eventos por fecha UTC y devuelve la cantidad de eventos de cada día.

Permite detectar cambios bruscos de actividad o problemas de instrumentación.

### 3.2. error_rate_by_type

Pregunta: ¿Qué tipos de eventos presentan errores y en qué fechas?

Agrupa los eventos por día UTC y tipo de evento.

Calcula:

- `total_events`: eventos del grupo.
- `error_events`: eventos cuyo nivel es `error`.
- `error_rate`: porcentaje de errores del grupo.

La métrica no representa una tasa global de errores de toda la aplicación.

Una tasa de error del 0 % indica que no se registraron eventos con nivel `error` en el grupo analizado. No garantiza la ausencia de errores en la aplicación.

### 3.3. api_latency_by_endpoint

Pregunta: ¿Qué endpoints presentan mayor latencia media?

Analiza eventos `api_latency_recorded` y agrupa las mediciones válidas por `endpoint_id`.

Calcula:

- `request_count`: número de mediciones válidas.
- `average_latency_ms`: duración media en milisegundos.

Se excluyen:

- Duraciones no numéricas.
- Duraciones negativas.
- Valores infinitos positivos o negativos.
- Valores NaN.
- Identificadores de endpoint ausentes o vacíos.

## 4. Implementación

Las funciones de análisis están en `services/telemetry/analysis.py`.

Cada función:

- Consulta Supabase mediante SQL con parámetros de fecha.
- Convierte las fechas a UTC mediante Pandas.
- Utiliza operaciones de agrupación y agregación de Pandas.
- Devuelve estructuras compatibles con JSON.
- No escribe ni modifica eventos.

El endpoint se encuentra en `services/api/routers/telemetry.py`.

Implementa una caché en memoria con las siguientes características:

- Duración de 60 segundos.
- Capacidad máxima de 100 entradas.
- Identificación mediante el intervalo temporal normalizado.
- Eliminación de entradas caducadas.
- Eliminación de la entrada con vencimiento más próximo cuando se alcanza la capacidad máxima.
- Protección mediante un bloqueo para coordinar el acceso concurrente.

La autenticación es obligatoria incluso cuando el resultado solicitado está disponible en caché.

Las fechas inválidas producen una respuesta HTTP 422.

Los errores de consulta a la base de datos producen HTTP 503.

Se ha comprobado que una petición sin autenticación recibe HTTP 403.

## 5. Evidencia histórica de funcionamiento

El 15 de noviembre de 2026 se verificó el funcionamiento del endpoint contra los eventos almacenados en Supabase.

Una respuesta real del reporte incluyó:

- Eventos diarios: 3 eventos el 11 de noviembre y 661 el 15 de noviembre, para la ventana consultada.
- Latencia de `inventory`: 1 medición, con media de 125 ms.
- Tasas de error de 0 % en los grupos presentes en esa consulta.

Estos valores corresponden a una consulta histórica concreta.

También se verificaron 24 eventos técnicos posteriores a las 22:00 UTC del 15 de noviembre, correspondientes a navegación y carga de páginas del backoffice.

Las páginas observadas incluyeron `login`, `home`, `account_profile` e `incidents`.

Se detectaron eventos duplicados de carga y rutas incorrectas como `login**` e `incidents**`.

Por tanto, el número de eventos no debe interpretarse como número de usuarios o acciones independientes.

### 5.1. Verificación histórica de Supabase

Consulta realizada el 15 de noviembre de 2026.

| Tipo de evento | Nivel | Registros |
|---|---|---:|
| `page_load_completed` | `info` | 454 |
| `page_viewed` | `info` | 232 |
| `api_latency_recorded` | `info` | 1 |
| `inbound_order_created` | `info` | 1 |
| **Total** | | **688** |

El único evento `inbound_order_created` contiene los identificadores `test-order`, `test-product` y `test-location`.

Se considera un registro de prueba y no acredita una transacción de inventario real.

No se encontraron eventos con nivel `error` en esta verificación histórica.

## 6. Recuperación del 21 de diciembre de 2026

El reporte técnico fue recuperado e integrado en la rama `feature/async-tasks`, conservando las funcionalidades restauradas del backend y del backoffice.

Se recuperaron o reforzaron:

- Las funciones de análisis mediante Pandas.
- El endpoint de informes.
- La autenticación obligatoria.
- La validación de fechas.
- El límite temporal de 90 días.
- La capacidad máxima de la caché.
- La exclusión de latencias no finitas.
- Las pruebas automatizadas aisladas.

No se modificó la estructura de la tabla de telemetría ni se eliminaron los registros históricos.

### 6.1. Consulta real autenticada

Se ejecutó mediante Swagger la siguiente consulta:

GET /telemetry/report?start_date=2026-11-11

Intervalo devuelto:

- Inicio: `2026-11-11T00:00:00+00:00`.
- Fin: `2026-12-21T09:09:00+00:00`.

La consulta devolvió correctamente las tres métricas implementadas.

### 6.2. Eventos por día

| Fecha UTC | Eventos |
|---|---:|
| 2026-11-11 | 3 |
| 2026-11-15 | 685 |
| 2026-12-21 | 3 |
| **Total** | **691** |

Se conservaron los 688 eventos históricos y se verificó la presencia de 3 eventos nuevos.

### 6.3. Distribución por tipo de evento

| Tipo de evento | Registros |
|---|---:|
| `page_load_completed` | 456 |
| `page_viewed` | 233 |
| `api_latency_recorded` | 1 |
| `inbound_order_created` | 1 |
| **Total** | **691** |

### 6.4. Errores registrados

| Fecha UTC | Tipo de evento | Total | Errores | Tasa |
|---|---|---:|---:|---:|
| 2026-11-11 | `page_viewed` | 3 | 0 | 0 % |
| 2026-11-15 | `api_latency_recorded` | 1 | 0 | 0 % |
| 2026-11-15 | `inbound_order_created` | 1 | 0 | 0 % |
| 2026-11-15 | `page_load_completed` | 454 | 0 | 0 % |
| 2026-11-15 | `page_viewed` | 229 | 0 | 0 % |
| 2026-12-21 | `page_load_completed` | 2 | 0 | 0 % |
| 2026-12-21 | `page_viewed` | 1 | 0 | 0 % |

No se encontraron eventos con nivel `error` dentro del intervalo consultado.

Este resultado no demuestra que la aplicación esté libre de errores.

### 6.5. Latencia por endpoint

| Endpoint | Mediciones | Latencia media |
|---|---:|---:|
| `inventory` | 1 | 125 ms |

La medición corresponde a un único registro histórico.

No existe todavía una muestra suficiente para evaluar el rendimiento habitual del endpoint.

## 7. Pruebas automatizadas

### 7.1. Resultado histórico

En noviembre de 2026, la suite de pruebas del backend terminó con:

`79 passed in 8.50s`

Comando utilizado entonces:

    python -m pytest services/api/tests -q

Este resultado corresponde a la versión histórica del proyecto y no constituye una verificación de toda la suite actual.

### 7.2. Resultado de la recuperación

El 21 de diciembre de 2026 se ejecutaron conjuntamente las tres suites aisladas recuperadas.

| Suite | Pruebas superadas |
|---|---:|
| Inventario | 11 |
| Recepción y almacenamiento de telemetría | 21 |
| Informes de telemetría | 28 |
| **Total** | **60** |

Comando utilizado:

    python -m pytest services/api/tests/test_inventory.py services/api/tests/test_telemetry.py services/api/tests/test_telemetry_report.py -v

Resultado:

`60 passed, 111 warnings in 2.10s`

Las advertencias corresponden a avisos de obsolescencia de dependencias relacionados con FastAPI, Starlette, AnyIO y Python.

No se produjeron fallos en las pruebas ejecutadas.

Las pruebas del reporte cubren:

- Autenticación obligatoria.
- Estructura de la respuesta.
- Cálculo de las tres métricas.
- Filtros temporales.
- Fechas inválidas y futuras.
- Límite máximo de 90 días.
- Normalización de zonas horarias.
- Intervalo predeterminado de siete días.
- Reutilización y caducidad de la caché.
- Capacidad máxima de la caché.
- Autenticación de resultados almacenados en caché.
- Errores de base de datos.
- Ausencia de eventos.
- Exclusión de latencias inválidas, negativas y no finitas.

Las pruebas utilizan aplicaciones FastAPI aisladas, bases de datos temporales o dependencias simuladas, según la suite.

También se comprobó que `/telemetry/events` y `/telemetry/report` aparecen en el esquema OpenAPI del servidor.

La consulta autenticada mediante Swagger complementa las pruebas automatizadas con una verificación sobre datos reales de Supabase.

## 8. Seguridad e integridad de los datos

El endpoint de informes requiere un usuario activo autenticado.

La consulta de métricas es de solo lectura y no altera los eventos almacenados.

El límite temporal de 90 días y la capacidad máxima de la caché reducen el riesgo de consultas excesivamente amplias y crecimiento ilimitado de memoria.

El receptor de telemetría conserva los identificadores de evento y evita insertar nuevamente registros con el mismo identificador.

La deduplicación por identificador fue comprobada mediante pruebas automatizadas y una petición repetida contra Supabase.

Esto no impide que se generen eventos equivalentes con identificadores diferentes.

## 9. Limitaciones conocidas

- El evento histórico `inbound_order_created` contiene identificadores de prueba y no acredita una operación auténtica de inventario.
- No se ha confirmado todavía un evento de error técnico real almacenado.
- Las mediciones de latencia disponibles son insuficientes para evaluar el rendimiento habitual.
- La instrumentación de latencias de API y eventos de negocio requiere comprobaciones adicionales.
- Los registros históricos incluyen duplicados de carga y nombres de rutas incorrectos.
- La deduplicación por identificador no elimina duplicados semánticos.
- La caché es local al proceso y no se comparte entre instancias del servidor.
- Las tres métricas se calculan mediante consultas independientes y no garantizan una instantánea transaccional común.
- El acceso al informe requiere autenticación, pero todavía no está restringido a roles administrativos específicos.
- El receptor de eventos no requiere autenticación y necesita una revisión de seguridad antes de una exposición pública.
- La suite completa del backend queda pendiente de adaptación y verificación.
- La interfaz visual del informe en el backoffice queda pendiente de recuperación.
- La verificación actual corresponde al backend ejecutado localmente y no acredita una reconstrucción completa del despliegue Docker.

La limitación histórica relativa a las rutas de listado y actualización de incidencias fue resuelta durante la recuperación del backend.

## 10. Conclusión

El reporte técnico de telemetría ha sido recuperado y verificado mediante pruebas automatizadas y una consulta autenticada sobre datos reales de Supabase.

La implementación permite consultar:

- El volumen diario de eventos.
- La proporción de errores por tipo y día.
- La latencia media por endpoint.

Se conservaron los 688 registros históricos y se verificaron 3 registros adicionales, alcanzando un total de 691 eventos en el intervalo consultado.

Las 60 pruebas automatizadas ejecutadas conjuntamente finalizaron correctamente.

La recuperación incorpora autenticación, límites temporales, una caché acotada y validación reforzada de las mediciones de latencia.

La generación y verificación de eventos de negocio auténticos, la instrumentación adicional y la recuperación de la interfaz visual del informe quedan identificadas como tareas pendientes.

Estas limitaciones se documentan explícitamente y no se presentan como requisitos ya verificados.
