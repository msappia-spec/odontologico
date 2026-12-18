# Documentación Técnica — Franciosi Odontología

> **Documento de arquitectura, módulos y base de datos**
>
> Relevamiento: **05/11/2026** · Versión de la aplicación: **1.0.0**
>
> Alcance: código fuente completo del repositorio `c:\Sistema\Odontologico`
> (backend FastAPI, frontend estático, scripts, migraciones y pruebas).
>
> Fuente de verdad: los modelos SQLAlchemy, los servicios, los routers y
> `app/db/migraciones.py`. Cuando una descripción del README y el código
> difieren, este documento sigue el código.

---

## 0. Resumen ejecutivo

**Franciosi Odontología** es un sistema de gestión para un consultorio
odontológico. Cubre siete módulos funcionales:

| Módulo | Función |
|---|---|
| **1. Turnos y WhatsApp** | Doctores, pacientes, agenda semanal, turnos, recordatorios, webhook y FAQ Bot. |
| **2. Historia clínica** | Ficha única por paciente, evoluciones inmutables y archivos adjuntos. |
| **3. Facturación y caja** | Prestaciones, aranceles por obra social, cierre de visitas, caja por medio de pago, liquidaciones y PDF. |
| **4. Anamnesis** | Ficha pública de salud previa a la consulta, con token HMAC. |
| **5. Cuenta corriente y financiación** | Saldo del paciente, libro mayor de débitos/créditos, planes de cuotas con entrega inicial y pagos con su medio. |
| **6. Proveedores y cuentas por pagar** | Mecánicos dentales, insumos y servicios/impuestos: facturas recibidas, pagos (efectivo/transferencia/tarjeta) y saldo con cada acreedor. |
| **7. Portal público de turnos** | Página `/reservar` sin login de empleado: disponibilidad, alta/actualización del paciente, reserva con control de concurrencia y cancelación. |

**Stack:** Python 3.14, FastAPI 0.143, SQLAlchemy 2.1, Pydantic 2.14,
SQLite (desarrollo) / PostgreSQL (producción), frontend HTML + CSS + JavaScript
vanilla, despliegue en Vercel.

**Base de datos:** 31 tablas, 31 entidades ORM principales y 12 enumeraciones de
dominio. La tabla `usuarios` guarda las credenciales del panel (hash bcrypt, rol
de superadmin, estado activo, vínculo opcional con `doctores` y la lista JSON de
módulos permitidos). `credenciales_biometricas` guarda las **passkeys** de
WebAuthn (huella / Face ID): sólo el `credential_id`, la clave pública COSE, el
contador anti-clonación y el nombre del dispositivo. No hay tablas de auditoría
ni archivos binarios; los pagos existen como libro mayor contable
(`transacciones_cc`) y como pagos de egresos (`pagos_egresos`), no como pasarela.

**Pruebas:** 45 archivos `test_*.py` (más `conftest.py`) y **1098 casos**
(1097 aprobados y 1 omitido; suite completa verificada).

**Conclusión de arquitectura:** es un **monolito modular por capas**, no un
sistema de microservicios ni un monolito desordenado. La separación de
responsabilidades es buena para el tamaño actual; el principal límite es que los
módulos comparten proceso, base y sesión, y que el frontend principal concentra
mucha lógica en un solo archivo.

---

## 1. Evaluación de estructura y modularidad

### 1.1. Veredicto

**Monolito modular organizado por capas técnicas, con cinco módulos de negocio
y un frontend desacoplado por HTTP.**

No es:

- **microservicios**: hay un único proceso/despliegue, una sola base y un solo
  `FastAPI()`;
- **arquitectura hexagonal/DDD completa**: no hay puertos/adaptadores formales,
  repositorios ni unidades de trabajo;
- **monolito de un solo archivo**: las rutas son delgadas, la lógica está en
  servicios y los contratos están en schemas.

Sí es:

- una aplicación **monolítica en despliegue**;
- **modular en código**, con un archivo de servicio por agregado;
- **estratificada** en `api → schemas → services → models → db`;
- con **cinco contextos funcionales** reconocibles (turnos, clínica,
  facturación, anamnesis, financiero) que comparten el mismo mecanismo de
  persistencia.

### 1.2. Evidencia concreta

| Dimensión | Observación en el código | Conclusión |
|---|---|---|
| Punto de entrada | Un único `app/main.py` crea `FastAPI`, monta estáticos y un `api_router`. | Monolito de despliegue. |
| Routers | 21 archivos en `app/api/v1/endpoints/`, agrupados por recurso. | Separación por dominio en la capa HTTP; `auth` y `usuarios` son los nuevos. |
| Servicios | 27 archivos en `app/services/`, uno por agregado o caso de uso. | Lógica de negocio fuera de las rutas. |
| Modelos | 31 tablas en 23 archivos, todas registradas en un único `Base.metadata`. | Modelo de datos compartido. |
| Schemas | 20 archivos Pydantic, con contratos de entrada/salida separados. | Contratos explícitos y validación centralizada. |
| Acceso a datos | Los servicios usan `Session` y `select()` directamente; no hay repositorios. | Acoplamiento servicio–ORM. |
| Transacciones | Cada servicio hace `commit()`; no hay Unit of Work explícita. | Transacciones locales por operación. |
| Frontend | Panel de 9.951 líneas en `app.js`, más `calendar.js`, `usuarios.js` (sesión y permisos) y `biometria.js` (huella/Face ID); vista móvil, ficha médica, odontograma y PDF de la ficha compartidos. | UI desacoplada por API, con el menú filtrado por módulos. |
| Despliegue | `vercel.json` declara `framework: fastapi`; un solo deploy. | Escalado y fallos acoplados. |
| Pruebas | SQLite en memoria + `TestClient`, 45 archivos `test_*.py`. | Buena testabilidad de la capa HTTP y servicios. |

### 1.3. Fortalezas

1. **Rutas delgadas.** Los endpoints validan el contrato y delegan; por ejemplo
   `crear_turno()` llama a `turno_service.crear_turno()`. La lógica no vive en
   los decoradores HTTP.
2. **Servicios con responsabilidad identificable.** `facturacion_service`,
   `disponibilidad_service`, `whatsapp_service`, etc. tienen un límite temático
   claro y docstrings extensos.
3. **Contratos Pydantic separados.** `Create`, `Update`, `Replace` y `Read` se
   distinguen; los campos calculados (`monto_total`, `alerta_medica`) se derivan
   en el schema.
4. **Errores de dominio centralizados.** `AppError` y sus subclases se traducen
   a HTTP en `main.py`; los servicios no repiten `try/except` de presentación.
5. **Reglas de integridad en varias capas.** Por ejemplo, el DNI único se
   valida en el servicio y se defiende con un índice único; la inmutabilidad de
   las evoluciones se defiende en rutas, servicio y eventos ORM.
6. **Soporte dual SQLite/PostgreSQL.** `UTCDateTime` normaliza la zona horaria y
   las migraciones aditivas funcionan en ambos motores.
7. **Documentación y pruebas alineadas.** Los tests cubren contratos HTTP,
   migraciones, esquema, flujos completos y reportes.

### 1.4. Acoplamientos y límites reales

1. **Acoplamiento servicio–servicio.** `facturacion_service` importa
   `arancel_service`, `obra_social_service` y `prestacion_service`;
   `liquidacion_service` importa `facturacion_service`; `turno_service` importa
   `disponibilidad_service` y `doctor_service`. Es un DAG razonable, pero no hay
   interfaces: cambiar la firma de un servicio impacta a sus consumidores.
2. **Acoplamiento servicio–ORM.** No existe una capa de repositorio. Los
   servicios conocen columnas, relaciones y `select()` de SQLAlchemy. Esto es
   simple y productivo hoy, pero dificulta sustituir la persistencia o testear
   sin base.
3. **Unidad de trabajo incompleta.** Varias operaciones hacen `commit()` dentro
   del servicio. Las operaciones compuestas (por ejemplo, guardar un convenio en
   lote) sí resuelven todo antes de un único commit, pero no hay un patrón
   uniforme de transacción para todos los casos.
4. **Modelo compartido por todos los módulos.** Una sola `Base` y un solo
   engine significan que cualquier cambio de esquema afecta a todo el sistema.
5. **Frontend principal monolítico.** `app.js` contiene estado, render, fetch,
   modales, facturación, disponibilidad, historia y anamnesis. `calendar.js` usa
   el puente `window.OdontoApp`; esa indirección evita duplicar lógica, pero
   aumenta el tamaño y el riesgo de regresiones.
6. **Contrato HTTP repetido en el navegador.** Los estados y etiquetas
   (`PENDIENTE`, `CONFIRMADO`, etc.) se replican en `app.js`, `medico.js`,
   `whatsapp_bot_service` y los reportes PDF. Un cambio de estado exige tocar
   varios lugares.
7. **Seguridad concentrada en un módulo.** `app/core/security.py` autentica con
   JWT (cookie HttpOnly) y autoriza cada router con `require_module(...)`, y el
   menú del panel oculta las secciones no habilitadas. Las limitaciones que
   quedan son de operación: el limitador de intentos es por proceso, no hay 2FA
   ni firma del webhook de WhatsApp.

### 1.5. Madurez relativa

| Atributo | Nivel | Motivo |
|---|---|---|
| Separación de conceptos | **Alto** | API, schemas, servicios, modelos y core están separados. |
| Cohesión por dominio | **Medio-alto** | Carpetas y archivos por recurso; no hay paquetes de feature autocontenidos. |
| Encapsulamiento de datos | **Medio** | ORM expuesto en servicios; sin repositorios. |
| Testabilidad | **Alto** | `TestClient`, SQLite en memoria, dependencia `get_db` sustituible. |
| Independencia de despliegue | **Bajo** | Un solo proceso y una sola base. |
| Evolución del esquema | **Medio-bajo** | `create_all` + migraciones aditivas manuales; sin Alembic. |
| Seguridad | **Medio** | JWT HS256 + bcrypt y permisos por módulo; faltan 2FA, firma del webhook y rate limit distribuido. |
| Modularidad del frontend | **Medio-bajo** | `app.js` concentra demasiadas vistas. |

### 1.6. Recomendación de evolución

No hace falta partir el sistema en microservicios. Para el tamaño actual conviene
**mantener el monolito modular** y mejorar sus límites internos:

1. ~~agregar autenticación y autorización por rol~~ (hecho: JWT + permisos por
   módulo); resta 2FA y la firma del webhook;
2. introducir Alembic para migraciones versionadas y reversibles;
3. separar `app.js` en módulos por vista (`turnos`, `facturacion`, `catalogos`,
   `whatsapp`, `historia`) sin cambiar el contrato HTTP;
4. encapsular el acceso a datos con repositorios sólo donde aporte valor
   (facturación y turnos), no como ceremonia universal;
5. reemplazar `Float` por `Numeric(12,2)` o mantener `Decimal` en la frontera de
   persistencia;
6. agregar una cola/outbox para envíos de WhatsApp y trabajos programados;
7. documentar y automatizar el scheduler de recordatorios (hoy es un endpoint).

---

## 2. Estructura del proyecto

### 2.1. Árbol de directorios

```
Odontologico/
├── app/
│   ├── __init__.py                  # Paquete y versión (1.0.0)
│   ├── main.py                      # FastAPI, lifespan, CORS, errores, /health
│   ├── api/v1/
│   │   ├── router.py                # Agrega los 15 routers de endpoints
│   │   └── endpoints/
│   │       ├── doctores.py          # CRUD y baja lógica de profesionales
│   │       ├── disponibilidad.py    # Agenda semanal, excepciones y bloques
│   │       ├── obras_sociales.py    # Catálogo de coberturas
│   │       ├── pacientes.py         # Alta, búsqueda y edición
│   │       ├── turnos.py            # Alta, listado y PATCH de turnos
│   │       ├── historias_clinicas.py# Ficha y evoluciones inmutables
│   │       ├── anamnesis.py         # Ficha pública y panel de salud
│   │       ├── odontogramas.py      # GET/PUT del odontograma por paciente
│   │       ├── fichas_medicas.py    # GET/PUT de la ficha médica del paciente
│   │       ├── prestaciones.py      # Catálogo de prácticas facturables
│   │       ├── aranceles.py         # Aranceles, convenios e importador
│   │       ├── facturacion.py       # Caja, presentaciones y liquidaciones
│   │       ├── finanzas.py          # Cuenta corriente, planes de cuotas y pagos
│   │       ├── egresos.py           # Módulo 6: proveedores, gastos y cuentas por pagar
│   │       ├── tareas.py            # Disparo de recordatorios
│   │       ├── whatsapp.py          # Webhook y recordatorios Click-to-Chat
│   │       └── whatsapp_menu.py     # CRUD del menú del FAQ Bot
│   ├── core/
│   │   ├── config.py                # Settings (pydantic-settings/.env)
│   │   ├── datetime_utils.py        # utcnow, UTC naive, rangos de día
│   │   ├── exceptions.py            # Errores de dominio → HTTP
│   │   ├── logging_config.py        # Logging a stdout
│   │   ├── money.py                 # Redondeo/suma con Decimal
│   │   ├── pagos.py                 # Validación de modalidad de pago
│   │   ├── anamnesis_token.py       # Token HMAC de la ficha pública
│   │   ├── pdf.py                   # Generador PDF sin dependencias
│   │   └── planilla_aranceles.py    # CSV/XLSX sin openpyxl
│   ├── db/
│   │   ├── base_class.py            # DeclarativeBase
│   │   ├── base.py                  # Importa todos los modelos (metadata)
│   │   ├── session.py               # engine, SessionLocal, get_db
│   │   ├── types.py                 # UTCDateTime (TIMESTAMPTZ ↔ UTC naive)
│   │   ├── init_db.py               # create_all + migración + seed
│   │   └── migraciones.py           # ALTER TABLE aditivos e idempotentes
│   ├── models/
│   │   ├── enums.py                 # Estados y tipos del dominio
│   │   ├── doctor.py                # doctores
│   │   ├── paciente.py              # pacientes
│   │   ├── obra_social.py           # obras_sociales
│   │   ├── disponibilidad.py        # disponibilidad_doctores
│   │   ├── disponibilidad_especifica.py # excepciones por fecha
│   │   ├── turno.py                 # turnos
│   │   ├── historia_clinica.py      # historias_clinicas
│   │   ├── evolucion_medica.py      # evoluciones_medicas (inmutable)
│   │   ├── archivo_adjunto.py       # archivos_adjuntos
│   │   ├── prestacion.py            # prestaciones
│   │   ├── arancel_obra_social.py   # aranceles_obra_social
│   │   ├── movimiento_caja.py       # movimientos_caja + detalles
│   │   ├── opcion_menu_whatsapp.py  # opciones_menu_whatsapp
│   │   ├── antecedentes_salud.py    # antecedentes_salud
│   │   ├── ficha_medica.py          # fichas_medicas + ficha_medica_trabajos
│   │   ├── odontograma.py           # odontogramas + odontograma_dientes
│   │   ├── cuenta_corriente.py      # cuentas_corrientes + transacciones_cc
│   │   │                            #   + planes_cuotas (PK UUID, NUMERIC)
│   │   └── egreso.py                # proveedores + gastos_facturas
│   │                                #   + pagos_egresos (PK UUID, NUMERIC)
│   ├── schemas/                     # Contratos Pydantic
│   │   ├── doctor.py, paciente.py, turno.py, disponibilidad.py
│   │   ├── obra_social.py, prestacion.py, arancel.py
│   │   ├── historia_clinica.py, antecedentes_salud.py, odontograma.py
│   │   ├── ficha_medica.py          # Ficha del paciente y libro de trabajos
│   │   ├── facturacion.py, whatsapp.py, finanzas.py, egreso.py
│   │   └── opcion_menu_whatsapp.py
│   ├── services/
│   │   ├── doctor_service.py
│   │   ├── paciente_service.py
│   │   ├── obra_social_service.py
│   │   ├── prestacion_service.py
│   │   ├── disponibilidad_service.py
│   │   ├── turno_service.py
│   │   ├── historia_clinica_service.py
│   │   ├── anamnesis_service.py
│   │   ├── ficha_pdf_service.py
│   │   ├── arancel_service.py
│   │   ├── facturacion_service.py
│   │   ├── liquidacion_service.py
│   │   ├── reporte_pdf_service.py
│   │   ├── odontograma_service.py
│   │   ├── ficha_medica_service.py  # Cabecera, estado bucal y libro de trabajos
│   │   ├── finanzas_service.py
│   │   ├── egreso_service.py
│   │   ├── whatsapp_menu_service.py
│   │   ├── whatsapp_bot_service.py
│   │   └── whatsapp_service.py
│   ├── web/
│   │   └── router.py                # Sirve /, /medico y /anamnesis/{token}
│   ├── resources/
│   │   └── historia_clinica_general.pdf # Plantilla de papel del PDF de la ficha
│   └── static/
│       ├── index.html               # Panel de secretaría
│       ├── styles.css               # Estilos del panel
│       ├── app.js                   # Estado, fetch, vistas y facturación
│       ├── calendar.js              # Calendario mensual y disponibilidad
│       ├── medico.html              # Vista móvil del odontólogo
│       ├── medico.css
│       ├── medico.js                # Agenda táctil, historia y evolución
│       ├── anamnesis.html           # Ficha pública del paciente
│       ├── anamnesis.css
│       ├── anamnesis.js
│       └── img/                     # Marca, logo y favicon SVG locales
├── scripts/
│   ├── seed.py                      # Datos demo idempotentes
│   ├── seed_nomenclador_cba.py      # Nomenclador de Córdoba
│   ├── importar_nomenclador_excel.py # Nomenclador desde Excel → prestaciones
│   ├── importar_pacientes_excel.py  # Pacientes del Access (Excel) → pacientes
│   ├── migrar_*.py                  # Migraciones legacy de SQLite
│   ├── migrar_sqlite_a_postgres.py  # Copia local → PostgreSQL
│   ├── replicar_datos_api.py        # Copia local → app desplegada vía HTTP
│   ├── enviar_ficha.py              # Enlace de la ficha de salud por API
│   ├── limpiar_base.py              # Limpieza transaccional de tablas
│   ├── crear_admin.py               # Primer superadmin + SECRET_KEY del archivo de entorno
│   ├── configurar_url_vercel.py     # Guarda DATABASE_URL local de producción
│   └── publicar.py                  # pytest + git + Vercel + verificación
├── tests/                           # 45 archivos test_*.py, 1098 casos
├── .env.example                     # Variables documentadas
├── requirements.txt                 # Dependencias fijas de producción
├── requirements-dev.txt             # pytest + esprima
├── pytest.ini                       # pythonpath, testpaths, warnings
├── vercel.json                      # framework: fastapi
├── ejecutar.bat                     # Atajo Windows: levanta Uvicorn y muestra las URLs
├── publicar.bat                     # Atajo Windows: actualiza el proyecto en Vercel
├── limpiar_vercel.bat               # Limpieza guiada de la base de Vercel/Neon
├── README.md                        # Guía funcional extensa
└── DOCUMENTACION.md                 # Este documento
```

### 2.2. Archivos de raíz

| Archivo | Función |
|---|---|
| `README.md` | Guía funcional y de uso: módulos, endpoints, despliegue y ejemplos `curl`. |
| `DOCUMENTACION.md` | Arquitectura, módulos y diccionario de datos (este archivo). |
| `requirements.txt` | Dependencias directas de runtime con versión fija. |
| `requirements-dev.txt` | `pytest==9.1.1` y `esprima==4.0.1`; incluye las de runtime. |
| `pytest.ini` | `pythonpath=.`, `testpaths=tests`, salida `-q`. |
| `.python-version` | `3.14`. |
| `.env.example` | Plantilla de variables de entorno. |
| `vercel.json` | Configuración mínima del framework FastAPI. |
| `.vercelignore` | Excluye `.venv`, bases, `tests/`, `scripts/`, logs y secretos del deploy. |
| `ejecutar.bat` | Levanta la app con el Python del `.venv` (`uvicorn app.main:app --host 0.0.0.0 --port 8000`); valida dependencias y puerto, y muestra URLs e IPs de la red. |
| `publicar.bat` | Ejecuta `python -m scripts.publicar --solo-deploy` con el Python del `.venv`: pruebas → deploy en Vercel → verificación, sin commit ni push. |

> **Nota:** `tests/` y `scripts/` no se empaquetan en Vercel (`.vercelignore`).
> El runtime sólo necesita `app/` y las dependencias de `requirements.txt`.

---

## 3. Arquitectura y flujo de datos

### 3.1. Vista de componentes

```
┌────────────────────────── Navegador ──────────────────────────┐
│  Panel secretaría        Vista móvil        Ficha pública      │
│  index.html              medico.html        anamnesis.html     │
│  app.js + calendar.js    medico.js          anamnesis.js       │
└───────────────┬───────────────┬───────────────────┬───────────┘
                │ fetch JSON    │ fetch JSON         │ fetch JSON
                ▼               ▼                   ▼
┌──────────────────────────── FastAPI (app/main.py) ────────────┐
│  CORS · manejador AppError · /health · /static · web.router    │
│                                                                │
│  api/v1/router.py                                              │
│    ├── endpoints (HTTP + Depends(get_db))                      │
│    ├── schemas Pydantic (validación / serialización)           │
│    └── services (reglas de negocio)                            │
│             ├── models SQLAlchemy 2.0                          │
│             ├── core (fechas, dinero, tokens, PDF, planillas)  │
│             └── integración WhatsApp (httpx → WAHA)            │
└───────────────────────────────┬────────────────────────────────┘
                                │ SessionLocal / get_db
                                ▼
                 ┌──────────────────────────────┐
                 │ SQLite (local)               │
                 │ PostgreSQL (Neon/producción) │
                 └──────────────────────────────┘
```

**Componentes externos opcionales:**

- **WAHA (WhatsApp HTTP API)** para envío real de recordatorios y respuestas.
  Si faltan `WAHA_URL` o `WAHA_API_KEY`, el envío se simula con un identificador
  ficticio (`waha.SIMULADO...`).
- **Vercel** para hosting serverless y **GitHub** para respaldo del código.
- **Tailwind CDN** y **Google Fonts (Inter)** para el frontend.

### 3.2. Capas y responsabilidades

| Capa | Ubicación | Responsabilidad | No debe hacer |
|---|---|---|---|
| Presentación web | `app/static`, `app/web` | HTML, CSS, JS, navegación, fetch y render. | Reglas de negocio o SQL. |
| API HTTP | `app/api/v1/endpoints` | Declarar rutas, dependencias, códigos y response models. | Cálculos de negocio extensos. |
| Contratos | `app/schemas` | Validar entrada, normalizar, serializar salida y campos calculados. | Persistencia. |
| Negocio | `app/services` | Reglas, transacciones, consultas y coordinación entre agregados. | Conocer HTTP o HTML. |
| Dominio/persistencia | `app/models` | Tablas, columnas, relaciones, constraints y eventos ORM. | Reglas de presentación. |
| Infraestructura | `app/core`, `app/db` | Configuración, engine, sesión, migraciones, utilidades. | Reglas de un módulo funcional. |

**Dirección de dependencias:** `endpoints → services → models/db`; `schemas` se
usa en los extremos; `core` es transversal. No hay imports de `endpoints` desde
servicios ni de `services` desde modelos.

### 3.3. Ciclo de una petición

1. El navegador hace `fetch("/api/v1/...")` con JSON.
2. FastAPI resuelve la ruta, inyecta una `Session` con `Depends(get_db)` y valida
   el body/query con el schema Pydantic.
3. El endpoint llama al servicio correspondiente.
4. El servicio consulta o modifica el ORM y hace `commit()` cuando corresponde.
5. SQLAlchemy traduce a SQL para SQLite o PostgreSQL.
6. El `response_model` serializa la entidad (o un DTO) a JSON.
7. Si se lanza una subclase de `AppError`, el handler global devuelve
   `{"detail": ...}` con el `status_code` de la excepción. Los errores de
   validación de Pydantic los traduce FastAPI a `422`.
8. `get_db` hace `rollback()` ante una excepción y siempre cierra la sesión.

**Convenciones transversales:**

- fechas: `datetime` **UTC naive** en toda la aplicación;
- importes: `float` en la base, operaciones con `Decimal` y redondeo a 2
  decimales (`app/core/money.py`);
- baja de catálogos: **lógica** (`activa = false`), no física;
- errores de negocio: excepciones de `app/core/exceptions.py`;
- configuración: `settings` único, leído de `.env`/entorno;
- compresión: `GZipMiddleware` con umbral de 1 KB comprime las respuestas
  grandes (el listado de pacientes con la base del Access pasa de 4,3 MB a
  ~250 KB) y deja intactas las chicas.

**Listados grandes.** `GET /api/v1/pacientes` devuelve la colección completa:
el panel y la vista móvil la piden una vez y filtran en el navegador (sin
pedidos por tecla). Con las ~10.000 fichas importadas del Access, el panel
pinta hasta 200 filas y la vista móvil hasta 60, con un aviso de recorte al
pie. El buscador de cada vista filtra sobre los datos ya cargados por nombre,
DNI, teléfono, cobertura y **categoría** (el código del catálogo —`MALO`— y su
nombre visible —*Malo*—, con los guiones bajos como espacios para que «sin
categorizar» encuentre); el panel arma además un índice de texto por paciente
una sola vez y lo rehace cuando cambian los pacientes o el catálogo, para no
normalizar cinco campos en cada tecla.

### 3.4. Flujos funcionales

#### 3.4.1. Alta de un turno y disponibilidad

1. La secretaría elige profesional, paciente, fecha, hora y duración.
2. `turno_service.crear_turno()` valida:
   - que el doctor exista y esté **activo**;
   - que el paciente exista;
   - que el doctor no tenga otro turno vigente que se cruce
     (`estado_turno != CANCELADO`, `inicio < fin_nuevo` y `fin > inicio_nuevo`);
   - que el paciente no esté citado en otro turno vigente que se cruce
     (control de “paciente ubicuo”);
   - que `fecha_hora_fin > fecha_hora_inicio`.
3. Se persiste el turno con `PENDIENTE` / `PENDIENTE_ENVIO`.
4. El índice parcial `uq_turno_doctor_fecha_inicio` impide duplicados exactos
   mientras el turno no esté cancelado. Cancelar libera ese inicio.
5. Para ofrecer horarios, `turno_service.horarios_disponibles()`:
   - resuelve la agenda efectiva del día;
   - si hay **cualquier** excepción cargada para esa fecha, ignora la agenda
     semanal y usa `HABILITADO` menos `BLOQUEADO`;
   - si no hay excepciones, usa `DisponibilidadDoctor` del día de la semana
     (0 = domingo);
   - parte los rangos en bloques de la duración pedida (30 minutos por defecto);
   - descarta los bloques que se cruzan con turnos vigentes.

#### 3.4.2. Recordatorios: envío automático y enlaces Click-to-Chat

Hay tres caminos que usan el **mismo** texto y el **mismo** seguimiento de la
respuesta (`conversaciones_whatsapp`):

**A. Tarea programada (`GET` / `POST /api/v1/tareas/enviar-recordatorios`)**

- Busca turnos cuya `fecha_hora_inicio` cae exactamente en el día
  `hoy + N` (`RECORDATORIO_DIAS`, por defecto 3).
- Filtra `estado_turno = PENDIENTE` y `estado_whatsapp = PENDIENTE_ENVIO`.
- Arma un **texto libre** con la instrucción de responder `1` / `si` para
  confirmar o `2` / `no` para cancelar.
- Si el paciente todavía no completó la anamnesis, agrega el enlace HMAC.
- Espera 1,5 s y envía por `httpx` a `{WAHA_URL}/api/sendText` (cabecera
  `X-Api-Key`, `chatId` `549...@c.us`) si hay `WAHA_URL` y `WAHA_API_KEY`; si no,
  simula el envío.
- Actualiza `estado_whatsapp` a `ENVIADO` o `FALLIDO` y guarda
  `whatsapp_mensaje_id` cuando el envío fue exitoso.
- Guarda en `conversaciones_whatsapp` la confirmación pendiente del teléfono.

> **Scheduler incluido.** `vercel.json` ejecuta el endpoint todos los días a
> las 12:00 UTC. El cron y cualquier ejecución manual deben presentar
> `Authorization: Bearer <CRON_SECRET>`.

**Texto del recordatorio.** WAHA no usa plantillas ni botones aprobados: el
mensaje es texto libre y cierra con las instrucciones de respuesta:

```
Respondé *1* (o *SI*) para confirmar el turno.
Respondé *2* (o *NO*) para cancelarlo.
```

El backend guarda el turno pendiente en `conversaciones_whatsapp`; las
respuestas `1`/`si` y `2`/`no` actualizan el estado del turno sin configuración
adicional.

**B. Click-to-Chat (`GET /api/v1/whatsapp/recordatorios-pendientes`)**

- Lista turnos no cancelados desde “ahora” hasta el final del día `hoy + N`.
- Incluye los que sigan en `PENDIENTE_ENVIO`, aunque ya estén confirmados.
- Devuelve el mensaje ya redactado y un enlace `https://wa.me/<número>?text=...`.
- La secretaría abre el enlace desde su propio WhatsApp; el panel llama a
  `POST /whatsapp/recordatorios-pendientes/{turno_id}/enviado`, que deja el
  turno en `ENVIADO` sin cambiar el estado clínico **y registra la confirmación
  pendiente** en `conversaciones_whatsapp`. Así el `1`/`si` o `2`/`no` que el
  paciente contesta después también confirma o cancela el turno.

**C. Envío automático desde el panel (`POST
/whatsapp/recordatorios-pendientes/{turno_id}/enviar`)**

- La pestaña *Recordatorios Pendientes* muestra una **ventana** de días (1, 2, 3,
  5, 7 o 14), no un único día como la tarea programada.
- El botón **Enviar automático** de cada fila manda el mensaje en el momento con
  `POST {WAHA_URL}/api/sendText` (mismo transporte y misma pausa de 1,5 s que la
  tarea programada); **Enviar todos** recorre la lista de a uno desde el panel.
- Deja el turno en `ENVIADO`, guarda `whatsapp_mensaje_id` y la confirmación
  pendiente; con WAHA sin credenciales responde `simulado: true` para que el
  panel avise que el mensaje no salió.
- Errores: `404` turno inexistente, `409` turno cancelado, `422` paciente sin
  teléfono válido (el turno sigue en `PENDIENTE_ENVIO`).

#### 3.4.3. Webhook de WhatsApp y FAQ Bot

**Evento de WAHA (`event: "message"`):**

1. `whatsapp_service.extraer_mensaje()` descarta `fromMe`, grupos (`@g.us`),
   estados (`@broadcast`), eventos distintos de `message` y mensajes vacíos.
   Esos casos responden `200` con `tipo = IGNORADO`.
2. Extrae el teléfono desde `payload.from`. Si termina en `@lid`
   (identificador de privacidad de WhatsApp), busca el número real en
   `payload._data.key.remoteJidAlt` (o `senderPn` / `participantAlt`), le quita
   `@s.whatsapp.net` o `@c.us` y usa ese número; si no viniera, contesta al
   `@lid` original. Los `@lid` nunca se normalizan con `549` ni se les cambia
   el dominio (dejarían de existir). El texto sale de `payload.body`.
3. `whatsapp_bot_service.responder_mensaje()` normaliza texto y teléfono y
   consulta `conversaciones_whatsapp`.
4. Si hay un recordatorio pendiente, `1`/`si` confirma y `2`/`no` cancela el
   turno (`tipo = CONFIRMACION`); cualquier otra respuesta repite la pregunta y
   mantiene el estado. El turno queda en `CONFIRMADO` o `CANCELADO` con
   `estado_whatsapp = RESPONDIDO` y el panel lo refleja **sin recargar la
   página**: la agenda y el Panel Principal consultan cada 10 segundos
   `GET /api/v1/turnos/sello` (huella liviana de todos los turnos) y, sólo si
   cambió, releen los turnos y redibujan; además revisan al volver a la pestaña
   o a la ventana. Si la novedad es una respuesta del paciente, el panel también
   muestra un **aviso de 5 segundos en la esquina inferior derecha** («El
   paciente confirmó el turno» o «El paciente canceló el turno») con el nombre,
   el horario y el profesional.
5. Sin confirmación pendiente, lee el menú activo de `opciones_menu_whatsapp`
   (o las cuatro opciones históricas si la tabla está vacía). Si el texto es un
   saludo o palabra clave (`hola`, `menu`, `inicio`, `turno`, `info`…) envía el
   menú; si es una tecla válida, responde según la opción (`TEXTO`, `PRECIO`,
   `OBRAS_SOCIALES`, `UBICACION` o `SECRETARIA`).
6. Cualquier otro texto o una tecla que no existe se **ignora en silencio**: no
   se envía nada por WhatsApp y el webhook responde `200` con
   `tipo = IGNORADO`. Sólo una opción `SECRETARIA` (y un saludo con el menú sin
   opciones activas) deriva a `Atención Manual Requerida`.

No hay `GET` de verificación: WAHA no lo usa. El webhook se configura en WAHA
apuntando a `/api/v1/whatsapp/webhook` con el evento `message`.

#### 3.4.4. Historia clínica y evoluciones

1. La ficha (`HistoriaClinica`) es **única por paciente** (`uq_historia_paciente`)
   y se crea de forma automática con la primera evolución o con la primera
   anamnesis enviada.
2. `numero_ficha` se deriva del id del paciente: `HC-{id:06d}` (por ejemplo,
   `HC-000123`) y es único (`uq_historia_numero_ficha`).
3. `POST /pacientes/{id}/evoluciones` valida paciente y doctor, crea la ficha si
   falta y guarda la evolución con sus adjuntos en una transacción.
4. La línea de tiempo se lee siempre con `ORDER BY fecha_atencion DESC, id DESC`.
5. **Inmutabilidad:**
   - la API sólo expone `POST` y `GET` (no hay `PUT`, `PATCH` ni `DELETE`);
   - el servicio no tiene funciones de edición/baja;
   - los eventos `before_update` y `before_delete` de `EvolucionMedica` lanzan
     `RegistroInmutableError` (HTTP 403).
6. `ArchivoAdjunto` guarda una **URL**, no el binario. La subida del archivo es
   responsabilidad externa al sistema.

> La inmutabilidad es de **aplicación/ORM**. Una sentencia SQL directa contra la
> base puede modificar una evolución; para bloquearlo también a nivel motor
> harían falta triggers o permisos de base de datos.

#### 3.4.5. Ficha médica pública, ficha del paciente y odontograma

