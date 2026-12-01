# Safe Flow Backend

API REST para la gestión de accesos, parqueaderos, residentes y novedades de conjuntos residenciales.

## Stack

- Python 3.14 (el CI usa 3.13)
- Django 5.2 y Django REST Framework 3.18
- drf-spectacular para el esquema OpenAPI y Swagger
- djangorestframework-simplejwt para tokens JWT
- PostgreSQL en Neon mediante `psycopg` 3
- Gunicorn para producción

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

En Windows, activá el entorno con `.venv\Scripts\activate` y copiá la plantilla con `copy .env.example .env`.

## Variables de entorno

Copiá `.env.example` a `.env` y completá los valores. El archivo `.env` está ignorado por Git.

| Variable | Uso |
| --- | --- |
| `DATABASE_URL` | Cadena de conexión a Neon. Obligatoria. |
| `SECRET_KEY` | Clave de Django. Obligatoria cuando `DEBUG=False`. |
| `DEBUG` | `True` solo en desarrollo; por defecto es `False`. |
| `ALLOWED_HOSTS` | Lista separada por comas. Obligatoria cuando `DEBUG=False`. |
| `CORS_ALLOW_ALL_ORIGINS` | Por defecto `False`. Habilitar solo en desarrollo. |
| `CORS_ALLOWED_ORIGINS` | Orígenes permitidos separados por comas. |

Cuando `DEBUG=False` se activan redirección HTTPS, cookies seguras, HSTS y `SECURE_PROXY_SSL_HEADER` para despliegues detrás de proxy.

`CORS_ALLOWED_ORIGINS` debe incluir el origen exacto del frontend con scheme, host y puerto, sin barra final. Los tokens JWT usan `SECRET_KEY`; no requieren otra variable.

## Arranque local

```bash
python manage.py runserver
```

La documentación interactiva queda en `/api/docs/` y el esquema OpenAPI en `/api/schema/`.

## Pruebas

```bash
python manage.py test --settings=config.settings_test --testrunner=config.test_runner.SeedRunner --verbosity 2
```

La suite usa SQLite en memoria: `config/test_schema.py` crea y siembra las 23 tablas porque los modelos son `managed=False`. No conecta con Neon ni genera migraciones.

## Endpoints

CRUD completo (GET, POST, PUT, PATCH, DELETE):

| Prefijo | Recursos |
| --- | --- |
| `/api/` | `vehiculos` |
| `/api/comun/` | `notificaciones`, `notificacion-estados` |
| `/api/usuarios/` | `perfiles` |
| `/api/personas/` | `roles`, `empresas`, `personas`, `administradores`, `guardias`, `residentes` |
| `/api/infraestructura/` | `apartamentos`, `parqueaderos`, `asambleas` |
| `/api/visitas/` | `autorizaciones` |
| `/api/financiero/` | `tarifas` |

Métodos parciales:

| Métodos | Recursos |
| --- | --- |
| GET, POST, PATCH (sin PUT ni DELETE) | `/api/accesos/turnos/`, `/api/accesos/registros-acceso/`, `/api/novedades/solicitudes/` |
| GET, POST (sin PUT, PATCH ni DELETE) | `/api/novedades/incidentes/`, `/api/financiero/pagos/`, `/api/financiero/recaudos/` |

Un verbo no soportado devuelve `405`. Un `DELETE` sobre un registro con dependencias devuelve `409` y el registro no se modifica.

Los listados admiten filtros por query params en vehículos, apartamentos, parqueaderos, turnos, registros de acceso y autorizaciones de visita. Las colecciones se devuelven paginadas: `{"count", "next", "previous", "results"}`. Parámetros: `page` y `page_size` (máximo 100, por defecto 20). Las acciones personalizadas que devuelven colecciones mantienen respuesta de arreglo.

Todos los endpoints requieren `Authorization: Bearer <access>`, excepto `POST /api/usuarios/login/`, `POST /api/token/refresh/`, `GET /api/schema/` y `GET /api/docs/`.

### Permisos por rol

Un usuario autenticado sin permiso sobre el recurso recibe `403`. Un recurso propio o ajeno que no existe para el rol devuelve `404` (el rol Residente solo ve sus propios registros).

| Recursos | Administrador | Guardia | Residente |
| --- | --- | --- | --- |
| `personas/*`, `usuarios/perfiles`, `financiero/*`, `infraestructura/asambleas` | CRUD | Sin acceso | Sin acceso |
| `accesos/turnos` | CRUD | CRUD | Sin acceso |
| `accesos/registros-acceso` | CRUD | CRUD | Lectura de sus propios registros |
| `vehiculos` | CRUD | Lectura | CRUD de sus propios vehículos |
| `visitas/autorizaciones` | CRUD | CRUD | CRUD de sus propias autorizaciones |
| `novedades/incidentes` | GET, POST | GET, POST | Sin acceso |
| `novedades/solicitudes` | GET, POST, PATCH | GET, POST, PATCH | GET y POST propios |
| `infraestructura/apartamentos` | CRUD | Lectura | Lectura de su apartamento |
| `infraestructura/parqueaderos` | CRUD | Lectura | Lectura de sus celdas |
| `comun/notificaciones` | CRUD | CRUD | Lectura de las propias |
| `comun/notificacion-estados` | CRUD | CRUD | Sin acceso |

