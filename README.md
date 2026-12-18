# Franciosi Odontología — Módulos 1 a 6

**Módulo 1: Gestión de Turnos y Automatización de WhatsApp** ·
**Módulo 2: Historias Clínicas y Evoluciones Médicas** ·
**Módulo 3: Obras Sociales, Liquidación de Médicos y Facturación Mixta** ·
**Módulo 4: Ficha médica (Historia Clínica General), odontograma y trabajo realizado** ·
**Módulo 5: Cuenta corriente, planes de cuotas y pagos** ·
**Módulo 6: Proveedores, egresos y cuentas por pagar** —
Backend en **FastAPI + SQLAlchemy 2.0**, con soporte dual **SQLite / PostgreSQL**.

El **Módulo 1** implementa:

1. **Modelo de datos** (`Doctor`, `Paciente`, `Turno` y `DisponibilidadDoctor`)
   con estados de turno y de notificación por WhatsApp, y restricciones de
   integridad para evitar solapamientos.
2. **Tarea programada** de recordatorios: detecta los turnos a *N* días (por
   defecto **3**), filtra los pendientes y dispara el envío de WhatsApp
   (simulado o real).
3. **Webhook de entrada de WhatsApp** (`POST /api/v1/whatsapp/webhook`) que
   procesa la respuesta de texto del paciente (`1`/`si` para confirmar,
   `2`/`no` para cancelar), localiza el turno por el estado persistido de la
   conversación y actualiza sus estados, y
   contesta los **mensajes de texto libre** con el *FAQ Bot* y el **menú
   configurable** en la vista *Bot WhatsApp* (texto libre, precio de la consulta,
   obras sociales, ubicación o derivar a una secretaria; lo que no es del menú
   se ignora en silencio, sin enviar nada).
4. **Recordatorios del panel con dos caminos y respuesta automática**
   (`GET /api/v1/whatsapp/recordatorios-pendientes`): la pestaña *Recordatorios
   Pendientes* lista los turnos próximos y permite mandar el aviso **por la API
   de WAHA** (`POST …/{turno_id}/enviar`, envío real sin abrir el celular) o por
   el enlace *Click-to-Chat* (`wa.me`) con el mensaje ya redactado. En los dos
   casos el turno queda `ENVIADO` y el teléfono espera la respuesta: si el
   paciente contesta **1 / SI** el turno pasa a `CONFIRMADO` y si contesta
   **2 / NO** queda `CANCELADO`, actualizado en la agenda del panel.
5. **Disponibilidad flexible por odontólogo** (`DisponibilidadDoctor`): rangos
   horarios por día de la semana —**varios por día**, p. ej. lunes 08:00-12:00 y
   16:00-20:00— que la secretaría administra en la pestaña *Disponibilidad*. El
   calendario ofrece **únicamente** los bloques (de 30 minutos por defecto, o de
   la duración que se elija) que caen dentro de esos rangos, descontando los
   turnos ya agendados.
6. **Estados con color** en la interfaz: los turnos `CONFIRMADO` se pintan en
   **verde** con prioridad, los `PENDIENTE` conservan el color del odontólogo y
   los `CANCELADO` quedan en gris atenuado.
7. **Vista semanal por odontólogo** en el calendario: el selector **Mes /
   Semana** permite ver de **lunes a viernes todos los turnos** del profesional
   elegido, con navegación entre semanas y las mismas acciones de editar,
   cancelar, confirmar o cobrar. La vista mensual se conserva para la agenda
   general del consultorio.
8. **Impresión de la agenda diaria**: el botón **Imprimir** del panel usa la
   fecha y el odontólogo elegidos, y cada columna de la vista semanal imprime su
   propio día. La hoja A4 incluye profesional, fecha, total de turnos, paciente,
   DNI, teléfono, cobertura y estado; los cancelados quedan atenuados para no
   perder el historial.

---

## 🩺 Módulo 2 · Historias Clínicas y Evoluciones Médicas

1. **Ficha clínica por paciente** (`HistoriaClinica`): se crea **sola** con la
   primera evolución (relación 1 a 1 con `Paciente`, defendida por el índice
   único `uq_historia_paciente`) y lleva el **número de ficha** visible
   (`HC-000123`, derivado del paciente e indexado como único en
   `uq_historia_numero_ficha`).
2. **Evoluciones médicas** (`EvolucionMedica`): **motivo de consulta**,
   **diagnóstico**, **tratamiento efectuado** y **observaciones**, con el
   **odontólogo que atendió** y la **fecha de atención** (`utcnow` por defecto,
   UTC naive como todo el proyecto).
3. **Radiografías y estudios** (`ArchivoAdjunto`): cada evolución puede llevar
   sus archivos (`url_archivo`, `tipo_archivo`, `fecha_subida`). Se guarda la
   **URL** del archivo, no el binario.
4. **Regla estricta de inmutabilidad** (normativa de salud): una evolución **no
   se puede editar ni borrar**. La API sólo expone **`POST`** (crear) y **`GET`**
   (leer) para el recurso: no hay `PUT`, `PATCH` ni `DELETE` y cualquier intento
   responde **405 Method Not Allowed**. La regla se defiende en **tres capas**:
   las rutas, el servicio (no tiene funciones de edición/baja) y los eventos del
   ORM —`before_update`/`before_delete` disparan `RegistroInmutableError`
   (**403**)—, de modo que ni un script ni una consola puedan alterar un registro.
5. **Búsqueda de pacientes** (`GET /pacientes?buscar=`): por **nombre** (sin
   distinguir mayúsculas ni acentos: `suarez` encuentra a *Suárez*) o por **DNI**
   parcial (se ignoran puntos y guiones: `30.123.456` encuentra a `30123456`).
6. **Celular del odontólogo** (`/medico`): el botón *Historia clínica* abre un
   **buscador por nombre o DNI**; al elegir al paciente se abre su ficha con la
   **línea de tiempo** de sus atenciones —de la más nueva a la más vieja, con el
   doctor que atendió en cada una— y un **formulario táctil** (motivo,
   diagnóstico, tratamiento, observaciones) para guardar la evolución del día.
7. **Panel Principal de la secretaría**: la misma consulta en **modo sólo
   lectura** (buscador + línea de tiempo, sin formulario de alta) y el botón
   *Historia* de cada fila de la tabla de pacientes, que abre la ficha en el
   panel.

---

## 💳 Módulo 3 · Obras Sociales, Liquidación de Médicos y Facturación Mixta

Facturación mixta: cada visita se cobra en parte **en el mostrador** (coseguro
del paciente) y en parte se **presenta a la obra social** para cobrarla por
período. El módulo cubre todo el circuito, desde el precio de cada práctica
hasta la liquidación mensual de los profesionales.

1. **Catálogo de prestaciones** (`Prestacion`): cada práctica facturable con su
   `codigo_nomenclador` (único: `uq_prestacion_codigo`), su descripción y su
   `valor_base` (el precio cuando el paciente no tiene cobertura). La baja es
   **lógica** (`activa = false`): sus aranceles y las facturas ya emitidas se
   conservan. El botón **Importar aranceles (PDF)** carga el listado oficial del
   Colegio: primero muestra una vista previa y, al confirmar, crea o actualiza las
   prácticas por código (`11.02` y `1102` se reconocen como la misma). Volver
   a importar el mismo PDF no duplica filas y las prácticas sin honorario
   conservan su valor.
2. **Aranceles por obra social** (`ArancelObraSocial`): para cada par
   (obra social, prestación) define **cuánto cubre la cobertura**
   (`monto_cubre_os`) y **cuánto queda de coseguro** para el paciente
   (`monto_coseguro_paciente`). Un par por vez: índice único
   `uq_arancel_os_prestacion` (`409` si se repite).
3. **Modalidad de pago del odontólogo**: `Doctor.tipo_pago`
   (`DUENO`, `COMISION`, `SUELDO`) y `Doctor.valor_pago` (porcentaje 0-100 o
   importe fijo mensual). La coherencia se valida en el alta y la edición
   (`422` si una comisión no trae porcentaje, o un sueldo no trae importe) y los
   doctores que ya existían quedan como `DUENO` (comportamiento histórico).
4. **Cierre de la visita (facturación mixta)**: al terminar la atención la
   secretaría elige qué prestaciones se hicieron y el sistema calcula, según la
   cobertura del paciente, **cuánto paga la OS** y **cuánto se cobra de
   coseguro en efectivo**; el resultado se guarda como **un movimiento de caja
   por turno** (`MovimientoCaja`, índice único `uq_movimiento_caja_turno`).
   - Paciente **sin cobertura** → se cobra el `valor_base` completo (particular)
     y el movimiento nace saldado (`COBRADO`).
   - Paciente **con cobertura pero sin arancel cargado** → la facturación se
     **rechaza** con `422` (no se inventan importes). Se puede forzar el cobro a
     valor de referencia con `permitir_particular: true`, que deja la
     advertencia registrada en el movimiento.
   - Un turno **cancelado** no se factura (`422`) y un turno **ya facturado**
     responde `409`. Al facturar, un turno `PENDIENTE` pasa a `CONFIRMADO`.
5. **Detalle congelado** (`DetalleMovimientoCaja`): cada práctica facturada
   guarda el código, la descripción y los importes **al momento del cierre**, de
   modo que editar el arancel mañana no cambia una factura ni una presentación ya
   emitida.
6. **Liquidación de obras sociales**: se agrupan los movimientos `PENDIENTE` de
   un mes por cobertura y se emite la **presentación del período**
   (`PRES-OS3-202611`), que los pasa a `EN_PROCESO_LIQUIDACION`. Cuando entra el
   depósito bancario, la secretaría marca cada orden como **cobrada**
   (`COBRADO`, con el importe realmente depositado si difiere) o **debitada**
   (`DEBITADO_OS`, con el motivo obligatorio). Se puede hacer de a una o sobre
   las órdenes tildadas, y el resumen del período se **exporta a CSV** (para
   Excel) o en **PDF** (para presentarlo ante la prepaga).
7. **Liquidación de profesionales**: a fin de mes, el reporte calcula la
   producción de cada odontólogo (coseguros cobrados + lo presentado a las obras
   sociales) y sus **honorarios** según su tipo de pago: dueño (100 % de su
   producción, o el porcentaje configurado), comisión (porcentaje) o sueldo fijo.
   La modalidad se configura en **Doctores → Editar** (*Tipo de pago*, con el
   porcentaje o el importe mensual que habilita cada opción) y el reporte se
   entrega en **CSV** o en un **PDF** con el detalle del cálculo.
8. **Panel "Facturación y Caja"**: nueva sección del menú con cinco pestañas —
   *Caja del día*, *Liquidación de obras sociales*, *Liquidación de médicos*,
   *Prestaciones y aranceles* y *Convenios*— más el **formulario de cobro** (que
   muestra el cartel **«Cobrar Coseguro en mostrador: $X.XXX»**, el arancel de
   cada práctica y lo que cubre la obra social) y el botón *Cobrar* de cada
   tarjeta de turno de la agenda.
9. **Convenios por obra social e importación de precios**: la pestaña *Convenios*
   muestra **todo el nomenclador base de Córdoba** para la cobertura elegida y,
   al lado del arancel de referencia de cada práctica, el campo **Monto que cubre
   la OS**; el **coseguro sugerido** (arancel base − lo que cubre la OS, nunca
   negativo) se calcula **en vivo** en el navegador y se guarda de verdad en
   `aranceles_obra_social` (los totales de la grilla —arancel base, cubre la OS y
   coseguro sugerido— se actualizan con cada tecla). La misma pantalla trae el
   **importador masivo**: *Descargar Plantilla Excel de Ejemplo* baja una planilla
   de **dos columnas** (`codigo` y `precio_cobertura`) en `.csv` (el que abre
   Excel es-AR) o `.xlsx`, se completa en Excel y se **arrastra** al recuadro; el
   sistema traduce cada código contra el nomenclador, muestra una **vista previa**
   (nuevas, actualizadas, sin cambios, sin precio y filas con error) y recién
   entonces confirma la importación.

---

## 🦷 Módulo 4 · Ficha médica (Historia Clínica General), odontograma y trabajo realizado

Antes de la consulta el paciente completa, desde el celular y **sin iniciar
sesión**, el cuestionario de salud del consultorio. El enlace viaja en el
recordatorio de WhatsApp y es la única credencial necesaria: un **token
HMAC-SHA256** firmado con `ANAMNESIS_TOKEN_SECRET` que identifica el turno y el
paciente.

1. **Modelo `AntecedentesSalud`**: una ficha por historia clínica (índice único
   `uq_antecedentes_historia_clinica`) que reproduce la **Historia Clínica
   General** de papel (`Historia-Clinica-GeneralNUEVA.pdf`). El encabezado
   **filiatorio** —fecha de nacimiento, estado civil, nacionalidad, domicilio,
   profesión, titular, lugar de trabajo y jerarquía— se sincroniza en el
   paciente (ver abajo) y el cuestionario clínico se agrupa en cinco bloques:
   **familiares** (padre, madre y hermanos), **personales** (enfermedades,
   medicación, alergias, diabetes, cardiopatía, Chagas, hepatitis, cirugías,
   hábitos…), **historia odontológica** (consulta previa, dolor, traumatismos y
   dificultades), **examen bucal** y **diagnóstico/plan**, estos dos últimos sólo
   desde el panel del profesional. Los textos son opcionales (se guardan limpios
   o en `NULL`) y los booleanos ausentes equivalen a «no». El paciente puede
   **corregir** su declaración reenviando el mismo enlace sin duplicar filas. El
   catálogo de preguntas vive en un único archivo (`ficha_medica.js`) que
   comparten la página pública, el panel y la vista móvil, así una pregunta nueva
   aparece en los tres lados y en el resumen.

   El **encabezado filiatorio** del PDF —fecha de nacimiento (con la edad
   calculada al lado), estado civil, nacionalidad, domicilio, profesión,
   titular de la obra social, lugar de trabajo y jerarquía— también forma parte
   de la ficha, pero el backend lo **sincroniza en el registro del paciente**:
   el dato es el mismo si se carga desde el enlace público, desde el modal de la
   secretaría o desde el formulario de *Pacientes*, y no hay que tipearlo dos
   veces. Un campo vacío **nunca borra** lo que ya estaba cargado (para limpiar
   un dato se usa `PATCH /api/v1/pacientes/{id}`). El formulario público se abre
   precargado con los filiatorios del paciente aunque la ficha siga pendiente.
2. **Página pública** `GET /anamnesis/{token}`: muestra el paciente, la fecha y
   el profesional del turno; el formulario o el resumen ya enviado. Se sirve sin
   caché (`Cache-Control: no-store`), sin `Referer` y con `noindex`.
3. **API pública** (`/api/v1/anamnesis/{token}`): `GET` devuelve el contexto y la
   declaración existente **sin crear la historia clínica**; `POST` guarda la
   ficha, crea la historia si es la primera vez y responde `400` para un token
   alterado o `404` si el turno ya no existe.
4. **Alerta médica para el odontólogo**: la ficha aparece en el Panel Principal y
   en `/medico`, con un **banner rojo flotante** y los motivos de riesgo
   (alergias, presión alta, problemas cardíacos, medicación, embarazo,
   anticoagulantes, diabetes, Chagas, epilepsia, hepatitis, cirugías, sangrado
   excesivo y el resto de los antecedentes del PDF; ver
   `calcular_motivos_alerta`). El detalle de la historia expone `alerta_medica` y
   `motivos_alerta` calculados, sin campos duplicados en la base.
5. **Recordatorio de WhatsApp**: mientras la ficha siga pendiente, el mensaje
   Click-to-Chat (y el mensaje de texto de WAHA) incluye el enlace
   público firmado. Una vez completada, el recordatorio vuelve a su texto normal.
6. **Panel interno «Fichas de salud»** (menú lateral del Panel Principal): lista
   los turnos de hoy y de los próximos `dias` con la ficha **pendiente** o
   **completada**, el teléfono del paciente, la fecha de carga y la **alerta
   médica** con sus motivos. Cada fila permite **cargar o editar la ficha desde
   el mostrador** (para el paciente que está presente o responde por teléfono),
   **abrir la ficha pública** o **enviarla al paciente** con el botón *Enviar
   ficha*. Los datos salen de `GET /api/v1/anamnesis/panel?dias=30&solo_pendientes=true`
   (el token se firma en el servidor, nunca en el navegador) y las pendientes
   alimentan el contador del menú. La carga asistida usa
   `PUT /api/v1/anamnesis/panel/{turno_id}`: reutiliza el mismo cuestionario y
   las mismas validaciones, crea la historia clínica si hace falta y recalcula
   la alerta médica.
7. **Envío manual de la ficha**: el botón *Enviar ficha* de cada fila **abre
   WhatsApp Web** en una pestaña nueva con el número del paciente y el mensaje ya
   escrito (paciente, fecha, profesional y enlace firmado), y la secretaría lo
   envía y lo confirma desde su propio WhatsApp: el sistema no manda nada solo por
   ese camino. Si el paciente no tiene un teléfono válido se abre el modal para
   copiar el texto y mandarlo por otro medio. *Más opciones* abre ese modal, con
   el **enlace firmado**, el **mensaje listo**, el enlace **Click-to-Chat** al
   teléfono del paciente o a un **destino alternativo** (por ejemplo el celular
   desde el que llamó) y dos salidas: *Copiar mensaje* para pegarlo en WhatsApp
   Web o *Enviar por API* para que salga por WAHA. El enlace y el texto
   los arma el servidor:
   `GET /api/v1/anamnesis/panel/{turno_id}/enlace?telefono=` los devuelve para
   cualquier turno no cancelado (aunque esté fuera de la ventana del panel) y
   `POST /api/v1/anamnesis/panel/{turno_id}/enviar` con `canal=manual` sólo
   prepara la copia, mientras que con `canal=api` manda el mensaje y avisa si el
   envío quedó **simulado** porque el servidor no tiene credenciales. Ningún
   canal completa la ficha ni marca el recordatorio del turno: la ficha se
   completa cuando el paciente envía el formulario. La misma operación está en la
   consola con `python -m scripts.enviar_ficha` (ver *Scripts de datos*).
   El texto cierra con el enlace **solo en su propia línea** (con una línea en
   blanco antes): WhatsApp únicamente lo muestra en azul y lo abre al tocarlo si
   la URL arranca una línea, no si va pegada a la frase. En el modal el enlace se
   muestra como link clickeable y, si la URL apunta a `localhost`/`127.0.0.1`, se
   avisa que WhatsApp no la reconoce y que el celular del paciente no puede
   alcanzar esa PC: hace falta `PUBLIC_BASE_URL` con el dominio público o un
   túnel.
8. **Ficha médica del paciente** (botón *Ficha médica* de la tarjeta, en el panel
   y en la vista móvil): abre la **hoja completa** de la Historia Clínica
   General. Arriba repite los **datos del paciente** (nombre, obra social,
   afiliado, nacimiento con la edad, domicilio, teléfono, titular, lugar de
   trabajo y jerarquía) y agrega los datos propios de la hoja: **grupo
   familiar**, **parentesco**, **antecedentes de enfermedad** y **Vto**. Debajo
   está el **odontograma** en notación FDI con las **dos denticiones** —la
   permanente 11-48 y la temporaria 51-85— y las referencias del papel:
   **rojo** = prestación existente, **azul** = prestación requerida y **X** =
   diente ausente o a extraer; *Borrar marca* limpia el diente seleccionado. Se
   guardan además prótesis fija y removible, coronas, cantidad de dientes
   existentes y observaciones (`GET/PUT /api/v1/pacientes/{id}/odontograma`, un
   odontograma por historia y los dientes se reemplazan en cada guardado).
   A la derecha del cuadro queda la leyenda con prótesis, coronas, cantidad de
   dientes y observaciones. Debajo se marca el **estado bucal general** —presencia
   de sarro SI/NO y enfermedad periodontal SI/NO— y se completa el libro
   **«Trabajo realizado»** con Fecha, Código (elegido del catálogo de
   prestaciones), Pieza dentaria, Trabajo realizado, Debe, Haber y **Saldo**
   acumulado (se calcula solo: Debe − Haber renglón por renglón). La cabecera y
   el libro viven en `fichas_medicas` /
   `ficha_medica_trabajos` y se leen o guardan con
   `GET/PUT /api/v1/pacientes/{id}/ficha-medica`: la lectura no crea la historia
   clínica y el `PUT` sí la crea si es la primera vez. Si el odontograma se
   guardó y la ficha falla, el modal avisa que los dientes ya quedaron
   registrados (las dos llamadas se informan por separado).
   La tabla de *Pacientes* tiene un botón **Ficha médica** en cada fila que abre
   esta hoja directamente para editarla. Dentro de la hoja, **Editar datos**
   cierra el modal y lleva al formulario de *Pacientes* con los filiatorios
   precargados (nombre, obra social, afiliado, nacimiento, domicilio, teléfono,
   trabajo, jerarquía y titular); en `/medico` el botón no se muestra porque esa
   vista no tiene el formulario de pacientes.
9. **Impresión de la Historia Clínica General** (botón *Imprimir* de la tarjeta
   de la ficha en el panel y en `/medico`, y del modal con el que la secretaría
   carga la ficha): `GET /api/v1/pacientes/{id}/historia-clinica/pdf` devuelve la
   ficha **en PDF sobre la misma plantilla de papel**
   (`app/resources/historia_clinica_general.pdf`). Las dos páginas oficiales
   quedan **iguales**: el sistema sólo escribe encima el paciente, sus
   filiatorios y las respuestas, y dibuja una **X** en la casilla SI/NO que
   corresponde (las reconocen por la fuente Wingdings 2 de la plantilla, no por
   coordenadas fijas). El odontograma, el detalle del examen bucal y los textos
   que no entran en las cuatro líneas del diagnóstico, del plan o de las
   observaciones van a una **página de anexo** (el formulario ya tiene el
   casillero «Continúa en Anexo Nº»). El PDF viaja con
   `Content-Disposition: inline` para que el navegador lo abra en el visor y se
   pueda imprimir o guardar; el profesional del encabezado se elige con
   `?doctor_id=` o, si se omite, se usa el del odontograma o el de la última
   evolución. Un paciente que todavía no tiene ficha imprime el formulario con
   sus datos filiatorios y el resto en blanco.

Variables específicas: `PUBLIC_BASE_URL` (dominio absoluto usado en el enlace;
en Vercel se deduce del despliegue) y `ANAMNESIS_TOKEN_SECRET` (secreto de firma;
si se omite se deriva una clave estable de la configuración del servidor).

---

## 💰 Módulo 5 · Cuenta corriente, planes de cuotas y pagos

Todo lo que el paciente debe —y todo lo que pagó— vive en un **libro mayor**
contable: la deuda son movimientos `DEBITO` y los pagos movimientos `CREDITO`.
El saldo **nunca se incrementa a mano**: `finanzas_service` lo recalcula sumando
el libro (`suma(DEBITO) - suma(CREDITO)`) dentro de la misma transacción, así una
carga manual o un reintento no descuadran la cuenta.

1. **Cuenta corriente por paciente** (`cuentas_corrientes`): una cuenta por
   paciente, defendida por el índice único `uq_cuenta_corriente_paciente`. Se
   abre con el primer movimiento (alta de plan o pago a cuenta); un `GET` **nunca
   escribe**. `GET /api/v1/finanzas/cuenta-corriente/paciente/{id}` devuelve el
   saldo (positivo = deuda, negativo = a favor), los totales de débitos y
   créditos, el historial de movimientos de lo más nuevo a lo más viejo y los
   planes del paciente. Un paciente sin movimientos responde `existe_cuenta:
   false` y no crea la fila; un paciente inexistente, `404`.
2. **Plan de cuotas** (`POST /api/v1/finanzas/plan-cuotas`): el total del
   tratamiento se registra como deuda (`DEBITO`) y el servicio calcula la
   **entrega inicial** (50 % por defecto, ajustable con
   `porcentaje_entrega_inicial`) y el valor de cada cuota sobre el saldo
   financiado. Con `pago_entrega_inicial: true` (el valor por defecto) la entrega
   se cobra en el acto (`CREDITO` en la misma transacción); con `false` queda
   como deuda a cobrar. `ajuste_ultima_cuota` muestra los centavos que absorbe la
   última cuota (por ejemplo `-0.01`) para que la suma cierre exacta. Una entrega
   que cubre el total responde **422**: no hay nada que financiar. El cobro de la
   entrega guarda su `medio_pago` (`EFECTIVO` por defecto o `TRANSFERENCIA`), que
   es lo que después permite cerrar la caja del día por medio.