1. El recordatorio incluye `/anamnesis/<token>` sólo si la ficha está pendiente.
2. El token tiene la forma `base64url(payload).base64url(HMAC-SHA256)`.
   Payload: `{"v":1,"turno_id":...,"paciente_id":...}`. Es determinístico y no
   requiere una tabla de enlaces.
3. `GET /api/v1/anamnesis/{token}` valida la firma, carga el turno y comprueba
   que el paciente del token coincida con el del turno. **No crea** la historia.
4. `POST /api/v1/anamnesis/{token}`:
   - crea la historia clínica si el paciente no la tenía;
   - crea o actualiza la fila única `AntecedentesSalud` con los bloques
     familiares, personales y odontológicos del PDF (el examen bucal y el
     diagnóstico no viajan por acá);
   - sincroniza los **datos filiatorios** del encabezado (fecha de nacimiento,
     estado civil, nacionalidad, domicilio, profesión, titular, lugar de trabajo
     y jerarquía) en el registro del paciente; los campos vacíos no borran lo
     que ya estaba cargado;
   - marca `completado = true` y `fecha_completado = utcnow()`;
   - devuelve el resumen con `alerta_medica` y `motivos_alerta`.
5. `PUT /api/v1/anamnesis/panel/{turno_id}` permite que la secretaría o el
   profesional carguen la ficha completa desde el mostrador, sin token: además
   del cuestionario acepta el **examen bucal** y el **diagnóstico/plan**, y
   sincroniza los filiatorios igual que el enlace público.
6. `GET/PUT /api/v1/pacientes/{id}/odontograma` es el gráfico que el
   profesional completa después de revisar al paciente: toca un diente y elige
   el color (o elige el color y toca varios dientes), en notación FDI con la
   dentición **permanente 11-48 y la temporaria 51-85**, y con las referencias
   del PDF: rojo (existente), azul (requerida) o X (ausente/a extraer); se
   guardan además prótesis, coronas y cantidad de dientes existentes. El `GET`
   no crea la historia; el `PUT` reemplaza los dientes.
7. La **ficha médica del paciente** (`GET/PUT
   /api/v1/pacientes/{id}/ficha-medica`) es la hoja de papel completa: adjunta
   los datos filiatorios del paciente, guarda el vencimiento, el grupo familiar,
   el parentesco y los antecedentes de enfermedad, el estado bucal general
   (sarro y enfermedad periodontal) y el libro **«Trabajo realizado»**
   (`fichas_medicas` + `ficha_medica_trabajos`). El saldo de cada renglón se
   calcula al leer (`Debe - Haber` acumulado) y no se persiste; el `PUT` crea la
   historia clínica si hace falta, reemplaza el libro y descarta los renglones en
   blanco. El botón *Ficha médica* de la tarjeta (panel y `/medico`) abre el
   modal completo: datos, odontograma, estado bucal y libro. En el panel, el
   **código de cada renglón se elige del catálogo de prestaciones activas**
   (`GET /api/v1/prestaciones?activas=true`); al elegirlo se completan el
   detalle y el importe si estaban vacíos. Antes de guardar se valida la hoja
   completa (fechas, topes de texto, código del catálogo e importes no
   negativos), de modo que un renglón inválido no deja el odontograma guardado a
   medias.
8. `GET /api/v1/anamnesis/panel` lista hasta 500 turnos no cancelados de la
   ventana pedida, con el estado de la ficha y el enlace firmado para reenviar.
10. `GET /api/v1/anamnesis/panel/{turno_id}/enlace` arma el enlace firmado, el
   texto sugerido y el Click-to-Chat (`wa.me`) de **cualquier** turno no
   cancelado, aunque esté fuera de la ventana del panel: la secretaría busca por
   paciente y no por fecha. El token se firma siempre en el servidor. El botón
   *Enviar ficha* de cada fila abre ese Click-to-Chat en una pestaña nueva
   (WhatsApp Web con el mensaje ya escrito) y la secretaría lo envía y lo
   confirma desde su propio WhatsApp; *Más opciones* abre el modal con el texto y
   el enlace para copiar o para mandar por API. El mensaje cierra con el enlace
   en su propia línea (WhatsApp sólo lo pinta en azul así), el modal lo muestra
   como link clickeable y avisa cuando la URL es `localhost`. El envío por API
   (`canal=api`) manda el texto por WAHA; la vista previa del enlace la arma
   WhatsApp.
11. `POST /api/v1/anamnesis/panel/{turno_id}/enviar` es el único camino de envío
   automático:
   - `canal=manual` (por defecto) **no envía nada**: devuelve el enlace y el
     mensaje para copiarlos en WhatsApp Web o desde el celular;
   - `canal=api` usa WAHA y queda `simulado=true` cuando faltan las credenciales
     (`settings.whatsapp_envio_real` es falso);
   - ninguno de los dos toca `turno.estado_whatsapp`: el recordatorio sigue
     pendiente y la ficha se completa recién con el `POST` público del paciente.
12. La CLI `python -m scripts.enviar_ficha` repite ese circuito desde la consola
   (busca por teléfono, DNI o nombre, elige el turno vigente más próximo y pide
   el enlace a la app desplegada) sin conocer el secreto ni la base. Muestra la
   fecha y hora tal como las guarda la agenda (la misma del panel y del mensaje):
   no las convierte de zona.
13. `GET /api/v1/pacientes/{id}/historia-clinica/pdf` imprime la ficha sobre la
    **plantilla de papel** (`app/resources/historia_clinica_general.pdf`):
    - abre una copia de las dos páginas oficiales y escribe encima el paciente,
      sus filiatorios y las respuestas;
    - ubica cada dato por la **etiqueta** del formulario (no por coordenadas
      fijas) y reconoce las casillas SI/NO por la fuente Wingdings 2: dibuja una
      X en la que eligió el paciente;
    - un campo vacío no se imprime (no inventa un «NO» en una ficha pendiente);
    - el odontograma, el detalle del examen bucal y los textos que no entran en
      las cuatro líneas del diagnóstico, del plan o de las observaciones van al
      **anexo** (el formulario marca «Continúa en Anexo Nº 1»);
    - responde `application/pdf` con `Content-Disposition: inline`; el
      profesional se elige con `?doctor_id=` y, si falta, se usa el del
      odontograma o el de la última evolución. Un paciente sin ficha imprime el
      formulario con sus datos y el resto en blanco (`200`, no `404`).
    El botón *Imprimir* está en la tarjeta de la ficha del panel y de `/medico`,
    y en el modal de carga de la secretaría. Si se reemplaza la plantilla, la
    prueba `tests/test_ficha_pdf.py` avisa cuando falta una etiqueta.

#### 3.4.6. Facturación de la visita y caja

1. `GET /turnos/{id}/prestaciones-disponibles` muestra cada práctica activa con
   el arancel que corresponde al paciente.
2. `POST /turnos/{id}/presupuesto` calcula el cartel del mostrador **sin
   escribir**.
3. `POST /turnos/{id}/facturar` resuelve cada práctica:
   - **sin obra social**: cobra `valor_base` como efectivo; no hay saldo de OS;
   - **con obra social y arancel**: `monto_cubre_os` va a `monto_pendiente_os` y
     `monto_coseguro_paciente` a `monto_efectivo`;
   - **con obra social sin arancel**: responde `422`, salvo
     `permitir_particular=true`, que cobra `valor_base` y deja una advertencia.
4. Crea **un** `MovimientoCaja` por turno (`uq_movimiento_caja_turno`) y sus
   `DetalleMovimientoCaja` con código, descripción, cantidad e importes
   **congelados**.
5. Si el turno estaba `PENDIENTE`, pasa a `CONFIRMADO`. Un turno `CANCELADO` no
   se puede facturar.
6. El movimiento nace `PENDIENTE` si queda saldo de OS; si no hay saldo (paciente
   particular), nace `COBRADO`.
7. La caja diaria (`GET /movimientos-caja`) y su resumen filtran por rango de
   fechas y estados; `cobrar` y `debitar` cierran la orden de la obra social.

**Ciclo de `estado_pago`:**

```
PENDIENTE → EN_PROCESO_LIQUIDACION → COBRADO
                                  └→ DEBITADO_OS
```

La presentación del período (`POST /liquidaciones/obras-sociales`) pasa todos los
movimientos `PENDIENTE` del mes a `EN_PROCESO_LIQUIDACION` en una transacción.
Si no hay pendientes, responde `422`.

#### 3.4.7. Liquidación de profesionales y PDF

- La producción de un profesional es la suma de `monto_efectivo` +
  `monto_pendiente_os` de sus movimientos del mes.
- `DUENO`: porcentaje de producción (`valor_pago`; sin valor = 100 %).
- `COMISION`: porcentaje obligatorio (0-100).
- `SUELDO`: importe fijo mensual, independiente de la producción.
- Los reportes PDF se generan con `app/core/pdf.py` (implementación propia, sin
  ReportLab) a partir de los mismos DTO que la API; no recalculan ni consultan la
  base.

#### 3.4.8. Cuenta corriente, planes de cuotas y pagos

1. La secretaría abre un tratamiento financiado
   (`POST /api/v1/finanzas/plan-cuotas`) con `paciente_id`, `monto_total`,
   `cantidad_cuotas` (1 a 120) y, opcionalmente, `porcentaje_entrega_inicial`
   (50 % por defecto) y `pago_entrega_inicial`.
2. El servicio calcula en `Decimal`: `entrega = total × porcentaje / 100`,
   `financiado = total − entrega`, `cuota = financiado / cantidad_cuotas`
   (`ROUND_HALF_UP` a 2 decimales) y el `ajuste_ultima_cuota` que cierra el plan
   al centavo. Si la entrega cubre el total, responde `422`.
3. Dentro de una única transacción: se abre la cuenta si es el primer movimiento
   (`SELECT … FOR UPDATE`), se registra un `DEBITO` por el total, un `CREDITO`
   por la entrega si se cobró en el acto, se guarda el plan en `ACTIVO`, se
   **recalcula** el saldo sumando el libro mayor y se sincroniza el estado de los
   planes. Cualquier error revierte todo.
4. Cada cobro posterior (`POST /api/v1/finanzas/pagar`) agrega un `CREDITO`
   imputado a una cuota (`plan_cuotas_id`) o como pago a cuenta, vuelve a
   recalcular el saldo y, si queda en cero o negativo, pasa los planes a
   `FINALIZADO`; el excedente se informa como `saldo_a_favor`.
5. `GET /api/v1/finanzas/cuenta-corriente/paciente/{id}` devuelve saldo, totales
   de débitos/créditos, historial descendente y planes. Es de **sólo lectura**:
   si el paciente nunca tuvo movimientos responde `existe_cuenta=false`.
6. La secretaría puede marcar un plan como `RECOBRABLE` (cobranza) o devolverlo a
   `ACTIVO` con `PATCH /finanzas/plan-cuotas/{id}/estado`; `FINALIZADO` a mano es
   `422` y una cuenta ya saldada es `409`.
7. En el panel, el formulario de pago ayuda a no cobrar de más sin querer:
   - **Al elegir un plan** en *Imputar al plan*, el importe se completa solo con
     el `monto_por_cuota` que devuelve el servidor (volver a *Saldo general*
     descarta esa precarga, nunca un importe escrito a mano).
   - **Si el pago supera la deuda**, el aviso bajo el formulario lo anticipa
     («El importe supera la deuda: $X quedarían como saldo a favor») y, al
     confirmar, el panel **pregunta** si ese excedente debe quedar como saldo a
     favor. Si la secretaría dice que no, no se envía nada: se enfoca el importe
     para corregirlo. Aceptar registra el pago con el `CREDITO` completo y el
     `saldo_a_favor` que informa el servidor. La deuda se compara al centavo
     contra el `saldo_actual` de la cuenta; el panel nunca recalcula el saldo.

#### 3.4.9. Flujo del frontend

- **Panel (`/`)**: `index.html` carga `app.js` y `calendar.js`.
  `app.js` expone `window.OdontoApp`; `calendar.js` consume ese puente en lugar
  de duplicar el estado. La carga inicial hace `GET /doctores`, `/pacientes`,
  `/turnos?limit=500`, `/obras-sociales` y `/categorias-paciente`, y luego pide
  en paralelo recordatorios, fichas de salud, disponibilidad, menú del bot y el
  tablero de cuentas por pagar del Módulo 6 (alimenta la insignia del menú; las
  tablas de proveedores y facturas se piden al entrar a la pestaña). Mientras la
  pestaña sigue abierta consulta cada 10 s `GET /turnos/sello` y relee los
  turnos sólo si la huella cambió: así ve la confirmación o cancelación que el
  paciente mandó por WhatsApp sin que nadie recargue (F5). Cuando la novedad es
  una respuesta, además aparece un **aviso de 5 s en la esquina inferior
  derecha** con el estado, el nombre del paciente, el horario y el profesional
  (`#toasts-turnos` + `.toast-turno`); no se repite para los turnos que ya venían
  respondidos al abrir el panel.
- **Vista móvil (`/medico`)**: `medico.js` es autónomo, no carga `app.js`.
  Recuerda el profesional en `localStorage`, consulta turnos por rango de fechas,
  agenda con `POST /turnos` y edita/cancela con `PATCH /turnos/{id}`. Consulta
  cada 10 s el sello de cambios (`GET /turnos/sello`) y sólo relee la agenda si
  cambió; también revisa al volver a la pestaña. Si el sello no está disponible,
  recarga la agenda cada 60 s como respaldo.
- **Anamnesis (`/anamnesis/{token}`)**: `anamnesis.js` lee el token del path,
  hace `GET` y `POST` contra `/api/v1/anamnesis/{token}` y usa `textContent`
  para insertar datos del paciente (evita XSS).
- **Comunicación**: `fetch` relativo al mismo origen; no hay build, npm ni
  framework de frontend. Tailwind y la fuente Inter se cargan por CDN.

### 3.5. Configuración y entornos

- `Settings` (`app/core/config.py`) es una instancia única creada al importar.
- En Vercel, si `DATABASE_URL` sigue siendo SQLite, se redirige a
  `sqlite:////tmp/odontologico.db`. Esa base es **efímera**: se pierde entre
  invocaciones/despliegues. Para persistencia real se debe configurar
  PostgreSQL (`postgresql+psycopg://...`).
- Las URLs `postgres://` y `postgresql://` se reescriben automáticamente al
  driver `psycopg` 3.
- `PUBLIC_BASE_URL` define la base de los enlaces de anamnesis. Si falta, en
  Vercel se usa `VERCEL_PROJECT_PRODUCTION_URL` o `VERCEL_URL`; en local,
  `http://localhost:8000`.
- El secreto de anamnesis sigue esta prioridad:
  `ANAMNESIS_TOKEN_SECRET` → SHA-256 derivado de
  `DATABASE_URL + APP_NAME + "anamnesis"`.

### 3.6. Transacciones, errores y límites

- `SessionLocal` usa `autoflush=False`, `autocommit=False` y
  `expire_on_commit=False`. Cada request recibe una sesión y la cierra al final.
- Los servicios hacen `commit()` y `rollback()` explícitos. No hay una capa que
  agrupe varias operaciones de servicios distintos en una sola transacción.
- Los errores de unicidad se traducen de `IntegrityError` a `ConflictoError`
  (HTTP 409), no a `500`.
- `AppError` permite adjuntar `extra` al JSON de error.
- Los listados tienen límites: turnos `limit <= 500`, evoluciones `<= 500`,
  fichas de salud `limit 500`; no hay paginación por cursor.

---

## 4. Dependencias principales

### 4.1. Runtime (`requirements.txt`)

| Dependencia | Versión | Propósito en la aplicación |
|---|---:|---|
| `fastapi` | 0.143.0 | Framework HTTP, inyección de dependencias, OpenAPI y validación de rutas. |
| `uvicorn[standard]` | 0.54.0 | Servidor ASGI para desarrollo local y ejecución en Vercel. |
| `SQLAlchemy` | 2.1.4 | ORM declarativo, engine, sesiones, relaciones y DDL. |
| `pydantic` | 2.14.1 | Schemas de entrada/salida, validadores y serialización. |
| `pydantic-settings` | 2.15.0 | Lectura de `.env` y variables de entorno tipadas. |
| `email-validator` | 2.3.0 | Soporte de `EmailStr` en el schema de paciente. |
| `httpx` | 0.28.1 | Cliente HTTP para WAHA (`/api/sendText`). |
| `psycopg[binary]` | 3.3.6 | Driver PostgreSQL 3 usado por SQLAlchemy. |
| `python-dotenv` | 1.2.4 | Carga de archivos `.env` (complemento de settings). |
| `tzdata` | 2026.5 | Base de zonas horarias en plataformas que no la traen. |
| `webauthn` | 3.0.1 | WebAuthn / passkeys: genera el desafío y verifica la firma de la huella o Face ID (clave pública COSE, origen y RP ID). |

### 4.2. Desarrollo (`requirements-dev.txt`)

| Dependencia | Versión | Propósito |
|---|---:|---|
| `pytest` | 9.1.1 | Ejecución de la suite de 1098 casos. |
| `esprima` | 4.0.1 | Parser JavaScript usado por pruebas de frontend/contratos. |

### 4.3. Frontend y herramientas externas

| Componente | Uso |
|---|---|
| HTML5 + CSS3 + JavaScript ES6 | Sin framework ni bundler. |
| Tailwind CSS (CDN) | Utilidades de layout y estilos del panel/móvil. |
| Google Fonts `Inter` | Tipografía del sistema. |
| SVG locales | Marca, logo y favicon en `app/static/img/`. |
| Vercel CLI | Deploy de producción desde `scripts/publicar.py`. |
| Git/GitHub | Control de versiones y respaldo. |

### 4.4. Dependencias que **no** se usan

- **Alembic**: no hay migraciones versionadas; se usan `create_all` y
  `app/db/migraciones.py`.
- **ReportLab / WeasyPrint**: el PDF se genera con `app/core/pdf.py`.
- **openpyxl / pandas**: el XLSX se lee/escribe con `zipfile` + `xml` en
  `app/core/planilla_aranceles.py`.
- **Redis / Celery / APScheduler**: no hay cola ni scheduler persistente.
- **JWT / bcrypt**: implementados en `app/core/security.py` (`PyJWT` 2.10.1 y
  `bcrypt` 5.0.0, fijados en `requirements.txt`). La cookie de sesión es
  `HttpOnly` + `SameSite=Lax`; el token también se devuelve como `Bearer`.
- **WebAuthn / passkeys**: `py_webauthn` 3.0.1 en `app/core/webauthn.py` (opciones,
  verificación de firma ES256/RS256/EdDSA y token de desafío firmado). El
  navegador sólo envía una firma; **no se guarda ningún dato biométrico**.
- **Node/npm**: el frontend se sirve tal cual.

---

## 5. Detalle de módulos y componentes

### 5.1. Punto de entrada e infraestructura

#### `app/main.py`

| Elemento | Función |
|---|---|
| `lifespan()` | Configura logging, ejecuta `init_db()` y registra el arranque/cierre. |
| `app` | Instancia FastAPI con título, versión, descripción y lifespan. |
| `CORSMiddleware` | Orígenes de `settings.cors_origins`; métodos GET, POST, PUT, PATCH, DELETE y OPTIONS. |
| `app_error_handler()` | Traduce `AppError` a `JSONResponse` con `detail` y `extra`. |
| `GET /health` | Devuelve estado, nombre y versión de la app. |
| `StaticFiles` | Monta `/static` sobre `app/static`. |
| `web_router` | Sirve `/`, `/medico` y `/anamnesis/{token}`. |
| `api_router` | Monta la API bajo `settings.api_v1_prefix` (`/api/v1`). |

#### `app/core/`

| Archivo | Funciones / clases principales | Propósito |
|---|---|---|
| `config.py` | `Settings`, `url_publica`, `anamnesis_secreto_efectivo`, `webauthn_rp_id`, `webauthn_rp_origin`, `whatsapp_envio_real` | Configuración tipada, adaptación a Vercel, normalización del driver PostgreSQL, secretos y Relying Party de WebAuthn. |
| `datetime_utils.py` | `utcnow`, `to_naive_utc`, `rango_del_dia`, `dia_semana_de` | Convención UTC naive y cálculo del día calendario (0 = domingo). |
| `exceptions.py` | `AppError`, `ValidacionError` (422), `RecursoNoEncontradoError` (404), `ConflictoError` (409), `TurnoSolapadoError`, `PacienteConTurnoSolapadoError` (400), `TurnoNoEncontradoError`, `TurnoYaFacturadoError`, `RespuestaWebhookInvalidaError` (400), `WhatsAppEnvioError` (502), `RegistroInmutableError` (403) | Errores de dominio con status HTTP. |
| `logging_config.py` | `configurar_logging()` | Un handler a stdout; no duplica si uvicorn ya configuró. |
| `money.py` | `redondear_monto`, `sumar_montos`, `multiplicar_monto`, `porcentaje_de` | Operaciones monetarias con `Decimal` y `ROUND_HALF_UP`. |
| `pagos.py` | `validar_modalidad_pago()` | Coherencia entre `tipo_pago` y `valor_pago`. |
| `whatsapp_utils.py` | `solo_digitos`, `normalizar_telefono_whatsapp`, `construir_enlace_click_to_chat` | Normalización de teléfonos y enlaces `wa.me` compartidos por recordatorios, bot, ficha y CLI (sin importar servicios). |
| `anamnesis_token.py` | `firmar_token_anamnesis`, `validar_token_anamnesis`, `construir_enlace_anamnesis`, `DatosTokenAnamnesis`, `TokenAnamnesisInvalidoError` | Token HMAC-SHA256 determinístico para la ficha pública. |
| `pdf.py` | `DocumentoPDF`, `Columna`, `ancho_texto`, `envolver`, `recortar`, `fecha_legible`, `nombre_archivo` | Generador PDF A4 con tablas, totales y paginado, sin dependencias. |
| `planilla_aranceles.py` | `leer_planilla`, `generar_csv`, `generar_xlsx`, `parsear_monto`, `canonizar_codigo`, `FilaPlanilla` | Importación/exportación de la planilla de aranceles (CSV/XLSX). |
| `security.py` | `MODULOS`, `hash_password`, `verificar_password`, `crear_token_acceso`, `get_current_user`, `require_module`, `LimitadorIntentos`, `limitador_login`, `limitador_biometria` | Contraseñas bcrypt, JWT HS256, permisos por módulo y límites de intentos. |
| `webauthn.py` | `opciones_de_registro`, `opciones_de_login`, `verificar_registro`, `verificar_login`, `crear_token_desafio`, `leer_token_desafio`, `b64url`, `bytes_de_b64url` | Huella / Face ID: desafío firmado y validación criptográfica con `py_webauthn`. |

#### `app/db/`

| Archivo | Elementos | Propósito |
|---|---|---|
| `base_class.py` | `Base(DeclarativeBase)` | Base común de todos los modelos. |
| `base.py` | Imports de todos los modelos (31 tablas) + `Base` | Garantiza que `Base.metadata` tenga todas las tablas. |
| `session.py` | `_crear_engine`, `engine`, `SessionLocal`, `get_db` | Engine SQLite/PostgreSQL, pool pre-ping, sesión por request. |
| `types.py` | `UTCDateTime` | `TIMESTAMP WITH TIME ZONE` en PostgreSQL, UTC naive en Python. |
| `init_db.py` | `init_db`, `drop_db` | `create_all`, columnas faltantes y seed del menú. |
| `migraciones.py` | `ColumnaNueva`, `COLUMNAS_NUEVAS`, `aplicar_columnas_faltantes` | `ALTER TABLE` aditivo e idempotente para bases existentes. |

**Columnas cubiertas por `COLUMNAS_NUEVAS`:**

| Tabla | Columna | DDL SQLite | DDL PostgreSQL |
|---|---|---|---|
| `doctores` | `tipo_pago` | `VARCHAR(15) NOT NULL DEFAULT 'DUENO'` | igual |
| `doctores` | `valor_pago` | `FLOAT` | `DOUBLE PRECISION` |
| `pacientes` | `dni` | `VARCHAR(20)` | `VARCHAR(20)` |
| `pacientes` | `obra_social_id` | `INTEGER` | `INTEGER` |
| `pacientes` | `numero_afiliado` | `VARCHAR(60)` | `VARCHAR(60)` |
| `pacientes` | `fecha_nacimiento` | `DATE` | `DATE` |
| `pacientes` | `estado_civil` | `VARCHAR(30)` | `VARCHAR(30)` |
| `pacientes` | `nacionalidad` | `VARCHAR(60)` | `VARCHAR(60)` |
| `pacientes` | `domicilio` | `VARCHAR(200)` | `VARCHAR(200)` |
| `pacientes` | `profesion` | `VARCHAR(120)` | `VARCHAR(120)` |
| `pacientes` | `titular` | `VARCHAR(120)` | `VARCHAR(120)` |
| `pacientes` | `lugar_trabajo` | `VARCHAR(120)` | `VARCHAR(120)` |
| `pacientes` | `jerarquia` | `VARCHAR(60)` | `VARCHAR(60)` |
| `turnos` | `whatsapp_mensaje_id` | `VARCHAR(128)` | `VARCHAR(128)` |

> Las **tablas nuevas** las crea `create_all`. Las **columnas nuevas** de tablas
> existentes deben agregarse a `COLUMNAS_NUEVAS`; `create_all` no las agrega.

#### `app/models/`

| Modelo | Tabla | Campos principales | Relaciones |
|---|---|---|---|
| `Doctor` | `doctores` | `id`, `nombre`, `especialidad`, `activo`, `tipo_pago`, `valor_pago` | 1-N turnos, disponibilidades, excepciones, evoluciones y movimientos. |
| `Paciente` | `pacientes` | `id`, `nombre`, `dni`, `telefono`, `email`, `obra_social_id`, `numero_afiliado`, filiatorios (`fecha_nacimiento`, `estado_civil`, `nacionalidad`, `domicilio`, `profesion`, `titular`, `lugar_trabajo`, `jerarquia`) | N-1 obra social; 1-N turnos; 1-1 historia clínica; 1-1 cuenta corriente. |
| `ObraSocial` | `obras_sociales` | `id`, `nombre`, `codigo`, `activa` | 1-N pacientes y aranceles. |
| `Turno` | `turnos` | `id`, `paciente_id`, `doctor_id`, fechas, estados, `whatsapp_mensaje_id` | N-1 paciente/doctor; 1-1 movimiento de caja. |
| `DisponibilidadDoctor` | `disponibilidad_doctores` | `id`, `doctor_id`, `dia_semana`, `hora_inicio`, `hora_fin` | N-1 doctor. |
| `DisponibilidadEspecifica` | `disponibilidad_especifica` | `id`, `doctor_id`, `fecha`, horas, `tipo` | N-1 doctor. |
| `HistoriaClinica` | `historias_clinicas` | `id`, `paciente_id`, `numero_ficha` | 1-1 paciente; 1-N evoluciones; 1-1 antecedentes; 1-1 odontograma; 1-1 ficha médica. |
| `EvolucionMedica` | `evoluciones_medicas` | `id`, `historia_clinica_id`, `doctor_id`, `fecha_atencion`, textos clínicos | N-1 historia/doctor; 1-N archivos. Inmutable. |
| `ArchivoAdjunto` | `archivos_adjuntos` | `id`, `evolucion_id`, `url_archivo`, `tipo_archivo`, `fecha_subida` | N-1 evolución. |
| `Prestacion` | `prestaciones` | `id`, `codigo_nomenclador`, `descripcion`, `valor_base`, `activa` | 1-N aranceles y detalles. |
| `ArancelObraSocial` | `aranceles_obra_social` | `id`, `obra_social_id`, `prestacion_id`, `monto_cubre_os`, `monto_coseguro_paciente` | N-1 obra social/prestación. |
| `MovimientoCaja` | `movimientos_caja` | `id`, `turno_id`, `doctor_id`, `fecha`, montos, `estado_pago`, `observaciones` | N-1 turno/doctor; 1-N detalles. |
| `DetalleMovimientoCaja` | `detalles_movimiento_caja` | `id`, `movimiento_caja_id`, `prestacion_id`, código/descripción, `cantidad`, montos | N-1 movimiento/prestación. |
| `OpcionMenuWhatsApp` | `opciones_menu_whatsapp` | `id`, `numero`, `titulo`, `tipo`, `respuesta`, `activa`, `orden` | Sin FK. |
| `AntecedentesSalud` | `antecedentes_salud` | `id`, `historia_clinica_id`, campos de la Historia Clínica General (familiares, personales, odontológicos, examen bucal y diagnóstico/plan), `completado`, `fecha_completado` | 1-1 historia clínica. Los **filiatorios** de la ficha no son columnas: se guardan en `pacientes`. |
| `Odontograma` | `odontogramas` | `id`, `historia_clinica_id`, `doctor_id`, prótesis fija/removible, coronas, dientes existentes, observaciones, `actualizado_en` | 1-1 historia clínica; 1-N dientes. |
| `OdontogramaDiente` | `odontograma_dientes` | `id`, `odontograma_id`, `diente` (FDI permanente 11-48 o temporario 51-85), `estado`, `notas` | N-1 odontograma; único por diente. |
| `FichaMedica` | `fichas_medicas` | `id`, `historia_clinica_id` (UQ), `vencimiento`, `grupo_familiar`, `parentesco`, `antecedentes_enfermedad`, `presencia_sarro`, `enfermedad_periodontal`, `actualizado_en` | 1-1 historia clínica; 1-N renglones de trabajo. |
| `FichaMedicaTrabajo` | `ficha_medica_trabajos` | `id`, `ficha_medica_id`, `orden`, `fecha`, `codigo`, `pieza`, `trabajo`, `debe`, `haber` | N-1 ficha médica. El saldo se calcula al leer. |
| `CuentaCorriente` | `cuentas_corrientes` | `id` (UUID), `paciente_id`, `saldo_actual` (`NUMERIC(10,2)`), `ultima_actualizacion` | 1-1 paciente; 1-N transacciones y planes (orden descendente por fecha). |
| `TransaccionCC` | `transacciones_cc` | `id` (UUID), `cuenta_corriente_id`, `tipo_movimiento`, `monto`, `descripcion`, `fecha`, `medio_pago` | N-1 cuenta. Libro mayor *append-only*. |
| `PlanCuotas` | `planes_cuotas` | `id` (UUID), `cuenta_corriente_id`, `monto_total_tratamiento`, `monto_entrega_inicial`, `cantidad_cuotas`, `monto_por_cuota`, `estado` | N-1 cuenta; `monto_financiado` y `ajuste_ultima_cuota` son propiedades. |
| `Proveedor` | `proveedores` | `id` (UUID), `nombre`, `telefono_contacto`, `tipo_proveedor`, `saldo_pendiente` (`NUMERIC(10,2)`) | Acreedor del consultorio; 1-N facturas. `facturas_abiertas` y `deuda_vencida` son propiedades. |
| `GastoFactura` | `gastos_facturas` | `id` (UUID), `proveedor_id`, `paciente_id`, `concepto`, `monto_total`, `monto_pagado`, `fecha_emision`, `fecha_vencimiento`, `estado_pago` | N-1 proveedor; N-1 paciente (opcional); 1-N pagos. `saldo_pendiente` y `vencida` son propiedades. |
| `PagoEgreso` | `pagos_egresos` | `id` (UUID), `gasto_factura_id`, `monto_pagado`, `metodo_pago`, `fecha_pago` | N-1 factura. *Append-only*. |
| `Usuario` | `usuarios` | `id` (UUID), `email` (UQ), `nombre_completo`, `hashed_password`, `es_superadmin`, `activo`, `doctor_id`, `modulos_permitidos` (JSON), `ultimo_acceso` | N-1 doctor opcional; 1-N credenciales biométricas. |
| `CredencialBiometrica` | `credenciales_biometricas` | `id` (UUID), `usuario_id`, `credential_id` (UQ, base64url), `public_key` (COSE), `sign_count`, `nombre_dispositivo`, `fecha_registro` | N-1 usuario; passkey de un celular o notebook. |

**Enumeraciones (`app/models/enums.py`):**

- `EstadoTurno`: `PENDIENTE`, `CONFIRMADO`, `CANCELADO`.
- `EstadoWhatsApp`: `PENDIENTE_ENVIO`, `ENVIADO`, `FALLIDO`, `RESPONDIDO`.
- `TipoOpcionMenu`: `TEXTO`, `PRECIO`, `OBRAS_SOCIALES`, `UBICACION`, `SECRETARIA`.
- `TipoPagoDoctor`: `DUENO`, `COMISION`, `SUELDO`.
- `EstadoPagoMovimiento`: `PENDIENTE`, `EN_PROCESO_LIQUIDACION`, `COBRADO`,
  `DEBITADO_OS`.
- `TipoDisponibilidadEspecifica`: `HABILITADO`, `BLOQUEADO`.
- `MedioPago`: `EFECTIVO`, `TRANSFERENCIA` (cómo paga el paciente; `VARCHAR(15)`).
- `TipoMovimientoCC`: `DEBITO`, `CREDITO` (se guarda como `VARCHAR(10)` con
  `native_enum=False` + `create_constraint=True`: lleva `CHECK` en la base).
- `EstadoPlanCuotas`: `ACTIVO`, `FINALIZADO`, `RECOBRABLE` (`VARCHAR(12)` con
  `CHECK`).
- `TipoProveedor`: `MECANICO_DENTAL`, `INSUMOS`, `SERVICIOS_IMPUESTOS`
  (`VARCHAR(20)` con `CHECK`).
- `EstadoPagoFactura`: `PENDIENTE`, `PARCIAL`, `PAGADO` (`VARCHAR(10)` con
  `CHECK`).
- `MetodoPagoEgreso`: `EFECTIVO`, `TRANSFERENCIA`, `TARJETA` (`VARCHAR(13)` con
  `CHECK`).

### 5.2. Schemas Pydantic (`app/schemas/`)

