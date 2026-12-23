# EventScale API

API de venta de entradas para eventos: registro y sesiones, administración de usuarios, creación de eventos con sus asientos y compra de entradas. Está hecha con FastAPI, SQLAlchemy asíncrono, PostgreSQL y RabbitMQ.

La parte más interesante es la compra: dos personas no pueden quedarse con el mismo asiento aunque lo pidan a la vez, y el aviso de compra no se pierde si la cola de mensajes está caída.

**Estado:** en desarrollo. No hay pasarela de pago y el envío de correos está simulado: el worker procesa cada compra, pero solo escribe un registro en el log.

- Cliente web: [repositorio](https://github.com/DavidAlarcon1803/portafolio) y [demo](https://portafolio-blond-five-68.vercel.app/). Usa la autenticación y la gestión de usuarios.
- Infraestructura: Railway (API), Neon (PostgreSQL) y CloudAMQP (RabbitMQ).

## Arquitectura

```mermaid
flowchart LR
    Cliente -->|HTTP| API
    API -->|venta y confirmación pendiente| DB[(PostgreSQL)]
    API -->|publica pendientes| Cola[RabbitMQ]
    Cola --> Worker
    Worker -->|marca como enviada| DB
    Cola -.->|tras 3 intentos| Fallidos[Cola de fallidos]
```

| Carpeta | Contenido |
| --- | --- |
| `src/routers` | Rutas HTTP |
| `src/services` | Compra, creación de eventos y confirmaciones |
| `src/models`, `src/schemas` | Tablas y formatos de entrada y salida |
| `src/worker.py` | Proceso que consume la cola |
| `migrations` | Migraciones de Alembic |

## Cómo funciona una compra

1. `POST /tickets/buy/{id}` lee la fila del ticket con `SELECT ... FOR UPDATE`. Si llega otra compra del mismo ticket, espera a que termine la primera y entonces lo encuentra vendido.
2. Se comprueba que el ticket esté disponible y que el evento no haya pasado.
3. En una sola transacción se marca el ticket como vendido y se guarda una fila en `purchase_confirmations`.
4. Después, la API publica en RabbitMQ las confirmaciones pendientes. Si RabbitMQ no responde, siguen en la base de datos y se reintenta cada minuto.
5. El worker procesa el mensaje y anota `sent_at`. Descarta los mensajes repetidos y los de compras que se hayan anulado. Tras tres intentos fallidos lo mueve a la cola `ticket_confirmations.failed`.

Liberar un ticket desde administración usa el mismo bloqueo de fila.

## Ejecutar en local

Hace falta Docker con Compose.

```bash
cp .env.example .env
openssl rand -hex 32        # copia el resultado en SECRET_KEY, dentro de .env
docker compose up --build
```

La API queda en <http://localhost:8000>, la documentación interactiva en <http://localhost:8000/docs> y el panel de RabbitMQ en <http://localhost:15672> (usuario y contraseña `eventscale`). Las migraciones se aplican solas antes de arrancar.

Para crear el primer administrador, o ascender a un usuario que ya existe:

```bash
docker compose exec api python -m src.create_admin correo@ejemplo.com
```

### Desarrollo sin contenedor para la API

Requiere Python 3.14 y [uv](https://docs.astral.sh/uv/). PostgreSQL y RabbitMQ siguen en Docker.

```bash
docker compose up -d db rabbitmq
uv sync
uv run alembic upgrade head
uv run uvicorn src.main:app --reload
uv run python -m src.worker     # en otra terminal
```

## Variables de entorno

| Variable | Obligatoria | Descripción |
| --- | --- | --- |
| `SECRET_KEY` | Sí | Clave para firmar los tokens, de 32 caracteres o más. Sin ella la aplicación no arranca |
| `DATABASE_URL` | Sí | Con el formato `postgresql+asyncpg://usuario:clave@host/base` |
| `RABBITMQ_URL` | Solo el worker | Sin ella, la API funciona y las confirmaciones quedan pendientes |
| `CORS_ORIGINS` | No | Orígenes permitidos, separados por comas. Por defecto, el cliente local y el desplegado |
| `SQL_ECHO` | No | `true` para ver las consultas SQL en los logs |
| `FORWARDED_ALLOW_IPS` | Detrás de un proxy | La lee Uvicorn. Proxies de los que se acepta la IP del cliente; sin ella, el límite de intentos cuenta a todos los visitantes como uno solo |

## Endpoints principales

| Método y ruta | Acceso | Descripción |
| --- | --- | --- |
| `POST /auth/register` | Público | Crear una cuenta |
| `POST /auth/token` | Público | Iniciar sesión (formulario con `username` y `password`) |
| `POST /auth/refresh` | Público | Obtener un access token nuevo con el refresh token |
| `POST /auth/logout` | Usuario | Cerrar la sesión |
| `GET`, `PATCH /users/me` | Usuario | Ver y editar el perfil |
| `POST /users/me/change-password` | Usuario | Cambiar la contraseña; devuelve tokens nuevos |
| `GET /users/` | Admin | Listar y buscar usuarios |
| `PATCH /users/{id}/admin-update` | Admin | Cambiar el rol o activar y desactivar una cuenta |
| `GET /events/` | Público | Próximos eventos |
| `GET /events/{id}/tickets` | Público | Entradas de un evento; admite `?status=available` |
| `POST /events/create` | Admin | Crear un evento con sus entradas |
| `POST /tickets/buy/{id}` | Usuario | Comprar una entrada |
| `GET /tickets/me` | Usuario | Entradas compradas |
| `POST /admin/tickets/{id}/release` | Admin | Anular una compra y liberar el asiento |

## Pruebas

```bash
uv run pytest
uv run ruff check .
```

Por defecto usan SQLite y no necesitan ningún servicio. SQLite ignora `FOR UPDATE`, así que la prueba de compras simultáneas solo se ejecuta con PostgreSQL. Necesita una base desechable, porque las pruebas borran su contenido:

```bash
docker compose exec db createdb -U eventscale eventscale_test
export TEST_DATABASE_URL=postgresql+asyncpg://eventscale:eventscale@localhost:5432/eventscale_test
export TEST_RABBITMQ_URL=amqp://eventscale:eventscale@localhost:5672/   # opcional
uv run pytest
```

En GitHub Actions se ejecutan todas, con PostgreSQL y RabbitMQ.

## Migrar una base que ya existe

Las primeras versiones creaban las tablas al arrancar, sin Alembic. La migración `0001` describe ese esquema y no toca lo que ya exista; la `0002` añade índices y la tabla de confirmaciones, sin modificar columnas. La versión anterior de la API sigue funcionando con la base migrada, por lo que conviene migrar antes de desplegar:

```bash
uv run alembic upgrade head
uv run alembic check        # confirma que la base coincide con los modelos
```

Si un evento tiene asientos repetidos, la `0002` falla y PostgreSQL deshace todos los cambios. La imagen de Docker no migra al arrancar: en un despliegue automático, `alembic upgrade head` debe ejecutarse como paso previo.

## Decisiones y limitaciones

- **Una sesión por usuario.** Los dos tokens llevan el identificador de la sesión, que se guarda en la base de datos. Iniciar sesión de nuevo, cerrarla, cambiar la contraseña o desactivar la cuenta los invalida a ambos.
- **El refresh token no rota.** Vale siete días desde el inicio de sesión. Así dos pestañas pueden renovar a la vez sin cerrarse la sesión una a la otra; a cambio, un token robado sirve hasta que la sesión se cierre o caduque.
- **Fechas en UTC.** La API exige zona horaria al crear un evento y guarda la fecha en UTC.
- **Entrega al menos una vez.** Si el worker cayera justo entre enviar un correo y anotarlo, ese correo se repetiría.
- **Límite de intentos en memoria.** El inicio de sesión y el registro se limitan por IP en cada proceso; con varias réplicas haría falta un almacén compartido.
- **Sin pago ni reserva temporal.** Comprar asigna el asiento de inmediato. El estado `locked` existe en la base, pero no se usa.
- **Sin máximo de entradas por usuario** ni verificación del correo.
- **Precio sin moneda.** Es un número entero y su unidad la decide quien crea el evento.