3. **Pagos** (`POST /api/v1/finanzas/pagar`): cada cobro es un `CREDITO` nuevo,
   imputado a una cuota (`plan_cuotas_id`, validando que el plan sea de ese
   paciente → `422` si no) o a cuenta general. La respuesta trae el saldo
   resultante y `saldo_a_favor` si el paciente pagó de más; cuando el saldo llega
   a cero los planes pasan solos a `FINALIZADO`. Cada pago registra su
   `medio_pago` (`EFECTIVO` por defecto o `TRANSFERENCIA`); los débitos lo dejan
   en `NULL`, porque una deuda no es un cobro.
4. **Estados del plan** (`PATCH /api/v1/finanzas/plan-cuotas/{id}/estado`):
   `ACTIVO` ↔ `RECOBRABLE` (deuda derivada a cobranza). `FINALIZADO` lo pone sólo
   el sistema: pedirlo a mano responde **422**, y tocar un plan de una cuenta ya
   saldada responde **409**.
5. **Dinero sin centavos perdidos**: las tres tablas usan `NUMERIC(10, 2)` y
   `Decimal` de punta a punta (el resto de la facturación sigue en `Float`). El
   JSON publica números y el redondeo ocurre siempre en el servidor.
6. **Atomicidad**: cuenta, movimientos, plan, saldo y estados se escriben en una
   sola transacción; si algo falla (p. ej. un `paciente_id` que no corresponde al
   plan) el `rollback` no deja deuda, pago ni plan a medio registrar.
7. **Medio de pago en el mostrador** (`FacturarTurnoRequest.medio_pago`): el
   cierre de la visita guarda si el coseguro/particular se cobró en **efectivo** o
   por **transferencia** (`movimientos_caja.medio_pago`, `NOT NULL DEFAULT
   'EFECTIVO'`, para que los cierres históricos sigan valiendo). `GET
   /api/v1/movimientos-caja/resumen` devuelve `monto_efectivo`,
   `monto_transferencia` y `monto_cobrado_paciente` (la suma de los dos), además
   de lo pendiente/acreditado/debitado de la obra social.
8. **Borrado de movimientos** (módulo de depuración, `DELETE
   /api/v1/finanzas/cuenta-corriente/transacciones/{id}`): elimina un movimiento
   del libro mayor cargado por error, recalcula el saldo desde el libro en la
   misma transacción, re-sincroniza los planes y, si la cuenta queda sin
   movimientos ni planes, la elimina (`cuenta_eliminada: true`). El borrado de un
   **cierre de caja** es el equivalente del Módulo 3 (`DELETE
   /api/v1/movimientos-caja/{id}`).
9. **Cobros del día para la caja** (`GET
   /api/v1/finanzas/cobros-cuenta-corriente`): los `CREDITO` del rango
   —entrega inicial, cuotas y pagos a cuenta— con el paciente, el concepto y el
   medio de pago, más `total`, `total_efectivo` y `total_transferencia`. Es la
   segunda mitad de la *Caja del día* del Módulo 3: sin estos cobros el día
   quedaría subvaluado, porque un paciente que paga su cuota por transferencia no
   aparece en ningún cierre de visita. Los pagos cargados antes de existir
   `medio_pago` se informan como `EFECTIVO` (era el único medio que el sistema
   suponía), así el total histórico sigue cerrando; los débitos nunca aparecen
   (son deuda, no ingreso). El resumen de la caja suma las dos fuentes en
   `total_ingresos`.

> La pestaña **Cuenta corriente** del panel (grupo *Operación*) opera el módulo
> completo: se elige el paciente, se ve su saldo y su libro mayor, se abren
> planes de cuotas y se registran pagos. Los dos formularios dejan elegir el
> **medio de pago** (efectivo o transferencia) y el libro mayor muestra una
> columna **Medio** en cada cobro. El botón **Informe** del encabezado muestra el
> consolidado de todos los pacientes (plan, lo que pagó y lo que debe, con la
> deuda total al pie) y lo puede **imprimir** o guardar en PDF. Los mismos
> endpoints siguen disponibles por API (Swagger en `/docs` o `curl`) en la tabla
> de la sección **Endpoints**.
>
> La pestaña **Caja del día** (Módulo 3) también se cierra por medio de pago: el
> formulario de cobro tiene su selector *Medio de pago*, la tabla de cierres
> muestra la columna **Medio** y, debajo, la tabla de **cobros de cuentas
> corrientes** del día (entregas, cuotas y pagos a cuenta) lista cada uno con su
> medio y su total, de modo que los KPIs de efectivo, transferencia e **ingresos
> del día** incluyan lo cobrado fuera del mostrador.
>
> La pestaña **Borrar movimientos** (también en *Operación*) es la herramienta de
> depuración del circuito financiero: elimina cierres de caja y movimientos del
> libro mayor cargados por error, de a uno o en lote. Siempre pide confirmación
> con el detalle del movimiento y, en la cuenta corriente, muestra el **saldo
> recalculado** que deja el servidor (deuda, saldo a favor o cuenta saldada).

---

## 🧾 Módulo 6 · Proveedores, egresos y cuentas por pagar

La otra mitad de la contabilidad: lo que **sale** del consultorio. Es un contexto
delimitado que se apoya en `Paciente` (sólo para vincular la pieza de un mecánico
dental) y **no escribe nada** de la historia clínica ni de la caja de cobros.

1. **Proveedores** (`proveedores`): `id` **UUID**, `nombre`, `telefono_contacto`,
   `tipo_proveedor` (`MECANICO_DENTAL` / `INSUMOS` / `SERVICIOS_IMPUESTOS`) y
   `saldo_pendiente` (`Numeric(10, 2)`, lo que el consultorio le debe **hoy**).
   El saldo nace en `0.00` y **sólo** lo mueven las facturas y los pagos: el
   cliente no puede enviarlo.
2. **Facturas recibidas** (`gastos_facturas`): `proveedor_id` (`RESTRICT`),
   `paciente_id` **opcional** (`SET NULL`; sólo se admite si el proveedor es
   `MECANICO_DENTAL`), `concepto`, `monto_total`, `monto_pagado`, `fecha_emision`,
   `fecha_vencimiento` y `estado_pago` (`PENDIENTE` → `PARCIAL` → `PAGADO`). Al
   registrarla, el `saldo_pendiente` del proveedor **sube** por el total, en la
   misma transacción.
3. **Pagos de egresos** (`pagos_egresos`): cada pago con su `monto_pagado` y su
   `metodo_pago` (`EFECTIVO`, `TRANSFERENCIA` o `TARJETA`). Un pago **baja** el
   saldo de la factura y **resta** el mismo importe del saldo del proveedor, de
   forma atómica; si el pago supera el saldo pendiente se rechaza con `422` y no
   se escribe nada (con un proveedor no existe el «saldo a favor»).

Endpoints (`/api/v1/egresos`):

| Método | Ruta | Para qué |
| --- | --- | --- |
| `POST` | `/egresos/proveedores` | Alta del proveedor (saldo inicial `0.00`) |
| `GET` | `/egresos/proveedores` | Listado alfabético con saldo, deuda vencida y facturas abiertas; filtros `tipo_proveedor` y `solo_con_deuda` |
| `GET` | `/egresos/proveedores/{id}` | Detalle con todas sus facturas y sus pagos |
| `POST` | `/egresos/facturas` | Registra el gasto y **aumenta** el saldo del proveedor |
| `GET` | `/egresos/facturas` | Cartera por vencimiento; filtros `proveedor_id`, `estado_pago`, `paciente_id`, `solo_vencidas` |
| `POST` | `/egresos/pagar` | Aplica el pago y devuelve los dos saldos resultantes |
| `GET` | `/egresos/cuentas-por-pagar` | Tablero: deuda total, vencida y desglose por rubro |

> **Atomicidad.** Todas las escrituras pasan por `egreso_service.transaccion`
> (el mismo patrón del Módulo 5): `commit` único al salir bien y `rollback` total
> si algo falla, con la fila del proveedor bloqueada (`SELECT … FOR UPDATE` en
> PostgreSQL) para que dos altas o dos pagos simultáneos no pisen el saldo. El
> bloqueo se toma con `populate_existing`, así la resta parte del saldo
> confirmado y no de una copia vieja en memoria (*lost update*). Los importes se
> calculan **siempre** en `Decimal` sobre `Numeric(10, 2)`.
>
> **Vencimiento.** Si el payload no trae `fecha_vencimiento` se toman **30 días**
> desde la emisión; un vencimiento anterior a la emisión responde `422`.
>
> La pestaña **Proveedores y egresos** del panel (grupo *Operación*) opera el
> módulo completo: tablero de deuda total, vencida y por rubro, alta de
> proveedor, tabla de proveedores con su saldo y la cartera de facturas por
> vencimiento, con el **alta de factura** y el **pago** en dos modales (importe
> precargado con el saldo, medio de pago y fecha). Los endpoints siguen
> documentados en Swagger (`/docs`).

---

## 📲 Módulo 7 · Portal público de autogestión de turnos (`/reservar`)

La secretaría comparte un link (`https://<dominio>/reservar`) por WhatsApp o
Instagram y el paciente reserva **sin usuario ni contraseña**, desde el celular,
en cuatro pasos: profesional → día y horario → DNI y contacto → confirmación.
La página es propia (`reservar.html` + `reservar.css` + `reservar.js`), no muestra
el menú del ERP y consume únicamente los endpoints públicos
`/api/v1/portal-turnos`.

**Aislamiento y seguridad.**

- El router **no** usa `get_current_user` ni `require_module`: es público a
  propósito, igual que `/anamnesis/{token}` y el webhook de WAHA.
- **Rate limiting por IP** con ventana deslizante: `60` lecturas/minuto y `12`
  operaciones/minuto (configurables). Al superarlo responde `429` con
  `Retry-After`, el mismo contrato que el login.
- **Privacidad estricta:** la disponibilidad devuelve sólo horas
  (`["09:00", "09:30", …]`); la búsqueda por DNI devuelve únicamente el **nombre
  de pila**, la obra social y el teléfono enmascarado (`***4589`). Nunca salen
  apellidos, teléfonos completos, motivos ni datos de otros pacientes.
- **Reserva transaccional:** se bloquea la fila del odontólogo
  (`SELECT … FOR UPDATE` en PostgreSQL), se **recalculan los horarios** justo
  antes de guardar y el índice único parcial
  `uq_turno_doctor_fecha_inicio` es la última barrera contra dos reservas
  simultáneas. Si algo falla, `rollback` completo (no queda paciente sin turno).
- **Antiabuso:** un mismo DNI no puede tener más de **2 turnos futuros activos**
  (`PENDIENTE` o `CONFIRMADO`); el intento responde `409` con `limite_turnos`.
- **Cancelación autogestionada:** DNI + código corto HMAC (u número de turno),
  sólo hasta **12 horas antes**. El turno pasa a `CANCELADO` y su bloque vuelve a
  ofrecerse. Repetir la cancelación es idempotente.
- **WhatsApp:** si WAHA está configurado (`WAHA_URL` + `WAHA_API_KEY`), se envía
  la confirmación con fecha, hora, profesional, cobertura y código de
  cancelación. Un fallo de WhatsApp deja el turno en `FALLIDO` pero **no**
  revierte la reserva.

| Método | Ruta | Para qué |
| --- | --- | --- |
| `GET` | `/portal-turnos/inicial` | Odontólogos activos y obras sociales activas |
| `GET` | `/portal-turnos/disponibilidad?doctor_id=&fecha=` | Horas libres de ese día (bloquea fechas pasadas) |
| `GET` | `/portal-turnos/buscar-paciente?dni=` | `nuevo: true` o nombre de pila + cobertura + teléfono enmascarado |
| `POST` | `/portal-turnos/reservar` | Alta/actualización del paciente y del turno, con re-chequeo concurrente |
| `POST` | `/portal-turnos/cancelar` | DNI + código; libera el horario si faltan ≥ 12 h |

El motivo que escribe el paciente se guarda en `turnos.motivo_consulta` (columna
anulable, migración aditiva) y queda disponible en el turno para la agenda y la
API. En la pestaña **Agenda** del panel, el botón **«Link de turnos»** copia la
URL pública lista para pegar.

Variables específicas: `PORTAL_MAX_PETICIONES` (60), `PORTAL_MAX_OPERACIONES`
(12), `PORTAL_VENTANA_SEGUNDOS` (60), `PORTAL_MAX_TURNOS_ACTIVOS` (2),
`PORTAL_CANCELACION_HORAS` (12), `PORTAL_DURACION_TURNO_MIN` (30) y
`PORTAL_DESFASE_HORARIO_HORAS` (-3, hora de pared del consultorio).

---

## 📁 Estructura del proyecto

```
Odontologico/
├── app/
│   ├── main.py                     # Instancia FastAPI, lifespan, manejador de errores
│   ├── core/
│   │   ├── config.py               # Configuración (pydantic-settings / .env)
│   │   ├── rate_limit.py           # Rate limiting por IP del portal público (ventana deslizante)
│   │   ├── datetime_utils.py       # Utilidades de fecha/hora (UTC naive)
│   │   ├── exceptions.py           # Excepciones de dominio -> códigos HTTP
│   │   ├── money.py                # Redondeo y suma de importes (centavos)
│   │   ├── aranceles_pdf.py        # Módulo 3: lectura del PDF de aranceles del Colegio
│   │   ├── planilla_aranceles.py   # Módulo 3: planilla de precios (CSV/XLSX) del importador
│   │   ├── pdf.py                  # Generador de PDF sin dependencias (reportes)
│   │   └── logging_config.py       # Configuración de logging
│   ├── db/
│   │   ├── base_class.py           # DeclarativeBase (SQLAlchemy 2.0)
│   │   ├── base.py                 # Agregador de metadatos (importa modelos)
│   │   ├── session.py              # Engine, SessionLocal, dependencia get_db
│   │   ├── types.py                # UTCDateTime (UTC naive en PostgreSQL)
│   │   └── init_db.py              # create_all / drop_all
│   ├── models/
│   │   ├── enums.py                # EstadoTurno, EstadoWhatsApp
│   │   ├── doctor.py               # Modelo Doctor
│   │   ├── paciente.py             # Modelo Paciente (obra_social_id → catálogo)
│   │   ├── categoria_paciente.py   # Catálogo administrable de categorías del paciente
│   │   ├── obra_social.py          # Modelo ObraSocial (catálogo de coberturas)
│   │   ├── disponibilidad.py       # Modelo DisponibilidadDoctor (agenda semanal)
│   │   ├── turno.py                # Modelo Turno (+ constraints)
│   │   ├── historia_clinica.py     # Módulo 2: ficha clínica del paciente (1 a 1)
│   │   ├── evolucion_medica.py     # Módulo 2: atención inmutable (bloquea UPDATE/DELETE)
│   │   ├── archivo_adjunto.py      # Módulo 2: radiografías/estudios de la evolución
│   │   ├── antecedentes_salud.py   # Módulo 4: ficha médica (preguntas del PDF)
│   │   ├── ficha_medica.py        # Módulo 4: ficha del paciente + libro de trabajos
│   │   ├── odontograma.py          # Módulo 4: odontograma + estado de cada diente
│   │   ├── prestacion.py           # Módulo 3: catálogo de prácticas facturables
│   │   ├── arancel_obra_social.py  # Módulo 3: cobertura y coseguro por práctica
│   │   ├── movimiento_caja.py      # Módulo 3: cierre de la visita + detalle congelado
│   │   ├── cuenta_corriente.py     # Módulo 5: cuenta, libro mayor (transacciones_cc) y planes
│   │   ├── egreso.py               # Módulo 6: proveedores, gastos recibidos y pagos de egresos
│   │   └── opcion_menu_whatsapp.py # FAQ Bot: menú configurable desde el panel
│   ├── schemas/                    # Esquemas Pydantic v2 (I/O de la API)
│   │   ├── doctor.py, paciente.py, turno.py, whatsapp.py
│   │   ├── obra_social.py          # Catálogo de obras sociales
│   │   ├── disponibilidad.py       # Rangos semanales y bloques ofrecidos
│   │   ├── historia_clinica.py     # Módulo 2: alta de evolución y ficha (sólo lectura)
│   │   ├── antecedentes_salud.py   # Módulo 4: cuestionario, lectura y envío del enlace
│   │   ├── ficha_medica.py        # Módulo 4: cabecera, estado bucal y trabajos
│   │   ├── odontograma.py          # Módulo 4: dientes, estados y totales por color
│   │   ├── opcion_menu_whatsapp.py # FAQ Bot: alta/edición/baja y vista previa del menú
│   │   ├── finanzas.py             # Módulo 5: cuenta corriente, plan de cuotas y pagos
│   │   ├── egreso.py               # Módulo 6: proveedores, gastos y pagos de egresos
│   │   └── prestacion.py, arancel.py, facturacion.py # Módulo 3: precios, caja y liquidaciones
│   ├── services/                   # Lógica de negocio
│   │   ├── turno_service.py        # Alta/consulta, solapamientos y bloques libres
│   │   ├── portal_turnos_service.py # Módulo 7: portal público, reserva transaccional y cancelación
│   │   ├── doctor_service.py       # Alta, edición (PUT/PATCH), baja lógica y pago
│   │   ├── paciente_service.py     # Alta/edición, búsqueda y resolución de la cobertura
│   │   ├── categoria_paciente_service.py # Catálogo de categorías (CRUD y aviso previo)
│   │   ├── obra_social_service.py  # CRUD del catálogo (nombre único, baja lógica)
│   │   ├── disponibilidad_service.py # CRUD de la agenda semanal por odontólogo
│   │   ├── historia_clinica_service.py # Módulo 2: ficha + alta/consulta de evoluciones
│   │   ├── anamnesis_service.py    # Módulo 4: ficha pública, panel y envío del enlace
│   │   ├── ficha_pdf_service.py    # Módulo 4: Historia Clínica General en PDF (plantilla)
│   │   ├── ficha_medica_service.py # Módulo 4: cabecera, estado bucal y libro de trabajos
│   │   ├── odontograma_service.py  # Módulo 4: lectura y guardado del odontograma
│   │   ├── prestacion_service.py   # Módulo 3: catálogo de prácticas (código único)
│   │   ├── arancel_service.py      # Módulo 3: aranceles por cobertura (resolución)
│   │   ├── facturacion_service.py  # Módulo 3: cierre de visita, caja y liquidación OS
│   │   ├── liquidacion_service.py  # Módulo 3: producción y honorarios por profesional
│   │   ├── reporte_pdf_service.py  # Módulo 3: los dos cierres de mes en PDF
│   │   ├── finanzas_service.py     # Módulo 5: libro mayor, planes de cuotas y pagos
│   │   ├── egreso_service.py       # Módulo 6: facturas recibidas, pagos y cuentas por pagar
│   │   ├── whatsapp_service.py     # Recordatorios, webhook y enlaces wa.me
│   │   ├── whatsapp_menu_service.py # FAQ Bot: CRUD, defaults y restauración del menú
│   │   └── whatsapp_bot_service.py # FAQ Bot: árbol de decisión de las respuestas
│   └── api/v1/
│       ├── router.py               # Router agregador
│       └── endpoints/
│           ├── doctores.py         # Doctor: CRUD + baja lógica (DELETE)
│           ├── pacientes.py, turnos.py
│           ├── categorias_paciente.py # Catálogo de categorías: CRUD + baja lógica
│           ├── historias_clinicas.py # Módulo 2: historia clínica (sólo GET y POST)
│           ├── anamnesis.py        # Módulo 4: ficha pública y panel de salud
│           ├── odontogramas.py     # Módulo 4: GET/PUT del odontograma por paciente
│           ├── fichas_medicas.py   # Módulo 4: GET/PUT de la ficha médica del paciente
│           ├── obras_sociales.py   # Catálogo de obras sociales: CRUD + baja lógica
│           ├── prestaciones.py     # Módulo 3: CRUD del catálogo de prácticas
│           ├── aranceles.py        # Módulo 3: aranceles por cobertura + convenios e importador
│           ├── facturacion.py      # Módulo 3: facturar, caja y liquidaciones
│           ├── finanzas.py         # Módulo 5: cuenta corriente, planes de cuotas y pagos
│           ├── egresos.py          # Módulo 6: proveedores, gastos y cuentas por pagar
│           ├── disponibilidad.py   # Agenda semanal + horarios disponibles
│           ├── tareas.py           # Tarea programada de recordatorios
│           ├── whatsapp.py         # Webhook WAHA (bot + confirmaciones) + recordatorios
│           ├── whatsapp_menu.py    # FAQ Bot: CRUD del menú que ve el paciente
│           ├── portal_turnos.py    # Módulo 7: endpoints públicos sin sesión (rate limited)
│           ├── auth.py             # Login/logout, sesión (/auth/me), módulos y huella/Face ID
│           └── usuarios.py         # Usuarios y permisos (ADMIN_USUARIOS)
│   ├── web/
│   │   └── router.py               # Sirve el panel (/), la agenda móvil (/medico) y /reservar
│   ├── resources/
│   │   └── historia_clinica_general.pdf # Plantilla de papel de la Historia Clínica General
│   └── static/                     # Interfaz web (panel de la secretaría + móvil)
│       ├── index.html              # Estructura + Tailwind (CDN)
│       ├── styles.css              # Componentes, animaciones y línea de tiempo clínica
│       ├── app.js                  # Lógica: fetch contra /api/v1 (+ ficha en sólo lectura)
│       ├── usuarios.js             # Login, sesión, menú por permisos y vista de usuarios
│       ├── biometria.js            # Huella / Face ID (WebAuthn): login y registro del dispositivo
│       ├── medico.html             # Vista móvil del odontólogo (agenda + historia clínica)
│       ├── medico.css              # Ajustes mobile-first (táctil, hojas, timeline clínico)
│       ├── medico.js               # Profesional + agenda + acciones + nueva evolución
│       ├── ficha_medica.js         # Módulo 4: catálogo único de preguntas, filiatorios y resumen
│       ├── ficha_medica.css        # Estilos del cuestionario (público, panel y móvil)
│       ├── odontograma.js          # Módulo 4: modal de la ficha médica (datos + dientes + trabajos)
│       ├── odontograma.css         # Hoja del papel: arcadas, estado bucal y libro de trabajos
│       ├── anamnesis.html          # Ficha pública del paciente (Módulo 4)
│       ├── anamnesis.css           # Estilos de la página pública
│       ├── anamnesis.js            # Token del path, GET/POST y resumen
│       ├── reservar.html           # Módulo 7: portal público de turnos (4 pasos, mobile-first)
│       ├── reservar.css            # Estilos del portal (sin el menú del ERP)
│       └── reservar.js             # Flujo: catálogos, disponibilidad, DNI, reserva y cancelación
├── scripts/
│   ├── seed.py                          # Datos de ejemplo (odontólogas, pacientes y turnos)
│   ├── seed_nomenclador_cba.py          # Nomenclador Córdoba (prestaciones + valor base)
│   ├── importar_nomenclador_excel.py   # Nomenclador desde Excel → prestaciones (altas y precios)
│   ├── importar_pacientes_excel.py    # Pacientes del Access (Excel) → tabla de pacientes
│   ├── publicar.py                      # Publicar en un paso: pruebas + commit + push + deploy
│   ├── crear_admin.py                   # Primer superadmin + SECRET_KEY del archivo de entorno
│   ├── migrar_historias_clinicas.py      # Migración Módulo 2: ficha, evoluciones y adjuntos
│   ├── migrar_ficha_medica.py            # Migración Módulo 4: ficha médica y trabajos
│   ├── migrar_facturacion.py            # Migración Módulo 3: prácticas, aranceles, caja y pagos
│   ├── migrar_turnos_unique_parcial.py  # Migración al índice único parcial de turnos
│   ├── migrar_pacientes_datos.py        # Migración: DNI y cobertura del paciente
│   └── migrar_obra_social.py            # Migración: obra_social (texto) → catálogo
├── tests/
│   ├── conftest.py                 # Fixtures (SQLite en memoria + TestClient)
│   ├── test_contrato_http_turnos.py # Contrato HTTP: PATCH de turnos y CORS
│   ├── test_disponibilidad.py      # Agenda semanal y bloques ofrecidos
│   ├── test_portal_turnos.py       # Módulo 7: privacidad, reserva, tope, doble reserva y cancelación
│   ├── test_doctores.py            # Edición, baja lógica y reactivación del doctor
│   ├── test_historias_clinicas.py  # Módulo 2: alta, cronología e inmutabilidad
│   ├── test_menu_whatsapp.py       # FAQ Bot: CRUD del menú, vista previa y tipos de respuesta
│   ├── test_facturacion.py         # Módulo 3: precios, cierre de caja y liquidaciones
│   ├── test_convenios.py           # Módulo 3: convenios por obra social e importador de precios
│   ├── test_reportes_pdf.py        # Módulo 3: reportes en PDF (estructura y datos)
│   ├── test_obras_sociales.py      # Catálogo de coberturas y su vínculo con pacientes
│   ├── test_pacientes.py
│   ├── test_categorias_paciente.py
│   ├── test_recordatorios_click_to_chat.py # Enlaces wa.me y recordatorios pendientes
│   ├── test_recordatorios_automaticos.py # Envío por WAHA desde el panel y respuesta 1/2
│   ├── test_seed_nomenclador_cba.py # Seed del nomenclador de Córdoba (idempotente)
│   ├── test_importar_nomenclador_excel.py # Nomenclador desde Excel (lectura, altas y bajas)
│   ├── test_importar_pacientes_excel.py # Pacientes de Access (lectura, catálogos y carga)
│   ├── test_ficha_medica.py        # Módulo 4: cabecera, estado bucal y libro de trabajos
│   ├── test_turnos.py
│   ├── test_turnos_actualizacion.py # PATCH /turnos/{id} (reprogramar, cancelar…)
│   ├── test_turnos_sello.py        # GET /turnos/sello: cambios por WhatsApp sin F5
│   ├── test_turnos_paciente_ubicuo.py
│   ├── test_web.py                 # Panel Principal, estáticos y salud de la API
│   └── test_whatsapp_flow.py
├── requirements.txt
├── pytest.ini
├── ejecutar.bat                    # Doble clic: levanta la app (Uvicorn) y muestra las URLs
├── publicar.bat                    # Doble clic: actualiza el proyecto en Vercel (deploy + verificación)
├── limpiar_vercel.bat              # Doble clic: limpia las tablas de Vercel/Neon
├── .env.example
└── README.md
```