| Archivo | Clases principales | Uso |
|---|---|---|
| `doctor.py` | `DoctorBase`, `DoctorCreate`, `DoctorReplace`, `DoctorUpdate`, `DoctorRead` | CRUD del profesional y validación de pago. |
| `paciente.py` | `PacienteDatosFiliatorios`, `PacienteDatosAdministrativos`, `PacienteBase`, `PacienteCreate`, `PacienteUpdate`, `PacienteRead` | Normaliza DNI, email, cobertura, filiatorios (fecha `AAAA-MM-DD` no futura) y campos vacíos; `PacienteRead` calcula `edad`. |
| `turno.py` | `TurnoBase`, `TurnoCreate`, `TurnoUpdate`, `TurnoRead` | Normaliza fechas UTC naive y valida el rango. |
| `disponibilidad.py` | `DisponibilidadBase/Create/Read/Reemplazo`, `BloqueDisponible`, `ExcepcionFechaBase`, `DisponibilidadEspecificaCreate/Read/Reemplazo`, `RangoEfectivoRead`, `HorariosDisponiblesRead` | Serializa horas como `HH:MM` y rechaza solapes semanales. |
| `obra_social.py` | `ObraSocialBase`, `ObraSocialCreate`, `ObraSocialUpdate`, `ObraSocialRead` | Catálogo de coberturas. |
| `prestacion.py` | `PrestacionBase`, `PrestacionCreate`, `PrestacionUpdate`, `PrestacionRead` | Catálogo de prácticas. |
| `arancel.py` | `ArancelObraSocialBase/Create/Update/Read`, `ConvenioFilaBase`, `GuardarConvenioRequest`, `ConvenioFilaRead`, `ConvenioObraSocialRead`, `ImportarArancelesRequest`, `ImportarArancelesFilaRead`, `ImportarArancelesRead` | Aranceles, convenios y reporte de importación. |
| `historia_clinica.py` | `ArchivoAdjuntoCreate/Read`, `EvolucionMedicaCreate/Read`, `HistoriaClinicaDetalle` | Alta y lectura clínica; no hay Update. |
| `antecedentes_salud.py` | `DeclaracionSaludCreate`, `FichaMedicaUpdate`, `AntecedentesSaludRead`, `AnamnesisPublicaRead`, `AnamnesisGuardadaRead`, `FichaSaludPanelRead`, `FichaSaludEnlaceRead`, `FichaSaludEnvioCreate`, `FichaSaludEnvioRead` | Ficha pública (sólo paciente), ficha completa del panel (con examen y diagnóstico), **filiatorios** (se guardan en el paciente y viajan también en `datos_filiatorios`), alertas calculadas y envío manual del enlace. |
| `odontograma.py` | `OdontogramaDienteCreate/Read`, `OdontogramaUpdate`, `OdontogramaRead` | Gráfico dental: notación FDI permanente 11-48 y temporaria 51-85, estados del PDF y totales por color. |
| `ficha_medica.py` | `FichaMedicaTrabajoCreate/Read`, `FichaMedicaUpdate`, `FichaMedicaRead` | Hoja del paciente: cabecera, estado bucal, libro «Trabajo realizado» con saldo acumulado y datos filiatorios del paciente. |
| `facturacion.py` | `PrestacionFacturadaCreate`, `FacturarTurnoRequest`, `PresupuestoTurnoRequest`, `PresupuestoCobroRead`, `DetalleMovimientoCajaRead`, `MovimientoCajaRead`, `PrestacionesDisponiblesRead`, `CobrarMovimientoRequest`, `DebitarMovimientoRequest`, `ResumenCajaRead`, `PresentacionObraSocialRead`, `LiquidacionProfesionalesRead` | Cierre de visita, caja, presentaciones y liquidaciones. |
| `finanzas.py` | `AbrirPlanCuotasRequest`, `PlanCuotasAbiertoRead`, `PlanCuotasRead`, `PlanCuotasEstadoUpdate`, `RegistrarPagoRequest`, `PagoRegistradoRead`, `TransaccionCCRead`, `CuentaCorrienteRead`, `CobroCuentaCorrienteRead`, `CobrosCuentaCorrienteRead` | Consulta del saldo, apertura de planes de cuotas, pagos con su medio y cobros del período para la caja del día; importes en `Decimal` publicados como número JSON. |
| `egreso.py` | `ProveedorCreate/Read/DetalleRead`, `GastoFacturaCreate/Read`, `PagoEgresoCreate/Read`, `PagoEgresoRegistradoRead`, `DeudaPorTipoRead`, `ResumenEgresosRead` | Módulo 6: alta de proveedores, facturas recibidas (vencimiento por defecto a 30 días, `paciente_id` opcional), pagos de egresos y tablero de cuentas por pagar; importes en `Decimal` publicados como número JSON. |
| `whatsapp.py` | `WhatsAppText`, `WhatsAppButtonReply`, `WhatsAppContext`, `WhatsAppInteractive`, `WhatsAppInboundMessage`, `WhatsAppWebhookPayload`, `WebhookProcesadoResponse`, `RespuestaBot`, `RecordatorioEnviado`, `RecordatorioResultado`, `RecordatorioPendiente`, `RecordatorioMarcado` | Parseo del webhook y respuestas. |
| `opcion_menu_whatsapp.py` | `OpcionMenuBase`, `OpcionMenuCreate`, `OpcionMenuUpdate`, `OpcionMenuRead`, `MenuWhatsAppVistaPrevia` | CRUD y vista previa del menú. |
| `usuario.py` | `PasswordFuerte`, `LoginRequest`, `ModuloRead`, `UsuarioCreate`, `UsuarioPermisosUpdate`, `ResetPasswordRequest`, `UsuarioRead`, `SesionRead`, `MensajeRead` | Cuentas del panel, regla de contraseña fuerte, lectura sin hash y respuesta de sesión. |
| `webauthn.py` | `OpcionesWebAuthnRead`, `WebAuthnOpcionesLoginRequest`, `RegistroBiometricoRequest`, `LoginBiometricoRequest`, `CredencialBiometricaRead`, `CredencialRegistradaRead` | Huella / Face ID: opciones WebAuthn (JSON del navegador), desafío firmado y dispositivos registrados. |

### 5.3. Servicios (`app/services/`)

| Archivo | Funciones principales | Responsabilidad |
|---|---|---|
| `doctor_service.py` | `_validar_pago`, `obtener_doctor`, `listar_doctores`, `crear_doctor`, `reemplazar_doctor`, `actualizar_doctor`, `dar_de_baja` | CRUD, baja lógica, filtro por activo y coherencia de pago. |
| `paciente_service.py` | `_sin_acentos`, `_normalizar_busqueda`, `obtener_paciente`, `_resolver_cobertura`, `_validar_dni_unico`, `crear_paciente`, `listar_pacientes`, `actualizar_paciente` | Búsqueda tolerante, DNI único y traducción de cobertura texto → FK. |
| `obra_social_service.py` | `obtener_obra_social`, `_validar_nombre_libre`, `listar_obras_sociales`, `crear_obra_social`, `actualizar_obra_social`, `desactivar_obra_social`, `resolver_por_nombre` | Catálogo con nombre único, baja lógica y compatibilidad con texto heredado. |
| `prestacion_service.py` | `obtener_prestacion`, `obtener_prestacion_activa`, `_validar_codigo_libre`, `listar_prestaciones`, `crear_prestacion`, `actualizar_prestacion`, `desactivar_prestacion` | Catálogo de prácticas y bloqueo de prácticas inactivas al facturar. |
| `disponibilidad_service.py` | `listar_rangos`, `rangos_del_dia`, `agregar_rango`, `reemplazar_agenda`, `eliminar_rango`, `RangoEfectivo`, `DisponibilidadEfectivaDia`, `listar_excepciones`, `excepciones_del_dia`, `agregar_excepcion`, `reemplazar_excepciones_del_dia`, `eliminar_excepcion`, `rangos_efectivos_del_dia` | Agenda semanal, excepciones por fecha, unión/resta de tramos y precedencia. |
| `turno_service.py` | `_validar_solapamiento`, `_validar_paciente_ubicuo`, `crear_turno`, `listar_turnos`, `obtener_turno`, `actualizar_turno`, `_bloques_de_rangos`, `_turnos_vigentes_del_dia`, `sello_de_turnos`, `horarios_disponibles` | Alta/edición, solapamientos, agenda, bloques libres y la huella (`sello_de_turnos`) con la que el frontend detecta los cambios hechos por WhatsApp. |
| `historia_clinica_service.py` | `numero_ficha_de`, `obtener_historia`, `obtener_o_crear_historia`, `crear_evolucion`, `listar_evoluciones`, `obtener_evolucion`, `detalle_historia` | Ficha automática, evoluciones inmutables y línea de tiempo. |
| `anamnesis_service.py` | `obtener_formulario_publico`, `guardar_declaracion_publica`, `guardar_declaracion_turno`, `listar_fichas_panel`, `obtener_enlace_ficha`, `enviar_ficha`, `necesita_completar_anamnesis` | Token, alta/edición de la ficha médica completa (paciente y profesional), sincronización de los filiatorios en el paciente, panel de fichas y envío manual del enlace. |
| `odontograma_service.py` | `obtener_odontograma`, `guardar_odontograma`, `_aplicar_cabecera`, `_odontograma_de` | Lectura sin crear la historia, alta/corrección del gráfico y reemplazo del conjunto de dientes. |
| `ficha_medica_service.py` | `obtener_ficha`, `guardar_ficha`, `_armar_read`, `_aplicar_cabecera`, `_ficha_de` | Lectura sin crear la historia, alta/corrección de la cabecera y el estado bucal, reemplazo del libro de trabajos y cálculo del saldo acumulado. |
| `presupuesto_service.py` | `obtener_presupuesto_orm`, `_armar_read`, `_aplicar`, `listar_presupuestos`, `obtener_presupuesto`, `crear_presupuesto`, `actualizar_presupuesto`, `eliminar_presupuesto` | Cotizaciones con trabajos, entregas y saldo calculado (el total no se guarda: se recalcula de los renglones). |
| `presupuesto_pdf_service.py` | `construir_pdf`, `generar_pdf`, `_pagina_primera`, `_pagina_continuacion`, `_texto_detalle`, `_dibujar_item` | PDF del presupuesto con el diseño del consultorio y paginación automática. |
| `presupuesto_whatsapp_service.py` | `construir_mensaje`, `_resolver_telefono`, `enviar_presupuesto`, `_pesos`, `_mes_en_letras` | Envía el PDF del presupuesto por WAHA: mensaje con fecha, trabajos, total, entregas, saldo y forma de pago; valida el número, admite corregirlo y lo guarda en la ficha sólo después del envío exitoso. |
| `arancel_service.py` | `obtener_arancel`, `listar_aranceles`, `crear_arancel`, `actualizar_arancel`, `reemplazar_arancel`, `eliminar_arancel`, `resolver_arancel`, `mapa_aranceles`, `coseguro_sugerido`, `convenio_de_obra_social`, `guardar_convenio`, `importar_aranceles`, `plantilla_aranceles` | Acuerdo OS–práctica, grilla de convenios, importador y plantilla. |
| `facturacion_service.py` | `periodo_mensual`, `numero_presentacion`, `movimiento_de_turno`, `listar_movimientos`, `resumen_caja`, `_resolver_prestaciones`, `prestaciones_disponibles`, `presupuestar`, `facturar_turno`, `cobrar_movimiento`, `debitar_movimiento`, `presentacion_del_periodo`, `generar_presentacion` | Motor de facturación mixta, caja y presentaciones a obras sociales. |
| `finanzas_service.py` | `transaccion`, `obtener_cuenta_corriente`, `informe_cuentas_corrientes`, `abrir_plan_cuotas`, `registrar_pago`, `cambiar_estado_plan`, `cobros_del_periodo`, `listar_transacciones`, `eliminar_transaccion` | Cuenta corriente, libro mayor *append-only*, recálculo del saldo, informe consolidado de la cobranza, planes de cuotas dentro de una unidad de trabajo (`commit`/`rollback`) y cobros del período (con su medio de pago) para la caja del día. |
| `egreso_service.py` | `transaccion`, `_bloquear_proveedor`, `crear_proveedor`, `listar_proveedores`, `obtener_proveedor`, `registrar_factura`, `listar_facturas`, `registrar_pago`, `recalcular_saldo_proveedor`, `resumen_cuentas_por_pagar` | Módulo 6: alta de facturas recibidas (sube el saldo del proveedor), pagos atómicos (bajan el saldo de la factura y del proveedor), cartera por vencimiento y tablero de cuentas por pagar; `Decimal` sobre `Numeric(10, 2)` y bloqueo del proveedor con `SELECT … FOR UPDATE` + `populate_existing` (la resta parte siempre del saldo confirmado, nunca de una copia vieja del *identity map*). |
| `liquidacion_service.py` | `_honorarios`, `liquidar_profesionales` | Producción mensual y honorarios según `tipo_pago`. |
| `reporte_pdf_service.py` | `pdf_presentacion_obra_social`, `pdf_liquidacion_profesionales`, `nombre_archivo_presentacion`, `nombre_archivo_liquidacion` | Render PDF de los dos reportes de facturación. |
| `whatsapp_menu_service.py` | `opciones_por_defecto`, `contar_opciones`, `listar_opciones`, `obtener_menu_vigente`, `obtener_opcion`, `crear_opcion`, `actualizar_opcion`, `desactivar_opcion`, `sembrar_menu_por_defecto`, `restaurar_menu_por_defecto` | Menú configurable, unicidad de tecla y seed inicial. |
| `whatsapp_bot_service.py` | `normalizar_texto`, `detectar_opcion`, `es_saludo_inicial`, `normalizar_destinatario`, `formatear_importe`, `obtener_prestacion_consulta`, `listar_obras_sociales_activas`, `mensaje_menu`, `mensaje_precio_consulta`, `mensaje_obras_sociales`, `mensaje_ubicacion`, `responder_mensaje` | Árbol de decisión del FAQ Bot y redacción de respuestas. |
| `whatsapp_service.py` | `construir_payload_recordatorio`, `enviar_mensaje_recordatorio`, `construir_payload_texto`, `enviar_mensaje_texto`, `construir_payload_archivo`, `enviar_archivo_whatsapp`, `enviar_recordatorios`, `enviar_recordatorio_pendiente`, `marcar_recordatorio_enviado`, `es_evento_de_mensaje`, `telefono_de_chat`, `numero_real_de_mensaje`, `extraer_mensaje`, `normalizar_telefono_waha`, `construir_mensaje_recordatorio`, `construir_enlace_whatsapp`, `listar_recordatorios_click_to_chat` | Transporte WAHA (`sendText` y `sendFile`), recordatorios (tarea programada y envío desde el panel), webhook (incluye remitentes `@lid`) y enlaces `wa.me`. |
| `whatsapp_conversacion_service.py` | `obtener_conversacion`, `marcar_confirmacion_pendiente`, `marcar_menu`, `cerrar_confirmacion`, `obtener_confirmacion_pendiente` | Estado de conversación por teléfono (menú / confirmación pendiente). |
| `usuario_service.py` | `normalizar_email`, `contar_superadmins_activos`, `listar_usuarios`, `obtener_por_email`, `obtener_usuario`, `crear_usuario`, `actualizar_permisos`, `resetear_password`, `registrar_acceso`, `leer_usuario` | Cuentas del panel: email único, hash bcrypt, regla del último superadmin, vínculo con el odontólogo y lectura sin contraseña. |
| `credencial_service.py` | `listar_credenciales`, `ids_de_credenciales`, `contar_credenciales`, `buscar_por_credential_id`, `guardar_credencial`, `actualizar_contador`, `eliminar_credencial` | Passkeys de WebAuthn: alta de un dispositivo, búsqueda por `credential_id`, actualización del contador anti-clonación y baja. |

**Orden de dependencia entre servicios (resumen):**

```
whatsapp_bot → whatsapp_service / whatsapp_conversacion_service → anamnesis_service → historia_clinica_service
liquidacion → facturacion → arancel / obra_social / prestacion
finanzas → paciente
egreso → paciente
turno → disponibilidad / doctor
paciente → obra_social
```

No hay ciclos de importación entre módulos de servicio en el estado actual.

### 5.4. Catálogo de endpoints

**Códigos HTTP habituales:** `200` lectura/actualización, `201` alta, `204`
borrado sin cuerpo, `400` payload/regla inválida o paciente ubicuo, `403`
registro inmutable, `404` recurso inexistente, `405` método no permitido, `409`
conflicto de unicidad/solapamiento/estado, `422` validación Pydantic, `502`
fallo de WhatsApp.

> En las tablas de rutas, `{id}` es una abreviatura didáctica. El nombre exacto
> del parámetro está en OpenAPI (`{doctor_id}`, `{paciente_id}`,
> `{obra_social_id}`, `{turno_id}`, `{prestacion_id}`, `{arancel_id}`,
> `{movimiento_id}`, `{opcion_id}`, `{evolucion_id}`). La validación automática
> confirma que las **85 combinaciones método + ruta** del OpenAPI están
> documentadas.

#### 5.4.1. Salud, interfaz y recursos básicos

| Método | Ruta | Resumen |
|---|---|---|
| `GET` | `/health` | Estado, nombre y versión de la app. |
| `GET` | `/` | Panel HTML de la secretaría. |
| `GET` | `/medico` | Vista HTML móvil del odontólogo. |
| `GET` | `/reservar` | Portal HTML público de turnos (Módulo 7). |
| `GET` | `/anamnesis/{token}` | Página HTML pública de la ficha de salud. |
| `GET` | `/docs` | Swagger UI generado por FastAPI. |
| `GET` | `/redoc` | ReDoc generado por FastAPI. |
| `GET` | `/openapi.json` | Esquema OpenAPI. |
| `GET` | `/static/*` | CSS, JS, SVG y demás recursos estáticos. |

#### 5.4.2. Doctores, disponibilidad, obras sociales, pacientes y turnos

| Método | Ruta | Resumen / regla |
|---|---|---|
| `POST` | `/api/v1/doctores` | Crea profesional; valida `tipo_pago`/`valor_pago`. |
| `GET` | `/api/v1/doctores?activos=` | Lista ordenada por nombre; filtro opcional. |
| `GET` | `/api/v1/doctores/{id}` | Detalle o 404. |
| `PUT` | `/api/v1/doctores/{id}` | Reemplazo total; `activo` omitido queda `true`. |
| `PATCH` | `/api/v1/doctores/{id}` | Actualización parcial; también baja/reactivación lógica. |
| `DELETE` | `/api/v1/doctores/{id}` | Baja lógica (`activo=false`), idempotente. |
| `GET` | `/api/v1/doctores/{id}/disponibilidad` | Agenda semanal ordenada. |
| `POST` | `/api/v1/doctores/{id}/disponibilidad` | Agrega rango; solape mismo día → 409. |
| `PUT` | `/api/v1/doctores/{id}/disponibilidad` | Reemplaza la semana completa; solapes → 422. |
| `DELETE` | `/api/v1/doctores/{id}/disponibilidad/{rango_id}` | Elimina un rango semanal. |
| `GET` | `/api/v1/doctores/{id}/disponibilidad-especifica` | Lista excepciones por fecha. |
| `POST` | `/api/v1/doctores/{id}/disponibilidad-especifica` | Agrega tramo `HABILITADO`/`BLOQUEADO`. |
| `PUT` | `/api/v1/doctores/{id}/disponibilidad-especifica/{fecha}` | Reemplaza los tramos de una fecha. |
| `DELETE` | `/api/v1/doctores/{id}/disponibilidad-especifica/{excepcion_id}` | Elimina una excepción. |
| `GET` | `/api/v1/doctores/{id}/horarios-disponibles` | Bloques libres; `duracion_minutos` 5-240. |
| `POST` | `/api/v1/obras-sociales` | Crea cobertura; nombre único (case-insensitive). |
| `GET` | `/api/v1/obras-sociales?activas=&nombre=` | Lista/busca coberturas. |
| `GET` | `/api/v1/obras-sociales/{id}` | Detalle. |
| `PUT` | `/api/v1/obras-sociales/{id}` | Reemplazo total. |
| `PATCH` | `/api/v1/obras-sociales/{id}` | Edición parcial/reactivación. |
| `DELETE` | `/api/v1/obras-sociales/{id}` | Baja lógica (`activa=false`). |
| `POST` | `/api/v1/pacientes` | Crea paciente; DNI único, cobertura resuelta, categoría del catálogo y datos filiatorios opcionales. |
| `GET` | `/api/v1/pacientes?telefono=&dni=&buscar=` | Filtros exactos o búsqueda por nombre/DNI. |
| `GET` | `/api/v1/pacientes/{id}` | Detalle (incluye `categoria_nombre` y `categoria_alerta`). |
| `PATCH` | `/api/v1/pacientes/{id}` | Edición parcial; `null` limpia campos. |
| `GET` | `/api/v1/categorias-paciente?activas=` | Catálogo de categorías (todas o sólo activas). |
| `POST` | `/api/v1/categorias-paciente` | Crea categoría; el código es único (`409`). |
| `GET` | `/api/v1/categorias-paciente/{id}` | Detalle de la categoría. |
| `PUT` | `/api/v1/categorias-paciente/{id}` | Reemplazo total. |
| `PATCH` | `/api/v1/categorias-paciente/{id}` | Edición parcial/reactivación; si cambia el código, actualiza los pacientes. |
| `DELETE` | `/api/v1/categorias-paciente/{id}` | Baja lógica (`activa=false`); la categoría por defecto responde `422`. |
| `POST` | `/api/v1/turnos` | Crea turno; valida solapes de doctor y paciente. |
| `GET` | `/api/v1/turnos?skip=&limit=&doctor_id=&paciente_id=&fecha_desde=&fecha_hasta=` | Lista paginada (máx. 500) por rango. |
| `GET` | `/api/v1/turnos/sello` | Huella (`sha1`) del estado de todos los turnos + cantidad. El panel y la vista móvil la consultan cada 10 s y releen los turnos sólo si cambió, para ver al instante la respuesta del paciente por WhatsApp. |
| `GET` | `/api/v1/turnos/{id}` | Detalle. |
| `PATCH` | `/api/v1/turnos/{id}` | Reprograma, reasigna, confirma, cancela o reactiva. |

#### 5.4.3. Historia clínica, ficha médica del paciente y odontograma

| Método | Ruta | Resumen / regla |
|---|---|---|
| `POST` | `/api/v1/pacientes/{id}/evoluciones` | Alta de evolución; crea la ficha si falta. |
| `GET` | `/api/v1/pacientes/{id}/evoluciones?skip=&limit=` | Línea de tiempo descendente (máx. 500). |
| `GET` | `/api/v1/pacientes/{id}/historia-clinica` | Ficha + evoluciones + antecedentes; sólo lectura. |
| `GET` | `/api/v1/pacientes/{id}/historia-clinica/pdf` | Historia Clínica General en PDF sobre la plantilla de papel (`?doctor_id=` opcional); anexo con odontograma y textos largos. |
| `GET` | `/api/v1/evoluciones/{id}` | Evolución puntual; sólo lectura. |
| `GET` | `/api/v1/pacientes/{id}/odontograma` | Gráfico dental + prótesis + totales; `id` en `null` si no se cargó. |
| `PUT` | `/api/v1/pacientes/{id}/odontograma` | Guarda el odontograma completo (FDI permanente 11-48 y temporaria 51-85; reemplaza los dientes). |
| `GET` | `/api/v1/pacientes/{id}/ficha-medica` | Hoja del paciente: datos filiatorios, vencimiento, grupo familiar, parentesco, antecedentes, sarro/periodontal y libro «Trabajo realizado» con saldo; `id` en `null` si no se cargó. |
| `PUT` | `/api/v1/pacientes/{id}/ficha-medica` | Guarda la ficha completa (crea la historia; reemplaza el libro, descarta renglones en blanco y recalcula el saldo). |
| `GET` | `/api/v1/anamnesis/panel?dias=&solo_pendientes=` | Turnos próximos con estado de ficha y enlace. |
| `GET` | `/api/v1/anamnesis/panel/{turno_id}/enlace?telefono=` | Enlace firmado, mensaje y `wa.me` de cualquier turno no cancelado. |
| `POST` | `/api/v1/anamnesis/panel/{turno_id}/enviar` | Prepara (`manual`) o envía (`api`) la ficha; no marca el recordatorio. |
| `PUT` | `/api/v1/anamnesis/panel/{turno_id}` | Carga/corrige la ficha completa (incluye examen bucal y diagnóstico). |
| `GET` | `/api/v1/anamnesis/{token}` | Contexto público de la ficha; no crea historia. |
| `POST` | `/api/v1/anamnesis/{token}` | Guarda/actualiza la declaración del paciente y completa la ficha. |

> No existen `PUT`, `PATCH` ni `DELETE` para evoluciones: cualquier intento
> devuelve `405 Method Not Allowed`.
>
> Los **datos filiatorios** de la ficha no son columnas de `antecedentes_salud`:
> el `POST` público y el `PUT` del panel los sincronizan en `pacientes`, y las
> lecturas (`GET /anamnesis/{token}`, `GET /anamnesis/panel`,
> `GET /pacientes/{id}/historia-clinica`) los devuelven dentro de
> `antecedentes_salud` —y en `datos_filiatorios` para precargar el formulario
> aunque la ficha siga pendiente.

#### 5.4.4. Prestaciones y aranceles

| Método | Ruta | Resumen / regla |
|---|---|---|
| `POST` | `/api/v1/prestaciones` | Crea práctica; código único, se guarda en mayúsculas. |
| `GET` | `/api/v1/prestaciones?activas=&buscar=` | Lista/busca por código o descripción. |
| `GET` | `/api/v1/prestaciones/{id}` | Detalle. |
| `PUT` | `/api/v1/prestaciones/{id}` | Reemplazo total. |
| `PATCH` | `/api/v1/prestaciones/{id}` | Edición parcial/reactivación. |
| `DELETE` | `/api/v1/prestaciones/{id}` | Baja lógica (`activa=false`). |
| `GET` | `/api/v1/obras-sociales/{id}/aranceles?prestacion_id=` | Aranceles de una cobertura. |
| `POST` | `/api/v1/obras-sociales/{id}/aranceles` | Alta de arancel para una práctica; par único. |
| `GET` | `/api/v1/aranceles/{id}` | Detalle del arancel. |
| `PUT` | `/api/v1/aranceles/{id}` | Reemplazo de montos. |
| `PATCH` | `/api/v1/aranceles/{id}` | Edición parcial de montos. |
| `DELETE` | `/api/v1/aranceles/{id}` | Baja física del acuerdo. |
| `GET` | `/api/v1/obras-sociales/{id}/convenio` | Grilla completa con coseguro sugerido y totales. |
| `PUT` | `/api/v1/obras-sociales/{id}/convenio` | Guarda la grilla en lote (una transacción). |
| `GET` | `/api/v1/obras-sociales/{id}/convenio/plantilla?formato=csv\|xlsx` | Descarga plantilla con `codigo` y `precio_cobertura`. |
| `POST` | `/api/v1/obras-sociales/{id}/importar-aranceles` | Importa CSV/XLSX; admite `simular=true`. |

#### 5.4.5. Facturación, caja, liquidaciones, tareas y WhatsApp

| Método | Ruta | Resumen / regla |
|---|---|---|
| `POST` | `/api/v1/turnos/{id}/facturar` | Cierra la visita y crea el movimiento de caja con su `medio_pago` (`EFECTIVO` por defecto / `TRANSFERENCIA`). |
| `POST` | `/api/v1/turnos/{id}/presupuesto` | Calcula el cobro sin escribir. |
| `GET` | `/api/v1/turnos/{id}/prestaciones-disponibles` | Prácticas activas con arancel resuelto. |
| `GET` | `/api/v1/turnos/{id}/facturacion` | Indica si el turno ya está facturado. |
| `GET` | `/api/v1/movimientos-caja/resumen?desde=&hasta=` | Totales de caja del rango: `monto_efectivo`, `monto_transferencia`, `monto_cobrado_paciente`, saldo de la OS y lo ingresado por cuentas corrientes (`monto_cc*`), con `total_ingresos`. |
| `GET` | `/api/v1/movimientos-caja?desde=&hasta=&doctor_id=&estado_pago=` | Lista de movimientos. |
| `GET` | `/api/v1/movimientos-caja/{id}` | Detalle con prácticas. |
| `POST` | `/api/v1/movimientos-caja/{id}/cobrar` | Marca cobro de la OS; importe opcional. |
| `POST` | `/api/v1/movimientos-caja/{id}/debitar` | Marca débito; motivo obligatorio. |
| `GET` | `/api/v1/liquidaciones/obras-sociales?obra_social_id=&anio=&mes=` | Presentación del período (sólo lectura). |
| `POST` | `/api/v1/liquidaciones/obras-sociales` | Genera presentación: `PENDIENTE` → `EN_PROCESO`. |
| `GET` | `/api/v1/liquidaciones/profesionales?anio=&mes=&doctor_id=` | Producción y honorarios del mes. |
| `GET` | `/api/v1/liquidaciones/obras-sociales/pdf?...` | Presentación en PDF. |
| `GET` | `/api/v1/liquidaciones/profesionales/pdf?...` | Liquidación en PDF. |
| `GET` / `POST` | `/api/v1/tareas/enviar-recordatorios?dias=` | Dispara recordatorios del día `hoy + N`; requiere `Bearer CRON_SECRET`. |
| `POST` | `/api/v1/whatsapp/webhook` | Procesa eventos de WAHA: confirmación por texto y menú del bot. |
| `GET` | `/api/v1/whatsapp/recordatorios-pendientes?dias=` | Lista con enlace `wa.me` y mensaje redactado. |
| `POST` | `/api/v1/whatsapp/recordatorios-pendientes/{turno_id}/enviar` | Envía el recordatorio por WAHA (`404`/`409`/`422`); deja el turno `ENVIADO` y la confirmación pendiente. |
| `POST` | `/api/v1/whatsapp/recordatorios-pendientes/{turno_id}/enviado` | Marca `ENVIADO` el aviso mandado por Click-to-Chat y registra la confirmación pendiente. |
| `GET` | `/api/v1/whatsapp/menu?activas=` | Lista opciones del FAQ Bot. |
| `POST` | `/api/v1/whatsapp/menu` | Crea opción; número de un dígito único. |
| `GET` | `/api/v1/whatsapp/menu/vista-previa` | Texto del menú activo. |
| `POST` | `/api/v1/whatsapp/menu/restaurar` | Restaura las cuatro opciones históricas. |
| `GET` | `/api/v1/whatsapp/menu/{id}` | Detalle de una opción. |
| `PUT` | `/api/v1/whatsapp/menu/{id}` | Reemplazo completo. |
| `PATCH` | `/api/v1/whatsapp/menu/{id}` | Edición parcial/reactivación. |
| `DELETE` | `/api/v1/whatsapp/menu/{id}` | Baja lógica (`activa=false`). |
| `POST` | `/api/v1/presupuestos/{id}/whatsapp` | **Presupuesto por WhatsApp:** genera el PDF, arma el resumen y lo manda con `POST {WAHA_URL}/api/sendFile` (`file.data` en base64, `caption` y `session`). `telefono` opcional (sin él usa el de la ficha); `actualizar_telefono=true` guarda el número corregido **después** del envío exitoso. `404` presupuesto inexistente, `422` número inválido, `502` fallo de WAHA; sin credenciales responde `simulado=true` sin salir a la red. |
| `GET` | `/api/v1/presupuestos/{id}/pdf` | PDF del presupuesto con el diseño del consultorio (`application/pdf`, inline). |

#### 5.4.6. Cuenta corriente y financiación

| Método | Ruta | Resumen / regla |
|---|---|---|
| `GET` | `/api/v1/finanzas/cuenta-corriente/paciente/{id}` | Saldo, totales e historial (del más nuevo al más viejo). Sin movimientos: `existe_cuenta=false` con saldo `0.00`; paciente inexistente: `404`. |
| `GET` | `/api/v1/finanzas/cuentas-corrientes` | **Informe consolidado:** una fila por paciente con cuenta (plan, `total_debitos`, `total_creditos`, `saldo_actual`) y al pie `deuda_total` —sólo saldos deudores—, `saldo_a_favor_total`, `total_debitado`, `total_cobrado` y los conteos. Sólo lectura. |
| `POST` | `/api/v1/finanzas/plan-cuotas` | Abre el plan: debita el total, calcula entrega inicial (50 % por defecto) y cuotas. La entrega se cobra con su `medio_pago`. Un porcentaje que cubre el total: `422`. |
| `POST` | `/api/v1/finanzas/pagar` | Registra un `CREDITO` (cuota o pago a cuenta) con su `medio_pago` (`EFECTIVO` por defecto / `TRANSFERENCIA`) y devuelve el saldo, más `saldo_a_favor` si pagó de más. Plan de otro paciente o medio inválido: `422`. |
| `GET` | `/api/v1/finanzas/cobros-cuenta-corriente?desde=&hasta=&medio_pago=` | **Caja del día:** créditos del rango (entrega, cuotas y pagos a cuenta) con paciente, concepto y medio, más `total`, `total_efectivo` y `total_transferencia`. Los pagos sin medio cuentan como efectivo. |
| `PATCH` | `/api/v1/finanzas/plan-cuotas/{id}/estado` | `ACTIVO` ↔ `RECOBRABLE` (cobranza). `FINALIZADO` a mano: `422`; cuenta saldada: `409`; plan inexistente: `404`. |
| `GET` | `/api/v1/finanzas/transacciones?paciente_id=&desde=&hasta=&tipo_movimiento=` | **Módulo de borrado:** libro mayor de todas las cuentas con su paciente. Paciente inexistente: `404`. Sólo lectura. |
| `DELETE` | `/api/v1/finanzas/cuenta-corriente/transacciones/{id}` | **Módulo de borrado:** elimina un movimiento, **recalcula el saldo** desde el libro mayor, re-sincroniza los planes y borra la cuenta si queda vacía (`cuenta_eliminada`). `404` si no existe. |

