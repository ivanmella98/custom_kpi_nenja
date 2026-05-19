# -*- coding: utf-8 -*-
from odoo import fields, models, api


class AlterVisionEstablishment(models.Model):
    """
    Maestro de Establecimientos sincronizado desde la API de AlterVision.
    Corresponde al endpoint GET /api/establishments.
    """
    _name = 'alter.vision.establishment'
    _description = 'Establecimiento AlterVision'
    _rec_name = 'establishment_name'
    _order = 'establishment_name asc'

    alias_id = fields.Char(
        string='Alias ID',
        required=True,
        index=True,
        help='Identificador único del establecimiento en AlterVision (alias_id).',
    )
    establishment_name = fields.Char(
        string='Nombre del establecimiento',
        required=True,
        help='Nombre comercial o descriptivo asignado al establecimiento físico.',
    )
    address = fields.Char(
        string='Dirección',
        help='Dirección física o ubicación geográfica del establecimiento.',
    )
    country_code = fields.Char(
        string='País (código)',
        size=5,
        help='Código de dos o tres letras correspondiente al país del establecimiento.',
    )
    state_code = fields.Char(
        string='Estado/Provincia (código)',
        size=10,
        help='Código regional del estado o provincia al que pertenece la tienda.',
    )
    latitude = fields.Float(
        string='Latitud',
        digits=(10, 7),
        help='Coordenada geográfica de latitud para ubicar la tienda en un mapa.',
    )
    longitude = fields.Float(
        string='Longitud',
        digits=(10, 7),
        help='Coordenada geográfica de longitud para ubicar la tienda en un mapa.',
    )
    timezone = fields.Char(
        string='Zona horaria',
        help='Zona horaria oficial del establecimiento (ej: America/Sao_Paulo).',
    )
    market_segment = fields.Char(
        string='Segmento de mercado',
        help='Categoría o segmento al que pertenece el establecimiento.',
    )
    company_name = fields.Char(
        string='Empresa',
        help='Nombre de la empresa o grupo corporativo propietario del establecimiento.',
    )
    tags_raw = fields.Char(
        string='Etiquetas',
        help='Etiquetas organizacionales del establecimiento, separadas por coma.',
    )
    has_device_active = fields.Boolean(
        string='Dispositivo activo',
        default=True,
        help='Indica si el establecimiento cuenta con un sensor o dispositivo de conteo activo en este momento.',
    )
    active = fields.Boolean(
        string='Activo',
        default=True,
        help='Indica si el registro de establecimiento está activo o ha sido archivado.',
    )
    # Relación con el partner de Odoo (opcional, para vincular con ventas)
    partner_id = fields.Many2one(
        comodel_name='res.partner',
        string='Contacto Odoo relacionado',
        help='Vincula este establecimiento con un contacto (partner) de Odoo para poder cruzar y calcular sus facturas de ventas.',
    )
    # Campos calculados/resúmenes
    traffic_ids = fields.One2many(
        comodel_name='alter.vision.traffic',
        inverse_name='establishment_id',
        string='Registros de tráfico',
        help='Historial completo de registros de tráfico horario o diario asociados a esta tienda.',
    )
    kpi_ids = fields.One2many(
        comodel_name='alter.vision.kpi',
        inverse_name='establishment_id',
        string='KPIs',
        help='Historial completo de métricas analíticas e indicadores clave de rendimiento (KPIs) de esta tienda.',
    )
    traffic_count = fields.Integer(
        string='Registros de tráfico',
        compute='_compute_traffic_count',
        store=True,
        help='Cantidad total de registros de tráfico actualmente acumulados en la base de datos para este establecimiento.',
    )

    _sql_constraints = [
        ('alias_id_unique', 'UNIQUE(alias_id)', 'El Alias ID debe ser único.'),
    ]

    @api.depends('traffic_ids')
    def _compute_traffic_count(self):
        for rec in self:
            rec.traffic_count = len(rec.traffic_ids)


    def action_view_traffic(self):
        self.ensure_one()
        return {
            'name': 'Tráfico: ' + self.establishment_name,
            'type': 'ir.actions.act_window',
            'res_model': 'alter.vision.traffic',
            'view_mode': 'list,pivot,graph,form',
            'domain': [('establishment_id', '=', self.id)],
            'context': {'default_establishment_id': self.id},
        }


    def action_view_kpi(self):
        self.ensure_one()
        return {
            'name': 'KPIs: ' + self.establishment_name,
            'type': 'ir.actions.act_window',
            'res_model': 'alter.vision.kpi',
            'view_mode': 'list,pivot,graph,form',
            'domain': [('establishment_id', '=', self.id)],
            'context': {'default_establishment_id': self.id},
        }