---

## 🚀 Puesta en marcha

```powershell
# 1) Crear y activar entorno virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # PowerShell
# .\.venv\Scripts\activate.bat      # CMD

# 2) Instalar dependencias
pip install -r requirements.txt

# 3) (Opcional) Configurar variables de entorno
Copy-Item .env.example .env

# 4) Cargar datos de ejemplo (crea odontologico.db)
python -m scripts.seed

# 4-bis) (Opcional) Precargar el nomenclador odontológico de Córdoba
python -m scripts.seed_nomenclador_cba

# 4-ter) (Opcional) Cargar la grilla completa del nomenclador desde Excel
#        (Capítulo, Código, Descripción y Arancel): crea las prácticas que
#        faltan y actualiza descripción y valor base de las que ya existen.
python -m scripts.importar_nomenclador_excel "C:\Users\Marcos\Downloads\nomenclador_odontologico.xlsx"

# 4-quater) (Opcional) Traer los pacientes del sistema anterior (Access)
#        (codigo, obra social, nombre, nro afiliado, plan obra social,
#        domicilio, Telefono y categoria): crea las obras sociales y las
#        categorías que falten y saltea los pacientes que ya existen.
python -m scripts.importar_pacientes_excel access/pacientes.xlsx --dry-run
python -m scripts.importar_pacientes_excel access/pacientes.xlsx

# 5) Crear el primer usuario del panel (superadmin). Pide la contraseña por
#    consola (mínimo 8: mayúscula, minúscula y número) y genera la SECRET_KEY
#    de las sesiones en el .env si todavía no existe.
python -m scripts.crear_admin --email admin@consultorio.com --nombre "Administrador"

# 6) Levantar el servidor
uvicorn app.main:app --reload
```

- **Panel Principal (interfaz de la secretaría):** <http://127.0.0.1:8000/>
  (pide login; usá el usuario creado en el paso 5)
- **Agenda móvil del odontólogo (celular):** <http://127.0.0.1:8000/medico>
  (comparte la sesión del panel; si se abre en otro celular, pide login)
- **Portal público de turnos:** <http://127.0.0.1:8000/reservar>
  (no pide login; es el link que se comparte con los pacientes)
- Documentación interactiva (OpenAPI/Swagger): <http://127.0.0.1:8000/docs>
- Health-check: <http://127.0.0.1:8000/health>

> **Atajo en Windows (`ejecutar.bat`).** Doble clic en `ejecutar.bat` (raíz del
> proyecto) levanta el servidor con el Python del `.venv`, escuchando en
> `0.0.0.0:8000` para poder entrar también desde el celular, y antes de arrancar
> comprueba el intérprete, las dependencias y que el puerto esté libre (avisa si
> el `.env` no define `DATABASE_URL`). Muestra las URLs, las IPs de esta PC en la
> red y el estado de la base (`Esquema verificado/creado`). Para detenerlo:
> `Ctrl+C` en esa ventana. Opciones: `ejecutar.bat 8080` (otro puerto, 1-65535;
> `08000` se lee como 8000), `--local` (sólo esta PC), `--reload` (recarga al
> guardar cambios), `--abrir` (abre el panel en el navegador) y `--help`. Si el
> puerto ya está tomado consulta `/health`: cuando responde esta app ofrece abrir
> el panel en lugar de arrancar un segundo servidor; si lo ocupa otro programa,
> lo avisa y sugiere otro puerto.

> **Siempre con `--reload` (o reiniciando el proceso).** Al editar o cancelar un
> turno la interfaz usa `PATCH /api/v1/turnos/{id}`. Si el servidor que responde
> es un proceso **viejo** (levantado antes del último cambio y sin `--reload`),
> seguirá atendiendo con el código anterior y el navegador mostrará
> **`405 Method Not Allowed`** aunque el endpoint ya exista en el repositorio:
> los cambios de Python recién se aplican al reiniciar el proceso. Para
> comprobarlo: `GET /openapi.json` debe listar `get` **y** `patch` en la ruta
> `/api/v1/turnos/{turno_id}`. En ese caso, detené el proceso (`Ctrl+C`) y
> volvé a levantar el servidor.
>
> **¿El panel aparece sin datos?** Revisá `DATABASE_URL`: si la sesión de
> PowerShell quedó con la variable apuntando a una base de prueba (por ejemplo
> `$env:DATABASE_URL = "sqlite:///./_e2e.db"`), el servidor arranca contra esa
> base vacía en lugar de `odontologico.db`. Se resuelve con
> `Remove-Item Env:DATABASE_URL` (o quitando la línea del `.env`) y reiniciando
> el servidor.

---

## ☁️ Despliegue en Vercel (opcional)

El repositorio está preparado para desplegarse en Vercel: `requirements.txt`
declara FastAPI y el proyecto define `app = FastAPI(...)` en `app/main.py`, que
es uno de los *entrypoints* que Vercel reconoce (`app.py`, `index.py`,
`server.py`, `main.py`, `wsgi.py`, `asgi.py` — y los mismos nombres dentro de
`app/` o `src/`). El `vercel.json` sólo declara el preset:

```json
{ "$schema": "https://openapi.vercel.sh/vercel.json", "framework": "fastapi" }
```

> ⚠️ **No usar `vercel.json` con `builds`/`routes`**: ese formato (API v2) está
> obsoleto y hace fallar el *build*. El contrato se verifica en
> `tests/test_deploy_vercel.py`.

### Publicar los cambios en un paso (`scripts/publicar.py`)

Subir una modificación son varios pasos que hay que repetir **en orden**:
probar, *commitear*, empujar a GitHub y desplegar en Vercel. El script los
encadena y corta al primer fallo (nunca se publica código sin probar ni quedan
*commits* locales sin subir):

```powershell
cd c:\Sistema\Odontologico
python -m scripts.publicar                        # pruebas + commit + push + deploy + verificación
python -m scripts.publicar -m "Arregla el panel"  # con mensaje de commit propio
python -m scripts.publicar --simulacro            # muestra qué haría, sin escribir nada
```

En Windows también está `publicar.bat` en la raíz (doble clic): **actualiza el
proyecto en Vercel** sin tocar Git. Usa el intérprete del `.venv`, corre las
pruebas, ejecuta el deploy (`--solo-deploy`), verifica la URL publicada y deja
la ventana abierta para leer el resultado. Acepta las mismas opciones
(`publicar.bat --sin-tests`, `publicar.bat --simulacro`, …). Para además
*commitear* y empujar a GitHub, usá `python -m scripts.publicar`.

| Opción | Para qué sirve |
|---|---|
| `-m, --mensaje "..."` | Mensaje del commit (si no se pasa, se arma uno con fecha y hora) |
| `--sin-tests` | No corre `pytest` antes de subir (no recomendado) |
| `--sin-deploy` | Sólo GitHub: *commitea* y empuja, sin desplegar |
| `--solo-deploy` | Sólo Vercel: despliega sin tocar git |
| `--forzar` | Despliega aunque no haya cambios nuevos |
| `--simulacro` | Informa qué haría y con qué archivos, sin ejecutar nada que escriba |
| `--sin-verificar` | No consulta la URL publicada al terminar |
| `--rama <nombre>` | Rama a empujar (por defecto, la que está activa) |
| `--url <base>` | Base de la app publicada que se verifica |

- Las pruebas corren con **el mismo intérprete** que ejecuta el script
  (`python -m pytest`); si alguna falla, no se sube nada.
- Si no hay cambios ni *commits* pendientes, no *commitea* ni despliega: lo
  informa y termina (es el caso de un doble clic de más).
- Al final consulta `/health`, el panel y `/medico` de la URL publicada. Un
  `401`/`403` se informa como **aviso**: es la *Deployment Protection* de Vercel,
  no un error de la aplicación.
- Controles: `tests/test_publicar.py` (con un ejecutor de comandos y un cliente
  HTTP falsos: no corren git, ni la CLI de Vercel, ni tocan la red).

### 0) Deploy por CLI (lo que se usó acá)

```powershell
npm install -g vercel     # una sola vez (requiere Node.js)
vercel login              # elegir "Continue with GitHub"
vercel --prod --yes       # desde c:\Sistema\Odontologico
```

La CLI respeta `.vercelignore` (no sube `.venv/`, la base `.db`, `tests/` ni
`scripts/`). Si el proyecto ya existía creado como *static*, borrar el
`vercel.json` viejo y redeployar es lo que fuerza el preset `fastapi`.

### Limpiar las tablas de producción

`limpiar_vercel.bat` (doble clic) vacía las tablas de la PostgreSQL de Neon que
usa Vercel, sin borrar el esquema. Ofrece dos modos:

- **Datos de trabajo:** pacientes, turnos, historias, evoluciones, anamnesis,
  adjuntos, caja, cuenta corriente (planes y movimientos) y disponibilidad
  específica. Conserva doctores, obras sociales, prestaciones, aranceles, agenda
  semanal y menú del bot.
- **Todas las tablas:** las 29 tablas de datos; conserva los usuarios del panel
  y sus credenciales biométricas (passkeys) y vuelve a sembrar el menú del FAQ
  Bot.

El CLI de Vercel no puede exportar `DATABASE_URL` porque está marcada como
`Secret` (`vercel env pull` la reemplaza por `[SENSITIVE]`). Por eso el `.bat`
pide la cadena de Neon una sola vez con entrada oculta y la guarda en
`.env.vercel.local`, que está ignorado por git. Primero muestra un simulacro con
los conteos y recién borra cuando se escribe `SI`.

```powershell
.\limpiar_vercel.bat --simulacro   # sólo conteos, no borra
.\limpiar_vercel.bat               # menú interactivo y confirmación
```

> Es una operación irreversible. Si esos datos importan, hacé un backup de Neon
> antes de ejecutarla.


### 1) Importar el proyecto

1. Entrar a <https://vercel.com/new> → **Import Git Repository** →
   `msappia-spec/odontologico` (rama `main`).
2. No hace falta tocar *Build Command*, *Output Directory* ni *Install Command*.
3. Definir las **Environment Variables** (Production y Preview):

   | Variable | Valor | ¿Obligatoria? |
   |---|---|---|
   | `DATABASE_URL` | `postgresql+psycopg://usuario:clave@host:5432/db` | Sí, para persistir datos |
   | `SECRET_KEY` | clave larga y aleatoria (la genera `crear_admin`) | Sí: firma las sesiones y los desafíos WebAuthn |
   | `RP_ID` | `TU-PROYECTO.vercel.app` (sin `https://` ni barra) | Recomendada: vincula las passkeys al dominio |
   | `RP_ORIGIN` | `https://TU-PROYECTO.vercel.app` | Recomendada: origen exacto que valida la huella/Face ID |
   | `DEBUG` | `false` | No |
   | `CORS_ORIGINS` | `["https://TU-PROYECTO.vercel.app"]` | No (por defecto `["*"]`) |
   | `RECORDATORIO_DIAS` | `3` | No |
   | `WHATSAPP_CODIGO_PAIS` | `549` | No |
   | `PUBLIC_BASE_URL` | `https://TU-PROYECTO.vercel.app` | No (se deduce en Vercel; sirve para enlaces de anamnesis) |
   | `ANAMNESIS_TOKEN_SECRET` | secreto largo y aleatorio | Recomendada (firma los enlaces de la ficha de salud) |
   | `WAHA_URL` / `WAHA_API_KEY` / `WAHA_SESSION` | URL de WAHA, API key y sesión (p. ej. `https://host.nip.io`, `turnos2026`, `default`) | Sólo para envíos reales |
   | Webhook de WAHA | `{PUBLIC_BASE_URL}/api/v1/whatsapp/webhook` | Sí, para recibir respuestas |
   | `WHATSAPP_CONSULTA_CODIGO` | `10100` | No (código del nomenclador de la consulta) |
   | `WHATSAPP_CONSULTORIO_DIRECCION` / `WHATSAPP_CONSULTORIO_HORARIOS` | texto | No (los publica el FAQ Bot con una opción de tipo `UBICACION`) |

4. **Deploy**.

### 2) URLs publicadas

- Panel Principal: `https://TU-PROYECTO.vercel.app/`
- Agenda móvil del odontólogo: `https://TU-PROYECTO.vercel.app/medico`
- Swagger: `/docs` · Health-check: `/health`

### 3) Particularidades del entorno *serverless*

- **Base de datos.** Vercel monta el código en un sistema de archivos de **sólo
  lectura**: el único directorio escribible es `/tmp`. Si no se define
  `DATABASE_URL` con PostgreSQL, la aplicación redirige el SQLite a
  `sqlite:////tmp/odontologico.db` (ver `app/core/config.py`): el panel y la
  vista móvil funcionan, pero **los datos se pierden** cuando Vercel recicla la
  instancia. El esquema lo crea el `lifespan` (`init_db()`); los datos de ejemplo
  se cargan una vez contra esa base con `python -m scripts.seed` y la base local
  se puede copiar entera con `python -m scripts.migrar_sqlite_a_postgres`
  (ver *Migrar los datos locales a la nube*).
- **Esquema desactualizado.** En cada arranque, `init_db()` ejecuta además
  `app/db/migraciones.py`, que agrega con `ALTER TABLE ... ADD COLUMN` las
  columnas incorporadas después de crear la base (por ejemplo
  `doctores.tipo_pago` y `doctores.valor_pago`). Es idempotente y sólo aditivo:
  no borra datos. Así un deploy sobre una PostgreSQL/Neon anterior no responde
  `500` por una columna faltante; los logs de Vercel muestran
  `Columna agregada en postgresql: doctores.tipo_pago` la primera vez.
- **Recordatorios.** Vercel Cron ejecuta diariamente
  `GET /api/v1/tareas/enviar-recordatorios` a las 12:00 UTC (09:00 Argentina).
  El endpoint exige `Authorization: Bearer <CRON_SECRET>`; Vercel lo agrega al
  definir `CRON_SECRET` en el proyecto. El disparo manual por `POST` exige la
  misma autorización.
- **Webhook de WhatsApp.** Configurar
  `https://TU-PROYECTO.vercel.app/api/v1/whatsapp/webhook` como webhook de WAHA
  para el evento `message`, y cargar `WAHA_URL`, `WAHA_API_KEY` y `WAHA_SESSION`
  en el proyecto.
- **Versión de Python.** Se fija con `.python-version` (3.14).
- **Frontend.** El panel y la vista móvil se sirven por el mismo dominio
  (`app.mount("/static", ...)` + rutas del `web_router`), por lo que no hay que
  cambiar nada respecto del uso local.

### 4) Migrar los datos locales a la nube

La base de desarrollo es `odontologico.db` (SQLite). Con `DATABASE_URL` ya
definida en Vercel, lo que tenés cargado localmente se copia con
`scripts/migrar_sqlite_a_postgres.py`:

```powershell
# Simulacro: informa qué copiaría y no escribe nada
python -m scripts.migrar_sqlite_a_postgres --destino "postgresql://usuario:clave@ep-xxx.sa-east-1.aws.neon.tech/neondb?sslmode=require"
# Copia real
python -m scripts.migrar_sqlite_a_postgres --destino "postgresql://..." --ejecutar
```

El script crea el esquema en el destino, copia las tablas en **orden de
dependencias** (obras sociales y doctores antes que pacientes y turnos) y conserva
los `id`, así que las claves foráneas siguen siendo válidas. Al terminar reajusta
las secuencias de PostgreSQL (`setval`) y compara los conteos: si algo no cuadra,
termina con error. `--modo agregar` inserta sólo las filas que falten, sin borrar
lo cargado desde la web. Controles en
`tests/test_migracion_sqlite_a_postgres.py`.

Existe además la vía **sin la cadena de PostgreSQL**: cuando la integración de Neon
la guarda como *sensitive* (`vercel env pull` devuelve `[SENSITIVE]`),
`python -m scripts.replicar_datos_api --ejecutar` copia los datos con la propia API
HTTP de la app desplegada, emparejando por nombre, documento/teléfono y
odontólogo + fecha del turno, sin tocar lo que ya existe. Controles en
`tests/test_replicar_datos_api.py`.

### 5) Mandar la ficha de salud sin abrir el panel (`scripts/enviar_ficha.py`)

El enlace de la ficha lo firma **el servidor** con `ANAMNESIS_TOKEN_SECRET`, así
que desde la consola no se puede armar: el script se lo pide a la app desplegada
(la misma que escribe en Neon) y no toca la base ni el secreto.

```powershell
python -m scripts.enviar_ficha --telefono "11 2233-4455"   # imprime enlace + mensaje
python -m scripts.enviar_ficha --dni 30111222 --api        # lo envía por WAHA
python -m scripts.enviar_ficha --nombre "Ana" --listar     # turnos del paciente, para elegir
python -m scripts.enviar_ficha --turno 42 --json           # respuesta cruda de la API
python -m scripts.enviar_ficha --dni 30111222 --destino 3515551234
```

Busca al paciente por teléfono (con o sin `+54`, espacios o guiones), DNI o
nombre; si hay varios, pide `--dni` y, si no hay turnos por delante, muestra los
últimos para elegir con `--turno`. Toma el **turno vigente más próximo** (los
cancelados quedan afuera) y llama a
`GET /api/v1/anamnesis/panel/{turno_id}/enlace`; con `--api` usa
`POST /api/v1/anamnesis/panel/{turno_id}/enviar` con `canal=api` y muestra el
identificador del mensaje (o el aviso de **envío simulado** si el servidor no tiene credenciales).
`--url` apunta a otra instancia (por defecto, producción). Código de salida `0`
si salió bien y `1` ante cualquier error explicado. La fecha y hora que imprime
son **las mismas que muestra el panel**: la agenda guarda la hora "de pared" del
consultorio (sin zona) y el mensaje que recibe el paciente usa ese mismo valor,
así que la consola no la convierte. Controles en `tests/test_enviar_ficha.py` con
un servidor HTTP falso, sin red.

---

## 🖥️ Interfaz web (Panel Principal de la secretaría)

Servida por la propia aplicación FastAPI, **sin pasos de build** ni dependencias
nuevas: HTML + Tailwind CSS (CDN) + JavaScript `fetch` contra la API.

- **URL:** <http://127.0.0.1:8000/> — la raíz sirve el panel principal.
- **Archivos:** `app/static/index.html`, `app/static/styles.css`,
  `app/static/app.js` (datos, formularios y toasts) y
  `app/static/calendar.js` (grilla mensual, filtro por odontólogo y panel del
  día). La pestaña **Presupuestos** vive en `app/static/presupuestos.js` con sus
  estilos en `app/static/presupuestos.css` (formulario, totales, listado, PDF y
  el modal de envío por WhatsApp). El router que sirve la página está en
  `app/web/router.py` y el montaje de `/static` en `app/main.py`.
- **Encabezado:** el `<h1>` (`text-3xl font-bold text-slate-800 tracking-tight`)
  abarca todo el ancho del área de contenido y va **arriba de todo**, por encima
  de la barra de acciones fija (*Recordatorios* / *Nuevo turno*) y del
  calendario. Muestra el **nombre de la operación elegida** en el menú lateral
  («Panel Principal», «Calendario», «Disponibilidad», «Doctores»…) y el subtítulo
  de abajo (`#page-subtitle`) explica para qué sirve; `app.js` los reescribe en
  cada cambio de pestaña. En el grupo *Operación* del menú, **Panel Principal va
  primero**.

### Secciones