> Los importes viajan como número JSON pero se calculan en `Decimal` en el
> servidor (`Numeric(10, 2)`): el redondeo nunca ocurre en el cliente y el saldo
> se reconstruye sumando el libro mayor, no incrementándolo.
>
> **Interfaz:** la pestaña **Cuenta corriente** del panel (`index.html` +
> `app.js`, grupo *Operación* del menú) consume estas rutas: el
> desplegable de pacientes pide la cuenta del elegido, la tabla de planes ofrece
> *Registrar pago* (precarga el valor de una cuota en el formulario), *A
> cobranza* y *Reactivar*, y los dos formularios de la vista abren el plan y
> registran el pago, cada uno con su selector de **medio** (`#cc-plan-medio`,
> `#cc-pago-medio`). El libro mayor muestra una columna **Medio** en cada cobro.
> Un paciente sin movimientos llega con `existe_cuenta = false` y el saldo en
> cero.
>
> El botón **Informe** del encabezado abre el modal `#modal-informe-cc` y pide
> `/finanzas/cuentas-corrientes`: KPIs (pacientes con cuenta, **deuda total**,
> total cobrado y saldo a favor), la tabla de todos los pacientes (nombre en
> negrita con DNI y teléfono, plan con cuotas y estado, total debitado, **pagó** y
> **debe**, con «A favor» o «Saldada» cuando corresponde) y el pie con la **deuda
> total de los pacientes**. El botón *Imprimir* arma el informe en una pestaña
> nueva con su propia hoja de estilo y abre el diálogo de impresión (o «Guardar
> como PDF»); no hay endpoint de PDF para este informe.
>
> **Módulo de borrado (pestaña «Borrar movimientos»).** Es la herramienta de
> depuración del circuito financiero, en el grupo *Operación* del menú, con dos
> paneles independientes:
>
> * **Movimientos de caja** (`GET /movimientos-caja` + `DELETE
>   /movimientos-caja/{id}`): cierres de visita del período (30 días por defecto)
>   con buscador local por paciente o DNI, cobertura, efectivo, saldo de la OS y
>   estado del cobro. Al borrar uno se eliminan también sus prácticas y el turno
>   vuelve a quedar sin facturar.
> * **Movimientos de cuenta corriente** (`GET /finanzas/transacciones` +
>   `DELETE /finanzas/cuenta-corriente/transacciones/{id}`): el libro mayor de
>   **todas** las cuentas, con filtros por paciente, rango de fechas y tipo
>   (`DEBITO`/`CREDITO`). El servidor reconstruye el saldo desde el libro mayor,
>   re-sincroniza los planes de cuotas y, si la cuenta queda sin movimientos ni
>   planes, la elimina (`cuenta_eliminada`).
>
> Los dos paneles permiten tildar filas y **borrar en lote**, y siempre piden
> confirmación con el detalle del movimiento (paciente, fecha, importes y estado)
> porque la operación **no se puede deshacer**. Las comprobaciones del frontend
> verifican que cada `getElementById` del módulo (`dep-*`) exista en el HTML.

#### 5.4.7. Proveedores, gastos y cuentas por pagar (Módulo 6)

| Método | Ruta | Resumen / regla |
|---|---|---|
| `POST` | `/api/v1/egresos/proveedores` | Alta del acreedor (`MECANICO_DENTAL`, `INSUMOS`, `SERVICIOS_IMPUESTOS`) con `saldo_pendiente` en `0.00`. Nombre vacío o rubro inexistente: `422`. |
| `GET` | `/api/v1/egresos/proveedores?tipo_proveedor=&solo_con_deuda=` | Listado alfabético con `saldo_pendiente`, `deuda_vencida` y `facturas_abiertas`. |
| `GET` | `/api/v1/egresos/proveedores/{id}` | Detalle con todas sus facturas (la más nueva primero) y los pagos de cada una. `404` si no existe. |
| `POST` | `/api/v1/egresos/facturas` | Registra la factura (`PENDIENTE`, `monto_pagado = 0`) y **aumenta** el saldo del proveedor en la misma transacción. `paciente_id` sólo con proveedor `MECANICO_DENTAL` (`422` en otro rubro); proveedor o paciente inexistente: `404`; vencimiento anterior a la emisión: `422`. |
| `GET` | `/api/v1/egresos/facturas?proveedor_id=&estado_pago=&paciente_id=&solo_vencidas=` | Cartera ordenada por vencimiento (lo que hay que pagar primero). |
| `POST` | `/api/v1/egresos/pagar` | Aplica el pago con su `metodo_pago` (`EFECTIVO` por defecto, `TRANSFERENCIA`, `TARJETA`), acumula `monto_pagado`, deja la factura en `PARCIAL`/`PAGADO` y **resta** el importe del saldo del proveedor. Pago mayor al saldo o factura ya paga: `422`; factura inexistente: `404`. |
| `GET` | `/api/v1/egresos/cuentas-por-pagar` | Tablero: `total_facturado`, `total_pagado`, `deuda_total`, `deuda_vencida`, `cantidad_proveedores`, `cantidad_facturas_abiertas` y `por_tipo`. |

> **Atomicidad:** la factura y el saldo del proveedor (o el pago, el estado y el
> saldo) se confirman en un único `COMMIT`; el proveedor se bloquea con
> `SELECT … FOR UPDATE` en PostgreSQL y se relee con `populate_existing` (la resta
> parte siempre del saldo confirmado, nunca de una copia vieja en memoria); los
> importes se calculan en `Decimal` sobre `Numeric(10, 2)`. El detalle está en
> §6.4.22-6.4.24.
>
> **Panel.** La pestaña **Proveedores y egresos** (`data-view="egresos"`, grupo
> *Operación*) opera el módulo completo: tablero de deuda total, vencida y por
> rubro, alta de proveedor, tabla de proveedores con su saldo y la cartera de
> facturas por vencimiento, con el alta de factura y el pago en dos modales
> (importe precargado con el saldo, medio de pago y fecha). El paciente sólo se
> habilita en un proveedor `MECANICO_DENTAL` y un pago mayor al saldo se avisa
> antes de enviarlo. Los endpoints siguen disponibles en Swagger (`/docs`) o
> `curl`.

#### 5.4.8. Portal público de turnos (Módulo 7)

Router **sin** `get_current_user` ni `require_module`, pensado para el paciente
que abre `/reservar` desde el celular. Se protege con rate limiting por IP
(`app/core/rate_limit.py`, ventana deslizante) y con respuestas mínimas.

| Método | Ruta | Resumen / regla |
|---|---|---|
| `GET` | `/api/v1/portal-turnos/inicial` | Doctores activos (`id`, `nombre`, `especialidad`) y obras sociales activas. Público. |
| `GET` | `/api/v1/portal-turnos/disponibilidad?doctor_id=&fecha=` | Horas libres (`HH:MM`) con la agenda del Módulo 1 y los turnos vigentes; descarta horas pasadas, fecha pasada → `422`. No expone datos de pacientes. |
| `GET` | `/api/v1/portal-turnos/buscar-paciente?dni=` | `nuevo: true` o `nombre` de pila + obra social + `telefono_enmascarado` (`***4589`). DNI inválido → `422`; rate limited. |
| `POST` | `/api/v1/portal-turnos/reservar` | Crea/actualiza paciente y turno. Tope de 2 futuros activos → `409` con `limite_turnos`; doble reserva → `409`; guarda `turno.motivo_consulta`. |
| `POST` | `/api/v1/portal-turnos/cancelar` | DNI + código HMAC (u id del turno). Sólo ≥ 12 h antes (`PORTAL_CANCELACION_HORAS`); idempotente; libera el bloque. |

> **Concurrencia y privacidad.** `reservar` bloquea la fila del odontólogo con
> `SELECT … FOR UPDATE` (PostgreSQL), recalcula la disponibilidad dentro de la
> misma transacción y confirma el turno con el índice único parcial
> `uq_turno_doctor_fecha_inicio` como última barrera. Cualquier `IntegrityError`
> hace `rollback` completo. El código de cancelación es un HMAC-SHA256 corto de
> `turno_id + DNI + SECRET_KEY`: no se persiste y necesita el DNI para usarse.
> El portal devuelve `429` con `Retry-After` al superar `PORTAL_MAX_PETICIONES`
> (lecturas) o `PORTAL_MAX_OPERACIONES` (reservas/cancelaciones) por IP en
> `PORTAL_VENTANA_SEGUNDOS`.

### 5.5. Interfaz web (`app/web` y `app/static`)

#### `app/web/router.py`

| Ruta | Archivo | Detalle |
|---|---|---|
| `GET /` | `index.html` | Panel principal de la secretaría; `Cache-Control: no-cache, must-revalidate`. |
| `GET /medico` | `medico.html` | Agenda móvil del odontólogo; `Cache-Control: no-cache, must-revalidate`. |
| `GET /reservar` | `reservar.html` | Portal público de turnos mobile-first (`reservar.css` + `reservar.js`); no pide sesión y no muestra el menú del ERP. |
| `GET /anamnesis/{token}` | `anamnesis.html` | Ficha pública; agrega `Cache-Control: no-store`, `Referrer-Policy: no-referrer` y `X-Robots-Tag: noindex`. |

`STATIC_DIR`, `INDEX_FILE`, `MEDICO_FILE` y `ANAMNESIS_FILE` resuelven rutas
absolutas con `pathlib`.

> **Por qué el panel no se cachea.** `StaticFiles` no envía `Cache-Control`, así
> que el navegador aplicaba su heurística y podía seguir usando un `app.js`
> anterior después de una actualización. El síntoma era desconcertante: la
> pestaña nueva aparecía en el menú pero el click **no hacía nada**, porque
> `cambiarVista()` ignora las vistas que no figuran en `VISTAS`. Por eso el
> middleware `revalidar_estaticos` (`app/main.py`) marca `no-cache` todo lo que
> se sirve desde `/static` y las páginas del panel hacen lo propio con
> `SIN_CACHE`: el navegador revalida contra el `ETag` y recibe `304` cuando el
> archivo no cambió. Como red de seguridad, `index.html` incluye un guardián que
> compara los enlaces `.nav-link[data-view]` del menú con las claves de
> `OdontoApp.VISTAS` y, si falta alguna, muestra un aviso con un botón para
> recargar (además de un `console.warn` en `cambiarVista`).

> **Por qué las vistas cuelgan directo de `<main>`.** `cambiarVista()` oculta
> todas las secciones salvo la activa, así que todo lo que quede *dentro* de una
> vista desaparece con ella. Al insertar la vista de **cuenta corriente** faltó
> el `</section>` de **facturación**: el navegador anidó la vista nueva (y los
> modales que vienen después en el documento, incluidos `#modal-turno` y
> `#modal-cobro`) dentro de `#view-facturacion`. Como esa sección arranca con
> `.hide`, los diálogos se abrían con `classList.remove("hide")` pero seguían
> dentro de un `display: none`: **«Nuevo turno» sólo respondía en facturación** y
> el botón **«Cobrar»** del panel del día no mostraba nada. La estructura
> correcta es `main > section#view-*` para cada operación, los modales como hijos
> del `<body>` y el `</main>` explícito antes de los dos `</div>` del layout.
> El test `test_las_vistas_son_hermanas_y_los_modales_quedan_fuera_de_ellas`
> (`tests/test_web.py`) lo vigila: recorre el árbol del documento y exige que
> cada `view-*` sea hija directa de `main` y que ningún `modal-*` viva dentro de
> una vista.

#### Archivos estáticos

| Archivo | Tamaño aproximado | Responsabilidad |
|---|---:|---|
| `index.html` | 3.329 líneas | Estructura del panel: login (con atajo biométrico), dashboard, agenda, calendario, doctores, pacientes (con filiatorios), historia, disponibilidad, recordatorios, fichas de salud, facturación, cuenta corriente, proveedores y egresos, bot y usuarios/permisos; incluye los contenedores de avisos (`#toasts` y `#toasts-turnos`) y el modal de huella/Face ID. |
| `styles.css` | 2.107 líneas | Componentes, animaciones (incluido el aviso de respuesta del paciente), login, grilla de permisos, atajo biométrico, timeline clínica y utilidades propias. |
| `app.js` | 9.951 líneas | Estado global, cliente `fetch`, render, modales (ficha médica, envío del enlace, factura y pago de proveedores), disponibilidad, facturación, caja, cuenta corriente, proveedores y egresos, historia, el control del sello de cambios de la agenda (sin F5), el aviso de 5 s de la respuesta del paciente, el filtrado del menú por permisos y puente `window.OdontoApp`. |
| `usuarios.js` | 789 líneas | Login/logout, verificación de sesión, expiración, `aplicarSesion` (compartido con el login biométrico), vista «Usuarios y Permisos» y modales de alta, permisos y blanqueo de contraseña; consume la API por `window.OdontoApp.api`. |
| `biometria.js` | 508 líneas | Huella digital / Face ID (WebAuthn): `navigator.credentials.get()` en el login, `create()` para registrar el dispositivo, modal de alta/baja de passkeys, soporte con respaldo de contraseña y base64url ↔ ArrayBuffer. |
| `calendar.js` | 1.686 líneas | Calendario mensual, filtro por odontólogo, tooltip, panel del día y bloques libres; consume `window.OdontoApp` y expone `window.OdontoCalendar`. |
| `ficha_medica.js` | 686 líneas | Catálogo único de **124 campos** (8 filiatorios + antecedentes familiares, personales, odontológicos, examen y diagnóstico) + formulario, edad calculada y resumen reutilizables. |
| `ficha_medica.css` | 226 líneas | Estilos del cuestionario en la página pública, el panel y la vista móvil (incluye la edad calculada). |
| `odontograma.js` | 1.520 líneas | Modal de la **ficha médica**: datos del paciente, odontograma permanente/temporario, estado bucal, libro «Trabajo realizado», guardado por API y botón *Editar datos* que delega en el formulario de pacientes. |
| `odontograma.css` | 901 líneas | Hoja del papel: datos, arcadas, estado bucal, tabla de trabajos, botón *Ficha médica*, móvil e impresión. |
| `presupuestos.js` | 793 líneas | Pestaña **Presupuestos**: buscador del nomenclador, totales en vivo, listado, PDF y el modal de envío por WhatsApp (teléfono de la ficha revisable, corrección opcional y guardado en el paciente). |
| `presupuestos.css` | 231 líneas | Estilos del formulario, los renglones de trabajo, los totales, el listado y sus acciones. |
| `medico.html` | 407 líneas | Vista mobile-first, selección de profesional, agenda, hoja de historia/evolución y acceso con huella/Face ID. |
| `medico.css` | 427 líneas | Estilos táctiles, hojas deslizantes y timeline. |
| `medico.js` | 1.976 líneas | Agenda autónoma, navegación de fechas, alta/edición/cancelación, evolución clínica, ingreso con huella/Face ID y control del sello de cambios cada 10 s (relectura sólo si la agenda cambió). |
| `anamnesis.html` | 192 líneas | Página pública: estados de carga/error, contexto del turno y contenedor del cuestionario. |
| `anamnesis.css` | 493 líneas | Estilos de la ficha pública. |
| `anamnesis.js` | 348 líneas | Token del path, GET/POST, validación de consentimiento, fusión de filiatorios y render seguro con `textContent`. |
| `reservar.html` | 251 líneas | Portal público de turnos: flujo guiado de 4 pasos, cancelación y datos de contacto accesibles. |
| `reservar.css` | 618 líneas | Estilos mobile-first del portal (sin el menú del ERP), con botones táctiles de 50 px. |
| `reservar.js` | 666 líneas | Catálogos, disponibilidad, búsqueda por DNI, reserva, confirmación con código y cancelación. |
| `img/marca-franciosi.svg` | — | Marca compacta usada en panel y anamnesis. |
| `img/logo-franciosi.svg` | — | Logo con nombre usado en `/medico`. |
| `img/logo-franciosi-horizontal.svg` | — | Variante horizontal de marca. |
| `img/favicon-franciosi.svg` | — | Favicon con fondo redondeado. |

**Grupos funcionales de `app.js`:**

- constantes de API, obras sociales y menú;
- `state` global (turnos, pacientes, doctores, disponibilidad, caja, fichas);
- utilidades de fecha, moneda, escape HTML y colores;
- cliente HTTP `api()` y `mensajeError()`;
- render de dashboard, agenda, doctores, pacientes, obras sociales y menú;
- historia clínica y anamnesis en modo lectura;
- ficha médica completa (formulario del panel y resumen) y botón de la ficha
  médica del paciente (hoja de papel con odontograma y trabajos);
- disponibilidad semanal y excepciones por fecha;
- facturación, caja, convenios, prestaciones y liquidaciones;
- modales de turno, paciente, obra social y opción de menú;
- eventos, inicialización y puente `window.OdontoApp`.

**Grupos funcionales de `medico.js`:**

- selección y recordatorio del doctor (`localStorage`);
- navegación por día/semana y tira de siete días;
- carga de turnos del día/semana y bloques libres;
- alta de paciente y turno;
- edición, confirmación y cancelación;
- historia clínica y alta de evolución inmutable;
- ficha médica (sólo lectura), botón de la ficha médica del paciente (datos,
  odontograma y trabajos) y alta de evolución;
- búsqueda local de fichas y refresco automático.

### 5.6. Scripts (`scripts/`)

| Script | Uso | Qué hace |
|---|---|---|
| `seed.py` | `python -m scripts.seed` | Carga odontólogas, pacientes, obras sociales, agenda, prestaciones, aranceles y turnos demo. Idempotente por claves naturales. |
| `seed_nomenclador_cba.py` | `python -m scripts.seed_nomenclador_cba [--actualizar] [--dry-run] [--sin-detalle]` | Precarga el nomenclador de Córdoba en `prestaciones`; no duplica códigos. |
| `importar_nomenclador_excel.py` | `python -m scripts.importar_nomenclador_excel planilla.xlsx [--dry-run] [--solo-nuevas] [--desactivar-faltantes] [--sin-detalle]` | Crea y actualiza `prestaciones` desde la grilla del nomenclador (columnas por nombre). |
| `importar_pacientes_excel.py` | `python -m scripts.importar_pacientes_excel access/pacientes.xlsx [--mutuales RUTA] [--categorias RUTA] [--telefono-sin-dato T] [--sin-plan] [--limite N] [--detalle] [--dry-run]` | Carga los pacientes del Access: crea obras sociales y categorías, normaliza el teléfono y saltea los que ya existen (idempotente). |
| `migrar_pacientes_datos.py` | `python -m scripts.migrar_pacientes_datos` | Agrega `dni`, `obra_social` (texto) y `numero_afiliado` a bases legacy. |
| `migrar_obra_social.py` | `python -m scripts.migrar_obra_social` | Crea `obras_sociales`, migra el texto heredado a `obra_social_id` y elimina la columna vieja si SQLite lo permite. |
| `migrar_historias_clinicas.py` | `python -m scripts.migrar_historias_clinicas` | Crea `historias_clinicas`, `evoluciones_medicas` y `archivos_adjuntos` con sus índices. |
| `migrar_ficha_medica.py` | `python -m scripts.migrar_ficha_medica` | Crea `fichas_medicas` y `ficha_medica_trabajos` con sus índices (copia de seguridad y verificación). |
| `migrar_facturacion.py` | `python -m scripts.migrar_facturacion` | Crea tablas del Módulo 3 y agrega columnas de pago a `doctores`. |
| `migrar_turnos_unique_parcial.py` | `python -m scripts.migrar_turnos_unique_parcial` | Convierte la unicidad de turnos al índice parcial que excluye cancelados. |
| `migrar_disponibilidad_especifica.py` | `python -m scripts.migrar_disponibilidad_especifica` | Crea la tabla de excepciones por fecha. |
| `migrar_sqlite_a_postgres.py` | `python -m scripts.migrar_sqlite_a_postgres --destino ... [--ejecutar] [--modo reemplazar\|agregar]` | Copia datos preservando IDs, reajusta secuencias y verifica conteos. Sin `--ejecutar` es simulacro. |
| `replicar_datos_api.py` | `python -m scripts.replicar_datos_api [--url ...] [--ejecutar]` | Copia datos locales a la app desplegada usando su API; empareja por clave natural. No replica excepciones ni `wamid`. |
| `enviar_ficha.py` | `python -m scripts.enviar_ficha --telefono\|--dni\|--nombre [--turno] [--api] [--destino] [--listar] [--json]` | Pide a la app el enlace firmado de la ficha y lo imprime (o lo envía por WAHA). No toca la base ni firma tokens. |
| `limpiar_base.py` | `python -m scripts.limpiar_base --env-file .env.vercel.local [--modo operativo\|todo] [--ejecutar]` | Vacía filas en una transacción, sin borrar el esquema. Sin `--ejecutar` es simulacro; rechaza SQLite salvo `--permitir-sqlite`. |
| `configurar_url_vercel.py` | `python -m scripts.configurar_url_vercel [--forzar]` | Pide con entrada oculta la `DATABASE_URL` de producción y la guarda en `.env.vercel.local` (ignorado por git). |
| `publicar.py` | `python -m scripts.publicar [opciones]` | Ejecuta pytest, commit, push, deploy Vercel y verificación de `/health`, `/` y `/medico`. |

**Opciones de `publicar.py`:** `-m`, `--sin-tests`, `--sin-deploy`,
`--solo-deploy`, `--forzar`, `--sin-verificar`, `--rama`, `--url`,
`--simulacro`, `--sin-colores`. Códigos de salida: `0` OK, `1` abortado,
`2` publicado con fallas de verificación.

### 5.7. Pruebas (`tests/`)

La suite usa `pytest` con una base **SQLite en memoria** (`StaticPool`), crea
todas las tablas con `Base.metadata.create_all`, sobreescribe `get_db` y evita
el `lifespan` para no tocar la base real. `whatsapp_sin_credenciales` es
`autouse` y fuerza envíos simulados.

| Archivo | Cobertura principal |
|---|---|
| `conftest.py` | Fixtures `engine`, `db_session`, `client`, `doctor`, `paciente`; aislamiento de WhatsApp. |
| `test_anamnesis.py` | Token HMAC, formulario público, ficha completa (familiares, personales, odontológicos), opciones/rangos, separación paciente/profesional, panel, alertas y acceso «Editar datos» de la ficha médica. |
| `test_ficha_pdf.py` | Plantilla de papel completa (todas las etiquetas del relleno), PDF con los datos y las casillas SI/NO marcadas, anexo con odontograma y textos largos, `application/pdf` en la API y `404` de paciente/profesional. |
| `test_contrato_http_turnos.py` | Contrato PATCH de turnos, códigos y CORS. |
| `test_convenios.py` | Grilla de convenios, plantilla, importador CSV/XLSX y cierre de visita. |
| `test_deploy_vercel.py` | Configuración de despliegue y archivos incluidos/excluidos. |
| `test_disponibilidad.py` | Agenda semanal, excepciones, bloques y solapes. |
| `test_doctores.py` | CRUD, baja lógica y reactivación. |
| `test_doctores_pago.py` | Modalidad de pago y su efecto en la liquidación. |
| `test_enviar_ficha.py` | Enlace y envío manual/API de la ficha, el formato del mensaje (enlace en su propia línea), el botón que abre WhatsApp Web y el modal del panel (link clickeable y aviso de URL local), y la CLI con servidor HTTP falso. |
| `test_facturacion.py` | Precios, cierre de caja (con su `medio_pago`), cobros, débitos, resumen de caja por medio (`monto_efectivo`/`monto_transferencia`/`total_ingresos`), presentaciones y liquidaciones. |
| `test_finanzas.py` | Cuenta sin movimientos (el `GET` no escribe), plan con entrega y ajuste al centavo, pagos con `medio_pago`, saldo a favor, rollback completo, estados del plan, cobros del período para la caja del día, DDL portable a PostgreSQL y los `CHECK` de los dos enums (en la metadata y con un `INSERT` inválido que levanta `IntegrityError`). |
| `test_egresos.py` | **Módulo 6:** alta de proveedores y filtros del listado, facturas recibidas (suben el saldo del proveedor), `paciente_id` sólo para mecánico dental, vencimiento por defecto, pagos parciales/totales con su método, atomicidad del pago y del alta, control decimal, recálculo del saldo, cartera por vencimiento, tablero de cuentas por pagar, DDL para PostgreSQL y los `CHECK` de la base. |
| `test_egresos_panel.py` | Pestaña **Proveedores y egresos**: enlace del menú y sección de la SPA, controles del tablero y de los dos modales, ids usados por `app.js` que existen en el HTML, endpoints del módulo, filtros de la cartera en el servidor y las reglas (paciente sólo en mecánico dental, pago nunca mayor al saldo). |
| `test_fechas_utc_naive.py` | Normalización UTC naive y comparaciones. |
| `test_historias_clinicas.py` | Alta, cronología, ficha y triple inmutabilidad. |
| `test_medico_agenda.py` | Flujo de la vista móvil y búsqueda de pacientes. |
| `test_menu_whatsapp.py` | CRUD del menú, tipos, vista previa y restauración. |
| `test_migracion_sqlite_a_postgres.py` | Copia de datos, mapeos y secuencias. |
| `test_migraciones_esquema.py` | `ALTER TABLE` aditivo, idempotencia y PostgreSQL. |
| `test_obras_sociales.py` | Catálogo, unicidad y vínculo con pacientes. |
| `test_odontograma.py` | Lectura sin crear historia, tres estados por color, reemplazo de dientes, FDI permanente y temporario, y validaciones. |
| `test_ficha_medica.py` | Ficha del paciente: lectura sin crear historia, cabecera y estado bucal, saldo acumulado del libro «Trabajo realizado», reemplazo y validaciones (`404`/`422`). |
| `test_pacientes.py` | DNI, cobertura, búsqueda y normalización. |
| `test_presupuestos.py` | Cotizaciones y sus totales, buscador por código/descripción, PDF paginado y envío por WhatsApp: teléfono de la ficha, corrección con y sin guardado, `404`/`422`/`502` y el `POST /api/sendFile` con el PDF en base64. |
| `test_publicar.py` | Ejecutor de comandos, git/Vercel simulados y verificación. |
| `test_recordatorios_click_to_chat.py` | Enlaces `wa.me`, ventana de días y marcado `ENVIADO`. |
| `test_recordatorios_automaticos.py` | Envío por WAHA desde el panel (real y simulado), `422`/`409`/`404` y el circuito `1`/`si` → confirmado y `2`/`no` → cancelado. |
| `test_replicar_datos_api.py` | Replicación por API con servidor HTTP falso. |
| `test_reportes_pdf.py` | Estructura PDF, paginado y datos de los reportes. |
| `test_seed_nomenclador_cba.py` | Seed idempotente, `--actualizar` y `--dry-run`. |
| `test_importar_pacientes_excel.py` | Importador de Access: lectura por nombre de columna, teléfono y plan, obras sociales y categorías, carga idempotente y `main`. |
| `test_turnos.py` | Alta y listado básico de turnos. |
| `test_turnos_actualizacion.py` | Reprogramación, cancelación y reactivación. |
| `test_turnos_paciente_ubicuo.py` | Prohibición de solapamiento del paciente entre profesionales. |
| `test_turnos_rango_fechas.py` | Filtros `fecha_desde`/`fecha_hasta`. |
| `test_turnos_sello.py` | **Sello de cambios de la agenda** (`GET /turnos/sello`): estable sin cambios y distinto al crear, confirmar, cancelar o reprogramar; incluye el circuito real del webhook (`1`/`si` y `2`/`no`) y un cambio guardado directo por ORM. |
| `test_web.py` | Panel, vista móvil, anamnesis, estáticos, `/health`, cabeceras de caché, el anidamiento del documento (vistas hijas de `main`, modales fuera de ellas) y los avisos del pago de la cuenta corriente (precarga de la cuota y confirmación del saldo a favor). |
| `test_whatsapp_bot.py` | FAQ Bot, normalización, menú, precios y atención manual. |
| `test_whatsapp_flow.py` | Flujo completo recordatorio → webhook → estado del turno. |

**Ejecución:**

```powershell
python -m pytest
python -m pytest tests/test_facturacion.py -q
python -m pytest --collect-only
```

---

## 6. Documentación detallada de la base de datos

### 6.1. Motor, convenciones y ciclo de vida

- **Desarrollo/pruebas:** SQLite (`sqlite:///./odontologico.db` o memoria).
- **Producción:** PostgreSQL a través de `DATABASE_URL` con driver `psycopg` 3.
- **Vercel sin PostgreSQL:** SQLite en `/tmp/odontologico.db`, efímero.
- **Engine:** `pool_pre_ping=True`; en SQLite `check_same_thread=False`; en
  PostgreSQL se fija la zona al inicio de cada transacción
  (`SET LOCAL TIME ZONE 'UTC'`) para que un servidor local en
  `America/Buenos_Aires` no corra las horas.
- **Sesión:** `autoflush=False`, `autocommit=False`, `expire_on_commit=False`.
- **Fechas:** columnas `UTCDateTime`; en PostgreSQL son
  `TIMESTAMP WITH TIME ZONE` y en SQLite `DATETIME`. En Python siempre se
  entregan como **UTC naive**.
- **Enumeraciones:** se guardan como `VARCHAR` (`native_enum=False`). Sólo los
  enums del Módulo 5 (`tipo_movimiento_cc`, `estado_plan_cuotas`) agregan el
  `CHECK` nombrado, porque declaran además `create_constraint=True`; en el resto
  la validación vive en Pydantic y en los servicios.
- **Importes:** `FLOAT` en facturación y caja, sin `NUMERIC`/`DECIMAL`; el
  redondeo se hace en la capa de servicio con `Decimal`. **Excepción:** las tres
  tablas del Módulo 5 usan `NUMERIC(10, 2)` y `Decimal` de punta a punta para que
  el saldo no acumule error binario.
- **Sin timestamps universales:** no todas las tablas tienen `created_at` ni
  `updated_at`; sólo `fecha_atencion`, `fecha_subida`, `fecha` y
  `fecha_completado` donde el negocio lo requiere.
- **Sin borrado físico de catálogos:** doctores, obras sociales y prestaciones
  usan baja lógica (`activo`/`activa`).
- **Sin tabla de auditoría:** no se registra quién cambió cada fila.

**Ciclo de inicialización (`init_db`):**

```
Base.metadata.create_all()
        ↓  (crea tablas e índices nuevos; no altera tablas existentes)
aplicar_columnas_faltantes()
        ↓  (ALTER TABLE ADICIONAL e idempotente)
sembrar_menu_por_defecto()
        ↓  (sólo si opciones_menu_whatsapp está vacía)
aplicación lista
```

### 6.2. Diagrama entidad-relación

```
                         ┌────────────────┐
                         │  obras_sociales│
                         └───┬────────┬───┘
                    SET NULL │        │ CASCADE
                 ┌───────────┘        └──────────────┐
                 ▼                                   ▼
          ┌────────────┐                     ┌─────────────────────┐
          │ pacientes  │                     │ aranceles_obra_social│
          └──┬───┬─────┘                     └──────────┬──────────┘
       CASCADE│   │1:1 (unique)                        │ CASCADE
             │   ▼                                     ▼
             │ ┌──────────────────┐             ┌──────────────┐
             │ │ historias_clinicas│             │ prestaciones │
             │ └───┬──────────┬───┘             └──────┬───────┘
             │     │1:N       │1:1 (unique)            │
             │     ▼          ▼                        │
             │ ┌──────────────┐ ┌──────────────────┐   │
             │ │evoluciones_  │ │antecedentes_salud│   │
             │ │medicas       │ └──────────────────┘   │
             │ └───┬──────────┘                        │
             │     │1:N                                │
             │     ▼                                   │
             │ ┌────────────────┐                      │
             │ │archivos_adjuntos│                     │
             │ └────────────────┘                      │
             │1:N                                      │
             ▼                                         │
      ┌────────────┐   1:N    ┌────────────────────┐  │
      │   turnos   │─────────▶│  movimientos_caja  │  │
      └──┬──────┬──┘          └─────────┬──────────┘  │
         │      │1:1 (unique)           │1:N           │
         │      └───────────────────────┘              │
         │                                             │
         │N:1                                          │
         ▼                                             │
  ┌────────────┐   1:N    ┌───────────────────────────┐│
  │  doctores  │─────────▶│ detalles_movimiento_caja  │◀┘
  └──┬───┬───┬─┘          └───────────────────────────┘
     │   │   │1:N
     │   │   └──▶ disponibilidad_doctores
     │   └──────▶ disponibilidad_especifica
     └──────────▶ evoluciones_medicas / movimientos_caja (RESTRICT)
```

**Lectura del diagrama:**

- `turnos` es el eje entre `pacientes`, `doctores` y la caja.
- `historias_clinicas` es el eje clínico entre un paciente, sus evoluciones, su
  ficha de salud, su ficha médica del paciente (`fichas_medicas` con sus
  `ficha_medica_trabajos`) y su odontograma.
- `aranceles_obra_social` es una **tabla de asociación con atributos** entre
  obras sociales y prestaciones (conceptual N:M).
- `opciones_menu_whatsapp` es una tabla independiente, sin relaciones.

### 6.3. Inventario de tablas

| # | Tabla | Módulo | Propósito |
|---:|---|---|---|
| 1 | `doctores` | 1 / 3 | Profesionales, estado y modalidad de pago. |
| 2 | `obras_sociales` | 3 | Catálogo de coberturas. |
| 3 | `prestaciones` | 3 | Catálogo de prácticas y precio base. |
| 4 | `opciones_menu_whatsapp` | 1 | Menú configurable del FAQ Bot. |
| 5 | `pacientes` | 1 | Datos personales y cobertura. |
| 6 | `turnos` | 1 | Citas y estado de notificación. |
| 7 | `disponibilidad_doctores` | 1 | Agenda semanal. |
| 8 | `disponibilidad_especifica` | 1 | Excepciones por fecha. |
| 9 | `historias_clinicas` | 2 | Cabecera clínica única por paciente. |
| 10 | `evoluciones_medicas` | 2 | Atenciones clínicas inmutables. |
| 11 | `archivos_adjuntos` | 2 | URLs de radiografías/estudios. |
| 12 | `antecedentes_salud` | 4 | Ficha médica (Historia Clínica General). |
| 13 | `aranceles_obra_social` | 3 | Cobertura y coseguro por práctica/OS. |
| 14 | `movimientos_caja` | 3 | Cierre económico de una visita. |
| 15 | `detalles_movimiento_caja` | 3 | Prácticas e importes congelados de la visita. |
| 16 | `odontogramas` | 4 | Cabecera del odontograma (prótesis, coronas, conteos). |
| 17 | `odontograma_dientes` | 4 | Estado pintado de cada diente (rojo/azul/X). |
| 18 | `cuentas_corrientes` | 5 / 1 | Saldo deudor y última actualización de la cuenta del paciente. |
| 19 | `transacciones_cc` | 5 | Libro mayor *append-only*: débitos (deuda) y créditos (pagos). |
| 20 | `planes_cuotas` | 5 | Tratamiento financiado: entrega inicial, cuotas y estado. |
| 21 | `proveedores` | 6 | Acreedores (mecánico dental, insumos, servicios/impuestos) y su saldo. |
| 22 | `gastos_facturas` | 6 | Facturas recibidas: concepto, importes, vencimiento y estado de pago. |
| 23 | `pagos_egresos` | 6 | Pagos aplicados a una factura, con su método. |
| 24 | `fichas_medicas` | 4 | Cabecera de la ficha médica: vencimiento, grupo familiar, antecedentes y estado bucal. |
| 25 | `ficha_medica_trabajos` | 4 | Libro «Trabajo realizado» (fecha, código, pieza, debe y haber). |
| 26 | `categorias_paciente` | 1 | Catálogo administrable de categorías de pacientes. |
| 27 | `conversaciones_whatsapp` | 1 | Estado del bot por teléfono (menú o confirmación pendiente). |
| 28 | `presupuestos` | 3 | Cotizaciones de tratamientos con entregas y saldo. |
| 29 | `presupuesto_items` | 3 | Renglones del presupuesto (código, pieza y precio). |
| 30 | `usuarios` | Panel | Cuentas, hash bcrypt y módulos permitidos. |
| 31 | `credenciales_biometricas` | Panel | Passkeys WebAuthn (huella / Face ID) por usuario. |

