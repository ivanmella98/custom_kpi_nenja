# -*- coding: utf-8 -*-
from odoo import fields, models, api


class AlterVisionTraffic(models.Model):
    """
    Hecho de tráfico horario por establecimiento.
    Almacena los datos de los endpoints:
      - GET /api/v2/countPerHour   → dato crudo horario
      - GET /api/v2/countAdjusted  → dato ajustado (is_adjusted=True)
    """
    _name = 'alter.vision.traffic'
    _description = 'Tráfico horario AlterVision'
    _rec_name = 'display_name'
    _order = 'traffic_date desc, traffic_hour asc'

    store_alias_id = fields.Char(
        string='Alias ID tienda',
        required=True,
        index=True,
        help='Identificador único (alias_id) de la tienda o establecimiento físico en AlterVision.',
    )
    establishment_id = fields.Many2one(
        comodel_name='alter.vision.establishment',
        string='Establecimiento',
        ondelete='set null',
        index=True,
        help='Referencia al registro maestro del establecimiento en Odoo.',
    )
    traffic_date = fields.Date(
        string='Fecha',
        required=True,
        index=True,
        help='Fecha del calendario en la que se registraron los conteos de personas.',
    )
    traffic_hour = fields.Integer(
        string='Hora',
        help='Hora local del establecimiento (0-23). Un valor de -1 indica que es un dato analítico total diario (/countAdjusted).',
    )
    count = fields.Integer(
        string='Conteo de personas',
        help='Cantidad total de personas contabilizadas (entradas/salidas) en este rango de tiempo.',
    )
    event_type = fields.Selection(
        selection=[
            ('1', '1 - Entrada'),
            ('2', '2 - Salida'),
            ('3', '3 - Pasantes'),
            ('4', '4 - Permanencia'),
            ('11', '11 - Entrada Ajustada'),
        ],
        string='Tipo de evento',
        required=True,
        help='Dirección o tipo de sensor del flujo de tráfico (Entrada, Salida, Entrada Ajustada, etc.).',
    )
    is_adjusted = fields.Boolean(
        string='Dato ajustado',
        default=False,
        help='Indica si el registro es una entrada corregida por la API de AlterVision (/countAdjusted), considerada fuente de verdad analítica.',
    )
    source_endpoint = fields.Char(
        string='Endpoint fuente',
        help='Ruta o endpoint de la API de AlterVision del cual se sincronizaron originalmente estos datos.',
    )
    raw_json_response = fields.Text(
        string='JSON Crudo',
        readonly=True,
        help='Payload JSON original devuelto por el servidor de AlterVision en la consulta.',
    )
    display_name = fields.Char(
        string='Nombre',
        compute='_compute_display_name',
        store=True,
        help='Nombre representativo y único de este registro de tráfico para facilidad de lectura en la UI.',
    )

    _sql_constraints = [
        (
            'unique_traffic_record',
            'UNIQUE(store_alias_id, traffic_date, traffic_hour, event_type, is_adjusted)',
            'Ya existe un registro de tráfico para esta tienda, fecha, hora, tipo de evento y ajuste.',
        ),
    ]

    @api.depends('store_alias_id', 'traffic_date', 'traffic_hour', 'is_adjusted')
    def _compute_display_name(self):
        for rec in self:
            hour_label = 'Día completo' if rec.traffic_hour == -1 else f'{rec.traffic_hour:02d}:00'
            adjusted_label = ' [Ajustado]' if rec.is_adjusted else ''
            rec.display_name = f'{rec.store_alias_id} | {rec.traffic_date} | {hour_label}{adjusted_label}'
