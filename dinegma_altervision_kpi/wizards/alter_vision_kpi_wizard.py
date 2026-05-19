# -*- coding: utf-8 -*-
from odoo import fields, models, api
from odoo.exceptions import UserError
from datetime import timedelta


class AlterVisionKpiWizard(models.TransientModel):
    """
    Wizard para generar KPIs masivamente para un rango de fechas
    y un conjunto de establecimientos.
    """
    _name = 'alter.vision.kpi.wizard'
    _description = 'Wizard - Generar KPIs AlterVision'

    date_from = fields.Date(
        string='Fecha desde',
        required=True,
        default=lambda self: fields.Date.today().replace(day=1),
    )
    date_to = fields.Date(
        string='Fecha hasta',
        required=True,
        default=fields.Date.today,
    )
    period_type = fields.Selection(
        selection=[
            ('weekly', 'Semanal'),
            ('monthly', 'Mensual'),
            ('yearly', 'Anual'),
        ],
        string='Agrupación',
        default='monthly',
        required=True,
    )
    establishment_ids = fields.Many2many(
        comodel_name='alter.vision.establishment',
        string='Establecimientos',
        help='Deje vacío para generar para todos los establecimientos activos.',
    )
    overwrite_existing = fields.Boolean(
        string='Sobreescribir KPIs existentes',
        default=False,
    )

    def action_generate_kpis(self):
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError('La fecha desde debe ser anterior o igual a la fecha hasta.')

        establishments = self.establishment_ids or self.env['alter.vision.establishment'].search(
            [('active', '=', True)]
        )
        if not establishments:
            raise UserError('No hay establecimientos activos para generar KPIs.')

        # Construir lista de períodos
        periods = self._get_periods()

        KPI = self.env['alter.vision.kpi']
        created = 0
        updated = 0

        for est in establishments:
            for (pdate_from, pdate_to) in periods:
                domain = [
                    ('establishment_id', '=', est.id),
                    ('date_from', '=', pdate_from),
                    ('date_to', '=', pdate_to),
                    ('period_type', '=', self.period_type),
                    ('seller_id', '=', False), # Por defecto el wizard genera los globales de tienda
                ]
                existing = KPI.search(domain, limit=1)
                if existing and not self.overwrite_existing:
                    continue

                vals = {
                    'establishment_id': est.id,
                    'date_from': pdate_from,
                    'date_to': pdate_to,
                    'period_type': self.period_type,
                }
                if existing:
                    existing.write(vals)
                    kpi_rec = existing
                    updated += 1
                else:
                    kpi_rec = KPI.create(vals)
                    created += 1

                # Calcular métricas automáticamente utilizando el método correcto
                kpi_rec.action_recalculate_metrics()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'KPIs generados',
                'message': f'{created} creados, {updated} actualizados.',
                'type': 'success',
                'sticky': False,
            },
        }

    def _get_periods(self):
        """Genera la lista de tuplas (date_from, date_to) según el tipo de período."""
        periods = []
        current = self.date_from

        if self.period_type == 'weekly':
            # Empezar en el lunes de la semana de current
            start = current - timedelta(days=current.weekday())
            while start <= self.date_to:
                end = min(start + timedelta(days=6), self.date_to)
                periods.append((start, end))
                start += timedelta(weeks=1)

        elif self.period_type == 'monthly':
            while current <= self.date_to:
                month_start = current.replace(day=1)
                # Último día del mes
                if current.month == 12:
                    month_end = current.replace(day=31)
                else:
                    month_end = (current.replace(month=current.month + 1, day=1) - timedelta(days=1))
                month_end = min(month_end, self.date_to)
                periods.append((month_start, month_end))
                # Avanzar al siguiente mes
                if current.month == 12:
                    current = current.replace(year=current.year + 1, month=1, day=1)
                else:
                    current = current.replace(month=current.month + 1, day=1)

        elif self.period_type == 'yearly':
            while current <= self.date_to:
                year_start = current.replace(month=1, day=1)
                year_end = current.replace(month=12, day=31)
                year_end = min(year_end, self.date_to)
                periods.append((year_start, year_end))
                # Avanzar al siguiente año
                current = current.replace(year=current.year + 1, month=1, day=1)

        return periods
