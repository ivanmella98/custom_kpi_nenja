# -*- coding: utf-8 -*-
from odoo import fields, models, api
from odoo.exceptions import ValidationError


class AlterVisionFidelizationTarget(models.Model):
    """
    Gestión de Metas de Fidelización (captación de clientes).
    Un contacto cuenta como fidelizado si cumple con campos mínimos y no es duplicado.
    """
    _name = 'alter.vision.fidelization.target'
    _description = 'Meta de Fidelización AlterVision'
    _rec_name = 'display_name'
    _order = 'date_from desc, establishment_id asc'

    establishment_id = fields.Many2one(
        comodel_name='alter.vision.establishment',
        string='Tienda',
        required=True,
        ondelete='cascade',
        help='Tienda o establecimiento físico asignado para esta meta de fidelización.',
    )
    date_from = fields.Date(
        string='Fecha inicio',
        required=True,
        help='Fecha de inicio del rango de validez de esta meta de fidelización (inclusive).',
    )
    date_to = fields.Date(
        string='Fecha fin',
        required=True,
        help='Fecha de finalización del rango de validez de esta meta de fidelización (inclusive).',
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
        help='Frecuencia o tipo de agrupación temporal para esta meta de fidelización (semanal, mensual o anual).',
    )
    
    target_fidelization = fields.Integer(
        string='Meta de Fidelizados',
        help='Número de nuevos clientes fidelizados (contactos válidos creados) objetivo para el establecimiento en el período.',
    )

    line_ids = fields.One2many(
        comodel_name='alter.vision.fidelization.target.line',
        inverse_name='target_id',
        string='Distribución por Vendedor',
        help='Líneas individuales de asignación porcentual de la meta general de fidelización entre los vendedores del local.',
    )

    @api.constrains('line_ids')
    def _check_percentage_sum(self):
        for rec in self:
            if rec.line_ids:
                total_pct = sum(rec.line_ids.mapped('percentage'))
                from odoo.tools import float_compare
                if float_compare(total_pct, 100.0, precision_digits=2) != 0:
                    raise ValidationError(
                        'La suma de los porcentajes de distribución de fidelización debe ser exactamente 100%%. '
                        'Actualmente tenés asignado un %.2f%%.' % total_pct
                    )

    display_name = fields.Char(
        compute='_compute_display_name',
        store=True,
        help='Nombre representativo que identifica el establecimiento y el período de vigencia de la meta de fidelización.',
    )

    @api.depends('establishment_id', 'date_from', 'date_to')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"FID: {rec.establishment_id.establishment_name} [{rec.date_from} - {rec.date_to}]"

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for rec in self:
            if rec.date_from > rec.date_to:
                raise ValidationError("La fecha inicio no puede ser posterior a la fecha fin.")


class AlterVisionFidelizationTargetLine(models.Model):
    """
    Distribución de la meta de fidelización de la tienda entre los vendedores.
    Cada vendedor recibe un porcentaje de la meta.
    """
    _name = 'alter.vision.fidelization.target.line'
    _description = 'Línea de Meta de Fidelización por Vendedor'

    target_id = fields.Many2one(
        comodel_name='alter.vision.fidelization.target',
        string='Meta Padre',
        ondelete='cascade',
        required=True,
        help='Referencia al registro de meta de fidelización general (padre) asignado a la tienda.',
    )
    user_id = fields.Many2one(
        comodel_name='res.users',
        string='Vendedor',
        required=True,
        help='Vendedor (usuario de Odoo) al que se le asigna la porción de la meta general de fidelización.',
    )
    percentage = fields.Float(
        string='% de Distribución',
        digits=(5, 2),
        default=0.0,
        help='Porcentaje de la meta general de fidelización de la tienda asignado a este vendedor (la suma de todos debe dar 100%).',
    )
    
    calculated_fidelization = fields.Integer(
        string='Meta fidelización asignada',
        compute='_compute_calculated_values',
        store=True,
        help='Cantidad de nuevos contactos/clientes fidelizados asignados como objetivo a este vendedor, calculada según el porcentaje de distribución.',
    )

    @api.depends('percentage', 'target_id.target_fidelization')
    def _compute_calculated_values(self):
        for line in self:
            line.calculated_fidelization = int(line.target_id.target_fidelization * (line.percentage / 100.0))