| Sección | Función |
|---------|---------|
| **Panel Principal** | KPIs (turnos de hoy, confirmados, pendientes, cancelados), **agenda del día en una columna por odontólogo** (cada columna trae el avatar, la especialidad y el cupo de turnos del profesional, con las tarjetas compactas del día y sus acciones *Confirmar asistencia* / *Editar* / *Cancelar* / *Reactivar*), próximos turnos, envío de recordatorios y tarjeta *Recordatorios por WhatsApp* con el contador de pendientes (lleva a esa pestaña). |
| **Calendario** | Grilla mensual de turnos con **color por estado** (`CONFIRMADO` en verde, `PENDIENTE` con el color del odontólogo y `CANCELADO` en gris atenuado), *tooltip* con el detalle del turno, **filtro por odontólogo** (*Todos los odontólogos* + un botón por profesional), vista **semanal por odontólogo** y panel del día con turnos ocupados y horarios disponibles. Incluye **impresión A4 de la agenda diaria** desde el panel (fecha y profesional elegidos) y desde cada columna de la semana. Los horarios disponibles salen de la **agenda semanal configurada por profesional**, no de una lista fija. Al hacer clic en un **horario disponible con un odontólogo filtrado**, el modal se abre con ese profesional ya seleccionado y **bloqueado** (con un aviso en pantalla), para que el turno no se agende por error en otra agenda. |
| **Agenda** | Navegación por día (‹ / Hoy / › + selector de fecha), filtro por doctor y tarjetas de turno. |
| **Disponibilidad** | Editor de la **agenda semanal por odontólogo**: un panel por día (lunes a domingo) con sus rangos y un botón para eliminar cada uno. Cada día ofrece **dos tramos fijos de un clic**: **Mañana 08:00-13:00** y **Tarde 15:30-18:00** (se pueden tener los dos el mismo día) y el alta manual *desde / hasta* queda plegada en «Otro horario». Incluye **Restaurar plantilla sugerida** (lun-vie con los dos tramos y sábado por la mañana), **Vaciar la semana** y un probador que muestra los **bloques libres** que la API ofrece para la fecha y la duración elegidas. |
| **Doctores** | Formulario de alta estilizado + tabla con la **forma de pago** de cada profesional, la cantidad de turnos, el **estado** (activo / dado de baja) y las acciones *Editar* (modal con `PUT` que incluye el desplegable **Tipo de pago** —*Dueño*, *Comisión por porcentaje* o *Sueldo fijo*— y habilita el campo numérico del porcentaje o del sueldo mensual), *Dar de baja* (`DELETE` lógico) y *Reactivar* (`PATCH`). |
| **Pacientes** | Formulario de alta y **edición** (nombre, teléfono, email, DNI, obra social —**desplegable del catálogo**—, Nº de afiliado y **datos filiatorios**: fecha de nacimiento, estado civil, nacionalidad, domicilio, profesión, titular, lugar de trabajo y jerarquía) + tabla de pacientes con buscador propio (**nombre, DNI, teléfono, cobertura o categoría** —por código o por el nombre del catálogo—) y acción *Editar*, donde la fecha de nacimiento se muestra con la **edad calculada**. La tabla muestra hasta 200 coincidencias y avisa al pie cuántas quedaron afuera: con los ~10.000 pacientes del sistema anterior, pintarlas todas congelaba el navegador. Los filiatorios son los mismos que carga la ficha médica: al guardar la ficha, el panel refresca la tabla de pacientes para mostrar los datos recién sincronizados. Si el paciente tenía una cobertura ya dada de baja, el formulario reincorpora la opción con el rótulo *(dada de baja)* para no perderla al guardar otros cambios. La **categoría del paciente** sale de un catálogo administrable: debajo del campo hay un enlace **Agregar o editar categorías** que abre un modal para crear, renombrar, dar de baja o reactivar categorías. Las categorías marcadas con **Avisar antes de asignar un turno** piden observaciones y muestran la alerta antes de agendar (es el comportamiento histórico de *Malo*). |
| **Obras Sociales** | Catálogo de coberturas: nombre (único) y código interno opcional, con alta/edición en modal, baja lógica y reactivación, filtro **Mostrar las dadas de baja** y contador de activas en el menú. Sólo las activas alimentan el desplegable del formulario de pacientes. |
| **Recordatorios Pendientes** | Turnos de los próximos días que todavía no recibieron el aviso, con la vista previa del mensaje y **dos formas de enviarlo**: el botón **Enviar automático** (API de WAHA, sin abrir el celular) de cada fila o **Enviar todos** para la lista completa, y el botón verde **Enviar por WhatsApp** (enlace Click-to-Chat). El contador se ve en el menú y en la cabecera. Cuando el paciente responde **1 / SI** el turno queda confirmado y con **2 / NO** se cancela. |
| **Bot WhatsApp** | **Menú configurable del FAQ Bot**: tabla con tecla, título, tipo de respuesta, texto (o detalle de lo que arma el bot), orden y estado; alta/edición en modal, baja lógica, reactivación, filtro **Mostrar las dadas de baja**, **vista previa** del mensaje exacto que recibe el paciente y **restaurar menú histórico**. La tecla (`0`..`9`) es única. |
| **Facturación y Caja** | **Módulo 3.** Cinco pestañas: *Caja del día* (KPIs de efectivo, **transferencia**, **ingresos del día** y saldo de obras sociales + movimientos del día con acciones *Cobrar* / *Debitar* y columna **Medio**, más la tabla de **cobros de cuentas corrientes** del día con sus totales por medio), *Liquidación de obras sociales* (cobertura + mes, totales del período, botón **Generar presentación del período**, tildado de órdenes pagadas o debitadas, cierre en lote y **exportación a CSV** o **PDF para la cobertura**), *Liquidación de médicos* (elegís el profesional y el mes: **tabla de subtotales** con la producción, el efectivo, lo presentado a las obras sociales, los honorarios por profesional y los totales del consultorio al pie —según la forma de pago configurada en *Doctores*— más exportación a CSV o **PDF de la liquidación**, que respeta el profesional elegido), *Prestaciones y aranceles* (catálogo de prácticas y tabla de aranceles por cobertura) y *Convenios* (**todo el nomenclador de Córdoba** para la cobertura elegida, con el campo **Monto que cubre la OS**, el **coseguro sugerido** calculado en vivo, los totales de la grilla, guardado en lote y el **importador masivo**: *Descargar Plantilla Excel de Ejemplo* —dos columnas: `codigo` y `precio_cobertura`, en `.csv` o `.xlsx`— + recuadro de **arrastrar y soltar** con vista previa por fila y confirmación). El **formulario de cobro** —que se abre con el botón *Cobrar una visita* o desde la tarjeta de un turno— tiene un **buscador rápido** por código del nomenclador o nombre, muestra por cada práctica su **arancel**, lo que **cubre la obra social** y el **coseguro**, avisa que el saldo queda **PENDIENTE para la liquidación de la cobertura** y calcula el cartel **«Cobrar Coseguro en mostrador: $X.XXX»** con el total de las prácticas; se confirma con **Confirmar y cerrar atención**, que registra el movimiento de caja y finaliza el turno. |
| **Presupuestos** | Cotizaciones del consultorio: elegís el paciente, cargás los trabajos con el **buscador del nomenclador** (código y descripción se completan solos, con el precio editable) o a mano, y ves el **total, las entregas y el saldo** calculados en vivo. La lista muestra el paciente, la fecha, el total, las entregas y el saldo, con las acciones *Editar*, *Eliminar*, **PDF** (descarga el documento con el diseño del consultorio) y el botón verde de **WhatsApp**: abre un modal con el **número de la ficha ya cargado** para revisarlo, permitir corregirlo y, si el envío sale bien, dejar tildado **Guardar este número en la ficha del paciente**. El mensaje lleva el saludo, la fecha, el detalle de los trabajos, el total, las entregas, el saldo y la forma de pago, con el **PDF adjunto**. |

| **Cuenta corriente** | **Módulo 5.** Elegís el paciente y ves su **saldo deudor** (KPIs de saldo, total debitado, total cobrado y cantidad de planes) con una nota que lo explica en palabras —*el paciente debe*, *saldo a favor* o *cuenta saldada*—, la **tabla de planes de cuotas** (valor de cada cuota, total del tratamiento, entrega inicial y estado `ACTIVO` / `EN COBRANZA` / `FINALIZADO`, con las acciones *Registrar pago* —precarga el importe de una cuota en el formulario—, *A cobranza* y *Reactivar*) y el **libro mayor** con todos los débitos (deuda) y créditos (pagos) del paciente, del más nuevo al más viejo. Los dos formularios de la vista **abren un plan** (`POST /finanzas/plan-cuotas`: total, cuotas, entrega inicial del 50 % y la opción de cobrarla en el acto) y **registran un pago** (`POST /finanzas/pagar`, imputable a un plan o a cuenta general, con fecha y concepto). El saldo lo calcula siempre el servidor: la vista no lo edita y el plan se cierra solo cuando la cuenta queda saldada. **Al elegir un plan** en *Imputar al plan* el importe se completa con el **valor de la cuota** que informa el servidor (volver a *Saldo general* descarta esa precarga, nunca un importe escrito a mano) y, si el pago **supera la deuda**, el formulario lo avisa en vivo y **pregunta** si el excedente debe quedar como **saldo a favor** antes de registrar nada: aceptar lo imputa como crédito y muestra el `saldo_a_favor`, y cancelar devuelve el foco al importe para corregirlo. |
| **Proveedores y egresos** | **Módulo 6.** Lo que el consultorio **debe**: tablero con la deuda total, la vencida, las facturas abiertas y la cantidad de proveedores, el desglose **por rubro** (mecánico dental, insumos, servicios) y la insignia del menú con las facturas impagas. El **alta de proveedor** (nombre, rubro y teléfono) vive en la misma vista; la tabla muestra el saldo, lo vencido y las facturas abiertas de cada uno con las acciones *Facturar* (abre el modal con el proveedor ya elegido) y *Facturas* (filtra la cartera). La **cartera de facturas recibidas** va por vencimiento, con filtros de proveedor, estado y *Sólo vencidas*, y el botón *Pagar* abre el modal con el **saldo precargado**, el **medio de pago** (`EFECTIVO`, `TRANSFERENCIA`, `TARJETA`) y la fecha; el servidor descuenta la factura y el saldo del proveedor en la misma operación. El campo **Paciente** del modal sólo se habilita en un proveedor mecánico dental (en otro rubro la API responde `422`) y un pago mayor al saldo se avisa antes de enviarlo. |

### Colores por estado del turno

El estado clínico manda sobre el color del odontólogo, tanto en la grilla mensual
(`calendar.js`) como en las tarjetas de turno del día y del panel principal (`app.js`):

| `estado_turno` | Color del bloque | Detalle |
|----------------|------------------|---------|
| `CONFIRMADO` | **verde** (`bg-green-500 text-white`) | Tiene prioridad: se pinta en verde aunque el odontólogo tenga otro color asignado. |
| `PENDIENTE` | color del odontólogo | Se conserva la paleta de los avatares/leyenda (`.cal-evento` con el color del profesional). |
| `CANCELADO` | gris atenuado | Tarjeta y bloque en gris, con el nombre tachado; el turno deja de contar y **libera su horario** en *Horarios disponibles*. |

### Disponibilidad médica (agenda semanal)

- Cada odontólogo tiene sus **rangos de atención** en la tabla
  `disponibilidad_doctores`: `dia_semana` (**0 = domingo … 6 = sábado**, igual que
  `Date.getDay()` de JavaScript), `hora_inicio` y `hora_fin`. Al no haber unicidad
  por día, un profesional puede tener **varios rangos el mismo día**.
- El panel los administra en la pestaña **Disponibilidad**: agregar
  (`POST`), eliminar (`DELETE`) y reemplazar toda la semana (`PUT`).
- Los **bloques** que el calendario ofrece se calculan en el backend
  (`turno_service.horarios_disponibles`) partiendo cada rango en tramos de 30
  minutos (configurable) y descartando los que se cruzan con turnos vigentes. Un
  profesional **sin rangos ese día no ofrece ningún horario** y el hueco entre
  dos rangos (p. ej. 12:00-16:00) no se ofrece.
- El script de datos de ejemplo carga la plantilla (lunes a viernes 09:00-13:00 y
  15:00-19:00, sábado por la mañana) **sólo si el profesional todavía no tiene
  rangos**, así `python -m scripts.seed` nunca pisa una agenda editada desde el
  panel.

### Indicadores visuales de WhatsApp

| Situación | Indicador en pantalla |
|-----------|-----------------------|
| `PENDIENTE_ENVIO` | ⏳ *Sin enviar* (gris) |
| `ENVIADO` | 🕐 **reloj amarillo** — enviado, el paciente aún no respondió |
| `FALLIDO` | ⚠️ *Falló el envío* (rojo) |
| Respondió **Confirmar** | ✔️ **tilde verde** — *Confirmado* |
| Respondió **Cancelar** | ✖️ **cruz roja** — *Cancelado* |

### Recordatorios Pendientes (envío automático y *Click-to-Chat*)

La pestaña ofrece las dos formas de avisar al paciente, con el mismo mensaje y el
mismo seguimiento de la respuesta:

- **Envío automático por la API (WAHA).** El botón **Enviar automático** de cada
  fila llama a `POST /api/v1/whatsapp/recordatorios-pendientes/{turno_id}/enviar`
  y el servidor manda el mensaje con `POST {WAHA_URL}/api/sendText`, desde el
  WhatsApp del consultorio y sin abrir el celular. **Enviar todos** recorre la
  lista de a uno (WAHA recomienda espaciar los envíos) y cuenta enviados,
  fallidos y simulados. Si el servidor no tiene `WAHA_URL`/`WAHA_API_KEY` el
  envío se **simula** (`simulado: true`) y el panel avisa que el mensaje no salió.
- **Click-to-Chat (`wa.me`).** El botón verde abre
  `https://wa.me/<teléfono>?text=<mensaje>` con el texto **codificado (URL
  Encoding)** en una pestaña nueva; la secretaría revisa y envía desde el
  WhatsApp del consultorio. Al abrirlo, el panel llama a
  `POST /api/v1/whatsapp/recordatorios-pendientes/{turno_id}/enviado`, que marca
  el turno como `ENVIADO` **sin tocar el estado clínico**. Si el paciente no
  tiene teléfono, el botón queda deshabilitado y la API responde `422` al
  intentar el envío automático.
- **La respuesta del paciente actualiza el turno.** Los dos caminos dejan el
  teléfono en `CONFIRMACION_TURNO` (`conversaciones_whatsapp`). Cuando el
  paciente contesta **1 / SI**, el webhook deja el turno en `CONFIRMADO`; con
  **2 / NO** lo deja en `CANCELADO` y `estado_whatsapp` en `RESPONDIDO`. El
  panel se actualiza **solo, sin recargar la página (F5)**: mientras la pestaña
  está abierta consulta cada 10 segundos `GET /api/v1/turnos/sello` —una huella
  liviana del estado de todos los turnos— y, sólo si cambió, relee los turnos y
  redibuja la agenda; además revisa al volver a la pestaña o a la ventana. Así el
  estado nuevo aparece en segundos: verde si confirmó y gris si canceló. La
  respuesta también se anuncia con una **notificación en la esquina inferior
  derecha** que muestra el estado («El paciente confirmó el turno» / «El paciente
  canceló el turno»), el nombre del paciente, el horario y el profesional, y se
  retira sola a los **5 segundos** (no repite avisos de turnos que ya venían
  respondidos al abrir el panel). La vista móvil del odontólogo (`/medico`) hace
  lo mismo sobre su propia agenda.
- El mensaje no depende del idioma del sistema: la fecha se arma "en letras"
  (`viernes 16 de octubre de 2026 a las 10:00`) y el profesional se nombra con
  su artículo (`con la Dra. Gómez`, `con el Dr. House`). Los teléfonos se
  normalizan a formato internacional con el prefijo de móvil de
  `WHATSAPP_CODIGO_PAIS` (`549` para Argentina).

### Conexión real con la API

El panel principal consume los mismos endpoints del backend:

- `POST /api/v1/doctores` y `POST /api/v1/pacientes` → botones **Guardar** de los formularios.
- `GET /api/v1/categorias-paciente` → catálogo de categorías del formulario de pacientes
  (desplegable, insignias de la tabla y modal *Categorías de pacientes*).
- `POST`, `PATCH` y `DELETE` sobre `/api/v1/categorias-paciente…` → alta, edición,
  baja lógica y reactivación desde ese modal. Al cambiar el código, la API actualiza
  en bloque a los pacientes que tenían la categoría.
- `POST /api/v1/turnos` → modal *Nuevo turno* (doctor + paciente + fecha + hora + duración).
- `PATCH /api/v1/turnos/{id}` → acciones **Editar**, **Cancelar** y **Reactivar** de las tarjetas de turno (día y calendario).
- `GET /api/v1/doctores/{id}/disponibilidad` → pestaña **Disponibilidad** y grilla
  mensual: cada profesional lee su agenda semanal al cargar los datos del panel.
- `POST`, `PUT` y `DELETE` sobre `/api/v1/doctores/{id}/disponibilidad…` →
  agregar, reemplazar y eliminar los rangos semanales desde la pestaña
  **Disponibilidad**.
- `GET /api/v1/doctores/{id}/horarios-disponibles?fecha=&duracion_minutos=` →
  probador de *bloques libres* de la pestaña **Disponibilidad** (el mismo cálculo
  que alimenta el panel *Horarios disponibles* del calendario).
- `POST /api/v1/tareas/enviar-recordatorios` → botones de recordatorios del Panel Principal.
- `GET /api/v1/whatsapp/recordatorios-pendientes?dias=N` → pestaña **Recordatorios
  Pendientes** (lista, contador del menú y de la cabecera).
- `POST /api/v1/whatsapp/recordatorios-pendientes/{turno_id}/enviar` → botones
  **Enviar automático** / **Enviar todos** de *Recordatorios Pendientes* (envío
  real por WAHA, sin abrir el celular).
- `POST /api/v1/whatsapp/recordatorios-pendientes/{turno_id}/enviado` → se llama al
  abrir el enlace de WhatsApp de una fila de *Recordatorios Pendientes*; marca el
  turno como enviado y deja la respuesta del paciente esperando para confirmar o
  cancelar.
- `POST /api/v1/whatsapp/webhook` → botones **“Responder: Confirma / Cancela”**,
  que aparecen en el turno una vez enviado el recordatorio. Reproducen un evento
  de WAHA con el teléfono del paciente y el texto `1` o `2`, lo que permite ver
  el ciclo completo (enviado → respuesta → confirmado/cancelado) sin un teléfono
  real. Como la confirmación depende de `conversaciones_whatsapp`, la asistencia
  también se puede confirmar sin WhatsApp con el botón **Confirmar asistencia**
  de la tarjeta del turno
  (`PATCH` con `{"estado_turno":"CONFIRMADO"}`) y con el tilde verde de la agenda
  móvil: son acciones de un toque pensadas para el paciente que avisa por teléfono
  o llega al consultorio.
- `POST /api/v1/whatsapp/webhook` con un evento `message` de WAHA y un texto →
  el **FAQ Bot** contesta solo con el menú de opciones; probándolo desde Swagger
  se puede ver la respuesta (`opcion`, `respuesta`, `atencion_manual`) sin
  conectar un teléfono.

> **Método HTTP de la actualización de turnos.** *Editar* y *Cancelar* comparten
> el mismo endpoint: **`PATCH /api/v1/turnos/{id}`** (el `fetch` del panel
> envía `method: "PATCH"` con `Content-Type: application/json` y, al cancelar,
> el cuerpo `{"estado_turno":"CANCELADO"}`). La ruta **no** expone `PUT` ni
> `DELETE`: si se invocan, la API responde `405 Method Not Allowed`. Cancelar no
> borra el turno (queda el historial con estado `CANCELADO`) y libera el bloque
> en *Horarios disponibles* del calendario. Una suite de pruebas
> (`tests/test_contrato_http_turnos.py`) fija este contrato por los dos lados
> —API y JavaScript del panel principal— para que una desalineación falle en `pytest`
> y no en el navegador.

> **Errores visibles para la secretaría.** El rechazo por *solapamiento del
> odontólogo* (`409`) y el de *paciente ya agendado en otra agenda* (`400`) se
> muestran dentro del modal —título, motivo y el turno en conflicto— y además se
> avisan con un *toast*, de modo que ninguna solicitud falla en silencio.

> Todo lo que se guarda desde la interfaz va a la **misma base SQLite**
> (`odontologico.db`) que usa la API.


---

## 📱 Vista móvil del odontólogo (`/medico`)

Interfaz **exclusiva para celulares**, pensada para que cada profesional consulte
y opere su propia agenda del día sin pasar por la recepción. Es otra página de la
misma aplicación (`app/static/medico.html` + `medico.css` + `medico.js`), servida
por `app/web/router.py` en **`/medico`** y **sin pasos de build**: Tailwind por
CDN, HTML y `fetch` contra la misma API `v1`.

- **Meta viewport móvil:** `width=device-width, initial-scale=1.0,
  viewport-fit=cover` (más `theme-color` y `mobile-web-app-capable`), campos con
  `font-size: 16px` para que iOS no haga zoom al enfocar y objetivos táctiles de
  **44 px** como mínimo.
- **Selección del profesional:** pantalla limpia con una tarjeta por odontólogo
  activo (`GET /doctores?activos=true`), su especialidad y cuántos turnos tiene
  hoy. La elección se guarda en **`localStorage`** (clave
  `odonto.medico.doctorId`), así el celular entra directo a la agenda en la
  próxima visita; el botón del encabezado permite cambiar de profesional.
- **Agenda del día:** una **lista vertical cronológica** que intercala los turnos
  ocupados (`GET /turnos?doctor_id=…`) con los **horarios disponibles** que
  calcula el backend
  (`GET /doctores/{id}/horarios-disponibles?fecha=hoy&duracion_minutos=30`), es
  decir, la disponibilidad **regular y específica** de ese día. La cabecera
  aclara si el día se rige por la *Agenda habitual* (semanal) o por un *Día
  personalizado* (excepciones por fecha) y resume cuántos turnos y horarios
  libres hay.
- **Turnos ocupados:** nombre del paciente, teléfono, DNI, horario y estado. El
  `CONFIRMADO` se pinta con **fondo verde**, el `PENDIENTE` toma el color del
  odontólogo y los cancelados del día se listan aparte, en gris y tachados.
- **Confirmar la asistencia en un toque:** el botón de *tilde* de cada turno
  pendiente ejecuta `PATCH /api/v1/turnos/{id}` con `{"estado_turno": "CONFIRMADO"}`
  (el mismo que el botón *Confirmar asistencia* del panel) y el bloque pasa al
  verde sin esperar la respuesta del recordatorio de WhatsApp.
- **Cancelar en un toque:** el botón de *cesto* abre una hoja de confirmación que
  ejecuta `PATCH /api/v1/turnos/{id}` con `{"estado_turno": "CANCELADO"}` (el
  mismo endpoint que el botón *Cancelar* del panel); el horario vuelve a quedar
  libre.
- **Agendar en un toque:** cada bloque *Horario disponible* es cliqueable y abre
  un formulario móvil simplificado (**Nombre, Teléfono y DNI** opcional). Se crea
  el paciente con `POST /api/v1/pacientes` —reutilizando la ficha si el DNI ya
  existe— y el turno con `POST /api/v1/turnos` en el horario del bloque.
- **Siempre sincronizado:** al usar los mismos endpoints y la misma base SQLite,
  lo que se agenda o cancela desde el celular aparece al instante en el Panel
  Principal de la recepción (y a la inversa). Ambas pantallas consultan cada 10 s
  `GET /api/v1/turnos/sello` y releen los turnos sólo si cambió —también al volver
  a la app y con el botón *Actualizar*—, así la confirmación o cancelación que el
  paciente manda por WhatsApp se ve sin recargar la página y, en el panel, se
  anuncia con una notificación de 5 segundos abajo a la derecha con el nombre del
  paciente. Los rechazos del
  backend se explican en pantalla: `409` (el odontólogo ya tiene un turno en ese
  horario), `400` (el paciente está citado en otra agenda) y los errores de
  validación del alta.

---

## 🗃️ Modelo de datos

| Entidad      | Campos |
|--------------|--------|
| **Doctor**   | `id`, `nombre`, `especialidad`, `activo`, `tipo_pago`, `valor_pago` |
| **Paciente** | `id`, `nombre`, `telefono`, `email`, `dni`, `obra_social_id`, `numero_afiliado` |
| **ObraSocial** | `id`, `nombre`, `codigo`, `activa` |
| **Turno**    | `id`, `paciente_id`, `doctor_id`, `fecha_hora_inicio`, `fecha_hora_fin`, `estado_turno`, `estado_whatsapp`, `whatsapp_mensaje_id` |
| **DisponibilidadDoctor** | `id`, `doctor_id`, `dia_semana`, `hora_inicio`, `hora_fin` |
| **Prestacion** | `id`, `codigo_nomenclador`, `descripcion`, `valor_base`, `activa` |
| **ArancelObraSocial** | `id`, `obra_social_id`, `prestacion_id`, `monto_cubre_os`, `monto_coseguro_paciente` |
| **MovimientoCaja** | `id`, `turno_id`, `doctor_id`, `fecha`, `monto_efectivo`, `medio_pago`, `monto_pendiente_os`, `monto_cobrado_os`, `estado_pago`, `observaciones` |
| **DetalleMovimientoCaja** | `id`, `movimiento_caja_id`, `prestacion_id`, `codigo_nomenclador`, `descripcion`, `cantidad`, `monto_cubre_os`, `monto_coseguro_paciente` |
| **DisponibilidadEspecifica** | `id`, `doctor_id`, `fecha`, `hora_inicio`, `hora_fin`, `tipo` |
| **HistoriaClinica** | `id`, `paciente_id` (UQ), `numero_ficha` (UQ) |
| **EvolucionMedica** | `id`, `historia_clinica_id`, `doctor_id`, `fecha_atencion`, `motivo_consulta`, `diagnostico`, `tratamiento_efectuado`, `observaciones` (inmutable) |
| **ArchivoAdjunto** | `id`, `evolucion_id`, `url_archivo`, `tipo_archivo`, `fecha_subida` |
| **AntecedentesSalud** | `id`, `historia_clinica_id` (UQ) + cuestionario completo de la Historia Clínica General (familiares, personales, odontológicos, examen bucal y plan) |
| **Odontograma** | `id`, `historia_clinica_id` (UQ), `doctor_id`, `protesis_fija`, `protesis_removible`, `coronas`, `dientes_existentes`, `observaciones`, `actualizado_en` |
| **OdontogramaDiente** | `id`, `odontograma_id`, `diente` (UQ con el odontograma), `estado`, `notas` |
| **FichaMedica** | `id`, `historia_clinica_id` (UQ), `vencimiento`, `grupo_familiar`, `parentesco`, `antecedentes_enfermedad`, `presencia_sarro`, `enfermedad_periodontal`, `actualizado_en` |
| **FichaMedicaTrabajo** | `id`, `ficha_medica_id`, `orden`, `fecha`, `codigo`, `pieza`, `trabajo`, `debe`, `haber` (el saldo se calcula) |
| **OpcionMenuWhatsApp** | `id`, `numero`, `titulo`, `tipo`, `respuesta`, `activa`, `orden` |
| **CuentaCorriente** | `id` (UUID), `paciente_id`, `saldo_actual`, `ultima_actualizacion` |
| **TransaccionCC** | `id` (UUID), `cuenta_corriente_id`, `tipo_movimiento`, `monto`, `descripcion`, `fecha`, `medio_pago` |
| **PlanCuotas** | `id` (UUID), `cuenta_corriente_id`, `monto_total_tratamiento`, `monto_entrega_inicial`, `cantidad_cuotas`, `monto_por_cuota`, `estado` (+ `monto_financiado` y `ajuste_ultima_cuota`, propiedades calculadas) |
| **Proveedor** | `id` (UUID), `nombre`, `telefono_contacto`, `tipo_proveedor`, `saldo_pendiente` (`Numeric(10, 2)`) |
| **GastoFactura** | `id` (UUID), `proveedor_id`, `paciente_id` (opcional, sólo mecánico dental), `concepto`, `monto_total`, `monto_pagado`, `fecha_emision`, `fecha_vencimiento`, `estado_pago` (+ `saldo_pendiente` y `vencida`, propiedades calculadas) |
| **PagoEgreso** | `id` (UUID), `gasto_factura_id`, `monto_pagado`, `metodo_pago`, `fecha_pago` |

