# -*- coding: utf-8 -*-
import base64
import logging
import requests

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

ALTERVISION_API_BASE = 'https://api.painelalter.com'


class AlterVisionConfig(models.Model):
    """
    Configuración de conexión con la API de AlterVision.
    Almacena credenciales y parámetros globales de integración.
    """
    _name = 'alter.vision.config'
    _description = 'Configuración AlterVision'
    _rec_name = 'name'

    name = fields.Char(
        string='Nombre de configuración',
        required=True,
        default='AlterVision Principal',
        help='Nombre identificativo para este registro de configuración (ej: AlterVision Principal).',
    )
    username = fields.Char(
        string='Usuario API',
        required=True,
        help='Nombre de usuario proporcionado por el equipo de AlterVision para autenticar las peticiones a la API.',
    )
    password = fields.Char(
        string='Contraseña API',
        required=True,
        help='Contraseña o clave secreta proporcionada por AlterVision para autenticar el acceso.',
    )
    active = fields.Boolean(
        string='Activo',
        default=True,
        help='Indica si esta configuración está activa para ser utilizada en los procesos automáticos de sincronización.',
    )
    base_url = fields.Char(
        string='URL Base API',
        default=ALTERVISION_API_BASE,
        required=True,
        help='Dirección base del servidor de la API de AlterVision a la cual realizar las peticiones HTTP.',
    )
    last_sync_establishments = fields.Datetime(
        string='Última sincronización de establecimientos',
        readonly=True,
        help='Fecha y hora en la que se realizó la última sincronización del maestro de establecimientos.',
    )
    last_sync_traffic = fields.Datetime(
        string='Última sincronización de tráfico',
        readonly=True,
        help='Fecha y hora en la que se completó con éxito la última descarga de registros de tráfico (horario o diario).',
    )
    traffic_sync_days_back = fields.Integer(
        string='Días hacia atrás para sincronizar tráfico',
        default=7,
        help='Número de días históricos hacia atrás que se consultarán en la API en cada ejecución para actualizar datos de tráfico.',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Sin verificar'),
            ('connected', 'Conectado'),
            ('error', 'Error'),
        ],
        string='Estado de conexión',
        default='draft',
        readonly=True,
        help='Estado actual de la conexión con el servidor (Sin verificar, Conectado con éxito o Error de credenciales/red).',
    )
    connection_error = fields.Text(
        string='Detalle del error',
        readonly=True,
        help='Mensaje técnico con el detalle del último error ocurrido al intentar realizar el test de conexión con el servidor de AlterVision.',
    )

    _sql_constraints = [
        ('name_unique', 'UNIQUE(name)', 'Ya existe una configuración con ese nombre.'),
    ]

    def _get_auth_header(self):
        """Construye el header de autenticación Basic Auth codificado en Base64."""
        self.ensure_one()
        credentials = f'{self.username}:{self.password}'
        encoded = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
        return {
            'Authorization': f'Basic {encoded}',
            'Content-Type': 'application/json',
        }

    def _make_request(self, endpoint, params=None):
        """
        Realiza una petición GET a la API de AlterVision.
        :param endpoint: ruta relativa del endpoint (ej. '/api/establishments')
        :param params: diccionario de query params opcionales
        :return: JSON de respuesta o lanza excepción
        """
        self.ensure_one()
        url = f'{self.base_url.rstrip("/")}{endpoint}'
        headers = self._get_auth_header()
        try:
            response = requests.get(url, headers=headers, params=params, timeout=60)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError as e:
            _logger.error('AlterVision - Error de conexión a %s: %s', url, str(e))
            raise UserError(_('No se pudo conectar a la API de AlterVision. Verifique la URL y la conexión a internet.\n%s') % str(e))
        except requests.exceptions.Timeout:
            _logger.error('AlterVision - Timeout en %s', url)
            raise UserError(_('Timeout al conectar con la API de AlterVision.'))
        except requests.exceptions.HTTPError as e:
            _logger.error('AlterVision - Error HTTP en %s: %s', url, str(e))
            raise UserError(_('Error HTTP al consultar la API de AlterVision: %s') % str(e))
        except ValueError as e:
            _logger.error('AlterVision - Error al parsear JSON de %s: %s', url, str(e))
            raise UserError(_('Respuesta inválida de la API de AlterVision (no es JSON válido).'))

    def action_test_connection(self):
        """Prueba la conexión con la API de AlterVision."""
        self.ensure_one()
        try:
            data = self._make_request('/api/establishments')
            if isinstance(data, list):
                self.write({
                    'state': 'connected',
                    'connection_error': False,
                })
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Conexión exitosa'),
                        'message': _('Se encontraron %d establecimientos en AlterVision.') % len(data),
                        'type': 'success',
                        'sticky': False,
                    },
                }
            else:
                self.write({'state': 'error', 'connection_error': str(data)})
                raise UserError(_('Respuesta inesperada de la API.'))
        except UserError as e:
            self.write({'state': 'error', 'connection_error': str(e)})
            raise

    def action_sync_all(self):
        """Ejecuta la sincronización completa: establecimientos + tráfico + dispositivos."""
        self.ensure_one()
        self.action_sync_establishments()
        self.action_sync_traffic()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Sincronización completada'),
                'message': _('Establecimientos, tráfico y estado de dispositivos sincronizados.'),
                'type': 'success',
                'sticky': False,
            },
        }

    def action_sync_establishments(self):
        """Sincroniza el maestro de establecimientos desde AlterVision."""
        self.ensure_one()
        Establishment = self.env['alter.vision.establishment']
        data = self._make_request('/api/establishments')
        count = 0
        for item in (data or []):
            alias_id = item.get('alias_id') or item.get('alias')
            if not alias_id:
                continue
            existing = Establishment.search([('alias_id', '=', str(alias_id))], limit=1)
            vals = {
                'alias_id': str(alias_id),
                'establishment_name': item.get('establishment_name', ''),
                'address': item.get('address', ''),
                'country_code': item.get('country', ''),
                'state_code': item.get('state', ''),
                'latitude': item.get('latitude', 0.0),
                'longitude': item.get('longitude', 0.0),
                'timezone': item.get('timezone', ''),
                'market_segment': item.get('marketSegment', ''),
                'company_name': item.get('company_name', ''),
                'tags_raw': ', '.join(item.get('tags', [])),
                'has_device_active': bool(item.get('hasDeviceActive', True)),
            }
            if existing:
                existing.write(vals)
            else:
                Establishment.create(vals)
            count += 1
        self.write({'last_sync_establishments': fields.Datetime.now()})
        _logger.info('AlterVision - %d establecimientos sincronizados.', count)
        return count

    def action_sync_traffic(self):
        """Sincroniza el tráfico horario desde AlterVision."""
        self.ensure_one()
        from datetime import date, timedelta
        import json

        Traffic = self.env['alter.vision.traffic']
        days_back = self.traffic_sync_days_back or 7
        date_end = date.today()
        date_begin = date_end - timedelta(days=days_back)

        params = {
            'dateBegin': date_begin.strftime('%Y-%m-%d'),
            'dateEnd': date_end.strftime('%Y-%m-%d'),
            'eventType': '1',
        }
        data = self._make_request('/api/v2/countPerHour', params=params)

        count_new = 0
        count_updated = 0
        for item in (data or []):
            store_id = str(item.get('store_identifier', ''))
            day = item.get('day', '')
            hour = item.get('hour', 0)
            traffic_count = item.get('count', 0)
            api_event_type = str(item.get('eventType') or item.get('event_type') or '1')
            if not store_id or not day:
                continue

            establishment = self.env['alter.vision.establishment'].search(
                [('alias_id', '=', store_id)], limit=1
            )

            domain = [
                ('store_alias_id', '=', store_id),
                ('traffic_date', '=', day),
                ('traffic_hour', '=', hour),
                ('event_type', '=', api_event_type),
                ('is_adjusted', '=', False),
            ]
            existing = Traffic.search(domain, limit=1)
            vals = {
                'store_alias_id': store_id,
                'establishment_id': establishment.id if establishment else False,
                'traffic_date': day,
                'traffic_hour': hour,
                'count': traffic_count,
                'event_type': api_event_type,
                'is_adjusted': False,
                'source_endpoint': '/api/v2/countPerHour',
                'raw_json_response': json.dumps(item, indent=2),
            }
            if existing:
                existing.write({
                    'count': traffic_count,
                    'raw_json_response': json.dumps(item, indent=2),
                })
                count_updated += 1
            else:
                Traffic.create(vals)
                count_new += 1

        self.write({'last_sync_traffic': fields.Datetime.now()})
        _logger.info(
            'AlterVision - Tráfico sincronizado: %d nuevos, %d actualizados.',
            count_new, count_updated
        )
        return count_new + count_updated

    def action_sync_adjusted_traffic(self):
        """Sincroniza el tráfico ajustado (fuente de verdad analítica)."""
        self.ensure_one()
        from datetime import date, timedelta

        Traffic = self.env['alter.vision.traffic']
        days_back = self.traffic_sync_days_back or 7
        date_end = date.today()
        date_begin = date_end - timedelta(days=days_back)

        params = {
            'dateBegin': date_begin.strftime('%Y-%m-%d'),
            'dateEnd': date_end.strftime('%Y-%m-%d'),
            'eventType': '1',
            'groupBy': 'day',
        }
        data = self._make_request('/api/v2/countAdjusted', params=params)

        # Respuesta: {"2021-05-01": {"alias_id": count, ...}, ...}
        count_new = 0
        count_updated = 0
        if isinstance(data, dict):
            for day, stores_data in data.items():
                if not isinstance(stores_data, dict):
                    continue
                for store_id, traffic_count in stores_data.items():
                    establishment = self.env['alter.vision.establishment'].search(
                        [('alias_id', '=', str(store_id))], limit=1
                    )
                    domain = [
                        ('store_alias_id', '=', str(store_id)),
                        ('traffic_date', '=', day),
                        ('traffic_hour', '=', -1),
                        ('event_type', '=', '1'),
                        ('is_adjusted', '=', True),
                    ]
                    existing = Traffic.search(domain, limit=1)
                    vals = {
                        'store_alias_id': str(store_id),
                        'establishment_id': establishment.id if establishment else False,
                        'traffic_date': day,
                        'traffic_hour': -1,  # -1 indica agregado del día
                        'count': traffic_count,
                        'event_type': '1',
                        'is_adjusted': True,
                        'source_endpoint': '/api/v2/countAdjusted',
                        'raw_json_response': json.dumps({store_id: traffic_count}, indent=2),
                    }
                    if existing:
                        existing.write({
                            'count': traffic_count,
                            'raw_json_response': json.dumps({store_id: traffic_count}, indent=2),
                        })
                        count_updated += 1
                    else:
                        Traffic.create(vals)
                        count_new += 1

        self.write({'last_sync_traffic': fields.Datetime.now()})
        _logger.info(
            'AlterVision - Tráfico ajustado sincronizado: %d nuevos, %d actualizados.',
            count_new, count_updated
        )
        return count_new + count_updated


    # ─── Métodos invocados por cron ───────────────────────────────────────────

    @api.model
    def cron_sync_establishments(self):
        """Cron: sincroniza maestro de establecimientos."""
        configs = self.search([('active', '=', True), ('state', '!=', 'error')])
        for config in configs:
            try:
                config.action_sync_establishments()
            except Exception as e:
                _logger.error('AlterVision cron_sync_establishments error: %s', str(e))

    @api.model
    def cron_sync_traffic(self):
        """Cron: sincroniza tráfico horario."""
        configs = self.search([('active', '=', True), ('state', '!=', 'error')])
        for config in configs:
            try:
                config.action_sync_traffic()
            except Exception as e:
                _logger.error('AlterVision cron_sync_traffic error: %s', str(e))

    @api.model
    def cron_sync_adjusted_traffic(self):
        """Cron: sincroniza tráfico ajustado (reconciliación)."""
        configs = self.search([('active', '=', True), ('state', '!=', 'error')])
        for config in configs:
            try:
                config.action_sync_adjusted_traffic()
            except Exception as e:
                _logger.error('AlterVision cron_sync_adjusted_traffic error: %s', str(e))

