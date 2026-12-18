"""Esquemas Pydantic para el flujo de WhatsApp (webhook y recordatorios)."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import EstadoTurno, EstadoWhatsApp

# ---------------------------------------------------------------------------
# Payload entrante del webhook (WAHA - WhatsApp HTTP API)
# ---------------------------------------------------------------------------


class WAHAKeyPayload(BaseModel):
    """``payload._data.key``: los JID internos que arma whatsmeow.

    WhatsApp puede entregar el chat con un identificador de privacidad
    (``@lid``) en lugar del número del paciente. Cuando eso pasa, el teléfono
    real viene en ``remoteJidAlt`` y, según la versión de WAHA y el tipo de
    chat, también en ``senderPn`` o ``participantAlt``, siempre con el formato
    ``549...@s.whatsapp.net``.
    """

    model_config = ConfigDict(extra="ignore")

    remote_jid_alt: Optional[str] = Field(default=None, alias="remoteJidAlt")
    sender_pn: Optional[str] = Field(default=None, alias="senderPn")
    participant_alt: Optional[str] = Field(default=None, alias="participantAlt")


class WAHAMessageData(BaseModel):
    """``payload._data``: estructura cruda del mensaje que agrega WAHA.

    Se modela sólo lo que necesita el webhook (la clave con los JID) y el resto
    se ignora: WAHA agrega ahí decenas de campos internos de whatsmeow.
    """

    model_config = ConfigDict(extra="ignore")

    key: Optional[WAHAKeyPayload] = None


class WAHAMessagePayload(BaseModel):
    """Mensaje dentro del campo ``payload`` del evento de WAHA."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: Optional[str] = Field(default=None, description="ID del mensaje en WhatsApp")
    from_: Optional[str] = Field(
        default=None, alias="from", description="Remitente, p. ej. '549...@c.us'"
    )
    to: Optional[str] = None
    body: Optional[str] = Field(
        default=None, description="Texto que escribió el paciente"
    )
    from_me: bool = Field(
        default=False, alias="fromMe", description="True si lo envió el consultorio"
    )
    timestamp: Optional[int | str] = None
    type: Optional[str] = None
    raw_data: Optional[WAHAMessageData] = Field(
        default=None,
        alias="_data",
        description=(
            "Datos crudos de whatsmeow; 'key.remoteJidAlt' trae el número real "
            "del paciente cuando el remitente llega como '@lid'."
        ),
    )


class WAHAWebhookPayload(BaseModel):
    """Evento que WAHA envía al webhook configurado."""

    model_config = ConfigDict(extra="ignore")

    event: Optional[str] = Field(
        default=None, description="'message' para mensajes entrantes"
    )
    session: Optional[str] = None
    payload: Optional[WAHAMessagePayload] = None


# Alias histórico: el resto del proyecto importa este nombre.
WhatsAppWebhookPayload = WAHAWebhookPayload


# ---------------------------------------------------------------------------
# Esquemas de salida
# ---------------------------------------------------------------------------


class WebhookProcesadoResponse(BaseModel):
    """Resultado del procesamiento de un webhook entrante de WhatsApp.

    El mismo endpoint atiende dos tipos de mensaje y el campo ``tipo`` dice cuál
    se procesó:

    * ``BOTON`` — respuesta a un recordatorio (**Confirmar** / **Cancelar**): se
      devuelve el turno actualizado (``turno_id``, ``estado_turno``,
      ``estado_whatsapp``, ``boton``).
    * ``BOT`` — mensaje de **texto libre** del paciente: lo contesta el FAQ Bot
      (``app.services.whatsapp_bot_service``) y se devuelve la ``opcion``
      detectada, el ``respuesta`` enviado y el ``mensaje_id_saliente`` de WAHA.
      ``atencion_manual`` queda en ``True`` cuando la opción elegida deriva a una
      secretaria: no hay respuesta automática y lo tiene que atender una
      persona.
    * ``IGNORADO`` — mensaje que el bot descarta **en silencio** (fromMe, grupo,
      evento que no es de un paciente o texto/tecla fuera del menú): no se envía
      nada por WhatsApp y se responde 200 para que WAHA no reintente.

    Los campos de cada rama son opcionales para poder tipar las dos respuestas
    con un único modelo (retrocompatible con el contrato anterior del webhook).
    """

    status: str = "ok"
    tipo: Literal["CONFIRMACION", "BOT", "IGNORADO", "BOTON"] = Field(
        default="BOT",
        description=(
            "Tipo de mensaje procesado: 'CONFIRMACION' (1/si o 2/no), 'BOT' "
            "(menú o respuesta), 'IGNORADO' (fromMe, grupo, otro evento o "
            "mensaje fuera del menú que el bot ignora en silencio)"
        ),
    )

    # --- Rama 1: confirmación/cancelación de un recordatorio ---
    turno_id: Optional[int] = None
    mensaje_id_contextual: Optional[str] = None
    boton: Optional[str] = Field(
        default=None, description="Compatibilidad: 'confirmar_turno' o 'cancelar_turno'"
    )
    estado_turno: Optional[EstadoTurno] = None
    estado_whatsapp: Optional[EstadoWhatsApp] = None

    # --- Rama 2: diálogo del FAQ Bot ---
    telefono: Optional[str] = None
    opcion: Optional[str] = None
    respuesta: Optional[str] = None
    mensaje_id_saliente: Optional[str] = None
    atencion_manual: bool = Field(
        default=False,
        description=(
            "True cuando una opción del menú deriva a una secretaria (no hubo "
            "respuesta automática)"
        ),
    )

    # --- Común a las dos ramas ---
    mensaje_id_entrante: Optional[str] = None


