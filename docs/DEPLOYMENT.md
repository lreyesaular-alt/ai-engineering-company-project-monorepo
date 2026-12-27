# BrasaLand - Despliegue independiente

## Requisitos

- Git.
- Docker Desktop con Docker Compose v2.
- PowerShell.

## Configuracion inicial

Desde la raiz del repositorio:

```powershell
if (-not (Test-Path .env.standalone)) {
    $config = Get-Content .env.example -Raw
    foreach ($placeholder in @("replace_with_generated_password", "replace_with_generated_secret")) {
        while ($config.Contains($placeholder)) {
            $secret = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
            $position = $config.IndexOf($placeholder)
            $config = $config.Remove($position, $placeholder.Length).Insert($position, $secret)
        }
    }
    Set-Content .env.standalone $config -Encoding ascii
}
```

No publicar ni compartir el archivo .env.standalone.

## Arranque

```powershell
docker compose --env-file .env.standalone -p brasaland-standalone -f docker-compose.standalone.yml up -d --build --wait --wait-timeout 180
```

## Acceso local

- Web publica: http://127.0.0.1:3006
- Brasa Points: http://127.0.0.1:3006/application.html
- Backoffice: http://127.0.0.1:3005
- Registro: http://127.0.0.1:3005/register
- API: http://127.0.0.1:8005
- Swagger: http://127.0.0.1:8005/docs
- Health: http://127.0.0.1:8005/api/health

Crear una cuenta de prueba con credenciales ficticias.

## Arquitectura

- PostgreSQL 17: inventario, incidencias, telemetria, informes y tareas.
- Redis 7: broker y resultados de Celery.
- FastAPI: autenticacion y operaciones de negocio.
- Celery: procesamiento asincrono.
- Next.js: backoffice.
- Nginx sin privilegios: web publica estatica.

PostgreSQL y Redis no publican puertos al host.
La API utiliza un usuario de base de datos sin privilegios administrativos.

## Verificacion

```powershell
docker compose --env-file .env.standalone -p brasaland-standalone -f docker-compose.standalone.yml ps
Invoke-RestMethod http://127.0.0.1:8005/api/health
```

## Persistencia y parada

```powershell
docker compose --env-file .env.standalone -p brasaland-standalone -f docker-compose.standalone.yml stop
```

Los volumenes conservan la base de datos, Redis, usuarios, perfiles y almacenamiento de tareas.

No ejecutar down -v si se desea conservar los datos.

## Estado de validacion

- 291 pruebas automatizadas superadas.
- 5 pruebas de PostgreSQL real incluidas.
- Registro, login, perfiles e inventario verificados.
- Incidencias e informes semanales verificados.
- Procesamiento CSV exitoso y fallido verificado.
- Limpieza de archivos temporales y DLQ verificadas.

## Limitaciones

Este despliegue esta destinado al desarrollo local, no a produccion.
La autenticacion utiliza TinyDB.
Los limites de peticiones son por proceso.
Se requieren copias de seguridad, HTTPS y controles adicionales para produccion.
La web publica recupera los tres archivos originales del Hito 1 (commit 6d88c53 del repositorio ai-engineering-company-project).
Depende del CDN de Tailwind y de una imagen externa de Unsplash.
Brasa Points simula el registro: no persiste datos ni envia correos.
La validacion completa del formulario queda pendiente.


## Programacion semanal

El entorno standalone incluye siete servicios: PostgreSQL, Redis,
FastAPI, Celery worker, Celery Beat, backoffice y website.

Beat programa el ETL cada lunes a las 06:00 UTC y conserva su estado
en el volumen beat_data. No requiere credenciales PostgreSQL.

Mantener una sola instancia del programador. No eliminar los volumenes
persistentes. La programacion esta habilitada en standalone, no en
los entornos historicos.

Consultar su estado:

    docker compose --env-file .env.standalone -p brasaland-standalone -f docker-compose.standalone.yml logs --tail 30 beat

El arranque y el horario se han verificado; queda pendiente confirmar
la primera ejecucion automatica real.


## Recuperacion de la web publica

- Los tres archivos recuperados coinciden con los originales mediante SHA256.
- API, login, portada, formulario y JavaScript responden HTTP 200.
- Los siete contenedores permanecen activos.
- Portada y controles del formulario comprobados visualmente.
- Pendiente: pruebas completas de envio y validacion del formulario.

## Copias de seguridad

Se han realizado respaldos locales fuera del repositorio de PostgreSQL,
Redis, autenticacion, perfiles, uploads, Beat y configuracion standalone.

Se verificaron la lectura completa del dump PostgreSQL y el checksum RDB.
Las copias se realizaron con los servicios activos: no constituyen una
instantanea global simultanea. Falta probar la restauracion completa
en un entorno aislado.

Mantener las copias privadas y nunca publicar credenciales en Git.
