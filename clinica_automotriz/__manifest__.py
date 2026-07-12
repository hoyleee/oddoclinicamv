{
    'name': 'Diagnósticos',
    'version': '1.1',
    'category': 'Clinica Mv/diagnosticos',
    'summary': 'Gestión de reportes de diagnóstico vehicular ',
    'depends': ['base', 'mail', 'fleet','sale'],
    'data': [
        'security/security_groups.xml',
        'security/ir.model.access.csv',  # <-- Obligatorio primero en Odoo 19
        'data/automotive_data.xml',
        'reports/diagnosis_report.xml',           # <-- Registro del reporte primero
        'reports/diagnosis_report_template.xml',
        'views/diagnosis_views.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}