class RespuestaBot(BaseModel):
    """Resultado del FAQ Bot para un mensaje entrante de texto.

    Lo devuelve ``whatsapp_bot_service.responder_mensaje`` y sirve tanto para el
    webhook como para invocar el bot a mano (pruebas, consola, scripts).
    """

    telefono: str
    texto_entrante: str
    tipo: Literal[
        "MENU",
        "PRECIO",
        "OBRAS_SOCIALES",
        "UBICACION",
        "TEXTO",
        "MANUAL",
        "CONFIRMACION",
        "CANCELACION",
        "CONFIRMACION_PENDIENTE",
        "IGNORADO",
    ]
    opcion: Optional[str] = Field(
        default=None, description="Opción del menú detectada ('1'..'4'), si hubo"
    )
    respuesta: Optional[str] = Field(
        default=None, description="Texto enviado al paciente; None si requiere atención manual"
    )
    mensaje_id_saliente: Optional[str] = Field(
        default=None, description="ID devuelto por WAHA (o 'waha.SIMULADO...')"
    )
    atencion_manual: bool = Field(
        default=False, description="True cuando no hubo respuesta automática"
    )
    turno_id: Optional[int] = Field(
        default=None, description="Turno confirmado/cancelado, si aplica"
    )
    estado_turno: Optional[EstadoTurno] = None
    estado_whatsapp: Optional[EstadoWhatsApp] = None


class RecordatorioEnviado(BaseModel):
    """Detalle del envío de un recordatorio individual."""

    turno_id: int
    telefono: str
    doctor: str
    fecha_hora_inicio: str
    resultado: str = Field(
        ...,
        description=(
            "Resultado del envío: 'ENVIADO' (WAHA aceptó el mensaje), 'FALLIDO' "
            "(WAHA o la red devolvieron un error) o 'SIN_TELEFONO' (el paciente "
            "no tiene un número utilizable)."
        ),
    )
    whatsapp_mensaje_id: Optional[str] = None
    simulado: bool = Field(
        default=False,
        description=(
            "True cuando el servidor no tiene credenciales de WAHA: el mensaje "
            "NO salió y sólo se registró el envío simulado."
        ),
    )
    error: Optional[str] = None


class RecordatorioResultado(BaseModel):
    """Resumen de la ejecución de la tarea programada de recordatorios."""

    fecha_objetivo: str
    dias_antelacion: int
    evaluados: int
    enviados: int
    fallidos: int
    detalles: List[RecordatorioEnviado] = Field(default_factory=list)


class RecordatorioPendiente(BaseModel):
    """Recordatorio pendiente listo para enviar por enlace Click-to-Chat.

    Es el ítem que consume la pestaña *Recordatorios Pendientes* del panel: trae
    los datos del turno, el mensaje ya redactado y el enlace oficial de WhatsApp
    (``https://wa.me/<telefono>?text=<mensaje>``) con el texto codificado
    (URL Encoding), de modo que la secretaría sólo deba pulsar el botón verde.
    """

    turno_id: int
    paciente_id: int
    paciente: str
    doctor: str
    telefono: str = Field(..., description="Teléfono tal como está registrado")
    telefono_whatsapp: str = Field(
        ...,
        description=(
            "Sólo dígitos y con código de país, en el formato que exige wa.me "
            "(por ejemplo '5491122334455'). Cadena vacía si no hay teléfono."
        ),
    )
    fecha_hora_inicio: datetime
    fecha_hora_fin: datetime
    estado_turno: EstadoTurno
    estado_whatsapp: EstadoWhatsApp
    dias_restantes: int = Field(
        ..., description="Días que faltan para el turno (0 = es hoy)"
    )
    mensaje: str = Field(..., description="Texto personalizado del recordatorio")
    enlace_whatsapp: str = Field(
        ...,
        description=(
            "URL de Click-to-Chat (wa.me) con el mensaje ya codificado, lista "
            "para abrir en WhatsApp. Cadena vacía si el paciente no tiene un "
            "teléfono válido cargado."
        ),
    )


class RecordatorioMarcado(BaseModel):
    """Resultado de marcar un recordatorio como enviado desde el panel.

    Lo devuelve ``POST /whatsapp/recordatorios-pendientes/{turno_id}/enviado``
    cuando la secretaría manda el mensaje a mano (Click-to-Chat): además de
    dejar el turno en ``ENVIADO``, el teléfono queda esperando la respuesta para
    que el próximo ``1`` / ``si`` o ``2`` / ``no`` del paciente confirme o
    cancele el turno.
    """

    turno_id: int
    estado_turno: EstadoTurno
    estado_whatsapp: EstadoWhatsApp
    confirmacion_pendiente: bool = Field(
        ...,
        description=(
            "True si el teléfono del paciente quedó esperando la confirmación "
            "del turno (sin teléfono válido no hay a quién correlacionar)."
        ),
    )
    whatsapp_mensaje_id: Optional[str] = None
