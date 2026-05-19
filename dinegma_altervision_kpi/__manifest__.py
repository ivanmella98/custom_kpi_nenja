# -*- coding: utf-8 -*-
{
    'name': 'AlterVision - Integración de Tráfico y KPIs',
    'version': '18.0.1.0.0',
    'category': '',
    'summary': 'Integración con la API de AlterVision para tráfico de personas y KPIs comerciales',
    'description': """
        Módulo de integración con AlterVision Panel para sincronizar:
        - Maestro de establecimientos (tiendas)
        - Flujo/tráfico horario por establecimiento
        - Estado y uptime de dispositivos de conteo
        - KPIs calculados: tasa de conversión, visitantes vs ventas

        Base URL API: https://api.painelalter.com
        Autenticación: Basic Auth (usuario:password codificado en Base64)
    """,
    'author': 'INGENIO SOLUTIONS',
    'website': '',
    'depends': ['base', 'mail', 'sale_management', 'ks_dashboard_ninja'],
    'data': [
        'security/alter_vision_security.xml',
        'security/ir.model.access.csv',
        'data/ir_cron_data.xml',
        'data/ks_dashboard_kpi_data.xml',
        'views/alter_vision_config_views.xml',
        'views/alter_vision_establishment_views.xml',
        'views/alter_vision_traffic_views.xml',
        'views/alter_vision_sales_target_views.xml',
        'views/alter_vision_fidelization_target_views.xml',
        'views/alter_vision_kpi_views.xml',
        'views/alter_vision_menus.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'LGPL-3',
}