### 6.4. Diccionario de datos exhaustivo

> Convenciones de las tablas:
>
> - **PK**: clave primaria entera autoincremental (índice implícito). Las tablas
>   del Módulo 5, `presupuestos`, `usuarios` y `credenciales_biometricas` usan
>   **PK `UUID`** (`CHAR(32)` en SQLite y `UUID` nativo en PostgreSQL); por eso
>   sus claves foráneas a tablas con PK entera siguen siendo `INTEGER`.
> - **FK**: clave foránea, con la acción `ON DELETE` indicada.
> - **Nulo**: `No` = `NOT NULL`; `Sí` = admite `NULL`.
> - **Default**: valor a nivel de base (`server_default`). El default Python
>   puede ser equivalente, pero no se lista por separado.
> - Los tipos se muestran como `SQLite / PostgreSQL`.

#### 6.4.1. `doctores`

Almacena a los profesionales odontólogos, su estado y la modalidad con la que
se liquida su producción.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `nombre` | `VARCHAR(120) / VARCHAR(120)` | No | — | — | Nombre visible del profesional. |
| `especialidad` | `VARCHAR(120) / VARCHAR(120)` | No | — | — | Especialidad odontológica. |
| `activo` | `BOOLEAN / BOOLEAN` | No | `true` | — | Baja lógica; `false` no recibe turnos nuevos. |
| `tipo_pago` | `VARCHAR(15) / VARCHAR(15)` | No | `'DUENO'` | — | `DUENO`, `COMISION` o `SUELDO`; sin `CHECK` en base. |
| `valor_pago` | `FLOAT / FLOAT` | Sí | `NULL` | — | Porcentaje 0-100 para dueño/comisión o importe mensual para sueldo. |

**Restricciones y notas:**

- `ix_doctores_id` es un índice no único sobre la PK (redundante en la mayoría
  de los motores).
- `tipo_pago` se valida en Pydantic y en `doctor_service`; la base **no** tiene
  `CHECK` para ese enum.
- `valor_pago` es `NULL` mientras no se configura. En `DUENO`, `NULL` significa
  100 % de la producción; en `COMISION` es obligatorio; en `SUELDO` debe ser
  mayor que 0.
- No hay `created_at`/`updated_at`.
- El borrado físico no se usa: los endpoints hacen baja lógica.

#### 6.4.2. `obras_sociales`

Catálogo de obras sociales y prepagas que pueden asignarse a un paciente y
tener un convenio de aranceles.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `nombre` | `VARCHAR(120) / VARCHAR(120)` | No | — | **UQ** `uq_obra_social_nombre` | Nombre de la cobertura. |
| `codigo` | `VARCHAR(30) / VARCHAR(30)` | Sí | `NULL` | — | Código interno o del financiador. |
| `activa` | `BOOLEAN / BOOLEAN` | No | `true` | — | Baja lógica; deja de ofrecerse en desplegables. |

**Restricciones y notas:**

- El índice único `uq_obra_social_nombre` es **case-sensitive** en SQLite y
  PostgreSQL. El servicio valida con `lower()` antes de crear/editar; ante una
  carrera, el índice protege la unicidad exacta, no la equivalencia de
  mayúsculas.
- `activa = false` conserva la fila porque los pacientes siguen apuntándole.
- No hay `created_at`/`updated_at`.

#### 6.4.3. `prestaciones`

Catálogo de prácticas facturables con su código de nomenclador y precio de
referencia.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `codigo_nomenclador` | `VARCHAR(30) / VARCHAR(30)` | No | — | **UQ** `uq_prestacion_codigo` | Código de la práctica (se normaliza a mayúsculas en el servicio). |
| `descripcion` | `VARCHAR(200) / VARCHAR(200)` | No | — | — | Descripción de la práctica. |
| `valor_base` | `FLOAT / FLOAT` | No | `0` | — | Precio de referencia particular. |
| `activa` | `BOOLEAN / BOOLEAN` | No | `true` | — | Baja lógica; no se ofrece al facturar. |

**Restricciones y notas:**

- El código es único; la comparación del servicio es case-insensitive, pero el
  índice de base es exacto.
- Las facturas ya emitidas no dependen de esta fila: guardan copia en
  `detalles_movimiento_caja`.
- No hay `created_at`/`updated_at`.

#### 6.4.4. `opciones_menu_whatsapp`

Menú configurable que recibe el paciente cuando escribe al WhatsApp del
consultorio.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `numero` | `VARCHAR(1) / VARCHAR(1)` | No | — | **UQ** `uq_opcion_menu_numero` | Tecla que responde el paciente (un dígito). |
| `titulo` | `VARCHAR(80) / VARCHAR(80)` | No | — | — | Texto que se muestra en el menú. |
| `tipo` | `VARCHAR(20) / VARCHAR(20)` | No | `'TEXTO'` | — | `TEXTO`, `PRECIO`, `OBRAS_SOCIALES`, `UBICACION` o `SECRETARIA`; sin `CHECK`. |
| `respuesta` | `TEXT / TEXT` | Sí | `NULL` | — | Texto libre para las opciones de tipo `TEXTO`; obligatorio en ese caso a nivel de servicio. |
| `activa` | `BOOLEAN / BOOLEAN` | No | `true` | — | Baja lógica; no se muestra ni se atiende. |
| `orden` | `INTEGER / INTEGER` | No | `0` | — | Orden de aparición; desempate por `numero`. |

**Restricciones y notas:**

- La tabla no tiene claves foráneas.
- Si está vacía, el bot usa cuatro opciones históricas no persistidas; `init_db`
  las siembra una sola vez.
- `restaurar_menu_por_defecto` borra todas las filas y vuelve a insertar las
  cuatro históricas.

#### 6.4.5. `pacientes`

Datos administrativos y **filiatorios** de la persona que reserva turnos y recibe
notificaciones. Los filiatorios son los del encabezado de la Historia Clínica
General y los comparte la ficha médica (Módulo 4).

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `nombre` | `VARCHAR(120) / VARCHAR(120)` | No | — | — | Nombre completo. |
| `dni` | `VARCHAR(20) / VARCHAR(20)` | Sí | `NULL` | **UQ** `uq_paciente_dni` | Documento normalizado (sin puntos/guiones). |
| `telefono` | `VARCHAR(30) / VARCHAR(30)` | No | — | **IDX** `ix_pacientes_telefono` | Teléfono de contacto; no es único. |
| `email` | `VARCHAR(120) / VARCHAR(120)` | Sí | `NULL` | — | Correo validado por `EmailStr`. |
| `obra_social_id` | `INTEGER / INTEGER` | Sí | `NULL` | **FK** → `obras_sociales.id` (`SET NULL`); **IDX** `ix_pacientes_obra_social_id` | Cobertura del paciente. |
| `numero_afiliado` | `VARCHAR(60) / VARCHAR(60)` | Sí | `NULL` | — | Número de afiliado dentro de la cobertura. |
| `fecha_nacimiento` | `DATE / DATE` | Sí | `NULL` | — | Filiatorio: fecha de nacimiento. La **edad no se persiste**, se calcula en `PacienteRead`. |
| `estado_civil` | `VARCHAR(30) / VARCHAR(30)` | Sí | `NULL` | — | Filiatorio: estado civil. |
| `nacionalidad` | `VARCHAR(60) / VARCHAR(60)` | Sí | `NULL` | — | Filiatorio: nacionalidad. |
| `domicilio` | `VARCHAR(200) / VARCHAR(200)` | Sí | `NULL` | — | Filiatorio: calle, número, barrio y localidad. |
| `profesion` | `VARCHAR(120) / VARCHAR(120)` | Sí | `NULL` | — | Filiatorio: profesión o actividad. |
| `titular` | `VARCHAR(120) / VARCHAR(120)` | Sí | `NULL` | — | Filiatorio: titular de la obra social. |
| `lugar_trabajo` | `VARCHAR(120) / VARCHAR(120)` | Sí | `NULL` | — | Filiatorio: lugar de trabajo. |
| `jerarquia` | `VARCHAR(60) / VARCHAR(60)` | Sí | `NULL` | — | Filiatorio: jerarquía o categoría laboral. |
| `categoria` | `VARCHAR(30) / VARCHAR(30)` | No | `'SIN_CATEGORIZAR'` | Código del catálogo `categorias_paciente` (validado por el servicio) | Categoría administrativa del paciente; `SIN_CATEGORIZAR` es el valor por defecto. |
| `categoria_observaciones` | `TEXT / TEXT` | Sí | `NULL` | — | Motivo de la categoría (máx. 1000 caracteres); sólo se admite si la categoría tiene `alerta`. |

**Restricciones y notas:**

- `uq_paciente_dni` es un índice único: admite múltiples `NULL`, pero no dos
  documentos informados iguales. La normalización se hace en Pydantic; la base
  no valida el formato.
- `telefono` es obligatorio pero no único: dos pacientes podrían compartir un
  teléfono familiar.
- No existe endpoint `DELETE /pacientes`; no hay baja lógica ni física expuesta.
- `obra_social_id` es `SET NULL`: si se borrara físicamente una cobertura, el
  paciente queda sin cobertura, pero no se elimina.
- Los **datos filiatorios** (los ocho del encabezado de la Historia Clínica
  General) son la única fuente de verdad: la ficha médica los muestra y, al
  guardarla, `anamnesis_service` los copia acá. Un campo vacío **no borra** un
  dato ya cargado; para limpiarlo se usa `PATCH /api/v1/pacientes/{id}` con
  `null`, que sí distingue «no enviado» de «vaciar». La ficha expone los valores
  vigentes en `datos_filiatorios` (respuesta pública y panel) y también dentro de
  `antecedentes_salud` cuando ya está completada.
- La **categoría administrativa** (`categoria`) guarda el **código** de una fila
  del catálogo `categorias_paciente` (ver §6.4.6), no una clave foránea: la
  secretaría puede crear categorías desde el panel sin recrear la tabla. El
  servicio valida que exista y esté activa (`422` si no) y sólo admite
  `categoria_observaciones` cuando la categoría tiene `alerta = true` (el
  comportamiento histórico de `MALO`). `PacienteRead` devuelve además
  `categoria_nombre` y `categoria_alerta` para que el panel y la agenda móvil no
  dependan del código.

#### 6.4.6. `categorias_paciente`

Catálogo **administrable** de categorías con las que la secretaría califica al
paciente. Se edita desde el modal *Categorías de pacientes* (enlace **Agregar o
editar categorías** debajo del campo del formulario de pacientes). Reemplaza al
enum fijo anterior: `pacientes.categoria` guarda el **código** de la fila elegida.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `codigo` | `VARCHAR(30) / VARCHAR(30)` | No | — | **UQ** `uq_categoria_paciente_codigo` | Identificador interno en mayúsculas (letras, números y `_`, empieza con letra). |
| `nombre` | `VARCHAR(60) / VARCHAR(60)` | No | — | — | Nombre visible en el desplegable y en las insignias. |
| `alerta` | `BOOLEAN / BOOLEAN` | No | `false` | — | Pide observaciones y avisa antes de asignar un turno. |
| `activa` | `BOOLEAN / BOOLEAN` | No | `true` | — | Baja lógica: deja de ofrecerse, pero los pacientes conservan el código. |
| `orden` | `INTEGER / INTEGER` | No | `0` | — | Orden del desplegable (empate: por nombre). |

**Restricciones y notas:**

- `init_db` siembra el catálogo histórico **sólo si la tabla está vacía**:
  `SIN_CATEGORIZAR` (*Sin categorizar*), `EXCELENTE` (*Excelente*) y `MALO`
  (*Malo*, con `alerta = true`). El primero es el valor por defecto del esquema:
  no se puede desactivar ni cambiarle el código (`422`).
- El código es único sin distinguir mayúsculas ni espacios: `" vip "` se guarda
  como `VIP` y un segundo alta con el mismo código responde `409`.
- Al **cambiar el código**, el servicio actualiza en bloque
  `pacientes.categoria` para no dejar códigos huérfanos.
- Dar de baja una categoría **no** borra la fila ni reescribe las fichas: el
  paciente conserva su código y el panel sigue mostrando el nombre (con el
  rótulo *dada de baja* en el desplegable si se edita esa ficha).
- En PostgreSQL, `init_db` quita el `CHECK` si una base vieja lo tuviera
  (`categoria_paciente`) y ensancha `pacientes.categoria` a `VARCHAR(30)`. En
  SQLite, si una base vieja conserva ese `CHECK` (no lo crean las versiones
  actuales de SQLAlchemy), el arranque deja un aviso en el log y las categorías
  nuevas fallan con `422` hasta recrear el esquema.

#### 6.4.7. `turnos`

Cita de un paciente con un profesional, con estado clínico y estado de
notificación por WhatsApp.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `paciente_id` | `INTEGER / INTEGER` | No | — | **FK** → `pacientes.id` (`CASCADE`); **IDX** `ix_turnos_paciente_id` | Paciente citado. |
| `doctor_id` | `INTEGER / INTEGER` | No | — | **FK** → `doctores.id` (`CASCADE`); **IDX** `ix_turnos_doctor_id` | Profesional que atiende. |
| `fecha_hora_inicio` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | — | **IDX** `ix_turnos_fecha_hora_inicio`; **UQ parcial** `uq_turno_doctor_fecha_inicio` | Inicio del turno (UTC naive en Python). |
| `fecha_hora_fin` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | — | — | Fin del turno; debe ser posterior al inicio. |
| `estado_turno` | `VARCHAR(20) / VARCHAR(20)` | No | `'PENDIENTE'` | — | `PENDIENTE`, `CONFIRMADO` o `CANCELADO`; sin `CHECK`. |
| `estado_whatsapp` | `VARCHAR(20) / VARCHAR(20)` | No | `'PENDIENTE_ENVIO'` | — | `PENDIENTE_ENVIO`, `ENVIADO`, `FALLIDO` o `RESPONDIDO`; sin `CHECK`. |
| `whatsapp_mensaje_id` | `VARCHAR(128) / VARCHAR(128)` | Sí | `NULL` | **IDX** `ix_turnos_whatsapp_mensaje_id` | Identificador del mensaje saliente de WAHA (auditoría). |
| `motivo_consulta` | `TEXT / TEXT` | Sí | `NULL` | — | Motivo que el paciente escribe en el portal público (Módulo 7). No es un dato clínico; los turnos del panel quedan en `NULL`. Migración aditiva. |

**Restricciones e índices:**

- **PK** implícita (`ix_turnos_id`).
- `uq_turno_doctor_fecha_inicio`: índice **único parcial** sobre
  `(doctor_id, fecha_hora_inicio)` con `WHERE estado_turno != 'CANCELADO'`.
  Un doctor no puede tener dos turnos vigentes con el mismo inicio; cancelar
  libera ese inicio.
- `ck_turno_fin_posterior_inicio`: `CHECK (fecha_hora_fin > fecha_hora_inicio)`.
- `ix_turnos_paciente_id`, `ix_turnos_doctor_id`,
  `ix_turnos_fecha_hora_inicio`, `ix_turnos_whatsapp_mensaje_id`.
- **No** hay restricción de exclusión para solapamientos parciales: se validan
  en `turno_service` (`inicio < fin_ajeno` y `fin > inicio_ajeno`).
- **No** hay unicidad por paciente: el control de “paciente ubicuo” también es
  de servicio.
- `estado_turno` y `estado_whatsapp` no tienen `CHECK`; una escritura SQL
  directa podría guardar un valor no previsto.

#### 6.4.8. `disponibilidad_doctores`

Agenda **semanal** habitual del profesional: varios tramos por día de la semana.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `doctor_id` | `INTEGER / INTEGER` | No | — | **FK** → `doctores.id` (`CASCADE`); **IDX** `ix_disponibilidad_doctor_dia` | Profesional. |
| `dia_semana` | `INTEGER / INTEGER` | No | — | **IDX** `ix_disponibilidad_doctor_dia` | 0 = domingo … 6 = sábado. |
| `hora_inicio` | `TIME / TIME WITHOUT TIME ZONE` | No | — | — | Inicio del tramo. |
| `hora_fin` | `TIME / TIME WITHOUT TIME ZONE` | No | — | — | Fin del tramo, estrictamente posterior. |

**Restricciones e índices:**

- `ck_disponibilidad_dia_semana_valido`:
  `CHECK (dia_semana >= 0 AND dia_semana <= 6)`.
- `ck_disponibilidad_fin_posterior_inicio`: `CHECK (hora_fin > hora_inicio)`.
- `ix_disponibilidad_doctor_dia` compuesto `(doctor_id, dia_semana)`.
- `ix_disponibilidad_doctores_doctor_id` e `ix_disponibilidad_doctores_id`.
- **No** hay unicidad por día: se permiten varios rangos (mañana/tarde).
- **No** hay restricción de solape en base: `disponibilidad_service` y el schema
  de reemplazo rechazan solapes del mismo día. Los rangos contiguos se aceptan.
- `dia_semana` sigue la convención de JavaScript `Date.getDay()`.

#### 6.4.9. `disponibilidad_especifica`

Excepciones de agenda para **una fecha concreta**.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `doctor_id` | `INTEGER / INTEGER` | No | — | **FK** → `doctores.id` (`CASCADE`); **IDX** `ix_especifica_doctor_fecha` | Profesional. |
| `fecha` | `DATE / DATE` | No | — | **IDX** `ix_especifica_doctor_fecha`; **IDX** `ix_disponibilidad_especifica_fecha` | Fecha calendario afectada. |
| `hora_inicio` | `TIME / TIME WITHOUT TIME ZONE` | No | — | — | Inicio del tramo. |
| `hora_fin` | `TIME / TIME WITHOUT TIME ZONE` | No | — | — | Fin del tramo, estrictamente posterior. |
| `tipo` | `VARCHAR(20) / VARCHAR(20)` | No | `'HABILITADO'` | — | `HABILITADO` suma atención; `BLOQUEADO` la resta. |

**Restricciones e índices:**

- `ck_especifica_fin_posterior_inicio`: `CHECK (hora_fin > hora_inicio)`.
- `ck_especifica_tipo_valido`:
  `CHECK (tipo IN ('HABILITADO', 'BLOQUEADO'))`.
- `ix_especifica_doctor_fecha` compuesto `(doctor_id, fecha)`.
- `ix_disponibilidad_especifica_doctor_id`, `ix_disponibilidad_especifica_fecha`
  e `ix_disponibilidad_especifica_id`.
- **No** hay unicidad por `(doctor, fecha, hora_inicio)`: se permiten varios
  tramos; el servicio valida solapes de tramos del mismo tipo.
- Regla de precedencia: si existe **cualquier** excepción para la fecha, la
  agenda semanal se ignora y el día se calcula con `HABILITADO` − `BLOQUEADO`.

#### 6.4.10. `historias_clinicas`

Cabecera de la ficha clínica de un paciente.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `paciente_id` | `INTEGER / INTEGER` | No | — | **FK** → `pacientes.id` (`CASCADE`); **UQ** `uq_historia_paciente`; **IDX** `ix_historias_clinicas_paciente_id` | Paciente dueño de la ficha. |
| `numero_ficha` | `VARCHAR(30) / VARCHAR(30)` | No | — | **UQ** `uq_historia_numero_ficha` | Número visible `HC-000123`. |

**Restricciones y notas:**

- `uq_historia_paciente` garantiza la relación **1:1** con `pacientes`.
- `uq_historia_numero_ficha` garantiza que no se repita el número visible.
- El número se deriva del `paciente_id` (`HC-{id:06d}`) y lo asigna el servicio,
  no la base.
- La ficha se crea con la primera evolución o la primera anamnesis; no se crea
  desde un `GET` de sólo lectura.
- No hay endpoint de borrado de historia.

#### 6.4.11. `antecedentes_salud`

Ficha médica que el paciente completa antes de la consulta y que el profesional
termina de cargar desde el panel. Cuelga de la historia clínica, no directamente
del paciente, y reproduce la **Historia Clínica General** del consultorio
(`Historia-Clinica-GeneralNUEVA.pdf`).

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `historia_clinica_id` | `INTEGER / INTEGER` | No | — | **FK** → `historias_clinicas.id` (`CASCADE`); **UQ** `uq_antecedentes_historia_clinica` | Ficha clínica asociada. |
| `completado` | `BOOLEAN / BOOLEAN` | No | `false` | — | Indica que la ficha fue enviada. |
| `fecha_completado` | `DATETIME / TIMESTAMP WITH TIME ZONE` | Sí | `NULL` | — | Momento del envío (UTC naive en Python). |

**Bloques del cuestionario.** Los booleanos son `BOOLEAN NOT NULL DEFAULT false`;
los textos son `TEXT NULL` (máx. 1000 en la API) y las opciones `VARCHAR(20)
NULL`:

| Bloque | Booleanos | Textos | Opciones / números |
|---|---|---|---|
| Familiares | `padre_vive`, `madre_vive`, `hermanos`, `hermanos_sanos` | `padre_patologias`, `madre_patologias`, `hermanos_detalle` | — |
| Personales | `enfermedad_actual`, `tratamiento_medico`, `deporte`, `deporte_malestar`, `alergia_anestesia`, `alergia_penicilina`, `cicatriza_bien`, `sangra_mucho`, `colageno`, `fiebre_reumatica`, `diabetes`, `diabetes_controlada`, `problemas_cardiacos`, `anticoagulantes`, `presion_alta`, `chagas`, `problemas_renales`, `ulcera_gastrica`, `hepatitis`, `problemas_hepaticos`, `convulsiones`, `epilepsia`, `sifilis_gonorrea`, `enfermedad_infectocontagiosa`, `transfusiones`, `operaciones`, `problemas_respiratorios`, `fuma`, `embarazo`, `otra_enfermedad` | `enfermedad_actual_detalle`, `tratamiento_medico_detalle`, `medicacion_actual`, `medicamentos_ultimos_5_anios`, `alergias_medicamentos`, `alergia_otros`, `fiebre_reumatica_proteccion`, `diabetes_tratamiento`, `problemas_cardiacos_detalle`, `anticoagulantes_frecuencia`, `chagas_tratamiento`, `problemas_hepaticos_detalle`, `epilepsia_medicacion`, `enfermedad_infectocontagiosa_detalle`, `operaciones_detalle`, `operaciones_cuando`, `problemas_respiratorios_detalle`, `otra_enfermedad_detalle`, `tratamientos_alternativos`, `medico_clinico`, `centro_derivacion` | `hepatitis_tipo` (`A`/`B`/`C`); `embarazo_meses` (`INTEGER` 0-12) |
| Odontológicos | `consulta_previa`, `medicacion_previa`, `medicacion_previa_resultados`, `dolor`, `traumatismo_dental`, `fractura_dental`, `dificultad_hablar`, `dificultad_masticar`, `dificultad_abrir_boca`, `dificultad_tragar` | `medicacion_previa_detalle`, `medicacion_previa_desde`, `dolor_zona`, `dolor_calmante`, `traumatismo_cuando`, `traumatismo_como`, `fractura_cual`, `fractura_tratamiento` | `dolor_intensidad`, `dolor_duracion`, `dolor_desencadenante`, `dolor_estimulo`, `dolor_localizacion` |
| Examen bucal | `labios_anormal`, `lengua_anormal`, `paladar_anormal`, `piso_boca_anormal`, `carrillos_anormal`, `rebordes_anormal`, `trigono_anormal`, `retromolar_anormal`, `lesiones_manchas`, `lesiones_abultamiento`, `lesiones_ulceraciones`, `lesiones_ampollas`, `sangrado_encias`, `pus_boca`, `movilidad_dental`, `dientes_altos`, `cara_hinchada`, `cara_hinchada_hielo`, `cara_hinchada_calor`, `sarro`, `enfermedad_periodontal` | `examen_bucal_detalle`, `lesiones_otros`, `sangrado_encias_cuando`, `pus_boca_donde`, `cara_hinchada_otros`, `indice_placa` | `higiene_bucal` (`MUY_BUENO`, `BUENO`, `DEFICIENTE`, `MALO`); `momentos_azucar` (`INTEGER` 0-50) |
| Diagnóstico | — | `diagnostico_presuntivo`, `plan_tratamiento`, `observaciones` | `fecha_plan` (`DATE`) |

**Restricciones y notas:**

- `uq_antecedentes_historia_clinica` impide duplicar el cuestionario por ficha.
- `motivos_alerta` y `alerta_medica` **no son columnas**: se calculan con
  `calcular_motivos_alerta` (modelo) y se exponen como campos Pydantic, así la
  tarjeta del panel y la API nunca se desincronizan.
- El enlace público sólo escribe los bloques del paciente
  (`DeclaracionSaludCreate`): el **examen bucal** y el **diagnóstico** sólo los
  acepta el `PUT` interno con `FichaMedicaUpdate`.
- Los **datos filiatorios** de la ficha (`fecha_nacimiento`, `estado_civil`,
  `nacionalidad`, `domicilio`, `profesion`, `titular`, `lugar_trabajo`,
  `jerarquia`) **no se guardan en esta tabla**: el servicio los sincroniza en
  `pacientes` y al leer los completa desde el paciente. Así la secretaría no los
  tipea dos veces y una corrección en el formulario de pacientes se ve en la
  ficha.
- Los textos vacíos se normalizan a `NULL` y las opciones cerradas se guardan en
  MAYÚSCULAS.
- No hay historial de versiones de la ficha: el reenvío actualiza la misma fila.

#### 6.4.12. `evoluciones_medicas`

Cada atención registrada en la historia clínica. Es un registro clínico con
valor legal y, por diseño, **inmutable**.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `historia_clinica_id` | `INTEGER / INTEGER` | No | — | **FK** → `historias_clinicas.id` (`CASCADE`); **IDX** `ix_evolucion_historia_fecha` | Ficha del paciente. |
| `doctor_id` | `INTEGER / INTEGER` | No | — | **FK** → `doctores.id` (`RESTRICT`); **IDX** `ix_evoluciones_medicas_doctor_id` | Profesional que atendió. |
| `fecha_atencion` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `CURRENT_TIMESTAMP` / `now()` | **IDX** `ix_evolucion_historia_fecha`; **IDX** `ix_evoluciones_medicas_fecha_atencion` | Fecha/hora de la atención. |
| `motivo_consulta` | `TEXT / TEXT` | No | — | — | Motivo de la consulta. |
| `diagnostico` | `TEXT / TEXT` | No | — | — | Diagnóstico. |
| `tratamiento_efectuado` | `TEXT / TEXT` | No | — | — | Tratamiento realizado. |
| `observaciones` | `TEXT / TEXT` | Sí | `NULL` | — | Observaciones adicionales. |

**Restricciones e índices:**

- `ix_evolucion_historia_fecha` compuesto `(historia_clinica_id, fecha_atencion)`.
- Índices individuales sobre `historia_clinica_id`, `doctor_id`,
  `fecha_atencion` e `id`.
- **Inmutabilidad:** los eventos ORM `before_update` y `before_delete` lanzan
  `RegistroInmutableError`; el servicio no expone edición/baja; la API no declara
  `PUT`/`PATCH`/`DELETE`.
- `doctor_id` usa `RESTRICT` para que un profesional con evoluciones no pueda
  borrarse físicamente.
- `historia_clinica_id` usa `CASCADE`; en la práctica no se borra una historia.
- Los textos clínicos tienen un máximo de 4000 caracteres en el schema.

#### 6.4.13. `archivos_adjuntos`

Referencias a radiografías, fotos o estudios asociados a una evolución.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `evolucion_id` | `INTEGER / INTEGER` | No | — | **FK** → `evoluciones_medicas.id` (`CASCADE`); **IDX** `ix_adjunto_evolucion` | Evolución a la que pertenece. |
| `url_archivo` | `VARCHAR(500) / VARCHAR(500)` | No | — | — | URL del archivo ya subido. |
| `tipo_archivo` | `VARCHAR(30) / VARCHAR(30)` | No | `'RADIOGRAFIA'` | — | Tipo normalizado a mayúsculas (`FOTO`, `ESTUDIO`, `OTRO`…). |
| `fecha_subida` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `CURRENT_TIMESTAMP` / `now()` | — | Momento de alta del adjunto. |

**Restricciones y notas:**

- No se guarda el binario, ni tamaño, ni MIME, ni hash: sólo la URL.
- `ix_adjunto_evolucion` y `ix_archivos_adjuntos_evolucion_id` indexan la FK.
- No hay endpoint independiente de adjuntos: se crean junto con la evolución.

#### 6.4.14. `aranceles_obra_social`

Acuerdo económico entre una obra social y una práctica: cuánto cubre la
cobertura y cuánto paga el paciente como coseguro.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `obra_social_id` | `INTEGER / INTEGER` | No | — | **FK** → `obras_sociales.id` (`CASCADE`); **IDX** `ix_aranceles_obra_social_obra_social_id` | Cobertura. |
| `prestacion_id` | `INTEGER / INTEGER` | No | — | **FK** → `prestaciones.id` (`CASCADE`); **IDX** `ix_aranceles_obra_social_prestacion_id` | Práctica. |
| `monto_cubre_os` | `FLOAT / FLOAT` | No | `0` | — | Importe que paga la obra social. |
| `monto_coseguro_paciente` | `FLOAT / FLOAT` | No | `0` | — | Importe a cobrar en el mostrador. |

**Restricciones y notas:**

- `uq_arancel_os_prestacion` es un índice único sobre
  `(obra_social_id, prestacion_id)`: una cobertura no puede tener dos aranceles
  para la misma práctica.
- No hay `CHECK` de montos no negativos en la base; los schemas y servicios
  validan `>= 0`.
- Ambas FK usan `CASCADE`: el arancel es configuración; si se borra la cobertura
  o la práctica, la fila no tiene sentido.
- La relación conceptual es **N:M** entre `obras_sociales` y `prestaciones`,
  resuelta con esta tabla de asociación con atributos.

#### 6.4.15. `movimientos_caja`

Cierre económico de una visita. Resume lo cobrado en efectivo y lo pendiente de
la obra social.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `turno_id` | `INTEGER / INTEGER` | No | — | **FK** → `turnos.id` (`RESTRICT`); **UQ** `uq_movimiento_caja_turno` | Turno facturado; un único cierre por turno. |
| `doctor_id` | `INTEGER / INTEGER` | No | — | **FK** → `doctores.id` (`RESTRICT`); **IDX** `ix_movimientos_caja_doctor_id` | Profesional que produjo la atención. |
| `fecha` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `CURRENT_TIMESTAMP` / `now()` | **IDX** `ix_movimiento_caja_fecha`; **IDX** `ix_movimientos_caja_fecha` | Fecha del cierre; usada por caja y liquidaciones. |
| `monto_efectivo` | `FLOAT / FLOAT` | No | `0` | — | Cobrado en mostrador (coseguros + particulares). Desde el medio de pago es **sólo el efectivo**: lo transferido se cuenta aparte. |
| `medio_pago` | `VARCHAR(15) / VARCHAR(15)` | No | `'EFECTIVO'` | `CHECK` `medio_pago_movimiento_caja` | `EFECTIVO` o `TRANSFERENCIA`: cómo pagó el paciente el importe del mostrador. Los cierres históricos quedan en efectivo. |
| `monto_pendiente_os` | `FLOAT / FLOAT` | No | `0` | — | Importe presentado a la obra social. |
| `monto_cobrado_os` | `FLOAT / FLOAT` | Sí | `NULL` | — | Importe realmente acreditado por la OS; `NULL` = todavía no pagó. |
| `estado_pago` | `VARCHAR(25) / VARCHAR(25)` | No | `'PENDIENTE'` | — | `PENDIENTE`, `EN_PROCESO_LIQUIDACION`, `COBRADO` o `DEBITADO_OS`; sin `CHECK`. |
| `observaciones` | `TEXT / TEXT` | Sí | `NULL` | — | Nota del cierre o motivo del débito. |

**Restricciones e índices:**

- `uq_movimiento_caja_turno` garantiza **un solo movimiento por turno**.
- `ix_movimiento_caja_fecha` e `ix_movimientos_caja_fecha` indexan `fecha`
  (el esquema del modelo declara el primero; el segundo puede existir como
  índice legacy en bases ya migradas).
- `ix_movimientos_caja_turno_id`, `ix_movimientos_caja_doctor_id`,
  `ix_movimientos_caja_id`.
- `turno_id` y `doctor_id` usan `RESTRICT`: el movimiento es un comprobante
  contable y no debe desaparecer en cascada.
- No hay `CHECK` de importes ni de estado.
- `monto_total` no se guarda: se calcula como `monto_efectivo +
  monto_pendiente_os` en los DTO/servicios.
- En un paciente particular, `monto_cobrado_os` se guarda `0` y el movimiento
  nace `COBRADO`.

#### 6.4.16. `detalles_movimiento_caja`

Prácticas realizadas en una visita, con los importes **congelados** al momento
de facturar.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `movimiento_caja_id` | `INTEGER / INTEGER` | No | — | **FK** → `movimientos_caja.id` (`CASCADE`); **IDX** `ix_detalle_movimiento` | Movimiento padre. |
| `prestacion_id` | `INTEGER / INTEGER` | No | — | **FK** → `prestaciones.id` (`RESTRICT`); **IDX** `ix_detalles_movimiento_caja_prestacion_id` | Práctica original. |
| `codigo_nomenclador` | `VARCHAR(30) / VARCHAR(30)` | No | — | — | Copia del código al facturar. |
| `descripcion` | `VARCHAR(200) / VARCHAR(200)` | No | — | — | Copia de la descripción al facturar. |
| `cantidad` | `INTEGER / INTEGER` | No | `1` | — | Repeticiones de la práctica (1-99 en API). |
| `monto_cubre_os` | `FLOAT / FLOAT` | No | `0` | — | Total que cubre la OS para esa línea. |
| `monto_coseguro_paciente` | `FLOAT / FLOAT` | No | `0` | — | Total del coseguro para esa línea. |