Al crear un vehículo, una autorización o una solicitud, el Residente no necesita enviar su documento: el servidor lo asigna desde el token. Si intenta enviar el documento de otra persona, responde `403`.

En la base de datos los roles pueden aparecer como `Guarda` y `Propietario`; el backend los normaliza a `Guardia` y `Residente` respectivamente.

### Contactos

Una persona puede tener varios teléfonos y varios correos. La identidad de cada contacto es la pareja `(doc_persona, telefono)` o `(doc_persona, email)`.

| Ruta | Resultado |
| --- | --- |
| `GET`, `POST` `/api/personas/telefonos/` | Lista o crea teléfonos |
| `GET` `/api/personas/telefonos/por-persona/{doc}/` | Teléfonos de una persona |
| `GET`, `DELETE` `/api/personas/telefonos/{doc}/{telefono}/` | Consulta o elimina un teléfono concreto |
| `GET`, `POST` `/api/personas/correos/` | Lista o crea correos |
| `GET` `/api/personas/correos/por-persona/{doc}/` | Correos de una persona |
| `GET`, `DELETE` `/api/personas/correos/{doc}/{email}/` | Consulta o elimina un correo concreto |

Para cambiar un teléfono o correo se elimina el registro y se crea el nuevo; no se admite `PUT` ni `PATCH` sobre la pareja de identidad.

### Acciones de solo lectura

| Ruta | Resultado |
| --- | --- |
| `/api/comun/notificaciones/no-leidas/` | Notificaciones sin leer |
| `/api/comun/notificacion-estados/por-notificacion/{id}/` | Historial de una notificación |
| `/api/usuarios/perfiles/activos/` | Perfiles activos, sin contraseña |
| `/api/personas/personas/por-rol/{id}/` | Personas de un rol |
| `/api/personas/personas/por-empresa/{nit}/` | Personas de una empresa |

### Acciones de escritura

| Ruta | Resultado |
| --- | --- |
| `POST /api/usuarios/login/` | Tokens `access` y `refresh` con datos básicos del perfil |
| `POST /api/token/refresh/` | Renueva el `access` a partir del `refresh` |
| `POST /api/accesos/registros-acceso/ingreso/` | Registra ingreso, reserva la primera celda disponible y la marca como `Ocupado` |
| `POST /api/accesos/registros-acceso/{id}/salida/` | Cierra el registro, marca la salida y libera la celda |
| `POST /api/financiero/pagos/arqueo-turno/` | Compara el recaudo físico con los pagos en efectivo y actualiza el estado del turno |
| `PATCH /api/novedades/solicitudes/{id}/cambiar-estado/` | Actualiza solo `estado_solicitud` |

El login acepta `num_documento` y `contrasenia`. Las acciones responden `400` ante payload inválido; el login responde `401` para credenciales incorrectas y `403` para perfil inactivo. El `access` dura 60 minutos y el `refresh` 7 días.

## Decisiones

- Las tablas ya existen en Neon: los modelos usan `managed=False`, `db_table` exacto y foreign keys con `DO_NOTHING`. No se ejecutan migraciones propias.
- La contraseña de `Perfil` se valida, se hashea con `make_password` y se expone como `write_only`.
- Los endpoints requieren JWT válido (`Authorization: Bearer <access>`), excepto login, refresh, esquema y documentación. La autorización se aplica por rol en `config/permissions.py` y el Residente queda limitado a sus propios registros.
- Cada router define un `root_view_name` propio para evitar nombres duplicados.
- `/admin/` no está ruteado en `config/urls.py`; por eso responde `404` aunque la base tenga las tablas de `django.contrib`.
- Frontend y documentación de arquitectura quedan fuera de este repositorio.

## Despliegue

El `Procfile` inicia la aplicación con Gunicorn. La plataforma debe proveer `PORT` y las variables de entorno indicadas.

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
```

Los archivos estáticos de Swagger requieren servir `STATIC_ROOT` con el servidor o CDN de la plataforma.

## Pendientes

- Ajustar la matriz de permisos cuando el frontend confirme nuevos flujos de Guardia y Residente.
- En autorizaciones de visita, limitar la placa a vehículos propios o del visitante; hoy solo se exige que el vehículo exista.
- El frontend debe enviar `Authorization: Bearer <access>` en cada petición, renovar con `/api/token/refresh/` y consumir las listas paginadas.