> La tabla resume los **25 modelos** (una clase ORM por tabla). El detalle campo
> por campo, con tipos, índices y constraints, está en **`DOCUMENTACION.md` §6.4**.

**Enumeraciones**

- `EstadoTurno`: `PENDIENTE`, `CONFIRMADO`, `CANCELADO`
- `EstadoWhatsApp`: `PENDIENTE_ENVIO`, `ENVIADO`, `FALLIDO`, `RESPONDIDO`
- `TipoPagoDoctor`: `DUENO`, `COMISION`, `SUELDO` (cómo se liquida la producción)
- `EstadoPagoMovimiento`: `PENDIENTE`, `EN_PROCESO_LIQUIDACION`, `COBRADO`, `DEBITADO_OS`
- `TipoOpcionMenu`: `TEXTO`, `PRECIO`, `OBRAS_SOCIALES`, `UBICACION`, `SECRETARIA` (FAQ Bot)
- `TipoDisponibilidadEspecifica`: `HABILITADO`, `BLOQUEADO` (excepciones de agenda)
- `TipoMovimientoCC` (**Módulo 5**): `DEBITO` (suma deuda), `CREDITO` (la reduce)
- `EstadoPlanCuotas` (**Módulo 5**): `ACTIVO`, `FINALIZADO`, `RECOBRABLE`
- `MedioPago` (**Módulos 3 y 5**): `EFECTIVO`, `TRANSFERENCIA` (cómo paga el paciente)
- `TipoProveedor` (**Módulo 6**): `MECANICO_DENTAL`, `INSUMOS`, `SERVICIOS_IMPUESTOS`
- `EstadoPagoFactura` (**Módulo 6**): `PENDIENTE`, `PARCIAL`, `PAGADO`
- `MetodoPagoEgreso` (**Módulo 6**): `EFECTIVO`, `TRANSFERENCIA`, `TARJETA` (cómo paga el consultorio)

**Restricciones de integridad del turno**

- `uq_turno_doctor_fecha_inicio` → **índice único parcial** sobre
  (`doctor_id`, `fecha_hora_inicio`, `WHERE estado_turno <> 'CANCELADO'`): impide
  que un mismo doctor tenga dos turnos **vigentes** con idéntica fecha/hora de
  inicio. Al excluir los `CANCELADO`, cancelar un turno libera su horario exacto.
- `ck_turno_fin_posterior_inicio` → `CheckConstraint(fecha_hora_fin > fecha_hora_inicio)`.

**Restricciones de integridad de la disponibilidad**

- `ck_disponibilidad_dia_semana_valido` →
  `CheckConstraint(dia_semana >= 0 AND dia_semana <= 6)` (0 = domingo … 6 = sábado).
- `ck_disponibilidad_fin_posterior_inicio` →
  `CheckConstraint(hora_fin > hora_inicio)`.
- `doctor_id` es `ForeignKey(..., ondelete="CASCADE")`: al borrar un profesional
  se eliminan sus rangos (el ORM también usa `delete-orphan`).
- `ix_disponibilidad_doctor_dia`: índice compuesto por (`doctor_id`, `dia_semana`).
- El solapamiento **entre rangos del mismo día** se valida en la capa de servicio
  (`disponibilidad_service.agregar_rango` → `409`; y el `PUT` de la semana entera
  lo valida el esquema `DisponibilidadReemplazo` → `422`). Los rangos
  **contiguos** (08:00-12:00 y 12:00-16:00) se aceptan siempre.

**Restricciones de integridad del paciente**

- `uq_paciente_dni` → **índice único** sobre `dni`: el documento es opcional,
  pero no se repite entre pacientes. Al tratarse de un índice único, admite
  tantos `NULL` como pacientes sin documento haya (ni SQLite ni PostgreSQL
  consideran duplicados dos `NULL`), mientras que un DNI informado —normalizado
  sin puntos ni guiones— sí es excluyente.
- `nombre` y `telefono` son obligatorios; `email`, `dni`, `obra_social_id` y
  `numero_afiliado` se guardan como `NULL` cuando llegan vacíos.
- `obra_social_id` es `ForeignKey(..., ondelete="SET NULL")` al catálogo
  `obras_sociales` (índice `ix_pacientes_obra_social_id`). La cobertura se expone
  también como nombre en la lectura (`obra_social`), resuelto desde la relación,
  para que el panel muestre la tabla sin hacer *joins* en el navegador.

**Restricciones de integridad del catálogo de obras sociales**

- `uq_obra_social_nombre` → **índice único** sobre `nombre`: el nombre de la
  cobertura no se repite (la verificación previa del servicio tampoco distingue
  mayúsculas → `409`, y el índice cubre la condición de carrera).
- `activa` implementa el **borrado lógico** del catálogo: `DELETE
  /api/v1/obras-sociales/{id}` marca `activa = false` y la cobertura deja de
  ofrecerse en el desplegable, pero la fila se conserva porque los pacientes que
  la tenían siguen apuntándole (su nombre se sigue viendo en la ficha).
- `codigo` es opcional (`VARCHAR(30)`) y sirve para identificar la cobertura ante
  el financiador; enviarlo vacío se guarda como `NULL`.

**Restricciones de integridad de la facturación (Módulo 3)**

- `uq_prestacion_codigo` → **índice único** sobre `codigo_nomenclador`: el código
  con el que la obra social reconoce la práctica no se repite (la verificación
  previa del servicio tampoco distingue mayúsculas → `409`). La baja de la
  práctica es **lógica** (`activa = false`).
- `uq_arancel_os_prestacion` → **índice único** sobre
  (`obra_social_id`, `prestacion_id`): una cobertura tiene **un** arancel por
  práctica (repetirlo responde `409`). El borrado del arancel es **físico**
  (`DELETE /aranceles/{id}`): es una tabla de precios, y las facturas ya emitidas
  conservan sus importes congelados en el detalle.
- `uq_movimiento_caja_turno` → **índice único** sobre `turno_id`: un turno se
  factura **una sola vez** (el cierre de caja es el comprobante de esa visita; la
  segunda facturación responde `409`).
- `ix_movimiento_caja_fecha` → índice por `fecha`: la caja diaria y las
  liquidaciones consultan por rango de fechas (mes calendario).
- `turno_id` y `doctor_id` son `ForeignKey(..., ondelete="RESTRICT")`: el
  movimiento es un registro contable y no se borra en cascada (mismo criterio que
  `EvolucionMedica.doctor_id`).
- `doctor_id` en `detalles_movimiento_caja` es `RESTRICT`, pero el detalle guarda
  su **propia copia** de la práctica (`codigo_nomenclador`, `descripcion` y los
  importes): la factura no cambia si luego se edita el catálogo.
- Los **importes** (`valor_base`, montos de arancel, `monto_efectivo`,
  `monto_pendiente_os`) son `Float` y se redondean a **dos decimales** con
  `app.core.money` (aritmética decimal, para que el total del mostrador coincida
  exactamente con el que calcula la obra social).

> **Sobre la baja de doctores.** `activo` en `Doctor` funciona igual que `activa`
> en el catálogo: `DELETE /api/v1/doctores/{id}` marca `activo = false`
> (`doctor_service.dar_de_baja`) sin borrar la fila, de modo que sus turnos y su
> historial se conservan, deja de ofrecerse en las agendas y desplegables y se
> reactiva con `PATCH {"activo": true}`. La regla se aplica en un solo lugar
> (`doctor_service.obtener_doctor(..., solo_activos=True)`), que usan el alta y la
> reprogramación de turnos: agendar con un profesional dado de baja responde
> `404` con el detalle de que está inactivo.

> **Sobre el solapamiento (nota de diseño).** Un índice único sólo puede
> bloquear duplicados **exactos**; los solapamientos *parciales* (p. ej.
> 09:00–09:30 vs. 09:15–09:45) se validan además en la capa de servicio
> `turno_service._validar_solapamiento` (condición `existente.inicio < nuevo.fin
> AND existente.fin > nuevo.inicio`), ignorando los turnos `CANCELADO`.
> Consecuencia: un turno cancelado **no** bloquea ni su inicio exacto ni los
> solapamientos parciales, por lo que el horario vuelve a estar disponible (es
> lo que ofrece el panel de *Horarios disponibles* del calendario).
>
> **Sobre el paciente ubicuo (nota de diseño).** Un paciente tampoco puede estar
> en dos agendas a la vez. Antes de crear o actualizar un turno, la capa de
> servicio ejecuta `turno_service._validar_paciente_ubicuo`, que busca otro turno
> **del mismo paciente** con otro odontólogo, en estado distinto de `CANCELADO` y
> con solapamiento parcial o exacto. Si existe, responde **HTTP 400** con
> `detail = "El paciente ya tiene un turno asignado con otro odontólogo en este
> horario"` y el detalle `turno_en_conflicto` (id, doctor_id y rango), que la
> interfaz usa para explicar dónde está el paciente. El caso del *mismo*
> odontólogo se excluye de esta validación porque ya lo cubre
> `_validar_solapamiento` con `409`. Un turno `CANCELADO` deja de bloquear: por
> eso, al reactivar un turno, el horario se revalida y puede rechazarse con `400`.
>
> **Migración de bases existentes.** Las bases creadas con la versión anterior
> conservan la `UniqueConstraint` global (un cancelado seguía bloqueando su
> inicio exacto). Para convertirlas al índice parcial, con la app detenida:
>
> ```bash
> python -m scripts.migrar_turnos_unique_parcial
> ```
>
> El script es idempotente (no hace nada si la restricción antigua ya no está) y
> guarda una copia de seguridad del archivo `.db` antes de reconstruir la tabla.
>
> **Migración de pacientes (DNI y cobertura).** Las bases creadas antes de
> incorporar `dni`, `obra_social` y `numero_afiliado` no reciben las columnas
> nuevas con `create_all`. Para agregarlas (operación no destructiva que conserva
> las filas existentes) y crear el índice único del DNI, con la app detenida:
>
> ```bash
> python -m scripts.migrar_pacientes_datos
> ```
>
> También es idempotente, guarda una copia de seguridad del `.db` y documenta el
> equivalente en PostgreSQL para quien cambie de motor.
>
> **Migración de la historia clínica (Módulo 2).** Las bases creadas antes de la
> historia clínica no reciben las tablas nuevas con `create_all` si la app no se
> reinicia; para crearlas **explícitamente** (operación puramente aditiva, no toca
> datos existentes), con la app detenida:
>
> ```bash
> python -m scripts.migrar_historias_clinicas
> ```
>
> Crea `historias_clinicas`, `evoluciones_medicas` y `archivos_adjuntos` con sus
> índices (``uq_historia_paciente``, ``uq_historia_numero_ficha``, el compuesto
> ``ix_evolucion_historia_fecha`` y ``ix_adjunto_evolucion``), completa los índices
> que falten si el archivo venía de una corrida interrumpida, guarda una copia del
> `.db` y verifica que `pacientes`, `doctores` y `turnos` conserven sus filas. Es
> idempotente: si ya está todo creado informa *"nada que migrar"*.
>
> En PostgreSQL, `Base.metadata.create_all` (que corre al arrancar la app) también
> crea las tres tablas; el encabezado del script incluye el DDL equivalente.
>
> **Migración de la ficha médica del paciente (Módulo 4).** Las tablas de la hoja
> de papel (`fichas_medicas` y `ficha_medica_trabajos`) también son **nuevas** y
> `create_all` las crea al arrancar. Para crearlas explícitamente, con la app
> detenida:
>
> ```bash
> python -m scripts.migrar_ficha_medica
> ```
>
> Es aditiva e idempotente: crea las dos tablas con sus índices
> (`uq_ficha_medica_historia` e `ix_ficha_trabajo_ficha`), completa los índices
> que falten, guarda una copia del `.db` y verifica que `pacientes` e
> `historias_clinicas` conserven sus filas. El encabezado incluye el DDL para
> PostgreSQL.
>
> **Migración de la facturación (Módulo 3).** El catálogo de prácticas, los
> aranceles y las tablas de caja son nuevas, y `doctores` suma las columnas
> `tipo_pago` y `valor_pago`. `create_all` crea las tablas nuevas pero **no**
> agrega columnas a una tabla existente, así que las bases con datos necesitan
> este paso (aditivo, no borra nada), con la app detenida:
>
> ```bash
> python -m scripts.migrar_facturacion
> ```
>
> Crea `prestaciones`, `aranceles_obra_social`, `movimientos_caja` y
> `detalles_movimiento_caja` con sus índices únicos (`uq_prestacion_codigo`,
> `uq_arancel_os_prestacion`, `uq_movimiento_caja_turno`), agrega
> `doctores.tipo_pago` (`VARCHAR(15) NOT NULL DEFAULT 'DUENO'`) y
> `doctores.valor_pago` (admite `NULL`), guarda una copia del `.db` y verifica que
> `pacientes`, `doctores`, `turnos` y `obras_sociales` conserven sus filas. Es
> idempotente y los doctores que ya existían quedan como **dueños** (se liquidan
> con el 100 % de su producción) hasta que se les configure otra modalidad.
> El encabezado del script incluye el `ALTER TABLE` y el DDL equivalente para
> PostgreSQL.
>
> **Cuenta corriente (Módulo 5).** Las tres tablas nuevas
> (`cuentas_corrientes`, `transacciones_cc` y `planes_cuotas`) son **puramente
> aditivas**: no agregan columnas a tablas existentes y no tienen script de
> migración propio. `Base.metadata.create_all`, que corre al arrancar la app, las
> crea en SQLite y en PostgreSQL; en una base ya poblada alcanza con reiniciar el
> proceso. Los dos enums del módulo se guardan como `VARCHAR` con su `CHECK`
> nombrado (`tipo_movimiento_cc`, `estado_plan_cuotas`) porque los modelos usan
> `native_enum=False` + `create_constraint=True`; en PostgreSQL **no** hace falta
> `CREATE TYPE` y tampoco hay tipos que limpiar si se reversa el cambio.
>
> **Medio de pago en la caja y en la cuenta corriente.** `movimientos_caja` y
> `transacciones_cc` recibieron la columna `medio_pago` (`EFECTIVO` /
> `TRANSFERENCIA`). En la caja es `NOT NULL DEFAULT 'EFECTIVO'` —los cierres
> históricos quedan en efectivo, que era el único medio que el sistema
> suponía— y en el libro mayor es **anulable**, porque un débito es deuda y no un
> cobro. `init_db` la agrega en cada arranque con `aplicar_columnas_faltantes`
> (idempotente, aditiva y sin perder filas); en SQLite alcanza con reiniciar la
> app y en PostgreSQL/Vercel el `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` corre
> solo. La caja del día cuenta los cobros con `medio_pago` nulo como efectivo,
> así el total histórico sigue cerrando.
>
> **Proveedores y cuentas por pagar (Módulo 6).** Las tres tablas nuevas
> (`proveedores`, `gastos_facturas` y `pagos_egresos`) son **puramente
> aditivas**: no agregan columnas a tablas existentes ni necesitan script de
> migración. `create_all` las crea en SQLite y en PostgreSQL al reiniciar el
> proceso; los tres enums (`tipo_proveedor`, `estado_pago_factura`,
> `metodo_pago_egreso`) viajan como `VARCHAR` con su `CHECK` nombrado
> (`native_enum=False` + `create_constraint=True`), así que en PostgreSQL **no**
> hace falta `CREATE TYPE`. Las claves foráneas son `RESTRICT` (factura →
> proveedor), `SET NULL` (factura → paciente) y `CASCADE` (pago → factura):
> borrar un paciente no borra la deuda con el laboratorio, pero los pagos
> acompañan a su factura. Los importes quedan en `NUMERIC(10, 2)` y la base
> rechaza por `CHECK` un `monto_pagado` mayor al `monto_total`, un
> `saldo_pendiente` negativo o un importe no positivo.
>
> **En PostgreSQL/Vercel este paso ya es automático:** `init_db()` llama a
> `aplicar_columnas_faltantes` (`app/db/migraciones.py`) en cada arranque y
> agrega esas columnas si faltan, sin borrar datos ni exigir acceso manual a la
> base. El script sigue siendo la vía explícita para SQLite y deja copia de
> seguridad.
>
> **Nomenclador odontológico de Córdoba (opcional, no es una migración).** La
> grilla referencial del Colegio Odontológico de la Provincia de Córdoba se
> precarga en la tabla `prestaciones` con `python -m scripts.seed_nomenclador_cba`:
> 9 códigos oficiales (`10100` consulta, `10400` urgencia, `20100`/`21600`
> obturaciones, `30100`/`30200` conductos, `50100` tartrectomía, `10010`/`10030`
> cirugía) con la descripción por capítulo y un **valor base orientativo**. Usa la
> misma `DATABASE_URL` que la aplicación (SQLite local o PostgreSQL en la nube) y
> **no duplica**: compara los códigos ya existentes sin distinguir mayúsculas ni
> espacios (idx. `uq_prestacion_codigo`) y los omite, así que se puede ejecutar
> todas las veces que haga falta. Acepta `--actualizar` (reescribe descripción y
> precio de los ya cargados, útil tras un aumento de la grilla), `--dry-run`
> (muestra sin escribir) y `--sin-detalle` (sólo el resumen). No toca pacientes,
> odontólogos ni turnos; los **aranceles por obra social** se cargan aparte, en
> *Facturación y Caja → Convenios* (la grilla completa del nomenclador, con la
> planilla de Excel para importarlos en lote) o de a uno en *Prestaciones y
> aranceles*, porque son el acuerdo con cada cobertura.
>
> **Actualización desde la planilla del nomenclador (Excel).** Cuando llega la
> grilla completa (*Capítulo*, *Código*, *Descripción* y *Arancel*) se carga con
> `python -m scripts.importar_nomenclador_excel "ruta\al\nomenclador.xlsx"`: las
> columnas se ubican por el **nombre** del encabezado (el orden no importa y las
> de más se ignoran), **crea** las prácticas que faltan y **actualiza**
> descripción y valor base de las que ya están, comparando por código sin
> distinguir mayúsculas, puntos ni espacios (`uq_prestacion_codigo`), así que
> correrla dos veces no duplica nada. Los aranceles publicados como «No
> publicado» o «A convenir» quedan en **$0** (el precio lo define la secretaría
> en el panel) y **no** pisan un precio ya cargado. Acepta `--dry-run` (muestra
> sin escribir), `--solo-nuevas` (no toca los precios ajustados a mano),
> `--desactivar-faltantes` (baja **lógica** de las que ya no figuran en la
> grilla) y `--sin-detalle`. Las prácticas que quedan así cargadas son las que
> después se cotizan por cobertura en *Facturación y Caja → Convenios*.
>
> **Pacientes del sistema anterior (Access).** La planilla `pacientes.xlsx` que
> exporta Access (`codigo`, `obra social`, `nombre`, `nro afiliado`, `plan obra
> social`, `domicilio`, `Telefono` y `categoria`) se carga con
> `python -m scripts.importar_pacientes_excel access/pacientes.xlsx`: las
> columnas se ubican por el **nombre** del encabezado, crea las **obras
> sociales** que falten con `mutuales.xlsx` (`codMutual` → `nomMutual`) y las
> **categorías** con `categorias.xlsx` (las que dicen «MALO» quedan con aviso
> previo al turno), busca esos dos catálogos junto a la planilla y es
> **idempotente** (saltea los pacientes cuyo nombre + teléfono ya existe o ya
> apareció en la misma planilla). El código `0`/`PARTICULAR` deja al paciente
> **sin obra social** y el `plan` se anexa al número de afiliado
> (`10-064083-11 (PLAN UNICO)`) porque el modelo no tiene un campo propio
> (`--sin-plan` lo desactiva). El teléfono se normaliza —de
> `+5493512169073LIDIA` queda el número— y, cuando la celda no trae ninguno
> (`0` o una anotación), el paciente **no se pierde**: se guarda con
> `--telefono-sin-dato` (por defecto `000000`) y el resumen informa cuántos
> quedaron así para completarlos desde el panel. Acepta `--dry-run` (muestra los
> totales sin escribir), `--limite N` (prueba con las primeras filas) y
> `--detalle`. El «codigo» del sistema anterior **no se importa**: no todos son
> documentos y usarlo como DNI sería incorrecto. Escribe donde apunte
> `DATABASE_URL`, así que la misma orden sirve para la base local y para Neon
> (con la cadena de producción en el entorno y `--dry-run` primero).
>
> **Qué cambia cuando la base tiene ~10.000 pacientes.** El panel pide el
> listado completo (`GET /api/v1/pacientes`) y filtra en el navegador. Con la
> base del Access esa respuesta pesa 4,3 MB: el JSON viaja **comprimido con
> gzip** (`GZipMiddleware`) y queda en ~250 KB. La tabla de pacientes trae su
> **buscador** —nombre, DNI, teléfono, cobertura o categoría, por código
> (`MALO`) o por el nombre del catálogo (*Malo*)— y pinta hasta 200 filas con
> un aviso al pie; la vista móvil del odontólogo busca por los mismos campos y
> lista hasta 60 fichas. El buscador arma un índice por paciente una sola vez
> (y lo rehace si cambia el catálogo de categorías), para que escribir no
> recorra los ~10.000 registros normalizando campos en cada tecla. Los listados
> de *turnos*, *presupuestos* y *cuenta corriente* no cambiaron.
>
> **Migración de la cobertura al catálogo.** Las bases creadas con el campo de
> texto `Paciente.obra_social` necesitan el paso a la clave foránea
> `obra_social_id` (tabla `obras_sociales`, nombre único sin distinguir
> mayúsculas). Con la app detenida:
>
> ```bash
> python -m scripts.migrar_obra_social
> ```
>
> Crea la tabla del catálogo y su índice único, agrega la columna
> `obra_social_id` (con su índice), **traslada** cada nombre distinto de texto al
> catálogo vinculando a sus pacientes (backfill, no destructivo) y elimina la
> columna heredada si el SQLite lo permite (3.35+). Verifica al final que la
> cantidad de pacientes no cambió, guarda una copia del `.db` y es idempotente.
> Si la base todavía no tenía ninguna de las dos columnas, el orden es primero
> `migrar_pacientes_datos` (agrega `obra_social` de texto + `dni`) y después
> `migrar_obra_social` (lo convierte en clave foránea).