**Restricciones y notas:**

- `ix_detalle_movimiento` e `ix_detalles_movimiento_caja_movimiento_caja_id`
  indexan la FK del movimiento.
- `prestacion_id` usa `RESTRICT`: la práctica no puede borrarse si está facturada.
- `movimiento_caja_id` usa `CASCADE`: los detalles pertenecen al movimiento.
- No hay unicidad por práctica dentro del movimiento; el payload puede repetir
  una práctica y se generarían líneas separadas.
- No hay columna de total por línea: se deriva como
  `monto_cubre_os + monto_coseguro_paciente`.
- Los campos congelados permiten que una factura histórica no cambie si luego se
  modifica el catálogo de prestaciones.

#### 6.4.17. `odontogramas`

Cabecera del odontograma que completa el profesional **después** de revisar al
paciente. Un odontograma por historia clínica.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `historia_clinica_id` | `INTEGER / INTEGER` | No | — | **FK** → `historias_clinicas.id` (`CASCADE`); **UQ** `uq_odontograma_historia` | Ficha clínica asociada. |
| `doctor_id` | `INTEGER / INTEGER` | Sí | `NULL` | **FK** → `doctores.id` (`SET NULL`) | Profesional que cargó el gráfico. |
| `protesis_fija` | `TEXT / TEXT` | Sí | `NULL` | — | Prótesis fija (texto libre). |
| `protesis_removible` | `TEXT / TEXT` | Sí | `NULL` | — | Prótesis removible. |
| `coronas` | `TEXT / TEXT` | Sí | `NULL` | — | Coronas. |
| `dientes_existentes` | `INTEGER / INTEGER` | Sí | `NULL` | — | Cantidad de dientes existentes (0-32). |
| `observaciones` | `TEXT / TEXT` | Sí | `NULL` | — | Observaciones del gráfico. |
| `actualizado_en` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `now()` | — | Último guardado (UTC naive en Python). |

#### 6.4.18. `odontograma_dientes`

Estado pintado de cada diente. Sólo se guardan los dientes con estado: el `PUT`
reemplaza el conjunto completo en cada guardado.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `odontograma_id` | `INTEGER / INTEGER` | No | — | **FK** → `odontogramas.id` (`CASCADE`); **UQ** `uq_odontograma_diente` | Odontograma dueño. |
| `diente` | `INTEGER / INTEGER` | No | — | **UQ** `uq_odontograma_diente` | Número FDI 11-18, 21-28, 31-38 o 41-48. |
| `estado` | `VARCHAR(12) / VARCHAR(12)` | No | — | — | `EXISTENTE` (rojo), `REQUERIDO` (azul) o `AUSENTE` (X). |
| `notas` | `TEXT / TEXT` | Sí | `NULL` | — | Detalle libre del diente. |

**Restricciones y notas:**

- `uq_odontograma_diente` impide dos filas del mismo diente en un odontograma.
- La API valida los números FDI contra `DIENTES_PERMANENTES` y los estados contra
  `ESTADOS_DIENTE`; un valor fuera de rango, un diente repetido o un estado
  desconocido responde `422`.
- `GET /pacientes/{id}/odontograma` **no** crea la historia clínica; el `PUT` sí
  la crea, igual que la ficha de salud.

#### 6.4.19. `cuentas_corrientes`

Una fila por paciente: es la «foto» del saldo. El detalle no se guarda acá sino
en `transacciones_cc`, de modo que el saldo siempre se puede reconstruir.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4` (Python) | **PK** | Identificador de la cuenta. |
| `paciente_id` | `INTEGER / INTEGER` | No | — | **FK** → `pacientes.id` (`RESTRICT`); **UQ** `uq_cuenta_corriente_paciente` | Paciente dueño de la cuenta. |
| `saldo_actual` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | `0` | — | `suma(DEBITO) - suma(CREDITO)`; positivo = deuda, negativo = a favor. |
| `ultima_actualizacion` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `now()` | — | Momento del último movimiento (UTC naive en Python). |

**Restricciones y notas:**

- `uq_cuenta_corriente_paciente` es un **índice único nombrado**: dos altas
  simultáneas del mismo paciente terminan en `409`, nunca en dos cuentas.
- `ON DELETE RESTRICT` en `paciente_id`: un paciente con movimientos contables no
  se puede borrar (la cuenta tiene valor de comprobante).
- El `GET` de la API **no** crea la cuenta: informa `existe_cuenta = false`.

#### 6.4.20. `transacciones_cc`

Libro mayor de la cuenta. Es *append-only*: un error se corrige con otro
movimiento, nunca editando ni borrando el anterior.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4` (Python) | **PK** | Identificador del movimiento. |
| `cuenta_corriente_id` | `CHAR(32) / UUID` | No | — | **FK** → `cuentas_corrientes.id` (`CASCADE`); **IDX** `ix_transaccion_cc_cuenta_fecha` | Cuenta a la que pertenece. |
| `tipo_movimiento` | `VARCHAR(10) / VARCHAR(10)` | No | — | `CHECK` `tipo_movimiento_cc` | `DEBITO` suma deuda; `CREDITO` la cancela. |
| `monto` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | — | `CHECK` `ck_transaccion_cc_monto_positivo` (`> 0`) | Importe, siempre positivo. |
| `descripcion` | `VARCHAR(200) / VARCHAR(200)` | No | — | — | Concepto («Tratamiento financiado: …», «Pago de cuota»). |
| `medio_pago` | `VARCHAR(15) / VARCHAR(15)` | Sí | `NULL` | `CHECK` `medio_pago_transaccion_cc` | En los `CREDITO`, cómo pagó el paciente (`EFECTIVO`/`TRANSFERENCIA`); `NULL` en los `DEBITO` (no son cobros) y en los pagos previos a la columna, que la caja cuenta como efectivo. |
| `fecha` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `now()` | **IDX** `ix_transaccion_cc_cuenta_fecha` | Fecha del movimiento; ordena el historial (descendente). |

**Restricciones y notas:**

- `monto > 0`: el signo lo pone `tipo_movimiento`, así no existen débitos
  negativos ni «créditos negativos» encubiertos.
- El enum viaja como `VARCHAR` (`native_enum=False`): el paso de SQLite a
  PostgreSQL no necesita `CREATE TYPE` ni una migración de datos. Con
  `create_constraint=True` el `CHECK` `tipo_movimiento_cc` sí queda en la tabla,
  así que una escritura SQL directa tampoco puede inventar un tipo. En una base
  creada antes de esa opción el `CHECK` no aparece (lo defienden Pydantic y el
  ORM); recrear la tabla o agregarlo a mano es la única vía, porque `create_all`
  no altera tablas existentes.
- `ON DELETE CASCADE`: sin cuenta, los movimientos no significan nada.

#### 6.4.21. `planes_cuotas`

Cabecera del tratamiento financiado: total, entrega inicial, cuotas y estado. La
deuda se registra en `transacciones_cc` (un `DEBITO` por el total y un `CREDITO`
por la entrega si se cobró en el acto).

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4` (Python) | **PK** | Identificador del plan. |
| `cuenta_corriente_id` | `CHAR(32) / UUID` | No | — | **FK** → `cuentas_corrientes.id` (`CASCADE`); **IDX** `ix_plan_cuotas_cuenta` | Cuenta que financia el plan. |
| `monto_total_tratamiento` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | — | `CHECK` `ck_plan_cuotas_monto_total` (`> 0`) | Importe total; es lo que se debita. |
| `monto_entrega_inicial` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | `0` | `CHECK` `ck_plan_cuotas_entrega_inicial` (`>= 0`) | Anticipo (50 % por defecto), esté cobrado o no. |
| `cantidad_cuotas` | `INTEGER / INTEGER` | No | — | `CHECK` `ck_plan_cuotas_cantidad` (`>= 1`) | Cuotas mensuales del saldo restante. |
| `monto_por_cuota` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | `0` | `CHECK` `ck_plan_cuotas_monto_cuota` (`>= 0`) | Valor de cada cuota, redondeado a dos decimales. |
| `estado` | `VARCHAR(12) / VARCHAR(12)` | No | `'ACTIVO'` | `CHECK` `estado_plan_cuotas` | `ACTIVO`; `FINALIZADO` cuando la cuenta queda saldada; `RECOBRABLE` para cobranza. |

**Restricciones y notas:**

- `monto_financiado` y `ajuste_ultima_cuota` son **propiedades calculadas** (no
  columnas): la primera es `total - entrega`; la segunda, la diferencia de
  centavos que absorbe la última cuota (`500 / 3 = 166.67` → `-0.01`).
- `FINALIZADO` no se fija a mano: lo pone `finanzas_service` cuando la cuenta
  queda saldada (la API responde `422` si se intenta).
- `RECOBRABLE` marca el plan para cobranza y se conserva mientras haya deuda.
- `estado` usa `VARCHAR(12)` con el `CHECK` `estado_plan_cuotas` (`ACTIVO`,
  `FINALIZADO` y `RECOBRABLE`, los valores del enum), por el mismo motivo que
  `tipo_movimiento`: `native_enum=False` + `create_constraint=True`.

#### 6.4.22. `proveedores` (Módulo 6)

Acreedores del consultorio. `saldo_pendiente` es la deuda **viva** con el
proveedor: sube con cada factura y baja con cada pago, siempre desde
`egreso_service` y dentro de la misma transacción.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4` (Python) | **PK** | Identificador del proveedor. |
| `nombre` | `VARCHAR(150) / VARCHAR(150)` | No | — | **IDX** `ix_proveedor_nombre` | Razón social o nombre. |
| `telefono_contacto` | `VARCHAR(50) / VARCHAR(50)` | Sí | `NULL` | — | Teléfono o WhatsApp de contacto. |
| `tipo_proveedor` | `VARCHAR(20) / VARCHAR(20)` | No | — | **IDX** `ix_proveedores_tipo_proveedor`; `CHECK` `tipo_proveedor` | `MECANICO_DENTAL`, `INSUMOS` o `SERVICIOS_IMPUESTOS`. |
| `saldo_pendiente` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | `0` | `CHECK` `ck_proveedor_saldo_no_negativo` (`>= 0`) | Cuánto le debe hoy el consultorio. |

**Restricciones y notas:**

- El saldo **no** se recibe del cliente: nace en `0.00` y sólo lo mueven las
  facturas y los pagos. El `CHECK` no negativo es la última defensa ante un pago
  aplicado dos veces por fuera del servicio.
- `facturas_abiertas` y `deuda_vencida` son **propiedades calculadas** (no
  columnas): se derivan de las facturas, así nunca quedan desfasadas.
- Es un saldo **verificable**: `egreso_service.recalcular_saldo_proveedor` lo
  reconstruye sumando las facturas abiertas.

#### 6.4.23. `gastos_facturas` (Módulo 6)

Factura recibida. `monto_pagado` es el acumulado de sus `pagos_egresos` y se
actualiza en la misma transacción que inserta el pago.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4` (Python) | **PK** | Identificador de la factura. |
| `proveedor_id` | `CHAR(32) / UUID` | No | — | **FK** → `proveedores.id` (`RESTRICT`); **IDX** `ix_gasto_factura_proveedor` | Proveedor que la emitió. |
| `paciente_id` | `INTEGER / INTEGER` | Sí | `NULL` | **FK** → `pacientes.id` (`SET NULL`); **IDX** `ix_gastos_facturas_paciente_id` | Paciente de la pieza; **sólo** con proveedor `MECANICO_DENTAL`. |
| `concepto` | `VARCHAR(255) / VARCHAR(255)` | No | — | — | Detalle del gasto («Corona de porcelana molar 36», «Luz Octubre»). |
| `monto_total` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | — | `CHECK` `ck_gasto_factura_monto_total` (`> 0`) | Importe total de la factura. |
| `monto_pagado` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | `0` | `CHECK` `ck_gasto_factura_monto_pagado` (`>= 0`) y `ck_gasto_factura_pago_no_excede` (`<= monto_total`) | Acumulado de los pagos aplicados. |
| `fecha_emision` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `now()` | — | Emisión (UTC naive). |
| `fecha_vencimiento` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | — | **IDX** `ix_gasto_factura_vencimiento` | Vencimiento; sin dato se toman 30 días desde la emisión. |
| `estado_pago` | `VARCHAR(10) / VARCHAR(10)` | No | `'PENDIENTE'` | `CHECK` `estado_pago_factura` | `PENDIENTE`, `PARCIAL` (hay pagos y queda saldo) o `PAGADO`. |

**Restricciones y notas:**

- `saldo_pendiente` y `vencida` son **propiedades calculadas**: la primera es
  `monto_total - monto_pagado`; la segunda marca las facturas con saldo cuyo
  vencimiento ya pasó.
- `monto_pagado <= monto_total` impide, desde la base, pagar de más una factura.
- `ON DELETE RESTRICT` hacia el proveedor (la factura es un comprobante) y
  `SET NULL` hacia el paciente (borrar un paciente no debe borrar la deuda con el
  laboratorio).

#### 6.4.24. `pagos_egresos` (Módulo 6)

*Append-only*: cada fila es un pago aplicado a una factura. No se edita ni se
borra; si hay que corregir, se registra otro pago.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4` (Python) | **PK** | Identificador del pago. |
| `gasto_factura_id` | `CHAR(32) / UUID` | No | — | **FK** → `gastos_facturas.id` (`CASCADE`); **IDX** `ix_pago_egreso_factura` | Factura cancelada (total o parcialmente). |
| `monto_pagado` | `NUMERIC(10, 2) / NUMERIC(10, 2)` | No | — | `CHECK` `ck_pago_egreso_monto_positivo` (`> 0`) | Importe pagado. |
| `metodo_pago` | `VARCHAR(13) / VARCHAR(13)` | No | `'EFECTIVO'` | `CHECK` `metodo_pago_egreso` | `EFECTIVO`, `TRANSFERENCIA` o `TARJETA` (medio con el que **sale** la plata). |
| `fecha_pago` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `now()` | **IDX** `ix_pago_egreso_fecha` | Momento del pago (UTC naive). |

**Restricciones y notas:**

- `metodo_pago` es un enum **distinto** de `MedioPago`: agrega `TARJETA` sin
  tocar los cobros del paciente (donde ese valor sería un ingreso imposible).
- `ON DELETE CASCADE` desde la factura: sin factura, un pago no significa nada.

#### 6.4.25. `fichas_medicas` (Módulo 4)

Cabecera de la hoja de papel que el consultorio archiva junto al odontograma.
Una ficha por historia clínica. Los datos filiatorios **no** se duplican acá:
viven en `pacientes` y la API los adjunta al leer.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `historia_clinica_id` | `INTEGER / INTEGER` | No | — | **FK** → `historias_clinicas.id` (`CASCADE`); **UQ** `uq_ficha_medica_historia` | Ficha clínica asociada. |
| `vencimiento` | `DATE / DATE` | Sí | `NULL` | — | Vencimiento de la credencial («Vto» del papel). |
| `grupo_familiar` | `VARCHAR(120) / VARCHAR(120)` | Sí | `NULL` | — | Grupo familiar del titular. |
| `parentesco` | `VARCHAR(60) / VARCHAR(60)` | Sí | `NULL` | — | Parentesco con el titular. |
| `antecedentes_enfermedad` | `TEXT / TEXT` | Sí | `NULL` | — | Antecedentes anotados por el profesional. |
| `presencia_sarro` | `BOOLEAN / BOOLEAN` | Sí | `NULL` | — | `true` = SI, `false` = NO, `NULL` = sin responder. |
| `enfermedad_periodontal` | `BOOLEAN / BOOLEAN` | Sí | `NULL` | — | `true` = SI, `false` = NO, `NULL` = sin responder. |
| `actualizado_en` | `DATETIME / TIMESTAMP WITH TIME ZONE` | No | `now()` | — | Último guardado (UTC naive en Python). |

**Restricciones y notas:**

- `GET /pacientes/{id}/ficha-medica` **no** crea la historia clínica; el `PUT` sí
  la crea, igual que el odontograma.
- El estado bucal admite `NULL` porque el papel puede quedar sin marcar; la API
  lo expone tal cual.

#### 6.4.26. `ficha_medica_trabajos` (Módulo 4)

Renglones del libro **«Trabajo realizado»**. El `PUT` reemplaza el conjunto
completo y descarta los renglones en blanco.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `INTEGER / INTEGER` | No | autoincremental | **PK** | Identificador interno. |
| `ficha_medica_id` | `INTEGER / INTEGER` | No | — | **FK** → `fichas_medicas.id` (`CASCADE`); **IDX** `ix_ficha_trabajo_ficha` | Ficha dueña. |
| `orden` | `INTEGER / INTEGER` | No | `0` | — | Posición en el libro (0 = primer renglón). |
| `fecha` | `DATE / DATE` | Sí | `NULL` | — | Fecha de la práctica. |
| `codigo` | `VARCHAR(30) / VARCHAR(30)` | Sí | `NULL` | — | Código del nomenclador tomado del catálogo de prestaciones (se conserva como texto en el histórico). |
| `pieza` | `VARCHAR(30) / VARCHAR(30)` | Sí | `NULL` | — | Pieza dentaria; admite varias («18, 17»). |
| `trabajo` | `TEXT / TEXT` | Sí | `NULL` | — | Práctica realizada. |
| `debe` | `FLOAT / FLOAT` | Sí | `NULL` | — | Importe debitado (≥ 0). |
| `haber` | `FLOAT / FLOAT` | Sí | `NULL` | — | Importe acreditado (≥ 0). |

**Restricciones y notas:**

- El **saldo no se guarda**: el servicio lo calcula al leer sumando `debe` y
  restando `haber` en el orden del libro (`saldo` de cada renglón y totales).
- Los importes negativos y los textos fuera de largo responden `422`; el tope de
  renglones es `MAX_RENGLONES_TRABAJO` (100).

#### 6.4.27. `usuarios` (panel)

