from odoo import models, fields, api

class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    # El modelo nativo ya tiene: name, license_plate, model_id, brand_id, color, chassis_number, etc.
    # Si quieres, puedes agregar campos nuevos para tu taller aquí:
    tipo_motor = fields.Char(string="Tipo de Motor")
    license_plate=fields.Char(string='Matricula', required=True)

class AutomotiveDiagnosis(models.Model):
    _name = 'automotive.diagnosis'
    _description = 'Reporte de Diagnóstico Vehicular'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Folio', required=True, copy=False, readonly=True, default='Nuevo')
    partner_id = fields.Many2one('res.partner', string='Cliente', required=True, tracking=True)
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehículo', required=True, tracking=True)
    
    # Campo relacionado directo de la flota (se llena solo)
    license_plate = fields.Char(string='Placa / Matrícula', related='vehicle_id.license_plate', store=True, readonly=False)
    
    mileage = fields.Integer(string='Kilometraje de Entrada', tracking=True)
    date = fields.Date(string='Fecha', default=fields.Date.context_today, tracking=True)
    mechanic_id = fields.Many2one('res.users', string='Mecánico', default=lambda self: self.env.user, tracking=True)
    
    line_ids = fields.One2many('automotive.diagnosis.line', 'diagnosis_id', string='Puntos Evaluados')
    conclusion = fields.Text(string='Conclusión General')
    state = fields.Selection([
        ('draft', 'Borrador'),
        ('done', 'Finalizado')
    ], string='Estado', default='draft', tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nuevo') == 'Nuevo':
                vals['name'] = self.env['ir.sequence'].next_by_code('automotive.diagnosis') or 'DIAG-%s' % fields.Date.today()
        return super().create(vals_list)
    def action_draft(self):
        for rec in self:
            rec.state = 'draft'
    
    def action_done(self):
        for rec in self:
            rec.state = 'done'
            # Actualiza el odómetro en el módulo de flotas automáticamente si aumentó
            if rec.vehicle_id and rec.mileage > rec.vehicle_id.odometer:
                self.env['fleet.vehicle.odometer'].create({
                    'vehicle_id': rec.vehicle_id.id,
                    'value': rec.mileage,
                    'date': rec.date,
                })

class AutomotiveSystem(models.Model):
    _name = 'automotive.system'
    _description = 'Sistemas del Vehículo'
    
    name = fields.Char(string='Nombre del Sistema', required=True) # Ej. Sistema de Frenos, Aire Acondicionado
    description = fields.Char(string='Descripción / Notas internas')


# --- NUEVO: Modelo para el Catálogo de Estados Personalizables ---
class AutomotiveStatus(models.Model):
    _name = 'automotive.status'
    _description = 'Estados de Evaluación'
    
    name = fields.Char(string='Estados', required=True) # Ej. Óptimo, Desgaste Leve, Reemplazo Urgente
    color_widget = fields.Selection([
        ('success', 'Verde (Correcto)'),
        ('warning', 'Amarillo (Advertencia)'),
        ('danger', 'Rojo (Peligro)'),
        ('info', 'Azul (Informativo)')
    ], string='Color Visual', default='success', required=True)
class AutomotiveDiagnosisLine(models.Model):
    _name = 'automotive.diagnosis.line'
    _description = fields.Text(string="Descripción")
    display_type = fields.Selection(
        selection=[
            ('line_section', "Section"),
            ('line_subsection', "Subsection"),
            ('line_note', "Note"),
        ],
    default=False)
    diagnosis_id = fields.Many2one('automotive.diagnosis', ondelete='cascade')
    system_id = fields.Many2one('automotive.system', string='Sistema', required=True)
    status_id = fields.Many2one('automotive.status', string='Estado', required=True)
    sequence = fields.Integer(string="Sequence", default=10)

    notes = fields.Char(string='Observaciones')