---

## 🔌 Endpoints

Prefijo base de la API: `/api/v1` (las rutas de la interfaz web —`/`, `/docs`,
`/static/*`— no llevan prefijo).

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET`  | `/` | Sirve el **panel principal web** de la secretaría |
| `GET`  | `/reservar` | **Módulo 7:** portal público de turnos (mobile-first, sin sesión de empleado) |
| `GET`  | `/docs` | Documentación interactiva (Swagger UI) |
| `GET`  | `/health` | Chequeo de estado |
| `GET`  | `/static/*` | Recursos de la interfaz (CSS/JS) |
| `POST` | `/doctores` | Crear doctor |
| `GET`  | `/doctores` | Listar doctores (`?activos=true/false`; sin filtro devuelve también los dados de baja) |
| `GET`  | `/doctores/{id}` | Obtener doctor |
| `PUT`  | `/doctores/{id}` | Reemplazar doctor (payload completo: `nombre`, `especialidad`, `activo`) |
| `PATCH`| `/doctores/{id}` | Actualizar doctor (parcial; `{"activo": false}` da de baja y `{"activo": true}` reactiva) |
| `DELETE`| `/doctores/{id}` | **Baja lógica** del doctor (`activo = false`, conserva sus turnos) |
| `GET`  | `/doctores/{id}/disponibilidad` | Listar la **agenda semanal** del odontólogo (varios rangos por día) |
| `POST` | `/doctores/{id}/disponibilidad` | Agregar un rango horario (si se solapa con otro del mismo día → `409`) |
| `PUT`  | `/doctores/{id}/disponibilidad` | Reemplazar la semana completa (rangos invertidos o solapados en el payload → `422`) |
| `DELETE`| `/doctores/{id}/disponibilidad/{rango_id}` | Eliminar un rango (`404` si no existe o pertenece a otro odontólogo) |
| `GET`  | `/doctores/{id}/horarios-disponibles` | **Bloques libres** de una fecha según la agenda configurada (`?fecha=AAAA-MM-DD&duracion_minutos=5..240`, 30 por defecto) |
| `POST` | `/pacientes` | Crear paciente (DNI único → `409` si ya existe) |
| `GET`  | `/pacientes` | Listar pacientes (`?telefono=...&dni=...`, exactos, y **`?buscar=`** por nombre sin acentos o DNI con puntos) |
| `GET`  | `/pacientes/{id}` | Obtener paciente |
| `PATCH`| `/pacientes/{id}` | Actualizar paciente (parcial: sólo los campos enviados) |
| `POST` | `/pacientes/{id}/evoluciones` | **Módulo 2:** registrar una evolución médica (crea la ficha del paciente) |
| `GET`  | `/pacientes/{id}/evoluciones` | **Módulo 2:** línea de tiempo del paciente (de la más nueva a la más vieja) |
| `GET`  | `/pacientes/{id}/historia-clinica` | **Módulo 2:** ficha completa + línea de tiempo (sólo lectura) |
| `GET`  | `/evoluciones/{id}` | **Módulo 2:** detalle de una evolución médica |
| `GET`  | `/anamnesis/panel` | **Módulo 4:** fichas de los turnos próximos (`?dias=1..365&solo_pendientes=`) con estado, alerta y enlace firmado |
| `PUT`  | `/anamnesis/panel/{turno_id}` | **Módulo 4:** cargar o corregir la ficha completa desde el mostrador (sin token; incluye examen bucal y diagnóstico) |
| `GET`  | `/anamnesis/panel/{turno_id}/enlace` | **Módulo 4:** enlace firmado + mensaje + `wa.me` de un turno no cancelado (`?telefono=` para otro destino) |
| `POST` | `/anamnesis/panel/{turno_id}/enviar` | **Módulo 4:** `canal=manual` sólo prepara el mensaje; `canal=api` lo manda por WhatsApp (no marca el recordatorio) |
| `GET`  | `/pacientes/{id}/odontograma` | **Módulo 4:** odontograma del paciente (dientes pintados, prótesis y totales; `id` en `null` si todavía no se cargó) |
| `PUT`  | `/pacientes/{id}/odontograma` | **Módulo 4:** guardar el odontograma completo (rojo/azul/X en notación FDI permanente 11-48 y temporaria 51-85; `422` con estado inválido, diente repetido o fuera de rango) |
| `GET`  | `/pacientes/{id}/ficha-medica` | **Módulo 4:** hoja del paciente (datos filiatorios, vencimiento, grupo familiar, parentesco, antecedentes, sarro/periodontal y libro «Trabajo realizado» con saldo; `id` en `null` si no se cargó) |
| `PUT`  | `/pacientes/{id}/ficha-medica` | **Módulo 4:** guardar la ficha completa (crea la historia; reemplaza el libro, descarta renglones en blanco y recalcula el saldo; `422` con importes negativos o textos largos) |
| `POST` | `/presupuestos` | **Presupuestos:** crear una cotización con trabajos, precios y entregas opcionales. Cada trabajo acepta un `codigo` de prestación (opcional) y una descripción de hasta 1000 caracteres con saltos de línea (paciente inexistente → `404`; lista vacía, código/descripción demasiado largos o importes negativos → `422`) |
| `GET`  | `/presupuestos` | Listar presupuestos (`?paciente_id=` y `?buscar=` por paciente/DNI, forma de pago, **código o descripción de los trabajos**) |
| `GET`  | `/presupuestos/{id}` | Obtener el presupuesto con total, entregas y saldo calculados |
| `PUT`  | `/presupuestos/{id}` | Reemplazar cabecera y todos los trabajos del presupuesto (mismo payload que el `POST`) |
| `DELETE`| `/presupuestos/{id}` | Eliminar el presupuesto y sus renglones (`204`) |
| `GET`  | `/presupuestos/{id}/pdf` | **PDF del presupuesto** con el diseño del documento del consultorio (`application/pdf`, inline). Imprime `Cód. <código> - <descripción>` y respeta los saltos de línea de la descripción |
| `POST` | `/presupuestos/{id}/whatsapp` | **Enviar el presupuesto por WhatsApp**: genera el PDF y lo manda como adjunto con el resumen del presupuesto (`{WAHA_URL}/api/sendFile`, PDF en base64). El `telefono` del cuerpo es opcional: sin él usa el de la ficha. `actualizar_telefono=true` guarda el número corregido en el paciente **después** de un envío exitoso. Presupuesto inexistente → `404`; número inválido → `422`; fallo de WAHA → `502`. Sin credenciales responde `simulado: true` |
| `POST` | `/obras-sociales` | Crear obra social (nombre único → `409`) |
| `GET`  | `/obras-sociales` | Listar el catálogo (`?activas=true/false`, `?nombre=`) |
| `GET`  | `/obras-sociales/{id}` | Obtener obra social |
| `PUT`  | `/obras-sociales/{id}` | Reemplazar obra social (payload completo: `nombre`, `codigo`, `activa`) |
| `PATCH`| `/obras-sociales/{id}` | Actualizar obra social (parcial; `{"activa": true}` la reactiva) |
| `DELETE`| `/obras-sociales/{id}` | **Baja lógica** de la cobertura (`activa = false`, conserva a los pacientes) |
| `POST` | `/turnos` | Crear turno (valida `400` paciente ya agendado en otra agenda y `409` solapamiento del odontólogo) |
| `GET`  | `/turnos` | Listar turnos (`?doctor_id=&paciente_id=&skip=&limit=`) |
| `GET`  | `/turnos/sello` | **Sello de cambios** de la agenda (`sha1` + cantidad): el panel y la vista móvil lo consultan cada 10 s y releen los turnos sólo si cambió (respuesta del paciente por WhatsApp sin F5) |
| `GET`  | `/turnos/{id}` | Obtener turno |
| `PATCH`| `/turnos/{id}` | Actualizar turno (reprogramar, reasignar, cancelar o reactivar) con las mismas validaciones |
| `GET` / `POST` | `/tareas/enviar-recordatorios` | **Tarea programada** de recordatorios WhatsApp; requiere `Bearer CRON_SECRET` |
| `GET`  | `/whatsapp/recordatorios-pendientes` | **Recordatorios pendientes** con enlace Click-to-Chat (`?dias=1..30`, por defecto 3) |
| `POST` | `/whatsapp/recordatorios-pendientes/{turno_id}/enviar` | **Envío automático** del recordatorio por WAHA (`404`, `409` cancelado, `422` sin teléfono) |
| `POST` | `/whatsapp/recordatorios-pendientes/{turno_id}/enviado` | Marca `ENVIADO` el aviso mandado por Click-to-Chat y deja la confirmación pendiente |
| `POST` | `/whatsapp/webhook` | **Webhook de WAHA**: `1`/`si` o `2`/`no` confirman/cancelan; otro texto → FAQ Bot o menú |
| `GET`  | `/whatsapp/menu` | **Bot WhatsApp:** opciones del menú (`?activas=true/false`; sin filtro, todas) |
| `POST` | `/whatsapp/menu` | Crear opción del menú (tecla única → `409`; `TEXTO` sin `respuesta` → `422`) |
| `GET`  | `/whatsapp/menu/vista-previa` | Texto del menú activo (o aviso de menú vacío) al escribir «hola» |
| `POST` | `/whatsapp/menu/restaurar` | Restaurar las cuatro opciones históricas (borra la configuración actual) |
| `GET`  | `/whatsapp/menu/{id}` | Obtener una opción |
| `PUT`  | `/whatsapp/menu/{id}` | Reemplazar una opción (payload completo) |
| `PATCH`| `/whatsapp/menu/{id}` | Modificar una opción (parcial; `{"activa": true}` la reactiva) |
| `DELETE`| `/whatsapp/menu/{id}` | **Baja lógica** de la opción (`activa = false`) |
| `POST` | `/prestaciones` | **Módulo 3:** crear prestación (código de nomenclador único → `409`) |
| `GET`  | `/prestaciones` | Listar el catálogo de prácticas (`?activas=true/false`, `?buscar=`) |
| `GET`  | `/prestaciones/{id}` | Obtener prestación |
| `PUT`  | `/prestaciones/{id}` | Reemplazar prestación (payload completo) |
| `PATCH`| `/prestaciones/{id}` | Actualizar prestación (parcial; `{"activa": true}` la reactiva) |
| `DELETE`| `/prestaciones/{id}` | **Baja lógica** de la práctica (`activa = false`) |
| `GET`  | `/obras-sociales/{id}/aranceles` | **Módulo 3:** aranceles de la cobertura (`?prestacion_id=`) |
| `POST` | `/obras-sociales/{id}/aranceles` | Cargar el arancel de una práctica (par repetido → `409`) |
| `GET`  | `/aranceles/{id}` | Obtener arancel |
| `PUT`  | `/aranceles/{id}` | Reemplazar los montos (cambiar la práctica → `422`) |
| `PATCH`| `/aranceles/{id}` | Actualizar los montos (parcial) |
| `DELETE`| `/aranceles/{id}` | Eliminar el arancel (`204`) |
| `GET`  | `/obras-sociales/{id}/convenio` | **Módulo 3:** grilla completa del nomenclador con la cobertura, el coseguro guardado y el **coseguro sugerido** |
| `PUT`  | `/obras-sociales/{id}/convenio` | Guardar la grilla en lote (si no se manda el coseguro, se sugiere `arancel base − monto`) |
| `GET`  | `/obras-sociales/{id}/convenio/plantilla` | Descargar la **plantilla de ejemplo** (`?formato=csv` —default— o `xlsx`) |
| `POST` | `/obras-sociales/{id}/importar-aranceles` | **Importador masivo**: procesa la planilla (`contenido`/`contenido_base64`, `simular`) y devuelve el reporte por fila |
| `POST` | `/turnos/{id}/facturar` | **Cerrar la visita**: calcula coseguro + saldo OS y crea el movimiento de caja |
| `POST` | `/turnos/{id}/presupuesto` | Calcula el **cartel del mostrador** sin escribir nada |
| `GET`  | `/turnos/{id}/prestaciones-disponibles` | Prácticas con el arancel resuelto para el paciente del turno |
| `GET`  | `/turnos/{id}/facturacion` | Estado de facturación del turno (y su movimiento) |
| `GET`  | `/movimientos-caja` | Caja con filtros (`?desde=&hasta=&obra_social_id=&doctor_id=&estado_pago=&turno_id=`) |
| `GET`  | `/movimientos-caja/resumen` | Totales del día (`?desde=&hasta=`, por defecto hoy) |
| `GET`  | `/movimientos-caja/{id}` | Obtener el cierre de una visita |
| `POST` | `/movimientos-caja/{id}/cobrar` | Marcar el **cobro** de la OS (`monto_cobrado_os` opcional; idempotente) |
| `POST` | `/movimientos-caja/{id}/debitar` | Marcar el **débito** de la OS (motivo obligatorio) |
| `GET`  | `/liquidaciones/obras-sociales` | **Presentación del período** de una cobertura (`?obra_social_id=&anio=&mes=`) |
| `POST` | `/liquidaciones/obras-sociales` | **Generar la presentación**: `PENDIENTE` → `EN_PROCESO_LIQUIDACION` |
| `GET`  | `/liquidaciones/profesionales` | **Liquidación del mes** por odontólogo (`?anio=&mes=&doctor_id=`) |
| `GET`  | `/liquidaciones/obras-sociales/pdf` | La **presentación en PDF** para la cobertura (`application/pdf`, descarga) |
| `GET`  | `/liquidaciones/profesionales/pdf` | La **liquidación en PDF** para el profesional (`application/pdf`, descarga) |
| `GET`  | `/finanzas/cuenta-corriente/paciente/{id}` | **Módulo 5:** saldo, totales de débitos/créditos y libro mayor del paciente (`existe_cuenta: false` si no tuvo movimientos; `404` si el paciente no existe) |
| `POST` | `/finanzas/plan-cuotas` | **Módulo 5:** abrir un tratamiento financiado (total, entrega inicial del 50 % y cuotas; `422` si la entrega cubre el total) |
| `POST` | `/finanzas/pagar` | **Módulo 5:** registrar un pago (`CREDITO`), imputable a un plan; devuelve el saldo y el `saldo_a_favor` |
| `PATCH`| `/finanzas/plan-cuotas/{id}/estado` | **Módulo 5:** `ACTIVO` ↔ `RECOBRABLE` (cobranza); `FINALIZADO` a mano → `422`; cuenta saldada → `409` |
| `GET`  | `/portal-turnos/inicial` | **Módulo 7:** doctores activos y obras sociales activas (público, rate limited) |
| `GET`  | `/portal-turnos/disponibilidad` | **Módulo 7:** horas libres de `doctor_id` en `fecha`; fechas pasadas → `422` |
| `GET`  | `/portal-turnos/buscar-paciente` | **Módulo 7:** `nuevo` o nombre de pila + cobertura + teléfono enmascarado (`***4589`) |
| `POST` | `/portal-turnos/reservar` | **Módulo 7:** alta/actualización del paciente y turno; tope de 2 futuros, doble reserva → `409` |
| `POST` | `/portal-turnos/cancelar` | **Módulo 7:** DNI + código HMAC (o id); libera el horario si faltan ≥ 12 h |

> **Métodos soportados.** Cada ruta acepta únicamente los métodos de esta tabla;
> cualquier otro responde `405 Method Not Allowed` (p. ej. `PUT` o `DELETE` sobre
> `/turnos/{id}`, porque reprogramar, cancelar y reactivar se hacen con `PATCH`).
> En cambio, `/doctores/{id}` y `/obras-sociales/{id}` **sí** exponen `PUT`,
> `PATCH` y `DELETE` (este último como baja lógica), y la agenda del odontólogo
> (`/doctores/{id}/disponibilidad`) usa `PUT`/`DELETE` para sus rangos.
>
> **Inmutabilidad de la historia clínica (Módulo 2).** Las evoluciones médicas
> son registros con valor legal: **sólo** se exponen `POST` (alta) y `GET`
> (lectura). No hay `PUT`, `PATCH` ni `DELETE` para
> `/pacientes/{id}/evoluciones`, `/pacientes/{id}/historia-clinica` ni
> `/evoluciones/{id}`: cualquier intento responde **405**. La regla se controla en
> tres capas (rutas, servicio y eventos del ORM → `403`
> `RegistroInmutableError`) y
> `tests/test_historias_clinicas.py` la vigila en cada corrida de las pruebas.
>
> **Reglas del cierre de caja (Módulo 3).** Un turno se factura **una sola vez**
> (`POST /turnos/{id}/facturar`; el segundo intento responde **409** y la base lo
> garantiza con `uq_movimiento_caja_turno`) y un turno cancelado no se factura
> (**422**). Si el paciente tiene cobertura y falta el arancel de una práctica, la
> facturación se rechaza con **422** salvo `permitir_particular: true`. Los montos
> **no se editan**: se corrigen registrando el cobro o el débito con su
> observación (`/movimientos-caja/{id}/cobrar` y `/debitar`), de modo que el
> circuito del dinero quede trazado. `POST /liquidaciones/obras-sociales` sin
> movimientos `PENDIENTE` responde **422** (no se emite una presentación vacía).
>
> **Reportes en PDF (Módulo 3).** Los dos cierres de mes se bajan también como
> **PDF** (`/liquidaciones/obras-sociales/pdf` y
> `/liquidaciones/profesionales/pdf`), además del CSV que arma el panel: son los
> que se imprimen o se adjuntan. Se generan en el backend con `app/core/pdf.py`,
> un generador propio del formato PDF 1.4 (Helvetica con `WinAnsiEncoding`,
> tablas con encabezado repetido y pie «Página X de Y») que **no agrega
> dependencias** al despliegue, y se alimentan con los **mismos servicios** que
> la pantalla: los importes no se recalculan. El archivo se entrega como
> descarga (`Content-Disposition`); una cobertura inexistente responde **404**.
>
> **Reglas de la cuenta corriente (Módulo 5).** El saldo **no se edita**: se
> corrige con un movimiento nuevo (`DEBITO`/`CREDITO`) y `finanzas_service` lo
> recalcula desde el libro mayor en la misma transacción. Un `GET` de la cuenta
> nunca crea filas (`existe_cuenta: false`), la cuenta es **una por paciente**
> (`uq_cuenta_corriente_paciente`, el segundo alta simultánea responde `409`) y
> los importes viajan en `NUMERIC(10, 2)` / `Decimal` (el JSON los publica como
> número). `FINALIZADO` sólo lo pone el sistema al saldar la cuenta; la secretaría
> mueve el plan entre `ACTIVO` y `RECOBRABLE` (cobranza). Las escrituras son
> atómicas: si algo falla no queda deuda ni pago a medio registrar.
>
> **CORS.** `app/main.py` registra `CORSMiddleware` con
> `allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]` (la lista
> se declara explícitamente porque es lo que responde al *preflight* del
> navegador). Los orígenes se configuran con `CORS_ORIGINS` (`["*"]` por
> defecto) y el envío de credenciales con `CORS_ALLOW_CREDENTIALS` (`false`).
> El panel principal se sirve desde el mismo origen, así que no depende de CORS; queda
> habilitado para clientes externos (SPA, apps móviles, pruebas locales en otro
> puerto).

### Ejemplos con `curl`

```bash
API=http://127.0.0.1:8000/api/v1

# Doctor
curl -X POST $API/doctores -H "Content-Type: application/json" \
  -d '{"nombre":"Dra. Ana Gómez","especialidad":"Ortodoncia"}'

# Editar un doctor (PUT = reemplazo total; PATCH = sólo los campos enviados)
curl -X PUT $API/doctores/1 -H "Content-Type: application/json" \
  -d '{"nombre":"Dra. Ana Gómez","especialidad":"Endodoncia","activo":true}'

curl -X PATCH $API/doctores/1 -H "Content-Type: application/json" \
  -d '{"especialidad":"Ortodoncia"}'

# Dar de baja / reactivar al doctor (baja lógica: conserva sus turnos)
curl -X DELETE $API/doctores/1
curl -X PATCH $API/doctores/1 -H "Content-Type: application/json" -d '{"activo":true}'

# Catálogo de obras sociales (alimenta el desplegable del formulario de pacientes)
curl -X POST $API/obras-sociales -H "Content-Type: application/json" \
  -d '{"nombre":"OSDE","codigo":"OSDE-01"}'

curl "$API/obras-sociales?activas=true"          # sólo las que se ofrecen
curl -X PATCH $API/obras-sociales/1 -H "Content-Type: application/json" \
  -d '{"nombre":"OSDE Binario"}'

# Paciente (nombre y teléfono son obligatorios; el resto es opcional)
# Los filiatorios son los de la Historia Clínica General; la edad se calcula
# (no se envía) y la ficha médica escribe en estos mismos campos.
curl -X POST $API/pacientes -H "Content-Type: application/json" \
  -d '{"nombre":"Juan Pérez","telefono":"+5491122334455","email":"juan@example.com",
       "dni":"30123456","obra_social_id":1,"numero_afiliado":"610012345678",
       "fecha_nacimiento":"1985-03-12","estado_civil":"Casado/a",
       "nacionalidad":"Argentina","domicilio":"Av. Colón 123, Córdoba",
       "profesion":"Docente","titular":"Juan Pérez",
       "lugar_trabajo":"Escuela N.º 12","jerarquia":"Titular"}'

# La cobertura también se acepta como texto heredado: se resuelve contra el
# catálogo (vincula la existente o la crea) y nunca se guarda como texto.
curl -X POST $API/pacientes -H "Content-Type: application/json" \
  -d '{"nombre":"Ana Suárez","telefono":"+5491155667788","obra_social":"OSDE"}'

# Actualizar los datos administrativos o filiatorios (null los limpia)
curl -X PATCH $API/pacientes/1 -H "Content-Type: application/json" \
  -d '{"obra_social_id":2,"numero_afiliado":"SM-998877","domicilio":null}'

# --- Módulo 2: historia clínica y evoluciones médicas -----------------------

# Buscar al paciente por nombre (sin acentos) o por DNI (con o sin puntos)
curl "$API/pacientes?buscar=suarez"
curl "$API/pacientes?buscar=30.123.456"

# Registrar una evolución: crea la ficha del paciente si todavía no la tenía
# (la ficha se numera sola: HC-000123) y guarda la radiografía de la atención.
curl -X POST $API/pacientes/1/evoluciones -H "Content-Type: application/json" -d '{
  "doctor_id": 1,
  "motivo_consulta": "Dolor en el molar inferior derecho",
  "diagnostico": "Pulpitis irreversible",
  "tratamiento_efectuado": "Endodoncia pieza 46",
  "observaciones": "Indicado ibuprofeno 400 mg cada 8 h",
  "archivos": [
    {"url_archivo": "https://estudios.local/rx-1082.png", "tipo_archivo": "RADIOGRAFIA"}
  ]}'

# Línea de tiempo del paciente (de la atención más nueva a la más vieja)
curl "$API/pacientes/1/evoluciones?limit=20"

# Ficha completa (número de ficha + todas las atenciones): lo que muestra el
# celular del odontólogo y el Panel Principal de la secretaría (sólo lectura)
curl "$API/pacientes/1/historia-clinica"

# Una evolución puntual
curl "$API/evoluciones/1"

# NO EXISTEN (responden 405 Method Not Allowed): los registros clínicos son
# inmutables. No hay forma de editar ni de borrar una evolución por la API.
curl -X PATCH $API/evoluciones/1 -H "Content-Type: application/json" -d '{"diagnostico":"Otro"}'
curl -X DELETE $API/evoluciones/1

# --- Módulo 3: prestaciones, aranceles, facturación y liquidaciones ----------

# Catálogo de prácticas (el código de nomenclador es único)
curl -X POST $API/prestaciones -H "Content-Type: application/json" \
  -d '{"codigo_nomenclador":"01.01","descripcion":"Consulta y diagnóstico","valor_base":18000}'

# Arancel de esa práctica para la obra social 1 (lo que cubre + el coseguro)
curl -X POST $API/obras-sociales/1/aranceles -H "Content-Type: application/json" \
  -d '{"prestacion_id":1,"monto_cubre_os":12000,"monto_coseguro_paciente":6000}'

curl "$API/obras-sociales/1/aranceles"          # tabla de precios de la cobertura

# Grilla de convenios: todo el nomenclador con lo que cubre la OS y el coseguro
curl "$API/obras-sociales/1/convenio"

# Guardar el monto que cubre la OS (el coseguro se sugiere: arancel base - monto)
curl -X PUT $API/obras-sociales/1/convenio -H "Content-Type: application/json" \
  -d '{"filas":[{"prestacion_id":1,"monto_cubre_os":12000}]}'

# Plantilla de ejemplo de dos columnas (codigo / precio_cobertura) para Excel
curl -OJ "$API/obras-sociales/1/convenio/plantilla?formato=csv"   # o formato=xlsx

# Importar la planilla completada ("simular": true para ver el reporte sin guardar)
curl -X POST "$API/obras-sociales/1/importar-aranceles" \
  -H "Content-Type: application/json" \
  -d '{"nombre_archivo":"convenio.csv","simular":true,
       "contenido":"codigo;precio_cobertura\n10100;12000\n"}'

# Qué le corresponde al paciente del turno 1 (arancel ya resuelto por práctica)
curl "$API/turnos/1/prestaciones-disponibles"

# Cartel del mostrador SIN escribir nada (es la misma cuenta que la facturación)
curl -X POST $API/turnos/1/presupuesto -H "Content-Type: application/json" \
  -d '{"prestaciones":[{"prestacion_id":1,"cantidad":1}]}'

# Cerrar la visita: separa el coseguro (efectivo) del saldo de la obra social
curl -X POST $API/turnos/1/facturar -H "Content-Type: application/json" -d '{
  "prestaciones": [{"prestacion_id": 1, "cantidad": 1}],
  "observaciones": "Se cobró el coseguro en efectivo"}'

# Si falta el arancel de una práctica la facturación responde 422; para cobrarla
# a valor de referencia (particular) sólo en esa visita: "permitir_particular": true

# Caja del día y su resumen
curl "$API/movimientos-caja?desde=2026-10-15&hasta=2026-10-15"
curl "$API/movimientos-caja/resumen?desde=2026-10-15&hasta=2026-10-15"

# Presentación del período de la obra social 1 (octubre 2026): sólo lectura
curl "$API/liquidaciones/obras-sociales?obra_social_id=1&anio=2026&mes=10"

# Generar la presentación: los movimientos PENDIENTE pasan a EN_PROCESO_LIQUIDACION
curl -X POST $API/liquidaciones/obras-sociales -H "Content-Type: application/json" \
  -d '{"obra_social_id":1,"anio":2026,"mes":10}'

# Cuando entra el depósito: cobrar una orden (con el importe realmente acreditado)
curl -X POST $API/movimientos-caja/1/cobrar -H "Content-Type: application/json" \
  -d '{"monto_cobrado_os":11500,"observaciones":"Depósito 44821"}'

# O debitarla (el motivo es obligatorio; admite débito parcial con monto_cobrado_os)
curl -X POST $API/movimientos-caja/2/debitar -H "Content-Type: application/json" \
  -d '{"observaciones":"Práctica rechazada por auditoría"}'

# Liquidación de profesionales del mes (dueño / comisión / sueldo)
curl "$API/liquidaciones/profesionales?anio=2026&mes=10"
curl "$API/liquidaciones/profesionales?anio=2026&mes=10&doctor_id=1"

# Los mismos dos reportes, en PDF ($API es la URL de la app; -o guarda el archivo)
curl -o presentacion-os1-202610.pdf \
  "$API/liquidaciones/obras-sociales/pdf?obra_social_id=1&anio=2026&mes=10"
curl -o liquidacion-profesionales-2026-10.pdf \
  "$API/liquidaciones/profesionales/pdf?anio=2026&mes=10"

# Modalidad de pago del odontólogo (dueño, comisión del 40 % o sueldo fijo)
curl -X PATCH $API/doctores/1 -H "Content-Type: application/json" \
  -d '{"tipo_pago":"COMISION","valor_pago":40}'

# Agenda semanal del odontólogo 1: lunes con dos tramos (mañana y tarde)
curl -X POST $API/doctores/1/disponibilidad -H "Content-Type: application/json" \
  -d '{"dia_semana":1,"hora_inicio":"08:00","hora_fin":"12:00"}'

curl -X POST $API/doctores/1/disponibilidad -H "Content-Type: application/json" \
  -d '{"dia_semana":1,"hora_inicio":"16:00","hora_fin":"20:00"}'

# Reemplazar la semana completa (lunes a viernes con doble turno)
curl -X PUT $API/doctores/1/disponibilidad -H "Content-Type: application/json" -d '{
  "rangos":[
    {"dia_semana":1,"hora_inicio":"09:00","hora_fin":"13:00"},
    {"dia_semana":1,"hora_inicio":"15:00","hora_fin":"19:00"},
    {"dia_semana":2,"hora_inicio":"09:00","hora_fin":"13:00"}
  ]}'

# Bloques libres del lunes siguiente (cada 30 minutos, sin los turnos agendados)
curl "$API/doctores/1/horarios-disponibles?fecha=2026-10-19&duracion_minutos=30"

# Quitar un rango de la agenda
curl -X DELETE $API/doctores/1/disponibilidad/1

# Turno (a 3 días vista)
curl -X POST $API/turnos -H "Content-Type: application/json" \
  -d '{"paciente_id":1,"doctor_id":1,
       "fecha_hora_inicio":"2026-10-15T10:00:00",
       "fecha_hora_fin":"2026-10-15T10:30:00"}'

# Ejecutar la tarea programada de recordatorios
curl -X POST $API/tareas/enviar-recordatorios

# Webhook de WAHA: el paciente confirma el turno respondiendo "1"
curl -X POST $API/whatsapp/webhook -H "Content-Type: application/json" -d '{
  "event":"message","session":"default",
  "payload":{"id":"waha.IN","from":"5491122334455@c.us","fromMe":false,
             "body":"1","type":"chat"}}'

# Recordatorios pendientes con su enlace Click-to-Chat (ventana de 7 días)
curl "$API/whatsapp/recordatorios-pendientes?dias=7"

# Webhook con un mensaje de TEXTO del paciente (lo contesta el FAQ Bot)
curl -X POST $API/whatsapp/webhook -H "Content-Type: application/json" -d '{
  "event":"message","session":"default",
  "payload":{"id":"waha.IN","from":"5491122334455@c.us","fromMe":false,
             "body":"hola","type":"chat"}}'

# La misma consulta eligiendo una tecla (con el menú histórico, 1 = precio)
curl -X POST $API/whatsapp/webhook -H "Content-Type: application/json" -d '{
  "event":"message","session":"default",
  "payload":{"id":"waha.IN","from":"5491122334455@c.us","fromMe":false,
             "body":"1","type":"chat"}}'
```

---

## 🤖 Automatización de WhatsApp

### Tarea programada (`whatsapp_service.enviar_recordatorios`)

- Calcula la fecha objetivo con `datetime` + `timedelta`:
  `fecha_objetivo = (ahora + timedelta(days=dias)).date()` (por defecto `dias=3`).
- Filtra turnos con `fecha_hora_inicio` dentro de ese día **y**
  `estado_turno == PENDIENTE` **y** `estado_whatsapp == PENDIENTE_ENVIO`.
- Por cada turno:
  - Registra el log: **`Enviando WhatsApp a <telefono>`**.
  - Dispara el envío: si están `WAHA_URL` y `WAHA_API_KEY`, espera 1,5 s y hace
    un `POST` **real** con `httpx` a `{WAHA_URL}/api/sendText` (cabecera
    `X-Api-Key`, `chatId` en formato `549...@c.us`); si no, **simula** el envío
    y genera un identificador ficticio (`waha.SIMULADO...`).
  - Actualiza el turno: `estado_whatsapp = ENVIADO` y guarda
    `whatsapp_mensaje_id` (o `FALLIDO` si hubo error).
  - Guarda en `conversaciones_whatsapp` que ese teléfono tiene una confirmación
    pendiente para el turno. El recordatorio pide responder **1** o **SI** para
    confirmar y **2** o **NO** para cancelar.

> **Programación real:** el endpoint actúa como disparador. En producción se
> puede invocar mediante un *cron*, el Task Scheduler de Windows o `APScheduler`,
> por ejemplo `POST /api/v1/tareas/enviar-recordatorios` una vez al día.

### Presupuestos por WhatsApp (`presupuesto_whatsapp_service`)

- El botón verde de la pestaña **Presupuestos** abre un modal con el **teléfono de
  la ficha ya cargado**: se revisa, se corrige si hace falta y recién ahí se
  envía. El modal recuerda que el número sale del paciente y permite tildar
  **Guardar este número en la ficha** para no tener que corregirlo cada vez.
- El servidor arma el PDF con `presupuesto_pdf_service.generar_pdf` (el mismo
  documento del botón **PDF**) y lo manda como **archivo adjunto** con
  `POST {WAHA_URL}/api/sendFile`: `file.data` viaja en **base64** (el PDF se
  genera al vuelo y no tiene una URL pública en Vercel), con `filename`,
  `mimetype`, `caption` y `session`.
- El `caption` lleva el saludo con el nombre del paciente, la fecha del
  presupuesto («septiembre de 2026»), la cantidad de trabajos, el **total** y
  —cuando hay entregas cargadas— las **entregas** y el **saldo**, más la
  **forma de pago** (importes con separador de miles, `$830.000`).
- Reglas: `telefono` vacío usa el de la ficha; menos de 10 dígitos → `422`;
  presupuesto inexistente → `404`; WAHA caído → `502`. Sin `WAHA_URL`/`WAHA_API_KEY`
  el envío se **simula** (la respuesta trae `simulado: true`) y el panel lo avisa.
  El número corregido se guarda **sólo después** de un envío exitoso, así que un
  error de WAHA no ensucia la ficha.
- El transporte es el mismo de los recordatorios (`_enviar_http_whatsapp` con
  `recurso="sendFile"`, cabecera `X-Api-Key` y pausa de 1,5 s), con timeout de
  30 s porque el cuerpo incluye el PDF en base64.

### FAQ Bot: respuestas automáticas (`whatsapp_bot_service`)

El paciente escribe al número del consultorio y el bot contesta solo, sin
intervención humana, con el **menú configurable** en la sección *Bot WhatsApp* del
panel (tabla `opciones_menu_whatsapp`). Cada opción tiene una tecla, un título, un
tipo de respuesta y un estado; las cuatro históricas se siembran solas la primera
vez que arranca la aplicación.

| Entrada | Respuesta |
|---|---|
| `hola`, `buenas`, `info`, `turnos`, `precios`, … | menú con las opciones activas, en el orden configurado |
| tecla de una opción `PRECIO` | tarifa de la consulta (`Prestacion` activa con el código `WHATSAPP_CONSULTA_CODIGO`, por defecto `10100`) |
| tecla de una opción `OBRAS_SOCIALES` | obras sociales con convenio (`ObraSocial.activa = True`), en un solo mensaje |
| tecla de una opción `UBICACION` | dirección y horarios del consultorio (`WHATSAPP_CONSULTORIO_*`) |
| tecla de una opción `TEXTO` | el mensaje escrito por la secretaría en el panel |
| tecla de una opción `SECRETARIA` | **Atención Manual Requerida** (no responde: queda para una secretaria) |
| tecla que no existe o cualquier otro texto | **silencio**: no se envía nada (modo silencioso); el webhook responde `200` con `tipo = IGNORADO` |

#### Menú configurable desde el panel

- **Administración.** La vista **Bot WhatsApp** permite crear opciones (tecla
  `0`..`9` única, título y tipo), editarlas, darlas de baja y reactivarlas. El
  borrado es **lógico** (`activa = false`): la fila se conserva para poder
  reactivarla.
- **Sin configuración.** Si la tabla está vacía, el bot usa las cuatro opciones
  históricas (`whatsapp_menu_service.opciones_por_defecto`). Si hay filas pero
  **todas** están dadas de baja, el bot no responde y deriva a atención manual.
- **Vista previa.** `GET /api/v1/whatsapp/menu/vista-previa` devuelve el texto
  del menú con las opciones activas, armado con la misma función que usa el
  webhook (`whatsapp_bot_service.mensaje_menu`), para comprobar el resultado
  antes de probarlo desde un teléfono. Si no hay ninguna opción activa muestra
  el aviso de menú vacío: el bot no envía nada y deriva a atención manual.
- **Restaurar.** `POST /api/v1/whatsapp/menu/restaurar` borra la configuración
  actual y vuelve a las cuatro opciones históricas.
- **Normalización del texto.** `normalizar_texto` pasa a minúsculas, saca
  acentos y emojis con `unicodedata` (NFKD), así que `"Holá"`, `"1️⃣"` (el
  teclado de WhatsApp) y `"OPCIÓN: 3"` se entienden igual.
- **Detección de la opción.** `detectar_opcion` acepta `1`, `1.`, `(1)`, `n°1`,
  `opcion 1`… pero **un sólo dígito**: `23` no es una opción del menú y se
  ignora en silencio. Un número fuera del menú configurado (`7`) también se
  ignora.
- **Modo silencioso.** Si el texto no es un saludo/palabra clave (`hola`,
  `menu`, `inicio`, `turno`, `info`, …) ni una tecla válida del menú —por
  ejemplo `Gracias`, `Ok`, `Ya llegué` o un número inexistente— el bot **no
  envía nada** por WhatsApp: responde `200` con `tipo = IGNORADO` y sólo deja
  una línea `INFO` en el log (`mensaje fuera de menú ignorado en silencio`).
- **Precio.** Se formatea con los separadores argentinos (`$18.000,00`) y, si la
  prestación no está cargada, se avisa que no se pudo consultar el valor (el
  `logger.warning` queda en los logs).
- **Atención manual.** No se manda ningún mensaje: se registra el log
  **`Atención Manual Requerida`** (nivel `WARNING`, logger
  `app.services.whatsapp_bot`) con el motivo y el texto original, para que la
  secretaría siga la conversación desde su WhatsApp.
- **Transporte.** El bot sólo decide *qué* contestar; el envío lo hace
  `whatsapp_service.enviar_mensaje_texto` (`POST` **real** a
  `{WAHA_URL}/api/sendText`, **simulado** sin credenciales), igual que los
  recordatorios.
- **Estado por paciente.** `conversaciones_whatsapp` guarda una fila por
  teléfono con el estado `MENU` o `CONFIRMACION_TURNO` y el turno pendiente. Se
  consulta en cada mensaje, así que la confirmación funciona aunque WAHA no
  envíe el identificador original.
- **Consultas a la base.** `obtener_prestacion_consulta` y
  `listar_obras_sociales_activas` se pueden usar sueltas (son funciones puras
  respecto del bot). El CRUD del menú y los tipos de respuesta se prueban en
  `tests/test_menu_whatsapp.py`; el árbol de decisión histórico, en
  `tests/test_whatsapp_bot.py`.

### Configuración del webhook en WAHA

No hay `GET` de verificación: WAHA no lo usa. En WAHA se configura el webhook
apuntando a la app:

- **URL**: `https://TU-PROYECTO.vercel.app/api/v1/whatsapp/webhook`
- **Eventos**: `message` (la app ignora `session.status`, `message.ack` y el
  resto).

### Webhook de entrada (`POST /api/v1/whatsapp/webhook`)

Sólo se procesan los eventos `event: "message"` cuyo `payload.fromMe` sea
`false` y cuyo remitente no sea un grupo (`@g.us`) ni un estado (`@broadcast`).
El resto responde `200` con `"tipo": "IGNORADO"` para que WAHA no reintente.

**Confirmación pendiente** → si el teléfono tiene un recordatorio esperando,
`1` / `si` confirma el turno y `2` / `no` lo cancela. La respuesta es
`"tipo": "CONFIRMACION"` con `turno_id`, `estado_turno` y
`estado_whatsapp = RESPONDIDO`. Cualquier otra respuesta repite la pregunta y
mantiene el estado pendiente.

**Saludo, palabra clave o tecla del menú** → lo contesta el FAQ Bot. Responde
`200` con `"tipo": "BOT"`, la `opcion` detectada (`null` si fue un saludo), el
`respuesta` enviado y `atencion_manual: true` cuando una opción deriva a una
persona.

**Cualquier otro texto** (fuera del menú: `Gracias`, `Ok`, `Ya llegué`, un
número inexistente…) → **modo silencioso**: el bot no envía nada por WhatsApp y
el webhook responde `200` con `"tipo": "IGNORADO"`, `status: "ignorado"` y sin
`respuesta` ni `mensaje_id_saliente`.

Los mensajes se parsean con esquemas Pydantic tolerantes a campos extra. Los
eventos ignorados también responden `200`.

**Remitentes con `@lid`** → WhatsApp puede entregar el chat con un identificador
de privacidad (`50783827554549@lid`) en lugar del número. El webhook busca el
teléfono real en `payload._data.key` (`remoteJidAlt`; `senderPn` y
`participantAlt` como respaldo), lo limpia de `@s.whatsapp.net` / `@c.us` y usa
ese número: así la confirmación coincide con el teléfono de la ficha y la
respuesta sale a `549...@c.us`. Si WAHA no manda el número real, se contesta al
`@lid` original. En el envío, `construir_chat_id_waha` deja intactos los `@lid`
y los `@c.us` y sólo aplica la normalización argentina (`549...@c.us`) cuando
recibe un teléfono limpio.

### Recordatorios por enlace *Click-to-Chat*

Como alternativa manual a WAHA, el panel ofrece la vía gratuita: el backend
**arma el enlace y la secretaría envía**.

`GET /api/v1/whatsapp/recordatorios-pendientes?dias=N` (`1 ≤ N ≤ 30`, por defecto
`RECORDATORIO_DIAS`) devuelve, ordenados por fecha, los turnos que caen dentro de
la ventana, con `estado_turno == PENDIENTE` y `estado_whatsapp ==
PENDIENTE_ENVIO`. Cada elemento (`RecordatorioPendiente`) trae el teléfono
normalizado, los días restantes, el mensaje ya redactado y el enlace:

```
https://wa.me/5491122334455?text=Hola%20Juan%20P%C3%A9rez%2C%20te%20recordamos...
```

`whatsapp_service` construye todo con funciones puras y testeables:
`normalizar_telefono_whatsapp` (sólo dígitos + `WHATSAPP_CODIGO_PAIS`),
`formatear_fecha_recordatorio` (fecha "en letras", sin depender del *locale*),
`profesional_con_articulo`, `construir_mensaje_recordatorio` y
`construir_enlace_whatsapp` (`urllib.parse.quote(..., safe="")`). El texto del
mensaje se define en `PLANTILLA_RECORDATORIO`.

> **Sin teléfono no hay enlace.** Si el paciente no tiene teléfono válido,
> `telefono_whatsapp` y `enlace_whatsapp` vuelven vacíos y el panel deshabilita
> el botón (el turno sigue en la lista, recordándole a la secretaría completar
> el dato desde *Pacientes → Editar*).


---

## 🔐 Login, usuarios y permisos

El panel y la API están protegidos con **JWT + permisos por pantalla**.

- **Primer usuario:** `python -m scripts.crear_admin --email ... --nombre "..."`.
  Crea un `es_superadmin` (acceso total) y asegura la `SECRET_KEY` de las
  sesiones en el `.env`.
- **Sesión:** `POST /api/v1/auth/login` valida la contraseña (bcrypt) y deja una
  cookie `HttpOnly` + `SameSite=Lax` de 8 horas; también devuelve el token para
  clientes `Bearer`. `GET /auth/me` revalida la cuenta en cada carga,
  `GET /auth/modulos` lista los permisos y `POST /auth/logout` cierra la sesión.
  Tras **5 intentos fallidos por minuto** desde la misma IP **o contra la misma
  cuenta** el login responde `429` con `Retry-After`.
- **Contraseñas:** mínimo 8 caracteres con una mayúscula, una minúscula y un
  número; se guardan **sólo** como hash bcrypt con sal aleatoria (nunca en texto
  plano, ni en logs).
- **Módulos:** `PANEL_PRINCIPAL`, `AGENDA_TURNOS`, `FICHAS_SALUD`,
  `CAJA_PRESUPUESTOS`, `CUENTA_CORRIENTE`, `PROVEEDORES_EGRESOS`,
  `BORRAR_MOVIMIENTOS` (sensible y separado de la caja), `REGISTROS`,
  `CONFIGURACION` y `ADMIN_USUARIOS`.
- **Menú dinámico:** cada ítem del sidebar declara `data-modulo`; el panel oculta
  las secciones sin permiso y la API responde `403` aunque se llame directo.
- **Administración:** *Configuración → Usuarios y Permisos* (visible con
  `ADMIN_USUARIOS` o superadmin) permite crear cuentas, marcar/desmarcar
  secciones con checkboxes, vincular un odontólogo, activar/desactivar la cuenta
  y blanquear la contraseña. Las cuentas **no se borran**: se desactivan, y el
  bloqueo es inmediato (no espera a que expire el token).
- **Huella digital / Face ID (WebAuthn / passkeys):** el login trae el botón
  secundario **«Ingresar con Huella Digital / FaceID»** y el menú lateral
  **«Registrar Huella de este dispositivo»** para registrar el celular o la
  notebook (se guarda **sólo la clave pública**; la huella nunca sale del
  dispositivo). Endpoints: `POST /auth/webauthn/registro/opciones` y
  `/registro/verificar` (con sesión), `POST /auth/webauthn/login/opciones` y
  `/login/verificar` (públicos) y `GET/DELETE /auth/webauthn/credenciales`. El
  ingreso con huella devuelve **el mismo JWT + cookie `HttpOnly` + módulos** que
  el login con contraseña, actualiza `sign_count` (anti-clonación) y
  `ultimo_acceso`, y tiene su propio limitador de intentos. Si el equipo no
  soporta WebAuthn, el botón se oculta y se explica que hay que usar la clave.
  La agenda móvil `/medico` ofrece el mismo atajo.
- **Requisito de dominio:** WebAuthn sólo funciona en **HTTPS** (los navegadores
  consideran seguro `http://localhost`). Definí `RP_ID` (dominio sin esquema,
  p. ej. `mi-panel.vercel.app`) y `RP_ORIGIN` (`https://mi-panel.vercel.app`) en
  producción; si el dominio cambia, las huellas registradas dejan de valer y hay
  que registrarlas otra vez.
- **Rutas públicas:** `/health`, las páginas web, `POST /whatsapp/webhook`,
  `/anamnesis/{token}`, el cron de `/tareas` (Bearer `CRON_SECRET`) y
  `POST /auth/webauthn/login/*`.

> **Antes de publicar:** definí `SECRET_KEY` en el entorno de Vercel y ejecutá
> `python -m scripts.crear_admin --env-file .env.vercel.local --email ...`
> apuntando a la base de producción. El script carga el `DATABASE_URL` de ese
> archivo antes de importar la app (no hace falta exportarlo en la consola) y
> crea/verifica el esquema sin borrar datos. Sin usuarios creados nadie puede
> entrar al panel.

Variables del `.env`:

```dotenv
SECRET_KEY="..."            # la genera crear_admin si falta
ACCESS_TOKEN_EXPIRE_HOURS=8
LOGIN_MAX_INTENTOS=5
LOGIN_VENTANA_SEGUNDOS=60
RP_ID=""                    # dominio sin https (localhost o *.vercel.app)
RP_ORIGIN=""               # origen exacto (http://localhost:8000 o https://…)
```

---

## ✅ Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Cubren (**1098 pruebas**, 1097 aprobadas y 1 omitida): creación y validación de turnos, solapamientos (exacto,
parcial y contiguo), el **sello de cambios de la agenda**
(`test_turnos_sello.py`: huella estable sin cambios y distinta al crear,
confirmar, cancelar o reprogramar; el circuito real `1`/`si` y `2`/`no` del
webhook y un cambio guardado directo por ORM, que es lo que permite al panel
actualizarse sin F5), la regla de **paciente ubicuo** (`test_turnos_paciente_ubicuo.py`:
mismo paciente en otra agenda → `400`, turnos contiguos y cancelados permitidos,
reprogramación y reactivación revalidadas), actualización de turnos, constraint de
rango, **disponibilidad semanal por odontólogo** (`test_disponibilidad.py`),
pacientes (alta, edición, DNI único y **datos filiatorios** con la edad
calculada), **gestión de doctores**
(`test_doctores.py`: `PUT` de reemplazo, `PATCH` parcial, baja lógica `DELETE` con
sus turnos conservados, filtro `?activos=`, `404` al agendar con un profesional
dado de baja y el modal/botones de la vista), **la forma de pago del
profesional** (`test_doctores_pago.py`: tipo y valor de pago persistidos y
validados en el alta, el `PUT` del modal y el `PATCH`, la liquidación del mes que
sale de esa regla y los controles del panel que habilitan el campo numérico),
**migraciones aditivas al arrancar** (`test_migraciones_esquema.py`: una base
vieja sin `tipo_pago`/`valor_pago` se completa sin perder filas, una base sin
los filiatorios del paciente recibe las columnas nuevas, una base con caja y
cuenta corriente previas recibe `medio_pago` (la caja queda en efectivo y el
libro mayor en `NULL`), el segundo
arranque no repite DDL y PostgreSQL usa `ADD COLUMN IF NOT EXISTS` para tolerar
instancias concurrentes de Vercel), **catálogo de obras sociales**
(`test_obras_sociales.py`: CRUD, nombre único `409` sin distinguir mayúsculas,
baja lógica y reactivación, filtros, vínculo por `obra_social_id`, compatibilidad
con el texto heredado y la cobertura del paciente que sobrevive a la baja), la
tarea de recordatorios (incluida la verificación del log de envío), el webhook
(confirmar / cancelar / no encontrado / inválido) y la interfaz web
(`test_web.py`: panel principal en `/`, el **encabezado** —el título de la
operación elegida arriba de todo, a todo el ancho, fuera de las `<section>` que
oculta la SPA, sin rastros de «Dashboard» y con *Panel Principal* primero en el
menú de operaciones—, estáticos CSS/JS, pestañas de disponibilidad y obras
sociales, **la agenda del día del Panel Principal en una columna por odontólogo**,
las cabeceras de caché que evitan servir un `app.js` viejo y el **anidamiento del
documento**: cada `view-*` cuelga directo de `main` y ningún `modal-*` vive dentro
de una vista —un `</section>` olvidado dejaba «Nuevo turno» y «Cobrar» abriendo
diálogos invisibles según la operación del menú—, los **dos avisos del formulario
de pago de la cuenta corriente** —elegir un plan completa el importe con el valor
de la cuota y un pago que supera la deuda se avisa y se confirma antes de dejar
saldo a favor—, además de los colores por estado y la salud de la API).

El **módulo de autenticación y permisos** tiene su archivo, `tests/test_auth.py`
(*31 pruebas*): hash bcrypt con sal, catálogo de módulos, `401` sin sesión,
login con token y cookie `HttpOnly`, email inexistente y clave incorrecta con el
mismo mensaje, cuenta desactivada, bloqueo `429` tras cinco intentos, logout,
`403` de cada router sin el módulo, superadmin con acceso total,
`BORRAR_MOVIMIENTOS` separado de la caja, corte inmediato al desactivar una
cuenta, alta de usuarios (email único y contraseña fuerte), permisos, blanqueo de
clave, regla del último superadmin, rutas públicas y la generación idempotente de
`SECRET_KEY`. También verifica que el panel traiga el login, los `data-modulo`
del menú, la vista «Usuarios y Permisos» y el login de la agenda móvil.

El **ingreso biométrico** se prueba en `tests/test_webauthn.py` (*19 pruebas*)
con un autenticador WebAuthn sintético (ES256, attestation `none`) que firma de
verdad, sin mockear `py_webauthn`: alta del dispositivo y guardado de la clave
pública, desafío de registro que exige sesión y no sirve para login, desafío
adulterado, login con huella que devuelve el mismo JWT + cookie + módulos,
firma adulterada y contador anti-clonación (no avanza → `401`), credencial de
otra persona, email inexistente sin enumeración, bloqueo `429` tras cinco fallos
(sin afectar el login con contraseña), baja de un dispositivo sólo por su dueño,
normalización de `RP_ID`/`RP_ORIGIN` y el atajo de huella en el panel y en
`/medico`.

La **ficha médica ampliada** se cubre en `tests/test_anamnesis.py`: además del
token y del camino público, verifica los bloques familiares, personales y
odontológicos del PDF, la normalización de textos y opciones cerradas, los
rangos numéricos, los nuevos motivos de alerta y que el enlace público **no**
pueda firmar el examen bucal ni el diagnóstico (eso sólo lo hace el `PUT`
interno). El **odontograma** tiene su archivo, `tests/test_odontograma.py`
(*13 pruebas*): lectura que no crea la historia clínica, los tres estados del
PDF, reemplazo del conjunto de dientes sin duplicar filas, normalización a
mayúsculas, dentición temporaria (51-85), creación de la ficha y rechazo
(`422`/`404`) de dientes FDI inválidos, estados desconocidos, dientes repetidos,
paciente u odontólogo inexistentes y cantidades fuera de rango. La **ficha
médica del paciente** se prueba en `tests/test_ficha_medica.py`: lectura sin
crear la historia, cabecera y estado bucal, saldo acumulado del libro «Trabajo
realizado», reemplazo del libro descartando renglones en blanco, creación de la
ficha y validaciones (`404`/`422`).

El **contrato HTTP del panel** se verifica en
`tests/test_contrato_http_turnos.py`: que `PATCH /api/v1/turnos/{id}` cancele y
libere el horario, que `PUT` y `DELETE` respondan `405` en la ruta de turnos, que
los archivos JavaScript usen exactamente los métodos que declara `app.openapi()`
(los `PUT`/`DELETE` del panel sólo apuntan a rutas `/doctores/`: la agenda semanal
y la gestión del profesional, declaradas por la API) y que el *preflight* de
CORS autorice `GET, POST, PUT, PATCH, DELETE, OPTIONS`.

La **disponibilidad flexible** se cubre en `tests/test_disponibilidad.py`
(*52 pruebas*): alta de **varios rangos el mismo día**, rangos contiguos
permitidos, solape con uno existente → `409`, rango invertido y `dia_semana`
fuera de `0..6` → `422`, reemplazo total de la semana (`PUT`, incluida la lista
vacía) con validación de solapes en el payload → `422`, borrado `204` (`404` si el
rango no existe o es de otro odontólogo) y, sobre todo, los **bloques ofrecidos**:
30 minutos por defecto y duración configurable (45 min → 5 bloques), huecos entre
rangos que no se ofrecen, días sin rangos con lista vacía, descuento de los turnos
agendados (incluido uno largo que cruza varios bloques), liberación del horario al
cancelar el turno y que la agenda de otro profesional no descuente nada.

Los **días personalizados por fecha** (`/doctores/{id}/disponibilidad-especifica`,
la tarjeta *Gestionar un día específico* del panel) también se cubren ahí:
precedencia `ESPECIFICO` sobre `SEMANAL` (lo que devuelve `origen`), un día con
sólo tramos `BLOQUEADO` que queda cerrado, el reemplazo del día completo (`PUT`,
incluido el bloqueo `00:00–23:59` y la lista vacía que devuelve el día a la
semana), el borrado `204` y **la baja repetida de un tramo ya eliminado → `404`**:
es el caso del doble clic en la cruz del chip. La baja se resuelve por `id` **y**
`doctor_id`, así que nunca alcanza el tramo de otro profesional, y el contrato del
panel se fija en los mismos tests: el chip inyecta el `id` real que devolvió la
API, el `DELETE` apunta a la excepción concreta, el día se recarga del servidor
después de cada cambio (con `forzar`, sin depender del cache) y un `404` se
informa como aviso «ya estaba eliminado» en lugar de como error.

Los **recordatorios por enlace** se cubren en
`tests/test_recordatorios_click_to_chat.py`: normalización de los teléfonos
(incluido el `549` de móvil), fecha "en letras", artículo del profesional, el
endpoint (orden cronológico, ventana de días, exclusión de turnos cancelados y
de los ya enviados, paciente sin teléfono, validación de `dias` con `422` y
lista vacía), la codificación de la URL y el flujo completo (abrir el enlace
marca `ENVIADO`, no altera el estado clínico y el turno sale de la lista).

La **ficha pública de salud** se cubre en `tests/test_anamnesis.py`: firma HMAC
determinística y rechazo de payloads/firmas alterados, `GET` público sin crear
la historia, `POST` que guarda y permite corregir la declaración, alerta médica
calculada, integración con el detalle de la historia y el recordatorio, y el
panel interno **Fichas de salud** (enlaces firmados, ventana de días, filtro de
pendientes, exclusión de cancelados y presencia en el menú del panel). La
**carga asistida por la secretaría** se prueba con el `PUT` interno: alta sin
historia previa, corrección sin duplicar la fila, recálculo de la alerta,
`404` para un turno inexistente, `409` para uno cancelado, `422` para textos
demasiado largos, la validación de las opciones cerradas y los rangos, y que el
formulario del panel se arma con el catálogo compartido (`ficha_medica.js`)
junto al botón de la ficha médica. Los **datos filiatorios** se prueban en los dos
lados: el enlace público y el `PUT` interno los guardan en el registro del
paciente (no en la tabla de la ficha), el reenvío con los campos vacíos no borra
lo ya cargado, la lectura —pública y del panel— los devuelve en
`datos_filiatorios` incluso con la ficha pendiente, y la edad nunca se persiste.

El **envío manual de la ficha** se cubre en `tests/test_enviar_ficha.py`
(*36 pruebas*): el enlace firmado y el mensaje de
`GET /anamnesis/panel/{turno_id}/enlace` (también para un turno fuera de la
ventana del panel y con un destino alternativo), el `POST .../enviar` con
`canal=manual` (devuelve el enlace, no envía y no marca nada), con `canal=api`
(sale **simulado** sin credenciales, exige un teléfono válido y guarda el
identificador sólo en ese camino), los `404`/`409`/`422` de turno inexistente,
cancelado y canal desconocido, los campos nuevos del panel (`mensaje`, `enlace`,
`enlace_whatsapp`), el **formato del mensaje** (el enlace va solo en la última
línea, con una línea en blanco antes, tanto en el envío de la ficha como en el
recordatorio) y el payload de WAHA, el botón y el modal de
envío (ids presentes en `index.html`, el clic que abre WhatsApp Web con el `wa.me`
de la ficha y el respaldo al modal cuando no hay teléfono, el enlace del modal
como `<a>` clickeable, el aviso de URL local, `canal=api` y aviso de envío
simulado en `app.js`, más un control de que `abrirModalEnviarFicha` no vuelva a
usar una variable inexistente) y la **CLI** contra un servidor
HTTP falso: búsqueda por teléfono/DNI/nombre, `--listar`, `--json`, `--destino`,
`--api`, turno cancelado descartado, paciente ambiguo o inexistente y API
inalcanzable.

La **facturación mixta del Módulo 3** se cubre en `tests/test_facturacion.py`
(*59 pruebas*): el catálogo de prestaciones (código único `409`, normalización y
baja lógica), los aranceles por cobertura (`409` al repetir el par, `PUT`/`PATCH`
de montos, borrado `204` y `422` al intentar cambiar la práctica), el **cierre de
la visita** (separación de coseguro y saldo de la OS, cantidad multiplicada,
particular que nace `COBRADO`, `422` sin arancel y con `permitir_particular`
cobrando a valor de referencia con la advertencia registrada, `409` al facturar
dos veces, `422` con un turno cancelado, confirmación del turno pendiente,
importes congelados en el detalle y `404` de la práctica dada de baja), la **caja**
(listado con filtros por día, cobertura, estado y turno; resumen del día;
cobro con importe distinto al presentado e idempotente; débito con motivo
obligatorio y débito parcial; `409` al cruzar cobro y débito), la **presentación
del período** (agrupación por cobertura y mes, `PENDIENTE` →
`EN_PROCESO_LIQUIDACION`, `422` sin pendientes, cierre individual de cobros y
débitos con sus totales) y la **liquidación de profesionales** (dueño 100 %,
comisión 40 %, sueldo fijo, producción con coseguros y obras sociales, mes
aislado y `422` de una comisión sin porcentaje). También verifica el **esquema**
(el DDL de las tablas nuevas compila con el dialecto de PostgreSQL, los enums son
`VARCHAR` —no tipos nativos— y los índices únicos existen) y el **panel**: la
pestaña *Facturación y Caja* con sus cinco paneles, el cartel del coseguro con
los tres importes del mostrador (arancel, cubre la OS y coseguro), el buscador de
prácticas, la tabla de subtotales de la liquidación de médicos, los
endpoints que consume `app.js` y un chequeo de contrato HTML ↔ JS (todos los
`getElementById` de `app.js` existen como `id` en `index.html`).

Los **convenios por obra social y el importador masivo de precios** se cubren en
`tests/test_convenios.py` (*36 pruebas*): la **grilla del convenio** (todo el
nomenclador con el arancel base, el coseguro sugerido y los totales; `404` si la
cobertura no existe), el **guardado en lote** (persistencia real en
`aranceles_obra_social`, coseguro sugerido cuando no se manda, altas y
actualizaciones, `sin_cambios`, atomicidad ante una práctica inexistente,
`422` con montos negativos o filas repetidas y `404` con una práctica dada de
baja), la **plantilla** (dos columnas exactas, BOM, precios precargados, `.xlsx`
válido, `422` con un formato desconocido), el **importador** (planilla `;`/`,` con
y sin cabecera, códigos con puntos, importes es-AR y en-US, miles con coma,
creación y actualización de aranceles, **simulación que no escribe**, códigos
desconocidos y precios ilegibles reportados por línea sin cortar la importación,
filas sin precio ignoradas, archivo vacío/roto/`.xls` con `422`, `.xlsx` con
`sharedStrings`, ida y vuelta de la plantilla descargada) y el **panel** (la
pestaña *Convenios* con su grilla y sus totales, el botón *Descargar Plantilla
Excel de Ejemplo*, el recuadro de arrastrar y soltar, el cálculo del coseguro en
JavaScript, los endpoints que consume y los estilos). Cierra con la
**integración**: el precio importado es el que cobra el mostrador y el saldo de la
obra social queda `PENDIENTE` en `movimientos_caja` para la liquidación del
período.

La **forma de pago del odontólogo y su liquidación** se cubren en
`tests/test_doctores_pago.py` (*28 pruebas*): el alta guarda la comisión con su
porcentaje, el sueldo fijo mensual y hasta la retención parcial de un dueño (con
round-trip por `GET` y listado), los casos incoherentes responden **422**
(comisión sin porcentaje, sueldo sin importe, porcentaje fuera de 0-100), el
`PATCH` cambia la modalidad sin tocar los datos personales, el `PUT` del modal
guarda la que se eligió y `PATCH {"tipo_pago": "DUENO", "valor_pago": null}` la
devuelve al 100 %; la **liquidación** del mes calcula los honorarios con la regla
vigente (100 % dueño, porcentaje de comisión, fijo del sueldo) y cambia cuando
cambia la configuración; y el **panel** ofrece el desplegable *Tipo de pago* con
las tres opciones del enum, el campo numérico que se habilita por tipo, el error
de la modalidad mostrado dentro del formulario, la columna *Forma de pago* en la
tabla de profesionales, la tabla de subtotales de la liquidación de médicos, el
buscador rápido del formulario de cobro y el **PDF** que respeta el profesional
elegido.

La **cuenta corriente, los planes de cuotas y los pagos del Módulo 5** se cubren
en `tests/test_finanzas.py` (*42 pruebas*): la consulta que **no escribe** (un
paciente sin movimientos devuelve `existe_cuenta: false` y la tabla sigue vacía,
un paciente inexistente responde `404`) y el historial del más nuevo al más viejo
con sus totales; la apertura del plan (deuda completa, entrega inicial del 50 %,
saldo financiado y el **ajuste al centavo** —`500 / 3 = 166.67` → `-0.01`—, más
`422` cuando la entrega cubre el total); los pagos (crédito nuevo, saldo
recalculado desde el libro mayor, saldo a favor al pagar de más y planes que
pasan solos a `FINALIZADO`); la **atomicidad** (un `paciente_id` cruzado deja
`rollback` completo: ni cuenta, ni movimientos, ni plan) y los **estados** del
plan (`RECOBRABLE` ↔ `ACTIVO`, `422` al intentar `FINALIZADO` a mano y `409` con
la cuenta saldada). Además verifica el **esquema**: el DDL de las tres tablas
compila con el dialecto de PostgreSQL, los enums viajan como `VARCHAR` y los
importes son `NUMERIC(10, 2)` con su `Decimal` intacto. Los dos enums llevan su
`CHECK` nombrado (`tipo_movimiento_cc`, `estado_plan_cuotas`): una prueba lo
comprueba en la metadata y otra intenta un `INSERT` directo con un tipo
inventado y espera el `IntegrityError` de la base. El **medio de pago y la caja
del día** tienen su bloque propio: cada crédito guarda si se cobró en efectivo o
por transferencia (los débitos quedan en `NULL`), `GET
/finanzas/cobros-cuenta-corriente` devuelve los cobros del rango con `total`,
`total_efectivo` y `total_transferencia`, los pagos cargados antes de existir la
columna se informan como efectivo y el **informe consolidado** suma sólo los
saldos deudores. `tests/test_facturacion.py` (*66 pruebas*) cubre, entre otras
cosas, que el cierre de la visita guarde su `medio_pago`, que el resumen de la
caja separe efectivo de transferencia y que `total_ingresos` sume el mostrador y
los cobros de cuentas corrientes.

El **Módulo 6** tiene su archivo propio, `tests/test_egresos.py` (*41 pruebas*):
el alta de proveedores con saldo `0.00` y rubro validado, el listado alfabético
con los filtros `tipo_proveedor` y `solo_con_deuda`, la factura de un mecánico
dental vinculada a un paciente (que **aumenta** el saldo del proveedor) y el
rechazo `422` de `paciente_id` en cualquier otro rubro, el vencimiento por
defecto de 30 días y la normalización de fechas con zona a UTC naive, los pagos
`PARCIAL` y `PAGADO` con su método (`EFECTIVO` / `TRANSFERENCIA` / `TARJETA`),
la **atomicidad** (un pago mayor al saldo no deja pago ni descuenta el saldo, y
un error a mitad de la transacción revierte factura y saldo), el control
decimal (tres facturas de `0.10` dan `0.30`), el recálculo del saldo desde las
facturas, la cartera por vencimiento con sus filtros, el tablero de cuentas por
pagar (deuda total, vencida y por rubro), el DDL compilado para PostgreSQL, los
`CHECK` de la base contra estados y saldos inventados y que las tres tablas
nuevas no necesiten migración de columnas.

Los **reportes en PDF del Módulo 3** se cubren en `tests/test_reportes_pdf.py`
(*21 pruebas*): el generador `app/core/pdf.py` (firma del archivo, tabla `xref`
con el offset **real** de cada objeto, `/Length` de cada contenido —si el stream
miente sobre su largo ningún visor abre el PDF—, paginado con el encabezado de
la tabla repetido, alineación a la derecha de los totales, codificación WinAnsi
de los acentos y degradación de los símbolos que la codificación no tiene), los
dos endpoints (tipo `application/pdf`, `Content-Disposition` con el nombre del
archivo, **404** de una cobertura inexistente, **422** del período inválido y que
las rutas JSON sigan respondiendo igual), el contenido del reporte (la cobertura,
el paciente **con acentos**, el DNI, los importes en formato `$ 15.000,00` y los
estados traducidos al castellano, no el enum) y que los datos duros (fecha, DNI,
importes, estado) entren en **una sola línea** con los anchos reales de las
columnas.


---

## ⚙️ Decisiones técnicas

- **SQLAlchemy 2.0** con tipado `Mapped[...]` / `mapped_column`.
- **fechas UTC "naive"** (ver `app/core/datetime_utils.py`) para un
  comportamiento idéntico en SQLite y PostgreSQL.
- **Excepciones de dominio** (`AppError`) traducidas a HTTP por un manejador
  global, manteniendo los endpoints limpios.
- **Portabilidad** `Enum(native_enum=False)`: usa `VARCHAR` en lugar de tipos
  ENUM nativos, válido para SQLite y PostgreSQL (sin `CREATE TYPE` al migrar de
  motor). Sólo los enums del Módulo 5 agregan `CHECK` (`create_constraint=True`);
  en los demás la validación queda en Pydantic y en el ORM.
- **PostgreSQL**: descomentar `psycopg[binary]` en `requirements.txt` y ajustar
  `DATABASE_URL="postgresql+psycopg://usuario:password@host:5432/db"`.
- **Interfaz web sin build**: HTML + Tailwind por CDN + `fetch` (vanilla JS).
  Evita añadir dependencias (`jinja2`, bundlers) y se sirve directamente con
  `StaticFiles` + `FileResponse`, por lo que los tests siguen usando el mismo
  `app.main:app` sin cambios.
- **Disponibilidad en la base, no en el código**: la agenda semanal se administra
  por API (`disponibilidad_doctores`) y el frontend sólo la consume; el cálculo de
  los bloques vive en `turno_service.horarios_disponibles`, una única
  implementación que usan tanto la API como la vista previa del panel.
  `dia_semana` usa **0 = domingo … 6 = sábado** para coincidir con
  `Date.getDay()` del navegador y no convertir nada en el cliente.
- **CORS explícito** (`CORSMiddleware`) con la lista completa de métodos verbales
  —incluidos `PUT`, `PATCH` y `DELETE`— y orígenes configurables por entorno
  (`CORS_ORIGINS`). La interfaz se sirve desde el mismo origen y no lo necesita,
  pero así la API queda consumible desde otros clientes sin tocar código.
- **Facturación con importes congelados (Módulo 3)**: el cierre de una visita
  guarda en `detalles_movimiento_caja` una **copia** del código, la descripción y
  los importes de cada práctica. Editar el arancel o el catálogo después **no**
  cambia una factura ni una presentación ya emitida (trazabilidad contable), y la
  factura sobrevive a la baja lógica de la práctica.
- **Un solo motor de cálculo**: el cartel del mostrador
  (`POST /turnos/{id}/presupuesto`) y la facturación real
  (`POST /turnos/{id}/facturar`) usan la misma función
  (`facturacion_service._resolver_prestaciones`), así que el importe que ve la
  secretaría antes de confirmar es exactamente el que queda guardado. La ayuda de
  carga (`/turnos/{id}/prestaciones-disponibles`) expone el arancel ya resuelto
  por práctica para que el formulario no tenga que calcular nada.
- **Aritmética decimal para el dinero**: los importes se guardan como `Float`
  (decisión del módulo) pero se suman y redondean a dos decimales con
  `app.core.money` (`Decimal` + `ROUND_HALF_UP`), evitando los típicos
  `0.30000000000000004` en un total de caja.
- **La cuenta corriente es un libro mayor (Módulo 5)**: en vez de un campo
  «debe/haber» editable, cada deuda y cada pago son filas *append-only* de
  `transacciones_cc` (`DEBITO`/`CREDITO`) y el saldo se **recalcula** sumando el
  libro dentro de la misma transacción. Por eso este módulo sí usa
  `NUMERIC(10, 2)` con `Decimal` de punta a punta: acá el centavo es un
  comprobante, no un total de pantalla. El JSON publica números para no romper el
  contrato del panel.
- **Presentación determinística**: el número de presentación del período
  (`PRES-OS3-202611`) se **deriva** de la cobertura y el mes en lugar de guardarse
  en una tabla propia. La presentación se reconstruye desde los movimientos (una
  única fuente de verdad) y el estado de cada orden vive en el propio movimiento
  (`PENDIENTE` → `EN_PROCESO_LIQUIDACION` → `COBRADO` / `DEBITADO_OS`).
- **Cobros y débitos sin editar la factura**: corregir el circuito del dinero se
  hace marcando el cobro (con el importe realmente depositado si difiere) o el
  débito (con el motivo obligatorio) del movimiento, nunca reescribiendo los
  montos: así queda trazado qué pasó con cada orden presentada.
- **Baja lógica vs. configuración**: las prácticas y las coberturas usan borrado
  lógico (`activa`) porque los registros históricos las referencian, mientras que
  el **arancel** (una tabla de precios) se puede borrar y volver a cargar sin
  afectar ninguna liquidación pasada.