Cuentas de acceso al panel. `id` es `UUID` (`CHAR(32)` en SQLite / `UUID` nativo
en PostgreSQL), igual que las tablas contables y `credenciales_biometricas`.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4()` | **PK** | Identificador de la cuenta. |
| `email` | `VARCHAR(150) / VARCHAR(150)` | No | — | **UQ** + **IDX** | Usuario del login (se guarda en minúsculas). |
| `nombre_completo` | `VARCHAR(150) / VARCHAR(150)` | No | — | — | Nombre visible en el panel y la agenda móvil. |
| `hashed_password` | `VARCHAR(255) / VARCHAR(255)` | No | — | — | Hash bcrypt con sal; nunca la clave. |
| `es_superadmin` | `BOOLEAN / BOOLEAN` | No | `false` | — | Acceso total sin importar los módulos. |
| `activo` | `BOOLEAN / BOOLEAN` | No | `true` | — | `false` corta el acceso en la siguiente petición. |
| `doctor_id` | `INTEGER / INTEGER` | Sí | `NULL` | **FK** → `doctores.id` (`SET NULL`); **IDX** | Odontólogo vinculado (agenda móvil). |
| `modulos_permitidos` | `JSON / JSON` | No | `'[]'` | — | Códigos del catálogo habilitados. |
| `ultimo_acceso` | `DATETIME / TIMESTAMP` | Sí | `NULL` | — | Último login correcto (UTC naive). |

**Restricciones y notas:** la contraseña se guarda sólo como hash; el sistema no
puede quedar sin superadmins activos; desactivar una cuenta invalida su token en
la siguiente petición aunque el JWT siga vigente.

#### 6.4.28. `credenciales_biometricas` (WebAuthn / passkeys)

Llaves públicas de los dispositivos registrados por cada usuario (huella digital
o Face ID). La clave privada nunca sale del Secure Enclave / TPM.

| Campo | Tipo SQLite / PostgreSQL | Nulo | Default | Clave / índice | Descripción |
|---|---|---|---|---|---|
| `id` | `CHAR(32) / UUID` | No | `uuid4()` | **PK** | Identificador del registro. |
| `usuario_id` | `CHAR(32) / UUID` | No | — | **FK** → `usuarios.id` (`CASCADE`); **IDX** | Dueño de la credencial. |
| `credential_id` | `VARCHAR(2048) / VARCHAR(2048)` | No | — | **UQ** + **IDX** | ID del autenticador en base64url sin `=` (el estándar permite hasta 1023 bytes). |
| `public_key` | `BLOB / BYTEA` | No | — | — | Clave pública COSE (no es un secreto). |
| `sign_count` | `INTEGER / INTEGER` | No | `0` | — | Contador de firmas (anti-clonación). |
| `nombre_dispositivo` | `VARCHAR(100) / VARCHAR(100)` | No | `Dispositivo` | — | «Celular del doctor», «Notebook». |
| `fecha_registro` | `DATETIME / TIMESTAMP` | No | `utcnow()` | — | Alta del dispositivo (UTC naive). |

**Restricciones y notas:** un `credential_id` pertenece a una sola cuenta; al
borrar el usuario se borran sus credenciales; un contador que retrocede se
rechaza como posible clonación; el ingreso con huella actualiza `sign_count` y
`ultimo_acceso` y emite el mismo JWT que la contraseña.

### 6.5. Relaciones del sistema
| Origen | Campo | Destino | Cardinalidad | `ON DELETE` | Regla |
|---|---|---|---|---|---|
| `pacientes` | `obra_social_id` | `obras_sociales.id` | N:1 | `SET NULL` | Un paciente tiene una cobertura o ninguna. |
| `turnos` | `paciente_id` | `pacientes.id` | N:1 | `CASCADE` | Un paciente tiene muchos turnos. |
| `turnos` | `doctor_id` | `doctores.id` | N:1 | `CASCADE` | Un doctor tiene muchos turnos. |
| `disponibilidad_doctores` | `doctor_id` | `doctores.id` | N:1 | `CASCADE` | Varios rangos semanales por doctor. |
| `disponibilidad_especifica` | `doctor_id` | `doctores.id` | N:1 | `CASCADE` | Varias excepciones por doctor. |
| `historias_clinicas` | `paciente_id` | `pacientes.id` | **1:1** (UQ) | `CASCADE` | Una ficha por paciente. |
| `antecedentes_salud` | `historia_clinica_id` | `historias_clinicas.id` | **1:1** (UQ) | `CASCADE` | Una ficha médica por ficha clínica. |
| `odontogramas` | `historia_clinica_id` | `historias_clinicas.id` | **1:1** (UQ) | `CASCADE` | Un odontograma por ficha clínica. |
| `odontogramas` | `doctor_id` | `doctores.id` | N:1 | `SET NULL` | Profesional que cargó el gráfico. |
| `odontograma_dientes` | `odontograma_id` | `odontogramas.id` | N:1 | `CASCADE` | Varios dientes por odontograma. |
| `fichas_medicas` | `historia_clinica_id` | `historias_clinicas.id` | **1:1** (UQ) | `CASCADE` | Una ficha médica por ficha clínica. |
| `ficha_medica_trabajos` | `ficha_medica_id` | `fichas_medicas.id` | N:1 | `CASCADE` | Varios renglones por ficha. |
| `evoluciones_medicas` | `historia_clinica_id` | `historias_clinicas.id` | N:1 | `CASCADE` | Muchas atenciones por ficha. |
| `evoluciones_medicas` | `doctor_id` | `doctores.id` | N:1 | `RESTRICT` | El doctor no se borra si firmó evoluciones. |
| `archivos_adjuntos` | `evolucion_id` | `evoluciones_medicas.id` | N:1 | `CASCADE` | Varios archivos por evolución. |
| `aranceles_obra_social` | `obra_social_id` | `obras_sociales.id` | N:1 | `CASCADE` | Varios aranceles por cobertura. |
| `aranceles_obra_social` | `prestacion_id` | `prestaciones.id` | N:1 | `CASCADE` | Varios aranceles por práctica. |
| `movimientos_caja` | `turno_id` | `turnos.id` | **1:1** (UQ) | `RESTRICT` | Un cierre por turno. |
| `movimientos_caja` | `doctor_id` | `doctores.id` | N:1 | `RESTRICT` | El doctor no se borra si tiene caja. |
| `detalles_movimiento_caja` | `movimiento_caja_id` | `movimientos_caja.id` | N:1 | `CASCADE` | Varias prácticas por movimiento. |
| `detalles_movimiento_caja` | `prestacion_id` | `prestaciones.id` | N:1 | `RESTRICT` | La práctica no se borra si está facturada. |
| `cuentas_corrientes` | `paciente_id` | `pacientes.id` | **1:1** (UQ) | `RESTRICT` | Una cuenta por paciente; el registro contable no se borra con el paciente. |
| `transacciones_cc` | `cuenta_corriente_id` | `cuentas_corrientes.id` | N:1 | `CASCADE` | Muchos movimientos por cuenta (libro mayor). |
| `planes_cuotas` | `cuenta_corriente_id` | `cuentas_corrientes.id` | N:1 | `CASCADE` | Varios planes financiados por cuenta. |
| `gastos_facturas` | `proveedor_id` | `proveedores.id` | N:1 | `RESTRICT` | Un proveedor emite muchas facturas; ninguna se borra en cascada. |
| `gastos_facturas` | `paciente_id` | `pacientes.id` | N:1 | `SET NULL` | Opcional: pieza de un paciente (sólo mecánico dental). |
| `pagos_egresos` | `gasto_factura_id` | `gastos_facturas.id` | N:1 | `CASCADE` | Un pago pertenece a una factura. |
| `usuarios` | `doctor_id` | `doctores.id` | N:1 | `SET NULL` | Varias cuentas pueden vincularse al mismo profesional (o a ninguno). |
| `credenciales_biometricas` | `usuario_id` | `usuarios.id` | N:1 | `CASCADE` | Un usuario registra varios dispositivos (celular y notebook). |

**Relación N:M conceptual:** `obras_sociales` ↔ `prestaciones`, resuelta por
`aranceles_obra_social` con los atributos `monto_cubre_os` y
`monto_coseguro_paciente`. No hay una tabla puente pura sin atributos.

**Relaciones 1:1 reales (defendidas por índice único):**

- `pacientes` ↔ `historias_clinicas` (`uq_historia_paciente`).
- `historias_clinicas` ↔ `antecedentes_salud` (`uq_antecedentes_historia_clinica`).
- `historias_clinicas` ↔ `odontogramas` (`uq_odontograma_historia`).
- `historias_clinicas` ↔ `fichas_medicas` (`uq_ficha_medica_historia`).
- `turnos` ↔ `movimientos_caja` (`uq_movimiento_caja_turno`).
- `pacientes` ↔ `cuentas_corrientes` (`uq_cuenta_corriente_paciente`).

### 6.6. Restricciones e integridad

#### Restricciones declaradas en la base

| Tipo | Nombre | Tabla | Definición |
|---|---|---|---|
| Índice único | `uq_paciente_dni` | `pacientes` | `dni` único, admite múltiples `NULL`. |
| Índice único | `uq_obra_social_nombre` | `obras_sociales` | `nombre` único. |
| Índice único | `uq_prestacion_codigo` | `prestaciones` | `codigo_nomenclador` único. |
| Índice único | `uq_arancel_os_prestacion` | `aranceles_obra_social` | `(obra_social_id, prestacion_id)` único. |
| Índice único | `uq_historia_paciente` | `historias_clinicas` | `paciente_id` único (1:1). |
| Índice único | `uq_historia_numero_ficha` | `historias_clinicas` | `numero_ficha` único. |
| Índice único | `uq_antecedentes_historia_clinica` | `antecedentes_salud` | `historia_clinica_id` único (1:1). |
| Índice único | `uq_odontograma_historia` | `odontogramas` | `historia_clinica_id` único (1:1). |
| Índice único | `uq_odontograma_diente` | `odontograma_dientes` | `(odontograma_id, diente)` único. |
| Índice único | `uq_ficha_medica_historia` | `fichas_medicas` | `historia_clinica_id` único (1:1). |
| Índice único | `uq_movimiento_caja_turno` | `movimientos_caja` | `turno_id` único (1:1). |
| Índice único | `uq_opcion_menu_numero` | `opciones_menu_whatsapp` | `numero` único. |
| Índice único | `uq_cuenta_corriente_paciente` | `cuentas_corrientes` | `paciente_id` único (1:1). |
| Índice único parcial | `uq_turno_doctor_fecha_inicio` | `turnos` | `(doctor_id, fecha_hora_inicio)` donde `estado_turno != 'CANCELADO'`. |
| `CHECK` | `ck_turno_fin_posterior_inicio` | `turnos` | `fecha_hora_fin > fecha_hora_inicio`. |
| `CHECK` | `ck_disponibilidad_dia_semana_valido` | `disponibilidad_doctores` | `dia_semana BETWEEN 0 AND 6`. |
| `CHECK` | `ck_disponibilidad_fin_posterior_inicio` | `disponibilidad_doctores` | `hora_fin > hora_inicio`. |
| `CHECK` | `ck_especifica_fin_posterior_inicio` | `disponibilidad_especifica` | `hora_fin > hora_inicio`. |
| `CHECK` | `ck_especifica_tipo_valido` | `disponibilidad_especifica` | `tipo IN ('HABILITADO','BLOQUEADO')`. |
| `CHECK` | `ck_transaccion_cc_monto_positivo` | `transacciones_cc` | `monto > 0`. |
| `CHECK` | `tipo_movimiento_cc` | `transacciones_cc` | `tipo_movimiento IN ('DEBITO','CREDITO')` (generado por el enum). |
| `CHECK` | `estado_plan_cuotas` | `planes_cuotas` | `estado IN ('ACTIVO','FINALIZADO','RECOBRABLE')` (generado por el enum). |
| `CHECK` | `ck_plan_cuotas_monto_total` | `planes_cuotas` | `monto_total_tratamiento > 0`. |
| `CHECK` | `ck_plan_cuotas_entrega_inicial` | `planes_cuotas` | `monto_entrega_inicial >= 0`. |
| `CHECK` | `ck_plan_cuotas_cantidad` | `planes_cuotas` | `cantidad_cuotas >= 1`. |
| `CHECK` | `ck_plan_cuotas_monto_cuota` | `planes_cuotas` | `monto_por_cuota >= 0`. |

#### Reglas que sólo viven en la aplicación

- Valores válidos de `EstadoTurno`, `EstadoWhatsApp`, `TipoPagoDoctor`,
  `EstadoPagoMovimiento` y `TipoOpcionMenu` (columnas `VARCHAR` sin `CHECK`; los
  enums del Módulo 5 sí llevan `CHECK` en la base).
- Que el saldo de la cuenta coincida con el libro mayor: se recalcula desde las
  transacciones en cada operación, nunca se incrementa a mano.
- Solapamiento **parcial** de turnos del mismo doctor y solapamiento del paciente
  con otro profesional.
- Solapamiento de rangos semanales o de excepciones del mismo tipo.
- Coherencia `tipo_pago`/`valor_pago`.
- DNI: formato y normalización; la base sólo aplica unicidad.
- Inmutabilidad de evoluciones.
- Un turno cancelado no se factura y un turno se factura una sola vez (la
  unicidad del movimiento sí está en base).
- Una práctica inactiva no se factura.
- Un paciente sin cobertura paga `valor_base`; con cobertura y sin arancel
  responde 422 salvo `permitir_particular`.
- Importes no negativos (schemas Pydantic).

#### Advertencia importante sobre SQLite y las claves foráneas

El proyecto **no ejecuta** `PRAGMA foreign_keys = ON` en las conexiones SQLite.
SQLite tiene las claves foráneas desactivadas por defecto; por lo tanto, en
desarrollo local:

- las FK existen en el DDL, pero **no se aplican** las acciones `CASCADE`,
  `RESTRICT` ni `SET NULL`;
- los `CHECK` y los índices únicos **sí** se aplican;
- un borrado físico directo puede dejar filas huérfanas;
- `passive_deletes=True` del ORM asume que la base borra en cascada, pero SQLite
  no lo hará sin el `PRAGMA`.

En PostgreSQL (producción recomendada) las FK sí se aplican. Si se necesita
paridad local, agregar un event listener de SQLAlchemy que ejecute
`PRAGMA foreign_keys=ON` al abrir cada conexión SQLite.

#### Concurrencia y transacciones

- Las condiciones de carrera de unicidad se resuelven con índices únicos y
  `IntegrityError` traducido a 409.
- La creación concurrente de historia clínica se resuelve releyendo la fila
  creada por la otra transacción.
- La creación concurrente del menú por defecto se resuelve con el índice único
  y rollback silencioso.
- No hay bloqueo optimista (`version`) ni aislamiento explícito por operación.
- Un turno puede cancelarse y volver a crearse en el mismo inicio; el índice
  parcial lo permite porque excluye `CANCELADO`.
- La cuenta corriente se crea *on demand* (`SELECT … FOR UPDATE` por paciente en
  PostgreSQL) y el alta duplicada se traduce a 409 con el índice único; el saldo
  y el estado de los planes se actualizan en la misma transacción que el
  movimiento, y cualquier fallo revierte todo (libro mayor incluido).

### 6.7. Estados y ciclos de vida

#### Turno (`turnos.estado_turno`)

| Valor | Significado | Efecto en agenda |
|---|---|---|
| `PENDIENTE` | Cita creada, aún no confirmada. | Ocupa el horario. |
| `CONFIRMADO` | Paciente confirmó o se confirmó desde el panel. | Ocupa el horario y se pinta verde. |
| `CANCELADO` | Cita anulada; no se borra. | **Libera** el horario y queda fuera del índice único parcial. |

No hay una máquina de estados formal: `PATCH /turnos/{id}` puede asignar
cualquiera de los tres valores; el webhook asigna confirmado/cancelado. Las
reglas de negocio (por ejemplo, no facturar cancelados) se validan en los
servicios.

#### Notificación (`turnos.estado_whatsapp`)

| Valor | Significado |
|---|---|
| `PENDIENTE_ENVIO` | Todavía no se envió el recordatorio. |
| `ENVIADO` | Se envió (real o simulado) y se guardó el identificador del mensaje. |
| `FALLIDO` | El envío falló. |
| `RESPONDIDO` | El paciente respondió con un botón. |

El enlace Click-to-Chat no envía por API: cuando la secretaría lo abre, el panel
llama a `POST /whatsapp/recordatorios-pendientes/{turno_id}/enviado`, que pasa el
turno a `ENVIADO` **y** registra la confirmación pendiente. El envío automático
del panel (`POST …/{turno_id}/enviar`) hace lo mismo con `POST /api/sendText` de
WAHA. En los dos casos la respuesta `1`/`si` deja el turno `CONFIRMADO` y
`2`/`no` lo deja `CANCELADO` con `estado_whatsapp = RESPONDIDO`.

#### Cobro (`movimientos_caja.estado_pago`)

| Valor | Significado |
|---|---|
| `PENDIENTE` | La OS todavía no pagó; el movimiento no fue presentado. |
| `EN_PROCESO_LIQUIDACION` | Se incluyó en una presentación del período. |
| `COBRADO` | La OS acreditó el importe (total o parcial). |
| `DEBITADO_OS` | La OS rechazó o debitó el importe; puede ser parcial. |

#### Disponibilidad específica (`disponibilidad_especifica.tipo`)

| Valor | Efecto |
|---|---|
| `HABILITADO` | Agrega atención en esa fecha. |
| `BLOQUEADO` | Recorta atención en esa fecha. |

#### Pago del profesional (`doctores.tipo_pago`)

| Valor | Cálculo |
|---|---|
| `DUENO` | `valor_pago` % de la producción; si es `NULL`, 100 %. |
| `COMISION` | `valor_pago` % obligatorio (0-100). |
| `SUELDO` | `valor_pago` fijo mensual, mayor que 0. |

#### Movimiento de cuenta corriente (`transacciones_cc.tipo_movimiento`)

| Valor | Significado | Efecto en el saldo |
|---|---|---|
| `DEBITO` | Deuda: alta de plan, ajuste de precio, cargo manual. | Suma. |
| `CREDITO` | Pago: cuota, entrega o pago a cuenta. | Resta. |

El libro es **inmutable**: no hay `UPDATE` ni `DELETE` de movimientos; una
corrección se hace con otro movimiento de signo contrario.

#### Plan de cuotas (`planes_cuotas.estado`)

| Valor | Significado | Quién lo asigna |
|---|---|---|
| `ACTIVO` | Plan en curso, con cuotas por vencer. | Alta del plan y `PATCH` manual. |
| `FINALIZADO` | La cuenta quedó saldada (`saldo <= 0`). | Sólo el servicio, al registrar el último pago (`422` si se intenta a mano). |
| `RECOBRABLE` | Deuda derivada a cobranza. | `PATCH` manual (`ACTIVO` ↔ `RECOBRABLE`). |

#### Menú del bot (`opciones_menu_whatsapp.tipo`)

`TEXTO` (respuesta manual), `PRECIO` (tarifa de consulta), `OBRAS_SOCIALES`
(coberturas activas), `UBICACION` (dirección/horarios del `.env`) y
`SECRETARIA` (deriva a atención manual, sin respuesta automática).

### 6.8. Fechas, dinero y diferencias entre motores

#### Fechas

- `UTCDateTime` declara `DateTime(timezone=True)`.
- En PostgreSQL la columna es `TIMESTAMP WITH TIME ZONE`; cada transacción fija
  `SET LOCAL TIME ZONE 'UTC'` y al leer se convierte a UTC y se quita `tzinfo`.
  Sin esa fijación, un servidor local en `America/Buenos_Aires` interpretaría un
  `09:00` naive como 12:00 UTC y el turno se mostraría corrido.
- En SQLite se guarda como texto `DATETIME` sin zona.
- Las comparaciones de rango se hacen con `rango_del_dia()` (00:00:00 a
  23:59:59.999999).
- El frontend interpreta las fechas como hora de pared del consultorio y envía
  `datetime` sin zona; con la sesión en UTC el valor guardado y el que se
  muestra son el mismo.
- No se almacena la zona horaria del consultorio ni se hacen conversiones de
  horario de verano.

#### Dinero

- Columnas `FLOAT`, no `DECIMAL`.
- `redondear_monto`, `sumar_montos`, `multiplicar_monto` y `porcentaje_de` usan
  `Decimal(str(valor))` y `ROUND_HALF_UP` a 2 decimales.
- **Excepción — Módulo 5:** `cuentas_corrientes`, `transacciones_cc` y
  `planes_cuotas` usan `NUMERIC(10, 2)` y `Decimal` de punta a punta (el ORM
  devuelve `Decimal`, no `float`), porque un saldo se suma y se resta muchas
  veces y el error binario del `FLOAT` se acumularía. La API los expone como
  número JSON y el redondeo se hace siempre en el servidor.
- Los importes se guardan ya redondeados por los servicios; una escritura SQL
  directa puede introducir más decimales.
- Moneda implícita: pesos argentinos (ARS).
- `monto_total` no se persiste; se calcula en los DTO.
- `detalles_movimiento_caja` congela importes para que la factura histórica no
  cambie con el catálogo.

#### Nulos

- `NULL` en textos opcionales significa “no informado”, no cadena vacía. Los
  schemas convierten `""`/espacios a `NULL`.
- `NULL` en `monto_cobrado_os` significa “la OS todavía no pagó”.
- `NULL` en `dni` es un paciente sin documento y no colisiona con otros `NULL`.
- `NULL` en `valor_pago` tiene semántica distinta según `tipo_pago`.

### 6.9. Índices y consultas críticas

| Consulta / caso de uso | Tabla(s) | Índice(s) disponible(s) | Observación |
|---|---|---|---|
| Turnos de un doctor en un rango | `turnos` | `ix_turnos_doctor_id`, `ix_turnos_fecha_hora_inicio` | No hay índice compuesto `(doctor_id, fecha_hora_inicio)`; a gran volumen conviene agregarlo. |
| Turnos de un paciente | `turnos` | `ix_turnos_paciente_id` | Frecuente en historia y vista móvil. |
| Buscar turno por mensaje de WhatsApp | `turnos` | `ix_turnos_whatsapp_mensaje_id` | Trazabilidad del recordatorio enviado. |
| Evitar duplicado exacto de turno | `turnos` | `uq_turno_doctor_fecha_inicio` (parcial) | Excluye cancelados. |
| Agenda semanal por doctor/día | `disponibilidad_doctores` | `ix_disponibilidad_doctor_dia` | Cubre `(doctor_id, dia_semana)`. |
| Excepciones por doctor/fecha | `disponibilidad_especifica` | `ix_especifica_doctor_fecha` | Cubre `(doctor_id, fecha)`. |
| Línea de tiempo clínica | `evoluciones_medicas` | `ix_evolucion_historia_fecha` | Cubre `(historia_clinica_id, fecha_atencion)`. |
| Ficha por paciente | `historias_clinicas` | `uq_historia_paciente` | 1:1. |
| Declaración por ficha | `antecedentes_salud` | `uq_antecedentes_historia_clinica` | 1:1. |
| Odontograma por ficha | `odontogramas` | `uq_odontograma_historia` | 1:1. |
| Dientes de un odontograma | `odontograma_dientes` | `ix_odontograma_dientes_odontograma_id`, `uq_odontograma_diente` | Lista ordenada y unicidad por diente. |
| Ficha médica por ficha | `fichas_medicas` | `uq_ficha_medica_historia` | 1:1. |
| Trabajos de una ficha | `ficha_medica_trabajos` | `ix_ficha_trabajo_ficha` | Renglones ordenados por `orden`. |
| Caja por fecha | `movimientos_caja` | `ix_movimiento_caja_fecha` | Puede existir un índice legacy duplicado. |
| Caja por doctor | `movimientos_caja` | `ix_movimientos_caja_doctor_id` | Reportes de liquidación. |
| Un cierre por turno | `movimientos_caja` | `uq_movimiento_caja_turno` | Unicidad. |
| Detalle por movimiento | `detalles_movimiento_caja` | `ix_detalle_movimiento` | Factura/presentación. |
| Arancel de un par OS/práctica | `aranceles_obra_social` | `uq_arancel_os_prestacion` | Búsqueda y unicidad. |
| Buscar paciente por nombre | `pacientes` | — | `lower/replace` sobre `nombre`; escaneo secuencial. A gran volumen: índice de expresión o `pg_trgm` en PostgreSQL. |
| Buscar paciente por DNI | `pacientes` | `uq_paciente_dni` | Coincidencia exacta; la búsqueda parcial usa `LIKE` y puede escanear. |
| Pacientes por teléfono | `pacientes` | `ix_pacientes_telefono` | Filtro exacto. |
| Prácticas por código | `prestaciones` | `uq_prestacion_codigo` | Búsqueda/unicidad. |
| Coberturas por nombre | `obras_sociales` | `uq_obra_social_nombre` | Exacta; la búsqueda parcial escanea. |
| Menú por tecla | `opciones_menu_whatsapp` | `uq_opcion_menu_numero` | Un dígito por opción. |
| Cuenta de un paciente | `cuentas_corrientes` | `uq_cuenta_corriente_paciente` | Búsqueda por `paciente_id` y unicidad 1:1. |
| Historial de una cuenta | `transacciones_cc` | `ix_transaccion_cc_cuenta_fecha` | Cubre `(cuenta_corriente_id, fecha)`; el `ORDER BY fecha DESC` sale del índice. |
| Planes de una cuenta | `planes_cuotas` | `ix_plan_cuotas_cuenta` | Ficha financiera del paciente. |

**Índices duplicados/legacy detectados:** en una base SQLite ya migrada pueden
coexistir `ix_movimiento_caja_fecha` e `ix_movimientos_caja_fecha` sobre la misma
columna; el modelo sólo declara el primero. También hay índices `ix_*_id` sobre
la PK que son redundantes. No afectan la corrección, pero conviene limpiarlos en
una migración controlada.

### 6.10. Migraciones y evolución del esquema

**No se usa Alembic.** El esquema se sostiene con tres mecanismos:

1. `Base.metadata.create_all(bind=engine)` al arrancar:
   - crea tablas nuevas con todos sus índices y constraints;
   - **no** agrega columnas, índices ni constraints a tablas existentes;
   - **no** renombra ni borra nada.
2. `aplicar_columnas_faltantes(engine)`:
   - agrega las columnas aditivas listadas en `COLUMNAS_NUEVAS` (pago del
     profesional, DNI/cobertura del paciente, `wamid` de WhatsApp y las ~91
     columnas de la ficha médica ampliada);
   - es aditivo e idempotente;
   - en PostgreSQL usa `ADD COLUMN IF NOT EXISTS`;
   - en SQLite ignora el error `duplicate column name`.
3. Scripts `scripts/migrar_*.py`:
   - resuelven casos legacy concretos (pacientes, obra social, historia,
     facturación, disponibilidad específica, índice parcial de turnos);
   - `migrar_sqlite_a_postgres.py` aplica además `aplicar_columnas_faltantes`
     sobre el **origen** antes de copiar, para que una base local vieja no falle
     con «no such column»;
   - suelen guardar copia `.db.bak-*` y verificar conteos;
   - no forman una cadena versionada ni tienen `down`.

**Consecuencias:**

- Agregar una tabla nueva suele ser suficiente con `create_all`, pero en
  producción conviene crear la tabla antes del despliegue para evitar carreras
  entre instancias.
- Agregar un índice o un `UNIQUE` a una tabla existente **no** lo hace
  `create_all`: hay que escribir el `CREATE INDEX` en un script o migración.
- Cambiar el tipo o el `NOT NULL` de una columna existente requiere una
  migración manual (SQLite suele necesitar reconstrucción de tabla).
- Renombrar o eliminar columnas no está soportado por el mecanismo actual.
- No hay tabla `alembic_version` ni historial de migraciones aplicadas.

**Caso concreto — Módulo 5:** las tablas `cuentas_corrientes`,
`transacciones_cc` y `planes_cuotas` son nuevas, así que `create_all` las crea
completas (PK `UUID`, `NUMERIC(10, 2)`, `CHECK`, índice único e índices de
consulta). No necesitan `CREATE TYPE` ni conversión de datos porque los enums son
`VARCHAR` (`native_enum=False`); el DDL se compila para PostgreSQL en
`tests/test_finanzas.py`, que falla si alguien introduce un tipo exclusivo de
SQLite.

**Caso concreto — columna `medio_pago` (Módulos 3 y 5):** al ser una columna
**nueva** en tablas existentes, sí pasa por `aplicar_columnas_faltantes`: en
`movimientos_caja` se agrega como `VARCHAR(15) NOT NULL DEFAULT 'EFECTIVO'`
(los cierres históricos quedan en efectivo) y en `transacciones_cc` como
`VARCHAR(15)` **anulable** (los débitos no llevan medio). Ninguna fila se pierde
ni se reescribe; el segundo arranque no repite el `ALTER TABLE` porque la
columna ya existe.

**Caso concreto — Módulo 6:** `proveedores`, `gastos_facturas` y `pagos_egresos`
también son tablas nuevas y **puramente aditivas**: ninguna columna se agrega a
tablas existentes, así que no hay entrada en `COLUMNAS_NUEVAS` ni script de
migración. `create_all` las crea con sus PK `UUID`, importes `NUMERIC(10, 2)`,
`CHECK` nombrados e índices, y los tres enums viajan como `VARCHAR` con su
`CHECK` (`tipo_proveedor`, `estado_pago_factura`, `metodo_pago_egreso`), sin
`CREATE TYPE` en PostgreSQL. `tests/test_egresos.py` compila el DDL para
PostgreSQL, verifica los `CHECK` contra escrituras SQL directas y comprueba que
`aplicar_columnas_faltantes` no tenga nada que hacer sobre una base ya creada.

### 6.11. Copias de seguridad y restauración

- **Local:** el archivo `odontologico.db` es la base completa; los scripts de
  migración generan copias `odontologico.db.bak-<fecha>`. No se versiona en Git.
- **Producción:** la copia debe hacerla el proveedor PostgreSQL (Neon u otro):
  backups automáticos, point-in-time recovery o `pg_dump`.
- Antes de una migración destructiva o de tipo:
  1. detener la aplicación;
  2. hacer backup verificado;
  3. ejecutar la migración en una copia;
  4. validar conteos y constraints;
  5. aplicar en producción;
  6. verificar `/health`, `/`, `/medico` y un flujo de lectura.
- Para restaurar SQLite: reemplazar el archivo con la app detenida y verificar
  `PRAGMA integrity_check`.
- Para PostgreSQL: restaurar el dump en una base nueva y apuntar
  `DATABASE_URL` a ella; no mezclar filas de dos backups.
- La información es **sensible** (datos clínicos y de salud). Los backups deben
  cifrarse y tener acceso restringido.

---

## 7. Guía para futuras modificaciones

### 7.1. Reglas de oro

1. **No editar la base a mano en producción.** Todo cambio de esquema debe estar
   en un modelo y en una migración reproducible.
2. **No confiar en `create_all` para columnas nuevas.** Sólo crea tablas
   faltantes; para columnas de tablas existentes hay que usar
   `COLUMNAS_NUEVAS` o un script.
3. **Mantener las rutas delgadas.** Validación de contrato en `schemas`, reglas en
   `services`, persistencia en `models`.
4. **No romper contratos HTTP.** Agregar campos es compatible; quitar o renombrar
   requiere deprecación y una transición.
5. **Toda fecha nueva debe ser UTC naive** con `UTCDateTime` y `utcnow`.
6. **Todo importe nuevo debe pasar por `app/core/money.py`.**
7. **Toda tabla clínica nueva debe evaluar inmutabilidad y privacidad.**
8. **Toda modificación debe tener test y actualización de este documento.**
9. **No commitear secretos ni bases.** `.env`, `*.db`, tokens y backups están
   fuera de Git.
10. **El deploy no debe depender de un cambio destructivo inmediato.** Aplicar
    primero esquemas compatibles, luego desplegar código y recién después
    limpiar.

### 7.2. Agregar una funcionalidad o endpoint

**Orden recomendado:**

1. **Definir el contrato** en `app/schemas/<dominio>.py`:
   - `Create`, `Update`, `Read` según corresponda;
   - validadores de normalización;
   - `ConfigDict(from_attributes=True)` para leer ORM.
2. **Definir la regla** en `app/services/<dominio>_service.py`:
   - una función pública por caso de uso;
   - lanzar `ValidacionError`, `RecursoNoEncontradoError` o `ConflictoError`;
   - hacer `commit()` y `refresh()` cuando corresponda;
   - no devolver `HTTPException` ni objetos de FastAPI.
3. **Exponer la ruta** en `app/api/v1/endpoints/<dominio>.py`:
   - `response_model`, `status_code`, `summary` y `description`;
   - `db: Session = Depends(get_db)`;
   - delegar en el servicio.
4. **Registrar el router** en `app/api/v1/router.py` si es un archivo nuevo.
5. **Actualizar el frontend**:
   - `app.js` para el panel;
   - `medico.js` si aplica a la vista móvil;
   - `anamnesis.js` sólo si es una ruta pública.
6. **Agregar tests** de contrato, reglas y caso borde.
7. **Actualizar `DOCUMENTACION.md`** (endpoint, tabla, estado, flujo).

**Esqueleto de endpoint:**

```python
@router.post(
    "",
    response_model=MiRecursoRead,
    status_code=status.HTTP_201_CREATED,
    summary="Crear mi recurso",
)
def crear_mi_recurso(
    payload: MiRecursoCreate,
    db: Session = Depends(get_db),
) -> MiRecurso:
    return mi_recurso_service.crear(db, payload)
```

**Esqueleto de servicio:**

```python
def crear(db: Session, data: MiRecursoCreate) -> MiRecurso:
    entidad = MiRecurso(**data.model_dump())
    db.add(entidad)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictoError("Ya existe un registro con esos datos.") from exc
    db.refresh(entidad)
    return entidad
```

**Checklist de un endpoint nuevo:**

- [ ] schema de entrada y salida;
- [ ] regla en servicio;
- [ ] ruta con `response_model`;
- [ ] router incluido;
- [ ] error de negocio mapeado a 4xx;
- [ ] frontend conectado o justificación de por qué no;
- [ ] test de éxito, 404, 409/422;
- [ ] documentación actualizada.

### 7.3. Agregar una tabla nueva

1. Crear `app/models/mi_tabla.py`:

```python
class MiTabla(Base):
    __tablename__ = "mi_tabla"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    activo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
```

2. Importarla en **dos** lugares:
   - `app/models/__init__.py` (para los imports públicos);
   - `app/db/base.py` (para que `Base.metadata` la conozca).
3. Crear sus schemas en `app/schemas/`.
4. Crear su servicio en `app/services/`.
5. Crear su endpoint en `app/api/v1/endpoints/` e incluirlo en el router.
6. Agregar tests.
7. Evaluar si necesita seed (`scripts/seed.py`) o datos iniciales.
8. Actualizar `DOCUMENTACION.md` (inventario, diccionario, relaciones).

**Migración:**

- Si la tabla es nueva y no tiene dependencias problemáticas, `create_all` la
  crea al arrancar.
- Si la tabla debe existir antes de desplegar el código que la usa, crear un
  script/migración con `CREATE TABLE IF NOT EXISTS` y sus índices.
- Si la tabla tiene datos iniciales obligatorios, sembrarlos con un script
  idempotente (`insert if not exists`), no asumir que `create_all` lo hace.
- Si la tabla es grande o tendrá backfill, no ejecutar el backfill en `lifespan`:
  usar un script separado con transacción y verificación.

### 7.4. Agregar una columna a una tabla existente

**Caso simple (columna opcional):**

1. Agregar el campo al modelo:

```python
telefono_alternativo: Mapped[Optional[str]] = mapped_column(
    String(30), nullable=True
)
```

2. Agregar la entrada en `app/db/migraciones.py`:

```python
ColumnaNueva(
    "pacientes",
    "telefono_alternativo",
    "VARCHAR(30)",
    "VARCHAR(30)",
),
```

3. Actualizar el schema Pydantic (`PacienteDatosAdministrativos`, `Read`).
4. Actualizar el servicio si debe normalizar o validar.
5. Agregar tests.
6. Actualizar este documento.

**Caso con `NOT NULL` y datos existentes (tres fases):**

1. Agregar la columna **nullable** (o con `DEFAULT`) y desplegar.
2. Ejecutar un backfill idempotente por lotes:
   ```sql
   UPDATE mi_tabla SET nueva_columna = <valor> WHERE nueva_columna IS NULL;
   ```
3. Recién entonces agregar `NOT NULL` (migración específica) y, si corresponde,
   el índice/constraint.

No agregar `NOT NULL` sin default en una tabla con filas: el `ALTER TABLE`
fallará o dejará la tabla bloqueada.

**Reglas:**

- En PostgreSQL usar `ADD COLUMN IF NOT EXISTS`.
- En SQLite no existe `IF NOT EXISTS` para columnas; el código tolera
  `duplicate column name`.
- Si la columna se usa en un índice, crear el índice en el mismo release o antes.
- Si la columna es obligatoria para la lógica nueva, el código debe tolerar
  `NULL` durante la ventana de transición.
- Actualizar también los scripts legacy si la base puede tener un esquema muy
  antiguo.

### 7.5. Cambiar el tipo, renombrar o eliminar una columna

**Regla general: expandir → migrar → contraer.** Nunca hacer los tres pasos en un
solo despliegue.

#### Cambiar el tipo

1. Crear una columna nueva con el tipo deseado.
2. Copiar y transformar los datos con un script verificable.
3. Desplegar código que escriba en ambas columnas (dual write) o que lea la
   nueva con fallback.
4. Backfill de lo que haya quedado.
5. Cambiar la lectura a la nueva columna.
6. Dejar de escribir la vieja.
7. Eliminarla en un release posterior.

En SQLite un cambio de tipo suele requerir reconstruir la tabla (crear nueva,
copiar, borrar, renombrar) y volver a crear índices. Hacerlo con la app detenida
y backup previo.

#### Renombrar

- No renombrar de golpe: agregar la nueva, copiar, exponer la nueva en la API
  (con alias Pydantic si hace falta), migrar clientes y luego eliminar la vieja.
- Mantener el nombre viejo en la API durante al menos un release si hay clientes
  externos.

#### Eliminar

- Confirmar que no hay lecturas/escrituras en el código.
- Hacer backup.
- En PostgreSQL, `DROP COLUMN`; en SQLite, reconstrucción de tabla.
- Si la columna tiene un índice o constraint asociado, borrarlo primero.
- No eliminar columnas de las que dependan vistas, scripts o reportes.

#### Cambiar un `CHECK` o un enum de base

- Cambiar un `CHECK` en SQLite requiere reconstrucción de tabla.
- Si el enum se guarda como `VARCHAR` sin `CHECK` (todos salvo los del Módulo 5),
  agregar un valor sólo requiere actualizar el enum Python, los schemas y la UI.
- Los enums del Módulo 5 sí llevan `CHECK` nombrado: agregar un valor obliga a
  recrear el constraint (ver §7.7).

### 7.6. Agregar índices, `UNIQUE` o claves foráneas

#### Índice simple

```sql
CREATE INDEX IF NOT EXISTS ix_mi_tabla_mi_columna
ON mi_tabla (mi_columna);
```

- En el modelo, declarar `index=True` para que `create_all` lo cree en bases
  nuevas.
- En bases existentes, crear el índice con un script o migración; `create_all`
  **no** lo agrega.
- Usar nombres estables (`ix_<tabla>_<columna>`), no autogenerados.

#### Índice único

1. Detectar duplicados:
   ```sql
   SELECT columna, COUNT(*) FROM mi_tabla GROUP BY columna HAVING COUNT(*) > 1;
   ```
2. Resolverlos antes de crear el índice.
3. Crear el índice único con nombre (`uq_...`).
4. Si la columna admite `NULL`, recordar que los `NULL` no colisionan.
5. Si la unicidad es case-insensitive, crear un índice funcional:
   ```sql
   CREATE UNIQUE INDEX uq_mi_tabla_lower ON mi_tabla (LOWER(columna));
   ```
   SQLite y PostgreSQL lo soportan; el servicio también debe normalizar.

#### Índice parcial

```sql
CREATE UNIQUE INDEX uq_mi_tabla_vigente
ON mi_tabla (clave)
WHERE estado != 'CANCELADO';
```

Es el patrón de `uq_turno_doctor_fecha_inicio`. Sirve para excluir filas
“borradas” o estados que no deben bloquear.

#### Clave foránea

- Elegir `ON DELETE` según el significado:
  - `CASCADE`: el hijo no existe sin el padre (detalle, archivo, agenda).
  - `RESTRICT`: el padre no debe borrarse si hay hijos (evolución, caja).
  - `SET NULL`: el vínculo es opcional (paciente → obra social).
- En PostgreSQL se puede agregar con `ALTER TABLE ... ADD CONSTRAINT`.
- En SQLite, agregar una FK a una tabla existente requiere reconstruir la tabla.
- Recordar que SQLite no aplica FKs sin `PRAGMA foreign_keys=ON`.
- Indexar la columna FK explícitamente; PostgreSQL no crea ese índice solo.

### 7.7. Agregar o cambiar un estado/enumeración

1. Agregar el valor en `app/models/enums.py`.
2. Actualizar los schemas que lo aceptan (Pydantic valida el enum).
3. Actualizar las reglas del servicio (`if/elif`, transiciones, cálculos).
4. Actualizar las etiquetas y colores de:
   - `app.js`;
   - `medico.js`;
   - `reporte_pdf_service.py` si el estado se imprime;
   - `README.md`/`DOCUMENTACION.md`.
5. Agregar tests de contrato y de lógica.
6. **No** hace falta migrar la columna si es `VARCHAR` sin `CHECK`; sí hace falta
   si se decide agregar un `CHECK` o un tipo enum nativo. Los enums del Módulo 5
   (`tipo_movimiento_cc`, `estado_plan_cuotas`) **sí** tienen `CHECK`: agregar un
   valor exige recrear el constraint (`ALTER TABLE ... DROP/ADD CONSTRAINT` en
   PostgreSQL; reconstrucción de tabla en SQLite).
7. Si se elimina un valor, primero migrar las filas existentes a otro valor y
   verificar que ningún cliente lo envíe.

**Transiciones recomendadas para turnos:**

```
PENDIENTE → CONFIRMADO
PENDIENTE → CANCELADO
CONFIRMADO → CANCELADO
CANCELADO → PENDIENTE (reactivación explícita)
```

El backend actual no impide otras asignaciones por `PATCH`; si se quiere una
máquina de estados estricta, implementarla en `turno_service` y cubrirla con
tests antes de documentarla como regla.

### 7.8. Modificar el frontend

- **No hay build ni npm.** Los archivos se sirven tal cual desde `app/static`.
- Usar el cliente existente `api()` de `app.js` o el `pedir()` de cada módulo;
  no repetir `fetch` con manejo de errores distinto.
- Escapar todo dato dinámico:
  - en panel/móvil, `esc()` antes de interpolar en `innerHTML`;
  - en anamnesis, `textContent` para datos del paciente.
- No insertar HTML del backend sin sanitizar.
- Mantener las fechas como `YYYY-MM-DD` y `HH:MM` en la UI; el backend espera
  `datetime` sin zona.
- Si se agrega una vista nueva:
  1. agregar el contenedor en `index.html`;
  2. agregar la entrada de navegación;
  3. implementar `render...()` y `cargar...()` en `app.js`;
  4. registrar eventos por delegación;
  5. actualizar `window.OdontoApp` si `calendar.js` necesita el estado;
  6. agregar estilos en `styles.css`;
  7. probar en `/medico` si el flujo es compartido.
- Para la vista móvil, recordar que `medico.js` es autónomo: no importa
  `app.js`. Si se comparte lógica, crear un módulo común explícito en lugar de
  duplicar.
- Evitar `onclick="..."` inline; el proyecto usa delegación de eventos por
  `data-*`.
- Probar en ancho móvil y con teclado; la vista móvil usa objetivos táctiles.

### 7.9. Agregar pruebas

**Patrón del proyecto:**

- `tests/conftest.py` provee `engine`, `db_session`, `client`, `doctor` y
  `paciente`.
- `client` usa `TestClient` sin `lifespan`, para no tocar la base real.
- `get_db` se sobreescribe con la sesión de prueba.
- WhatsApp se fuerza a simulación con `whatsapp_sin_credenciales`.
- No se debe llamar a la red: usar `monkeypatch`/fakes, como en
  `test_publicar.py` y `test_replicar_datos_api.py`.

**Casos mínimos para una funcionalidad nueva:**

1. camino feliz (201/200);
2. recurso inexistente (404);
3. conflicto de unicidad o solapamiento (409);
4. validación (422);
5. regla de negocio específica;
6. efecto en base (consultar la fila);
7. contrato de método no permitido, si aplica;
8. migración, si cambia el esquema.

**Ejemplo de test de contrato:**

```python
def test_crear_mi_recurso(client):
    respuesta = client.post("/api/v1/mi-recurso", json={"nombre": "Demo"})
    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == "Demo"
```

**Ejemplo de test de dinero y transacciones** (patrón de `tests/test_finanzas.py`):

```python
def test_el_saldo_coincide_con_el_libro_mayor(client, db_session, paciente):
    _abrir_plan(client, paciente.id, monto_total=1200, cantidad_cuotas=3)
    _pagar(client, paciente.id, 200)

    cuenta = _cuenta(client, paciente.id)
    # 1200 debitados - 600 de entrega - 200 del pago = 400
    assert Decimal(str(cuenta["saldo_actual"])) == Decimal("400.00")
    assert Decimal(str(cuenta["saldo_actual"])) == _saldo_del_libro_mayor(db_session)
```

Nunca comparar importes con `==` entre `float`; convertir a `Decimal` con `str`
como en los helpers del archivo. `_abrir_plan`, `_pagar`, `_cuenta` y
`_saldo_del_libro_mayor` son los helpers privados de `tests/test_finanzas.py`
(acá se muestran sin sus cuerpos).

**Comandos:**

```powershell
python -m pytest
python -m pytest tests/test_mi_recurso.py -q
python -m pytest --collect-only
```

### 7.10. Despliegue y migraciones en producción

**Antes de desplegar:**

1. Ejecutar la suite completa y confirmar 0 fallos.
2. Revisar que la migración sea **compatible hacia atrás** (el código viejo debe
   seguir funcionando mientras conviven instancias).
3. Si se agrega una columna, que sea nullable o con default.
4. Si se agrega un índice en una tabla grande, crearlo fuera de la ventana de
   arranque (`CREATE INDEX CONCURRENTLY` en PostgreSQL, si aplica).
5. Hacer backup de producción.
6. Probar la migración en una copia.
7. Desplegar y verificar `/health`, `/`, `/medico` y un flujo de lectura/escritura.

**Orden recomendado para cambios compatibles:**

```
1. Migración aditiva (columna/tabla/índice)
2. Deploy del código nuevo
3. Backfill (si hace falta)
4. Validación
5. Limpieza destructiva en un release posterior
```

**Vercel y concurrencia:**

- Varias instancias pueden ejecutar `init_db()` a la vez.
- PostgreSQL usa `ADD COLUMN IF NOT EXISTS` para tolerar la carrera.
- No poner backfills largos en `lifespan`: cada arranque los repetiría y la
  Function tiene límite de tiempo.
- Un deploy no debe depender de que el esquema se cree en el primer request: si
  la tabla es crítica, crearla en una migración previa.
- Si se cambia una variable de entorno, redesplegar; Vercel no siempre reinicia
  las Functions existentes.

**Rollback:**

- El rollback de código es inmediato con Vercel, pero **no revierte la base**.
- Por eso toda migración debe ser compatible con la versión anterior.
- Si el cambio es destructivo, el rollback exige restaurar el backup.
- Guardar el commit y la URL del deploy anterior.

**Flujo automatizado del proyecto:**

```powershell
python -m scripts.publicar
```

Hace, en orden: pytest → commit → push a GitHub → `vercel --prod --yes` →
verificación de `/health`, `/` y `/medico`. Si falla un test, no toca Git ni
Vercel.

En Windows, `publicar.bat` (doble clic) hace sólo la parte de Vercel
(`python -m scripts.publicar --solo-deploy`): pytest → deploy → verificación,
sin commit ni push.

### 7.11. Seguridad y privacidad

> El sistema maneja datos personales y clínicos. Antes de exponerlo a Internet
> con datos reales, resolver como mínimo los puntos **P0**.

| Prioridad | Tema | Situación actual | Acción recomendada |
|---|---|---|---|
| **Resuelto** | Autenticación | Login JWT HS256 (8 h) con cookie `HttpOnly` + `SameSite=Lax`; contraseñas bcrypt; `GET /auth/me` revalida la cuenta. | Mantener `SECRET_KEY` sólo en el entorno y rotarla si se sospecha compromiso. |
| **Resuelto** | Autorización | `require_module(...)` en cada router y menú dinámico por módulos; superadmin con acceso total; `BORRAR_MOVIMIENTOS` es un permiso aparte. | Revisar los módulos al alta de cada empleado y desactivar (no borrar) las cuentas. |
| **Resuelto** | Privacidad del portal | La disponibilidad devuelve sólo horas; la búsqueda por DNI, nombre de pila + cobertura + teléfono enmascarado; nunca apellidos, motivos ni datos de terceros. | Mantener la regla al agregar campos al portal y revisar `tests/test_portal_turnos.py`. |
| **P0** | Firma del webhook | `POST /whatsapp/webhook` no valida `X-Hub-Signature-256`. | Verificar HMAC del body con el secreto de la app de Meta antes de procesar. |
| **P1** | CORS | `CORS_ORIGINS=["*"]` por defecto. | Restringir a los dominios reales; no usar `*` con credenciales. |
| **P1** | Secretos | `WHATSAPP_*`, `ANAMNESIS_TOKEN_SECRET`, `DATABASE_URL` en entorno. | Mantener en Vercel/GitHub Secrets; rotar; nunca commitear `.env`. |
| **P1** | Enlaces de anamnesis | Token determinístico sin vencimiento. | Evaluar expiración/rotación; mientras el turno exista, el enlace sigue válido. |
| **P1** | Rate limiting | Login limitado a 5 fallos/min por IP y por cuenta (HTTP 429 + `Retry-After`); el ingreso con huella usa contadores propios. El portal público limita 60 lecturas/min y 12 operaciones/min por IP. Los contadores son por proceso. | Complementar con límites en el proxy/CDN para webhook y anamnesis. |
| **P1** | Auditoría | No se registra quién modificó pacientes, historias o caja. | Tabla de auditoría y usuario autenticado. |
| **P1** | Logs | Algunos logs incluyen teléfono y texto del paciente. | Minimizar PII, redactar teléfonos/textos clínicos y definir retención. |
| **P2** | Cabeceras | Sólo se agregan headers en la página de anamnesis. | CSP, `X-Content-Type-Options`, `X-Frame-Options`, HSTS en producción. |
| **P2** | Passkeys | Se acepta attestation `none` (la biometría la valida el sistema operativo) y el desafío firmado puede reutilizarse dentro de sus 2 minutos. | Suficiente para el consultorio; evaluar attestation certificada y desafíos de un solo uso si se exige hardware verificado. |
| **P2** | Archivos | `url_archivo` es una URL arbitraria. | Validar esquema/host, no permitir `file://`, considerar URLs firmadas. |
| **P2** | Dependencias | Versiones fijas, sin escaneo automatizado. | `pip-audit`, Dependabot y revisión periódica. |
| **P2** | Backups | Dependen del proveedor. | Verificar restore y cifrado de backups. |

