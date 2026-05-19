# -*- coding: utf-8 -*-
from odoo import fields, models, api
from odoo.exceptions import UserError


class AlterVisionKpi(models.Model):
    """
    Modelo Intermedio de KPIs Centralizados.
    Cruza: Tráfico (AlterVision) + Ventas (Odoo) + Metas (Odoo).
    Agrupación: Tienda, Vendedor y Período.
    """
    _name = 'alter.vision.kpi'
    _description = 'KPI Centralizado'
    _rec_name = 'display_name'
    _order = 'date_from desc, establishment_id asc, seller_id asc'

    establishment_id = fields.Many2one(
        comodel_name='alter.vision.establishment',
        string='Tienda',
        required=True,
        index=True,
        help='Establecimiento físico al que pertenecen estos indicadores de rendimiento.',
    )
    seller_id = fields.Many2one(
        comodel_name='res.users',
        string='Vendedor',
        index=True,
        help='Vendedor específico asignado a este registro de KPI. Si se deja vacío, representa los datos globales acumulados de la tienda.',
    )
    date_from = fields.Date(
        string='Desde',
        required=True,
        help='Fecha de inicio del período que abarca este análisis de KPIs (inclusive).',
    )
    date_to = fields.Date(
        string='Hasta',
        required=True,
        help='Fecha de fin del período que abarca este análisis de KPIs (inclusive).',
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
        help='Frecuencia o tipo de agrupación temporal para este registro de KPI (semanal, mensual o anual).',
    )

    is_locked = fields.Boolean(
        string='Bloqueado / Cerrado',
        default=False,
        help='Congela este registro de KPI para evitar cualquier recálculo futuro, asegurando la inmutabilidad de los datos históricos ya auditados.',
    )

    # ── Datos Reales (Odoo + AlterVision) ──────────────────────────────────
    real_visitors = fields.Integer(
        string='Visitantes Reales',
        help='Cantidad total de personas reales que ingresaron a la tienda durante el período seleccionado.',
    )
    real_transactions = fields.Integer(
        string='Transacciones Reales',
        help='Número total de transacciones de venta reales (facturas publicadas) registradas durante el período.',
    )
    real_sales_amount = fields.Float(
        string='Ventas Reales ($)',
        digits=(16, 2),
        help='Monto total neto de ventas reales facturadas (sin impuestos) durante el período.',
    )
    real_units = fields.Float(
        string='Unidades Vendidas',
        help='Cantidad total de unidades físicas de productos vendidos en las facturas del período.',
    )
    real_cost = fields.Float(
        string='Costo de Ventas',
        help='Costo total de venta de los productos facturados, calculado según el costo estándar de cada producto vendido.',
    )
    real_fidelized = fields.Integer(
        string='Fidelizados Reales',
        help='Cantidad real de nuevos contactos (clientes) creados en Odoo durante el período que cuentan con datos completos de contacto (correo electrónico y teléfono).',
    )

    # ── Metas (Odoo) ───────────────────────────────────────────────────────
    target_sales = fields.Float(
        string='Meta Ventas ($)',
        help='Meta global o individualizada de ventas estipulada para este período y establecimiento.',
    )
    target_fidelization = fields.Integer(
        string='Meta Fidelizados',
        help='Meta estipulada de captación de nuevos clientes fidelizados para este período y establecimiento.',
    )

    # ── KPIs Calculados ────────────────────────────────────────────────────
    sales_compliance_pct = fields.Float(
        string='% Cumplimiento Ventas',
        compute='_compute_kpi_metrics',
        store=True,
        group_operator='avg',
        help='Cálculo: (Ventas Reales / Meta de Ventas). Representa qué porcentaje de la meta estipulada se logró alcanzar.',
    )
    axf_upt = fields.Float(
        string='AxF (Art. por Factura)',
        compute='_compute_kpi_metrics',
        store=True,
        group_operator='avg',
        help='Cálculo: (Unidades Vendidas / Transacciones Reales). También conocido como UPT (Units Per Transaction). Indica el promedio de productos que se lleva cada cliente en una compra.',
    )
    conversion_rate = fields.Float(
        string='Tasa de Conversión (%)',
        compute='_compute_kpi_metrics',
        store=True,
        group_operator='avg',
        help='Cálculo: (Transacciones Reales / Visitantes Reales). Indica qué porcentaje de la gente que entró a la tienda terminó comprando.',
    )
    fidelization_rate = fields.Float(
        string='Tasa de Fidelización (%)',
        compute='_compute_kpi_metrics',
        store=True,
        group_operator='avg',
        help='Cálculo: (Fidelizados Reales / Meta de Fidelizados). Indica el progreso hacia la meta de captura de nuevos clientes válidos.',
    )
    margin_amount = fields.Float(
        string='Margen ($)',
        compute='_compute_kpi_metrics',
        store=True,
        help='Cálculo: (Ventas Reales - Costo de Ventas). Muestra la ganancia bruta en dinero generada por estas ventas.',
    )
    margin_pct = fields.Float(
        string='Margen (%)',
        compute='_compute_kpi_metrics',
        store=True,
        group_operator='avg',
        help='Cálculo: (Margen en $ / Ventas Reales). Representa el porcentaje de rentabilidad directa de las ventas realizadas.',
    )

    display_name = fields.Char(compute='_compute_display_name', store=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super(AlterVisionKpi, self).create(vals_list)
        # Al crear, calculamos métricas por primera vez automáticamente
        records.with_context(skip_recompute_metrics=True).action_recalculate_metrics()
        return records

    def write(self, vals):
        # Ya no auto-recalculamos al guardar, la actualización es estrictamente manual
        # mediante el botón "Recalcular Métricas" para evitar sobrescrituras no deseadas.
        return super(AlterVisionKpi, self).write(vals)

    @api.depends('establishment_id', 'seller_id', 'date_from', 'date_to')
    def _compute_display_name(self):
        for rec in self:
            seller = rec.seller_id.name or 'Global'
            rec.display_name = f"{rec.establishment_id.establishment_name} | {seller} | {rec.date_from}"

    @api.onchange('period_type', 'date_from')
    def _onchange_period_type_date(self):
        """
        Automatiza y corrige los límites de fechas según el período seleccionado.
        Ej: Si es Mensual y eligen 15/05, lo fuerza a 01/05 hasta 31/05.
        """
        if not self.date_from:
            return
            
        from dateutil.relativedelta import relativedelta
        import datetime
        
        if self.period_type == 'monthly':
            self.date_from = self.date_from.replace(day=1)
            self.date_to = self.date_from + relativedelta(months=1, days=-1)
        elif self.period_type == 'yearly':
            self.date_from = self.date_from.replace(month=1, day=1)
            self.date_to = self.date_from + relativedelta(years=1, days=-1)
        elif self.period_type == 'weekly':
            # Lunes de esa semana
            self.date_from = self.date_from - datetime.timedelta(days=self.date_from.weekday())
            self.date_to = self.date_from + datetime.timedelta(days=6)

    @api.depends('real_sales_amount', 'target_sales', 'real_units', 'real_transactions', 
                 'real_visitors', 'real_fidelized', 'target_fidelization', 'real_cost')
    def _compute_kpi_metrics(self):
        for rec in self:
            # % Cumplimiento (Guardado como ratio, ej: 1.0 para 100%)
            rec.sales_compliance_pct = (rec.real_sales_amount / rec.target_sales) if rec.target_sales else 0.0
            
            # AxF / UPT
            rec.axf_upt = (rec.real_units / rec.real_transactions) if rec.real_transactions else 0.0
            
            # Tasa Conversión (Guardado como ratio)
            rec.conversion_rate = (rec.real_transactions / rec.real_visitors) if rec.real_visitors else 0.0
            
            # Tasa Fidelización (Guardado como ratio)
            rec.fidelization_rate = (rec.real_fidelized / rec.target_fidelization) if rec.target_fidelization else 0.0
            
            # Margen (Guardado como ratio)
            rec.margin_amount = rec.real_sales_amount - rec.real_cost
            rec.margin_pct = (rec.margin_amount / rec.real_sales_amount) if rec.real_sales_amount else 0.0

    def action_recalculate_metrics(self):
        """
        Calcula los valores reales buscando en Odoo y AlterVision.
        """
        for rec in self:
            if rec.is_locked:
                continue

            # 1. Tráfico (AlterVision) - Solo si es KPI global de tienda (vendedor=False)
            visitors = 0
            if not rec.seller_id:
                traffic = self.env['alter.vision.traffic'].search([
                    ('establishment_id', '=', rec.establishment_id.id),
                    ('traffic_date', '>=', rec.date_from),
                    ('traffic_date', '<=', rec.date_to),
                    ('event_type', '=', '1'),
                    ('is_adjusted', '=', True),
                ])
                visitors = sum(traffic.mapped('count'))

            # 2. Ventas (Odoo)
            domain = [
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted'),
                ('invoice_date', '>=', rec.date_from),
                ('invoice_date', '<=', rec.date_to),
            ]
            # Si el establecimiento tiene un partner asociado, filtramos por ese partner
            if rec.establishment_id.partner_id:
                domain.append(('partner_id', '=', rec.establishment_id.partner_id.id))
            
            # Si el KPI es por vendedor
            if rec.seller_id:
                domain.append(('invoice_user_id', '=', rec.seller_id.id))

            invoices = self.env['account.move'].search(domain)
            
            transactions = len(invoices)
            sales_amount = sum(invoices.mapped('amount_untaxed'))
            units = 0.0
            cost = 0.0
            for inv in invoices:
                for line in inv.invoice_line_ids:
                    units += line.quantity
                    cost += line.quantity * line.product_id.standard_price

            # 3. Fidelización (Odoo - Nuevos contactos creados en el período)
            # Un contacto cuenta si tiene email/teléfono (ejemplo de "campos requeridos")
            import datetime
            date_from_dt = datetime.datetime.combine(rec.date_from, datetime.time.min)
            date_to_dt = datetime.datetime.combine(rec.date_to, datetime.time.max)
            fidel_domain = [
                ('create_date', '>=', date_from_dt),
                ('create_date', '<=', date_to_dt),
                ('email', '!=', False),
                ('phone', '!=', False),
            ]
            # Podríamos filtrar por comercial asignado si es por vendedor
            if rec.seller_id:
                fidel_domain.append(('user_id', '=', rec.seller_id.id))
            
            fidelized = self.env['res.partner'].search_count(fidel_domain)

            # 4. Metas (Odoo)
            sales_target = 0.0
            fidel_target = 0
            
            # Buscar meta de ventas
            target_rec = self.env['alter.vision.sales.target'].search([
                ('establishment_id', '=', rec.establishment_id.id),
                ('date_from', '<=', rec.date_from),
                ('date_to', '>=', rec.date_to),
                ('period_type', '=', rec.period_type),
            ], limit=1)
            
            if target_rec:
                if rec.seller_id:
                    # Buscar línea de vendedor
                    line = target_rec.line_ids.filtered(lambda l: l.user_id == rec.seller_id)
                    sales_target = target_rec.target_sales * (line.percentage / 100.0) if line else 0.0
                else:
                    sales_target = target_rec.target_sales

            # Buscar meta fidelización
            fidel_rec = self.env['alter.vision.fidelization.target'].search([
                ('establishment_id', '=', rec.establishment_id.id),
                ('date_from', '<=', rec.date_from),
                ('date_to', '>=', rec.date_to),
                ('period_type', '=', rec.period_type),
            ], limit=1)
            if fidel_rec:
                if rec.seller_id:
                    # Buscar línea de vendedor para fidelización
                    line = fidel_rec.line_ids.filtered(lambda l: l.user_id == rec.seller_id)
                    fidel_target = int(fidel_rec.target_fidelization * (line.percentage / 100.0)) if line else 0
                else:
                    fidel_target = fidel_rec.target_fidelization

            rec.write({
                'real_visitors': visitors,
                'real_transactions': transactions,
                'real_sales_amount': sales_amount,
                'real_units': units,
                'real_cost': cost,
                'real_fidelized': fidelized,
                'target_sales': sales_target,
                'target_fidelization': fidel_target,
                'is_locked': True,
            })
