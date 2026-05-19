# AlterVision - Integración de Tráfico y KPIs en Odoo 18

## Descripción

Módulo de integración entre **Odoo 18** y la plataforma **AlterVision** para sincronizar datos de tráfico de personas (conteo de visitantes) en establecimientos y calcular KPIs comerciales cruzados con las ventas de Odoo.

---

## Arquitectura

```
ALTER_VISION/
├── __manifest__.py
├── __init__.py
├── models/
│   ├── alter_vision_config.py        # Configuración API + métodos de sync + crons
│   ├── alter_vision_establishment.py # Maestro de tiendas/establecimientos
│   ├── alter_vision_traffic.py       # Hechos de tráfico horario
│   ├── alter_vision_device_status.py # Estado operativo de dispositivos
│   └── alter_vision_kpi.py           # KPIs calculados (tráfico × ventas)
├── wizards/
│   └── alter_vision_kpi_wizard.py    # Generación masiva de KPIs
├── views/
│   ├── alter_vision_config_views.xml
│   ├── alter_vision_establishment_views.xml
│   ├── alter_vision_traffic_views.xml
│   ├── alter_vision_device_status_views.xml
│   ├── alter_vision_kpi_views.xml
│   └── alter_vision_menus.xml
├── security/
│   ├── alter_vision_security.xml     # Grupos de acceso
│   └── ir.model.access.csv
└── data/
    └── ir_cron_data.xml              # 4 cron jobs programados
```

---

## Autenticación API

La API de AlterVision usa **Basic Authentication**:

```
Base URL: https://api.painelalter.com
Header:   Authorization: Basic <base64(usuario:password)>
```

Configurá las credenciales en **AlterVision → Configuración → Conexión API**.

---

## Endpoints utilizados

| Endpoint | Uso en el módulo |
|---|---|
| `GET /api/establishments` | Sincroniza el maestro de tiendas |
| `GET /api/v2/countPerHour` | Tráfico horario crudo |
| `GET /api/v2/countAdjusted` | Tráfico ajustado (fuente analítica) |
| `GET /api/deviceStatus` | Estado operativo de sensores |

---

## Cron jobs

| Cron | Frecuencia | Método |
|---|---|---|
| Sincronizar Establecimientos | Diario | `cron_sync_establishments()` |
| Sincronizar Tráfico Horario | Cada 2 horas | `cron_sync_traffic()` |
| Reconciliar Tráfico Ajustado | Diario | `cron_sync_adjusted_traffic()` |
| Sincronizar Estado Dispositivos | Cada hora | `cron_sync_device_status()` |

---

## Modelos

### `alter.vision.config`
Configuración de la conexión con la API. Almacena credenciales, tipo de evento por defecto y parámetros de sincronización.

### `alter.vision.establishment`
Maestro de establecimientos sincronizado desde AlterVision. Clave: `alias_id`. Puede vincularse a un `res.partner` de Odoo para cruzar con ventas.

### `alter.vision.traffic`
Fact table de tráfico horario. Diferencia dato **crudo** (`is_adjusted=False`, de `/countPerHour`) de dato **ajustado** (`is_adjusted=True`, de `/countAdjusted`).

Clave única: `(store_alias_id, traffic_date, traffic_hour, event_type, is_adjusted)`

### `alter.vision.device.status`
Estado operativo actual de cada sensor de conteo (`OK` / `NOK`).

### `alter.vision.kpi`
KPIs calculados por establecimiento y período. Combina:
- **Visitantes** → de `alter.vision.traffic`
- **Ventas, transacciones, unidades** → de `account.move` (facturas Odoo)

KPIs calculados automáticamente:
- **Tasa de conversión** = Transacciones / Visitantes × 100
- **ATV** (Ticket promedio) = Ventas $ / Transacciones
- **UPT** (Unidades por transacción) = Unidades / Transacciones
- **Margen bruto** = (Ventas - Costo) / Ventas × 100
- **Venta por visitante** = Ventas $ / Visitantes

---

## Grupos de acceso

| Grupo | Permisos |
|---|---|
| `group_alter_vision_user` | Lectura de establecimientos, tráfico y KPIs |
| `group_alter_vision_manager` | Acceso completo: config, sync, generar KPIs |

---

## Tipos de evento AlterVision

| ID | Descripción |
|---|---|
| 1 | Entrada |
| 2 | Salida |
| 3 | Pasantes |
| 4 | Permanencia |
| 11 | Entrada Ajustada |

El tipo de evento usado como **denominador de conversión** se configura por credencial en el campo `default_event_type`.

---

## Instalación

1. Copiá el módulo a `extra_addons/DINEGMA/ALTER_VISION`
2. Actualizá la lista de módulos en Odoo
3. Instalá **AlterVision - Integración de Tráfico y KPIs**
4. Ir a **AlterVision → Configuración → Conexión API** y cargar credenciales
5. Hacer clic en **Probar Conexión** para validar
6. Ejecutar **Sincronización Completa** para cargar datos iniciales

---

## Dependencias

- `base`
- `mail`
- `sale_management`
- `requests` (librería Python estándar en Odoo)

---

## Notas técnicas

- El campo `alias_id` es el identificador dominante que mapea entre AlterVision y Odoo.
- El tráfico ajustado (`/countAdjusted`) es la **fuente de verdad analítica** recomendada.
- Los KPIs de fidelización y distribución por vendedor deben calcularse íntegramente desde Odoo.
- Para vincular ventas de Odoo a un establecimiento, asociá el `res.partner` correspondiente en el formulario del establecimiento.