**Buenas prácticas ya presentes:**

- consultas parametrizadas por SQLAlchemy (sin SQL concatenado con input);
- token HMAC con `compare_digest`;
- `Referrer-Policy: no-referrer` y `no-store` en la ficha pública;
- DNI/telefono normalizados;
- errores de dominio sin filtrar stack traces al cliente;
- `.env`, bases y tokens fuera de Git.

**Módulo de autenticación, usuarios y permisos (implementado):**

- `app/models/usuario.py`: tabla `usuarios` (UUID, email único, hash bcrypt,
  `es_superadmin`, `activo`, `doctor_id` opcional, módulos en JSON y
  `ultimo_acceso`).
- `app/models/credencial_biometrica.py`: tabla `credenciales_biometricas`
  (UUID, FK `usuario_id` con `CASCADE`, `credential_id` base64url único, clave
  pública COSE, `sign_count`, nombre del dispositivo y fecha UTC). Relación
  uno-a-muchos: un médico puede registrar su celular y su notebook.
- `app/core/security.py`: catálogo de los 10 módulos, `hash_password` /
  `verificar_password`, JWT HS256 (8 horas), `get_current_user`,
  `require_module(*codigos)` y limitadores de intentos por IP/cuenta (uno para
  contraseña y otro independiente para biometría).
- `app/core/webauthn.py`: resolución de `RP_ID` / `RP_ORIGIN`, opciones de
  registro y login, verificación con `py_webauthn` y **token de desafío** (JWT de
  2 minutos) que permite operar sin estado entre las dos peticiones, incluso en
  Vercel.
- `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` y `GET /auth/modulos`.
  `/usuarios` (con `ADMIN_USUARIOS`): listar, crear, cambiar módulos/estado y
  blanquear contraseña.
- WebAuthn / passkeys: `POST /auth/webauthn/registro/opciones` y
  `POST /auth/webauthn/registro/verificar` (con sesión);
  `POST /auth/webauthn/login/opciones` y `POST /auth/webauthn/login/verificar`
  (públicos, devuelven el mismo JWT + cookie + `modulos_permitidos` que el login
  tradicional); `GET /auth/webauthn/credenciales` y
  `DELETE /auth/webauthn/credenciales/{id}` para administrar los dispositivos.
- `scripts/crear_admin.py`: crea el primer superadmin y genera la `SECRET_KEY`
  del archivo de entorno. Con `--env-file` carga `DATABASE_URL` y el resto de
  las variables **antes** de importar la app, así el mismo comando sirve para la
  base local (`.env`) o para producción (`.env.vercel.local`). Verifica/crea el
  esquema con `init_db()` y nunca imprime la contraseña.
- Frontend: pantalla de login con atajo «Ingresar con Huella Digital / FaceID»,
  menú filtrado por `data-modulo`, vista «Usuarios y Permisos» con checkboxes y
  modal de passkeys (`biometria.js`); la agenda móvil del odontólogo pide sesión
  y también ofrece huella/Face ID. Si el navegador no soporta WebAuthn, el botón
  se oculta, se explica el motivo y la contraseña sigue disponible.
- Reglas: nadie puede desactivarse a sí mismo ni quitarse `ADMIN_USUARIOS`; el
  sistema nunca queda sin superadmins activos; un administrador común no puede
  administrar cuentas de superadmin.
- Seguridad de passkeys: el email inexistente y la cuenta sin credenciales
  reciben la misma respuesta (no hay enumeración); la credencial se busca por
  `credential_id` y debe pertenecer al usuario del desafío; un `sign_count` que
  retrocede se rechaza (clonación); los fallos biométricos se limitan por IP y
  por cuenta sin bloquear el login con contraseña. Los autenticadores que no
  implementan el contador (lo dejan en 0) funcionan igual; si un lector lo deja
  fijo en un valor positivo, hay que volver a registrar el dispositivo.
- Público a propósito: `/health`, las páginas web, `POST /whatsapp/webhook`,
  `/anamnesis/{token}`, el cron de `/tareas` (Bearer `CRON_SECRET`) y las dos
  rutas `webauthn/login/*`.

**Rotación de `ANAMNESIS_TOKEN_SECRET`:** invalida todos los enlaces emitidos
antes de la rotación. Si se rota, reenviar los enlaces desde el panel.

### 7.12. Checklist de “definición de terminado”

- [ ] El cambio tiene modelo/schema/servicio/ruta coherentes.
- [ ] No se modificó el contrato existente sin deprecación.
- [ ] Las fechas son UTC naive.
- [ ] Los importes usan `money.py`.
- [ ] La migración es compatible y está probada en SQLite y PostgreSQL.
- [ ] Se actualizaron `COLUMNAS_NUEVAS`/scripts si hacía falta.
- [ ] Se agregaron tests de éxito y error.
- [ ] La suite completa pasa.
- [ ] El frontend escapa datos.
- [ ] Se actualizó `DOCUMENTACION.md`.
- [ ] Se verificó `/health`, `/`, `/medico` en producción.

**Anti-patrones a evitar:**

- Poner lógica de negocio en el endpoint.
- Hacer `commit()` por cada fila dentro de un bucle sin transacción.
- Usar `create_all` como única estrategia de migración.
- Agregar una FK sin índice.
- Suponer que SQLite aplica `ON DELETE`.
- Guardar `datetime` con zona o comparar aware con naive.
- Sumar `float` directamente para dinero.
- Devolver entidades ORM sin `response_model`.
- Editar una evolución o borrarla desde un script.
- Duplicar la lógica de estados en el frontend sin actualizar todas las copias.
- Agregar un router nuevo sin `require_module(...)` (salvo las rutas públicas
  documentadas en 7.11).

---

## 8. Operación y despliegue

### 8.1. Puesta en marcha local

```powershell
cd c:\Sistema\Odontologico

# 1) Entorno virtual
py -m venv .venv
.\.venv\Scripts\activate

# 2) Dependencias
pip install -r requirements.txt
pip install -r requirements-dev.txt

# 3) Variables de entorno
copy .env.example .env
# editar .env con DATABASE_URL, secretos y datos del consultorio

# 4) Base de ejemplo (opcional)
python -m scripts.seed

# 5) Servidor
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**URLs locales:**

- Panel: `http://127.0.0.1:8000/`
- Vista móvil: `http://127.0.0.1:8000/medico`
- Swagger: `http://127.0.0.1:8000/docs`
- Salud: `http://127.0.0.1:8000/health`
- Ficha pública: `http://127.0.0.1:8000/anamnesis/<token>`

Para acceder desde el celular en la misma Wi-Fi, usar la IP de la PC y
`--host 0.0.0.0`, y permitir el puerto 8000 en el firewall.

**Atajo Windows:** doble clic en `ejecutar.bat` (raíz del proyecto) hace los pasos
4 y 5: toma el Python de `.venv` (o el del `PATH`), verifica que
`import fastapi, uvicorn` funcione y que el puerto esté libre —lo prueba con un
socket a `127.0.0.1`, así no depende del idioma de `netstat`—, imprime las URLs
(`/`, `/medico`, `/docs`, `/health`), las IPv4 de la PC para el celular y lanza
`uvicorn app.main:app --host 0.0.0.0 --port 8000`. Acepta `[puerto]` (1-65535),
`--local`, `--reload`, `--abrir` y `--help`. Si el puerto está ocupado consulta
`/health`: cuando responde esta app ofrece abrir el panel en el navegador (en
lugar de arrancar un segundo proceso, que en Windows fallaría con
`[Errno 10048]`); si lo ocupa otro programa, lo avisa y sugiere otro puerto.
También avisa si el `.env` no define `DATABASE_URL`.

### 8.2. Variables de entorno

| Variable | Default / ejemplo | Uso |
|---|---|---|
| `APP_NAME` | `Franciosi Odontología API` | Título de la app y `/health`. |
| `APP_VERSION` | `1.0.0` | Versión mostrada. |
| `API_V1_PREFIX` | `/api/v1` | Prefijo de la API. |
| `DEBUG` | `false` | Logging SQL y nivel DEBUG. |
| `DATABASE_URL` | `sqlite:///./odontologico.db` | Conexión principal. |
| `DATABASE_URL_DESTINO` | vacío | Destino opcional de `migrar_sqlite_a_postgres`. |
| `CORS_ORIGINS` | `["*"]` | Orígenes permitidos; acepta lista JSON. |
| `CORS_ALLOW_CREDENTIALS` | `false` | Cookies/credenciales CORS. |
| `SECRET_KEY` | vacío (clave derivada) | Firma de los JWT de sesión y de los desafíos WebAuthn. En producción es obligatoria. |
| `ACCESS_TOKEN_EXPIRE_HOURS` | `8` | Vigencia de la cookie/token de sesión. |
| `LOGIN_MAX_INTENTOS` | `5` | Fallos permitidos por IP y por cuenta antes del `429`. |
| `LOGIN_VENTANA_SEGUNDOS` | `60` | Ventana móvil de los limitadores (también la biometría). |
| `RP_ID` | vacío (se deduce del dominio) | Dominio de las passkeys, **sin** esquema ni puerto: `localhost` o `mi-panel.vercel.app`. |
| `RP_ORIGIN` | vacío (`PUBLIC_BASE_URL` / Vercel) | Origen exacto que valida WebAuthn: `http://localhost:8000` o `https://…`. |
| `RP_NAME` | `Franciosi Odontología` | Nombre visible en el diálogo de huella / Face ID. |
| `WEBAUTHN_CHALLENGE_EXPIRE_MINUTES` | `2` | Validez del desafío firmado entre opciones y verificación. |
| `WEBAUTHN_TIMEOUT_MS` | `60000` | Espera máxima del lector biométrico. |
| `WAHA_URL` | `http://localhost:3000` | URL base de WAHA (sin `/api`). |
| `WAHA_API_KEY` | vacío | Valor de la cabecera `X-Api-Key`. |
| `WAHA_SESSION` | `default` | Sesión de WAHA que envía y recibe. |
| `WHATSAPP_CONSULTA_CODIGO` | `10100` | Código de consulta para la opción PRECIO. |
| `WHATSAPP_CONSULTORIO_DIRECCION` | `Av. Colón 1234, Córdoba Capital` | Dirección del bot. |
| `WHATSAPP_CONSULTORIO_HORARIOS` | `Lunes a viernes...` | Horarios del bot. |
| `RECORDATORIO_DIAS` | `3` | Antelación de recordatorios. |
| `WHATSAPP_CODIGO_PAIS` | `549` | Prefijo para enlaces `wa.me`. |
| `PUBLIC_BASE_URL` | vacío | Base absoluta de enlaces públicos. |
| `ANAMNESIS_TOKEN_SECRET` | vacío | Secreto HMAC de la ficha. |
| `PORTAL_MAX_PETICIONES` | `60` | Lecturas por IP y ventana en el portal público. |
| `PORTAL_MAX_OPERACIONES` | `12` | Reservas/cancelaciones por IP y ventana. |
| `PORTAL_VENTANA_SEGUNDOS` | `60` | Ventana deslizante del rate limiting del portal. |
| `PORTAL_MAX_TURNOS_ACTIVOS` | `2` | Tope de turnos futuros (`PENDIENTE`/`CONFIRMADO`) por DNI. |
| `PORTAL_CANCELACION_HORAS` | `12` | Antelación mínima para cancelar desde el portal. |
| `PORTAL_DURACION_TURNO_MIN` | `30` | Ancho del bloque reservado por el paciente. |
| `PORTAL_DESFASE_HORARIO_HORAS` | `-3` | Desfase respecto de UTC para interpretar la hora de pared del consultorio (Argentina). |
| `VERCEL` / `VERCEL_URL` / `VERCEL_PROJECT_PRODUCTION_URL` | provistas por Vercel | Detección de entorno y URL pública. |

**Envío real:** requiere `WAHA_URL` y `WAHA_API_KEY`. Sin `WAHA_API_KEY` los
envíos se simulan (`settings.whatsapp_envio_real` es falso).

### 8.3. Seeds y datos de ejemplo

| Comando | Efecto |
|---|---|
| `python -m scripts.seed` | Datos demo completos; idempotente por claves naturales. |
| `python -m scripts.seed_nomenclador_cba` | Carga el nomenclador base; no duplica códigos. |
| `python -m scripts.seed_nomenclador_cba --actualizar` | Actualiza descripción/valor de códigos existentes. |
| `python -m scripts.seed_nomenclador_cba --dry-run` | Muestra sin escribir. |
| `python -m scripts.importar_pacientes_excel access/pacientes.xlsx --dry-run` | Totales de la importación de pacientes sin escribir. |
| `python -m scripts.importar_pacientes_excel access/pacientes.xlsx` | Importa los pacientes del Access (idempotente). |
| `python -m scripts.migrar_sqlite_a_postgres --destino ... --ejecutar` | Copia local a PostgreSQL. |
| `python -m scripts.replicar_datos_api --url ... --ejecutar` | Copia local a la app desplegada vía API. |

> `seed.py` **agrega** datos demo. No ejecutarlo sobre una base con datos reales
> sin revisar antes qué crea.

#### Importar los pacientes del Access a producción

El importador escribe donde apunte `DATABASE_URL`. Para cargar la base de Neon
se pasa la cadena en el entorno (o se toma de `.env.vercel.local`, ignorado por
git), siempre simulando primero:

```powershell
$env:DATABASE_URL='postgresql://usuario:clave@host/base?sslmode=require'
python -m scripts.importar_pacientes_excel access/pacientes.xlsx --dry-run
python -m scripts.importar_pacientes_excel access/pacientes.xlsx
Remove-Item Env:DATABASE_URL
```

Tarda alrededor de un minuto y medio (9.931 altas en lotes de 500). Es
idempotente por `nombre + teléfono`: una segunda pasada informa
`0 se insertarían`. No modifica los pacientes que ya existen, así que los datos
demo cargados a mano (con el nombre en otro orden) quedan como registros
aparte.

#### Limpieza de la base de producción (Vercel / Neon)

`limpiar_vercel.bat` (raíz del proyecto) vacía las tablas de la PostgreSQL que
usa Vercel, sin borrar el esquema. Vercel no almacena las tablas: la aplicación
se conecta a Neon mediante `DATABASE_URL`.

El CLI de Vercel marca `DATABASE_URL` como `Secret` y no la exporta
(`vercel env pull` escribe `[SENSITIVE]`). Por eso el `.bat` pide la cadena una
sola vez con entrada oculta y la guarda en `.env.vercel.local`, archivo ignorado
por git. También se puede crear a mano:

```dotenv
DATABASE_URL="postgresql://usuario:clave@host/db?sslmode=require"
```

Modos:

| Modo | Qué vacía | Qué conserva |
|---|---|---|
| `operativo` (recomendado) | `pacientes`, `turnos`, `historias_clinicas`, `evoluciones_medicas`, `antecedentes_salud`, `odontogramas`, `odontograma_dientes`, `archivos_adjuntos`, `movimientos_caja`, `detalles_movimiento_caja`, `disponibilidad_especifica`, `cuentas_corrientes`, `transacciones_cc`, `planes_cuotas` | `doctores`, `obras_sociales`, `prestaciones`, `aranceles_obra_social`, `disponibilidad_doctores` y `opciones_menu_whatsapp` |
| `todo` | Las 29 tablas de datos | Los `usuarios` del panel y sus `credenciales_biometricas`; vuelve a sembrar las 4 opciones del menú del bot |

El `.bat` primero ejecuta un **simulacro** (conteos), después pide escribir `SI`
y recién entonces borra. En PostgreSQL usa `TRUNCATE ... RESTART IDENTITY` sin
`CASCADE` y todo ocurre en una transacción; si falla, no deja cambios. Para
probar sin borrar:

```powershell
.\limpiar_vercel.bat --simulacro
```

Equivalente por consola:

```powershell
python -m scripts.limpiar_base --env-file .env.vercel.local --modo operativo
python -m scripts.limpiar_base --env-file .env.vercel.local --modo operativo --ejecutar
```

> No apuntar `.env.vercel.local` a la base local. El script rechaza SQLite por
> defecto justamente para evitar limpiar `odontologico.db` por error.

### 8.4. Pruebas y calidad

```powershell
python -m pytest
python -m pytest --collect-only
python -m pytest tests/test_facturacion.py -q
```

- La suite no usa la base real.
- WhatsApp se simula.
- Los tests de deploy/publicación usan fakes y no tocan Git, Vercel ni la red.
- Resultado actual: **1098 tests** (1097 aprobados y 1 omitido).

### 8.5. Publicación

**Automática:**

```powershell
python -m scripts.publicar
```

o doble clic en `publicar.bat` (sólo la parte de Vercel: deploy + verificación,
sin commit ni push).

**Por etapas:**

```powershell
python -m scripts.publicar --sin-deploy      # tests + commit + push
python -m scripts.publicar --solo-deploy     # sólo Vercel + verificación
python -m scripts.publicar --simulacro       # no escribe nada
```

**Requisitos:** Vercel CLI instalada y carpeta enlazada al proyecto; rama no
detached; remoto `origin`; tests en verde.

### 8.6. Particularidades de Vercel

- `vercel.json` sólo declara `framework: fastapi`; no hay `build` propio.
- `.vercelignore` excluye `tests/`, `scripts/`, `.venv`, bases, logs y `.env`.
- Sin `DATABASE_URL` PostgreSQL, la app usa SQLite en `/tmp` y **pierde datos**.
- El filesystem es de sólo lectura salvo `/tmp`.
- Las Functions pueden escalar horizontalmente: el código debe tolerar arranques
  concurrentes.
- `publicar.py` verifica `/health`, `/` y `/medico`; un 401/403 puede ser
  Deployment Protection de Vercel, no un fallo de la app.

### 8.7. Diagnóstico rápido

| Síntoma | Causa probable | Solución |
|---|---|---|
| `500` al listar/guardar doctores o pacientes | Falta una columna que `create_all` no agrega. | Ejecutar `init_db`/migración y revisar `COLUMNAS_NUEVAS`. |
| WAHA responde 401/403 | `WAHA_API_KEY` vacía o distinta. | Cargar la misma API key en WAHA y en el entorno. |
| WAHA responde 404 | `WAHA_URL` incluye `/api` o la sesión no existe. | Usar la URL base y verificar `WAHA_SESSION`. |
| Datos desaparecen en Vercel | SQLite en `/tmp`. | Configurar PostgreSQL. |
| `409` al crear turno | Solape del doctor o duplicado exacto. | Elegir otro horario; cancelar el turno viejo libera el inicio. |
| `400` “paciente ya tiene turno” | Paciente citado con otro profesional en el mismo rango. | Cambiar horario o cancelar el turno existente. |
| `405` al editar/borrar evolución | Inmutabilidad clínica. | Crear una evolución nueva; no se edita la anterior. |
| Fechas corridas | Se envió una fecha con zona o se interpretó UTC como local. | Enviar `datetime` sin zona y tratar todo como UTC naive. |
| “No se pudo conectar” en el panel | Backend caído, URL incorrecta o CORS. | Verificar `/health`, consola y `CORS_ORIGINS`. |
| `401/403` en la URL de Vercel | Deployment Protection. | Autenticarse en Vercel o desactivar protección para el dominio. |
| La migración no agrega un índice | `create_all` no altera tablas existentes. | Crear el índice con un script. |

---

## 9. Riesgos, deuda técnica y roadmap

### 9.1. Matriz de riesgos

| Prioridad | Riesgo | Impacto | Mitigación recomendada |
|---|---|---|---|
| **Resuelto** | API y panel sin autenticación | Ya no: login JWT + `require_module(...)` por router y menú dinámico. | Mantener `SECRET_KEY` en el entorno y crear el primer superadmin con `scripts/crear_admin.py`. |
| **P0** | Webhook POST sin firma | Un tercero podría simular respuestas de pacientes. | Validar `X-Hub-Signature-256` con el App Secret de Meta. |
| **P1** | SQLite efímero en Vercel | Pérdida total de datos entre despliegues. | `DATABASE_URL` PostgreSQL y backups verificados. |
| **P1** | Migraciones sin versionado | Deriva de esquema, cambios no reproducibles, rollback difícil. | Adoptar Alembic; mantener scripts legacy sólo para datos. |
| **P1** | `Float` para dinero | Errores de centavos en sumas/reportes de facturación y caja (el Módulo 5 ya usa `Numeric(10,2)`). | Extender `Numeric(12,2)`/`Decimal` persistido a `movimientos_caja` y `detalles_movimiento_caja`; mantener `money.py`. |
| **P1** | Sin auditoría | No se puede saber quién cambió una historia o un cobro. | Tabla `auditoria` + usuario autenticado + triggers/servicio. |
| **P1** | PII en logs | Teléfonos y textos de pacientes en stdout. | Redacción, retención y acceso restringido a logs. |
| **P1** | Sin rate limiting | Abuso del webhook, anamnesis o fuerza bruta futura. | Límites por IP/teléfono y backoff. |
| **P1** | Token de anamnesis sin expiración | Enlace válido mientras exista el turno. | Expiración explícita o versión de token por turno. |
| **P1** | CORS abierto | Cualquier origen puede llamar a la API desde un navegador. | Restringir dominios; no usar `*` con credenciales. |
| **P2** | `app.js` monolítico | Regresiones y difícil mantenimiento. | Separar por vistas/módulos sin cambiar la API. |
| **P2** | Replicación por API parcial | `scripts/replicar_datos_api.py` copia coberturas, doctores, pacientes y turnos; las cuentas corrientes y los planes no viajan (se recrean a mano). | Extender la replicación a `/finanzas` o usar `scripts/migrar_sqlite_a_postgres`, que copia **todas** las tablas de la metadata. |
| **P2** | FK no aplicadas en SQLite | Huérfanos en desarrollo/pruebas. | `PRAGMA foreign_keys=ON` por conexión. |
| **P2** | Enums sin `CHECK` | Valores inválidos por SQL directo (salvo el Módulo 5, que ya los tiene). | `CHECK` o enums nativos; validar en escritura. |
| **P2** | Índices duplicados/ausentes | Consultas lentas a gran volumen. | Limpiar duplicados; índices compuestos/expresiones. |
| **P2** | Sin scheduler | Recordatorios dependen de un cron externo no incluido. | Vercel Cron o worker con idempotencia. |
| **P2** | Sin outbox de WhatsApp | Un fallo entre envío y commit deja estados inconsistentes. | Patrón outbox + reintentos. |
| **P2** | Archivos sólo URL | No hay control de subida, permisos ni malware. | Almacenamiento gestionado + URLs firmadas + antivirus. |
| **P2** | Sin observabilidad | Diagnóstico sólo por logs. | Métricas, trazas, alertas y correlation id. |
| **P2** | Sin pruebas de carga | Límites desconocidos en Vercel/PostgreSQL. | Pruebas de carga y presupuesto de latencia. |

### 9.2. Deuda técnica priorizada

**Fase 1 — antes de producción con datos reales:**

1. ~~autenticación y roles~~ (hecho: JWT + módulos) y endurecer el webhook;
2. firma del webhook;
3. PostgreSQL persistente + backups;
4. CORS restringido;
5. revisión de logs/PII.

**Fase 2 — estabilidad y mantenibilidad:**

1. Alembic;
2. `Numeric` para los importes del Módulo 3 (el Módulo 5 ya lo usa);
3. auditoría;
4. `PRAGMA foreign_keys=ON` en SQLite;
5. tests de migración en PostgreSQL real (no sólo SQLite).

**Fase 3 — escala y producto:**

1. dividir `app.js`;
2. outbox/scheduler de WhatsApp;
3. pestaña de cuenta corriente en el panel (hoy el Módulo 5 es sólo API);
4. índices de búsqueda;
5. almacenamiento de archivos;
6. métricas y trazas;
7. mejoras de accesibilidad y experiencia móvil.

### 9.3. Lo que **no** es deuda técnica

- La separación rutas/servicios/modelos es adecuada para el tamaño actual.
- La ausencia de microservicios no es un problema: el dominio es pequeño y la
  transacción entre agregados es valiosa.
- Los snapshots de facturación (`detalles_movimiento_caja`) son una decisión
  correcta de trazabilidad, no duplicación innecesaria.
- La inmutabilidad clínica está bien defendida en tres capas aplicativas.

---

## 10. Anexos

### 10.1. Glosario

| Término | Definición |
|---|---|
| **Turno** | Cita de un paciente con un profesional en un rango horario. |
| **Disponibilidad semanal** | Rangos de atención recurrentes por día de la semana. |
| **Excepción de agenda** | Tramo `HABILITADO`/`BLOQUEADO` para una fecha concreta. |
| **Paciente ubicuo** | Control que impide citar al mismo paciente en dos agendas a la vez. |
| **Historia clínica** | Ficha única y permanente de un paciente. |
| **Evolución médica** | Registro inmutable de una atención clínica. |
| **Anamnesis** | Ficha médica (Historia Clínica General) que completa el paciente y termina el profesional. |
| **Obra social** | Cobertura o prepaga que financia total o parcialmente una práctica. |
| **Prestación** | Práctica facturable (consulta, obturación, endodoncia, etc.). |
| **Arancel** | Acuerdo de cobertura y coseguro para una práctica y una obra social. |
| **Coseguro** | Parte del costo que paga el paciente en el mostrador. |
| **Convenio** | Grilla completa de aranceles de una cobertura. |
| **Presentación** | Documento/período que el consultorio envía a la obra social para cobrar. |
| **Débito** | Importe que la obra social rechaza o descuenta. |
| **Cuenta corriente** | Saldo deudor de un paciente con el consultorio; una por paciente. |
| **Libro mayor** | Lista *append-only* de movimientos (`DEBITO`/`CREDITO`) que explica el saldo. |
| **Entrega inicial** | Anticipo que el paciente paga al abrir un plan de cuotas (50 % por defecto). |
| **Plan de cuotas** | Tratamiento financiado: entrega inicial + cuotas mensuales sobre el saldo restante. |
| **Saldo a favor** | Excedente pagado por el paciente; el saldo de la cuenta queda negativo. |
| **RECOBRABLE** | Estado del plan derivado a cobranza, con deuda pendiente. |
| **Id de mensaje WAHA** | Identificador del mensaje de WhatsApp; queda para auditoría. La correlación usa `conversaciones_whatsapp`. |
| **UTC naive** | Fecha/hora en UTC sin `tzinfo`, convención de todo el backend. |
| **Baja lógica** | Marcar `activo/activa = false` sin borrar la fila. |
| **Snapshot** | Copia congelada de datos (código, descripción, importes) al facturar. |
| **DTO** | Objeto de transferencia usado para la respuesta de la API. |

### 10.2. Consultas de diagnóstico

**Conteo de filas por tabla (SQLite/PostgreSQL):**

```sql
SELECT 'doctores' AS tabla, COUNT(*) AS filas FROM doctores
UNION ALL SELECT 'pacientes', COUNT(*) FROM pacientes
UNION ALL SELECT 'turnos', COUNT(*) FROM turnos
UNION ALL SELECT 'historias_clinicas', COUNT(*) FROM historias_clinicas
UNION ALL SELECT 'evoluciones_medicas', COUNT(*) FROM evoluciones_medicas
UNION ALL SELECT 'movimientos_caja', COUNT(*) FROM movimientos_caja
UNION ALL SELECT 'detalles_movimiento_caja', COUNT(*) FROM detalles_movimiento_caja
UNION ALL SELECT 'cuentas_corrientes', COUNT(*) FROM cuentas_corrientes
UNION ALL SELECT 'transacciones_cc', COUNT(*) FROM transacciones_cc
UNION ALL SELECT 'planes_cuotas', COUNT(*) FROM planes_cuotas;
```

**Duplicados de DNI (no debería devolver filas):**

```sql
SELECT dni, COUNT(*) FROM pacientes
WHERE dni IS NOT NULL
GROUP BY dni HAVING COUNT(*) > 1;
```

**Turnos huérfanos (si SQLite no aplicó FKs):**

```sql
SELECT t.id
FROM turnos t
LEFT JOIN pacientes p ON p.id = t.paciente_id
LEFT JOIN doctores d ON d.id = t.doctor_id
WHERE p.id IS NULL OR d.id IS NULL;
```

**Movimientos pendientes de presentar:**

```sql
SELECT id, turno_id, fecha, monto_pendiente_os
FROM movimientos_caja
WHERE estado_pago = 'PENDIENTE'
ORDER BY fecha;
```

**Turnos de un día:**

```sql
SELECT id, paciente_id, doctor_id, fecha_hora_inicio, estado_turno
FROM turnos
WHERE fecha_hora_inicio >= '2026-10-19 00:00:00'
  AND fecha_hora_inicio <= '2026-10-19 23:59:59.999999'
ORDER BY fecha_hora_inicio;
```

**Saldos desincronizados con el libro mayor (no debería devolver filas):**

```sql
SELECT c.id, c.paciente_id, c.saldo_actual, l.saldo_libro
FROM cuentas_corrientes c
JOIN (
    SELECT cuenta_corriente_id,
           SUM(CASE WHEN tipo_movimiento = 'DEBITO'  THEN monto ELSE 0 END)
         - SUM(CASE WHEN tipo_movimiento = 'CREDITO' THEN monto ELSE 0 END) AS saldo_libro
    FROM transacciones_cc
    GROUP BY cuenta_corriente_id
) l ON l.cuenta_corriente_id = c.id
WHERE c.saldo_actual <> l.saldo_libro;
```

**Planes en cobranza (`RECOBRABLE`):**

```sql
SELECT p.id, c.paciente_id, p.monto_total_tratamiento, c.saldo_actual
FROM planes_cuotas p
JOIN cuentas_corrientes c ON c.id = p.cuenta_corriente_id
WHERE p.estado = 'RECOBRABLE'
ORDER BY c.saldo_actual DESC;
```

**Integridad SQLite:**

```sql
PRAGMA integrity_check;
PRAGMA foreign_key_check;
```

### 10.3. Mapa de propiedad de archivos

| Si vas a cambiar... | Mirá primero... |
|---|---|
| Reglas de turnos | `turno_service.py`, `turno.py`, `test_turnos*.py` |
| Agenda/disponibilidad | `disponibilidad_service.py`, `disponibilidad*.py` |
| Historia clínica | `historia_clinica_service.py`, `evolucion_medica.py` |
| Anamnesis / ficha médica | `anamnesis_service.py`, `anamnesis_token.py`, `antecedentes_salud.py`, `ficha_medica.js`, `ficha_pdf_service.py` |
| Ficha médica del paciente | `ficha_medica_service.py`, `models/ficha_medica.py`, `schemas/ficha_medica.py`, `endpoints/fichas_medicas.py`, `odontograma.js`, `test_ficha_medica.py` |
| Odontograma | `odontograma_service.py`, `models/odontograma.py`, `endpoints/odontogramas.py`, `odontograma.js`, `test_odontograma.py` |
| Facturación/caja | `facturacion_service.py`, `movimiento_caja.py` |
| Cuenta corriente/pagos | `finanzas_service.py`, `models/cuenta_corriente.py`, `schemas/finanzas.py`, `endpoints/finanzas.py`, `test_finanzas.py` |
| Proveedores/egresos | `egreso_service.py`, `models/egreso.py`, `schemas/egreso.py`, `endpoints/egresos.py`, `test_egresos.py` |
| Aranceles/convenios | `arancel_service.py`, `arancel_obra_social.py` |
| Liquidaciones/PDF | `liquidacion_service.py`, `reporte_pdf_service.py`, `pdf.py` |
| WhatsApp | `whatsapp_service.py`, `whatsapp_bot_service.py`, `whatsapp_menu_service.py` |
| Configuración | `config.py`, `.env.example` |
| Esquema/migraciones | `models/`, `db/migraciones.py`, `db/base.py` |
| Panel | `index.html`, `app.js`, `calendar.js`, `styles.css` |
| Vista móvil | `medico.html`, `medico.js`, `medico.css` |
| Ficha pública | `anamnesis.html`, `anamnesis.js`, `anamnesis.css` |
| Deploy | `scripts/publicar.py`, `vercel.json`, `.vercelignore` |

### 10.4. Mantenimiento de este documento

Actualizar `DOCUMENTACION.md` cuando:

- se agrega/elimina una tabla, columna, índice o constraint;
- se agrega/elimina un endpoint;
- cambia un estado o una regla de negocio;
- cambia una variable de entorno;
- cambia el flujo de despliegue;
- se resuelve una deuda técnica de la sección 9.

**Verificación usada para generar este documento:**

```powershell
python -m pytest --collect-only
python -m pytest
git ls-files
```

**Fecha de última verificación:** 18/12/2026.
**Versión de la app:** 1.0.0.
**Resultado de la suite:** 1098 tests (1097 aprobados y 1 omitido).

### 10.5. Conclusión

El proyecto **no es un monolito acoplado sin estructura**, pero tampoco es una
arquitectura modular por features ni microservicios. Es un **monolito modular
por capas**, adecuado para un consultorio y para el tamaño actual del dominio:

- la separación `endpoint → schema → service → model` es consistente;
- los cinco módulos funcionales están identificables;
- la base está normalizada y las relaciones críticas están protegidas;
- la facturación conserva trazabilidad mediante snapshots;
- la historia clínica tiene una política de inmutabilidad explícita;
- el frontend está desacoplado por HTTP, aunque el panel merece dividirse.

Los riesgos principales no son de “arquitectura de carpetas”, sino de
**operación y seguridad**: la autenticación y los permisos por módulo ya están
resueltos (JWT + bcrypt + `require_module`), pero el webhook no verifica firma,
las migraciones no están versionadas y SQLite en Vercel no persiste. Resolver esos
puntos es más urgente que partir el sistema en servicios.

La evolución recomendada es incremental: **mantener el monolito modular**,
endurecer el webhook, sumar 2FA y rate limiting distribuido, adoptar PostgreSQL y
Alembic, y separar `app.js` por vistas. Con esas mejoras, la estructura actual
puede sostener el crecimiento del consultorio sin una reescritura.

---

*Fin de la documentación técnica.*
