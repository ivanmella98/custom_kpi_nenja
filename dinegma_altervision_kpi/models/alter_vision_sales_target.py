# -*- coding: utf-8 -*-
from odoo import fields, models, api
from odoo.exceptions import ValidationError


class AlterVisionSalesTarget(models.Model):
    """
    Gestión de Metas Comerciales por tienda y período.
    Incluye distribución porcentual entre vendedores.
    """
    _name = 'alter.vision.sales.target'
    _description = 'Meta de Ventas AlterVision'
    _rec_name = 'display_name'
    _order = 'date_from desc, establishment_id asc'

    establishment_id = fields.Many2one(
        comodel_name='alter.vision.establishment',
        string='Tienda',
        required=True,
        ondelete='cascade',
        help='Tienda o establecimiento físico asignado para esta meta comercial.',
    )
    date_from = fields.Date(
        string='Fecha inicio',
        required=True,
        help='Fecha de inicio del rango de validez de esta meta (inclusive).',
    )
    date_to = fields.Date(
        string='Fecha fin',
        required=True,
        help='Fecha de finalización del rango de validez de esta meta (inclusive).',
    )
    period_type = fields.Selection(
        selection=[
            ('weekly', 'Semanal'),
            ('monthly', 'Mensual'),
            ('yearly', 'Anual'),
        ],
        string='Tipo de período',
        required=True,
        default='monthly',
        help='Frecuencia o tipo de agrupación temporal para esta meta (semanal, mensual o anual).',
    )
    
    # Metas de la tienda
    target_sales = fields.Float(
        string='Meta de ventas ($)',
        digits=(16, 2),
        help='Monto neto de ventas totales (facturación sin impuestos) estipulado como objetivo para la tienda.',
    )
    target_atv = fields.Float(
        string='Meta Ticket Promedio (ATV)',
        digits=(16, 2),
        help='Valor monetario promedio de compra por ticket/factura estipulado como objetivo (Average Ticket Value).',
    )
    target_conversion = fields.Float(
        string='Meta Conversión (%)',
        digits=(5, 2),
        help='Porcentaje del total de visitantes que ingresan y que se espera terminen realizando una compra (Tasa de conversión objetivo).',
    )
    target_upt = fields.Float(
        string='Meta Unidades/Ticket (UPT)',
        digits=(5, 2),
        help='Cantidad de productos físicos promedio que se espera vender por cada transacción (Units Per Transaction).',
    )

    line_ids = fields.One2many(
        comodel_name='alter.vision.sales.target.line',
        inverse_name='target_id',
        string='Distribución por Vendedor',
        help='Líneas individuales de asignación porcentual de la meta general entre los vendedores del local.',
    )

    @api.constrains('line_ids')
    def _check_percentage_sum(self):
        for rec in self:
            if rec.line_ids:
                total_pct = sum(rec.line_ids.mapped('percentage'))
                from odoo.tools import float_compare
                if float_compare(total_pct, 100.0, precision_digits=2) != 0:
                    raise ValidationError(
                        'La suma de los porcentajes de distribución de ventas debe ser exactamente 100%%. '
                        'Actualmente tenés asignado un %.2f%%.' % total_pct
                    )

    display_name = fields.Char(
        compute='_compute_display_name',
        store=True,
        help='Nombre representativo que identifica el establecimiento y el período de vigencia de la meta comercial.',
    )

    @api.depends('establishment_id', 'date_from', 'date_to')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.establishment_id.establishment_name} [{rec.date_from} - {rec.date_to}]"

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from > rec.date_to:
                raise ValidationError("La fecha inicio no puede ser posterior a la fecha fin.")


class AlterVisionSalesTargetLine(models.Model):
    """
    Distribución de la meta de la tienda entre los vendedores.
    Cada vendedor recibe un porcentaje de la meta.
    """
    _name = 'alter.vision.sales.target.line'
    _description = 'Línea de Meta por Vendedor'

    target_id = fields.Many2one(
        comodel_name='alter.vision.sales.target',
        string='Meta Padre',
        ondelete='cascade',
        required=True,
        help='Referencia al registro de meta comercial general (padre) asignado a la tienda.',
    )
    user_id = fields.Many2one(
        comodel_name='res.users',
        string='Vendedor',
        required=True,
        help='Vendedor (usuario de Odoo) al que se le asigna la porción de la meta general.',
    )
    percentage = fields.Float(
        string='% de Distribución',
        digits=(5, 2),
        default=0.0,
        help='Porcentaje de la meta general de la tienda asignado a este vendedor (la suma de todos debe dar 100%).',
    )
    
    # Valores calculados en base al porcentaje para referencia visual
    calculated_sales = fields.Float(
        string='Meta ventas asignada',
        compute='_compute_calculated_values',
        store=True,
        help='Valor neto en dinero ($) de la meta de ventas asignada a este vendedor, calculada según el porcentaje de distribución.',
    )

    @api.depends('percentage', 'target_id.target_sales')
    def _compute_calculated_values(self):
        for line in self:
            line.calculated_sales = line.target_id.target_sales * (line.percentage / 100.0)
