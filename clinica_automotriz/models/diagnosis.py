from odoo import models, fields, api
from odoo.exceptions import UserError
import requests

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    diagnosis_id = fields.Many2one(
        'automotive.diagnosis',
        string='Diagnóstico',
        copy=False,
        ondelete='set null',
    )

    @api.constrains('diagnosis_id')
    def _check_diagnosis_link(self):
        for rec in self:
            if rec.diagnosis_id and rec.diagnosis_id.sale_order_id and rec.diagnosis_id.sale_order_id != rec:
                raise UserError('Este diagnóstico ya está vinculado a otra cotización.')

class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    # El modelo nativo ya tiene: name, license_plate, model_id, brand_id, color, chassis_number, etc.
    # Si quieres, puedes agregar campos nuevos para tu taller aquí:
    tipo_motor = fields.Char(string="Tipo de Motor")
    serie=fields.Char(string='Número de Serie')
    license_plate=fields.Char(string='Matricula', required=True)
    model_id = fields.Many2one(
        'fleet.vehicle.model',
        string="Model",
        required=False
    )
    def fetch_vehicle_from_jsonpe(self,token, placa):
        try:
            endpoint = "https://api.json.pe/api/placa"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            request_data = {
                'placa': placa
            }
            response = requests.post(endpoint, json=request_data, headers=headers)


            if response.status_code != 200:
                return {'error': True, 'message': 'Error retrieving placa data'}

            data = response.json().get('data', {})
            return {
                'message': 'ok',
                'error': False,
                'message': 'ok',
                'placa': data.get('placa', ''),
                'marca': data.get('marca', ''),
                'modelo': data.get('modelo', ''),
                'serie': data.get('serie', ''),
                'color': data.get('color', ''),
                'motor': data.get('motor', ''),
                'vin': data.get('vin',''),
                'anio': data.get('anio', ''),
               
            }

        except Exception as e:
            return {'error': True, 'message': str(e)}
    def update_license_plate(self):
        if self.company_id:
           token = self.company_id.token
           vehicle_data = self.fetch_vehicle_from_jsonpe(token, self.license_plate)
           #self.brand_id = self.env['fleet.vehicle.model.brand'].search([('name', 'ilike', vehicle_data.get('marca', ''))], limit=1).id
           #self.model_id = self.env['fleet.vehicle.model'].search([('name', 'ilike', vehicle_data.get('modelo', ''))], limit=1).id
           model_name = (vehicle_data.get('modelo') or '').strip()
           brand_name = (vehicle_data.get('marca') or '').strip()
           brand = self.env['fleet.vehicle.model.brand'].search([('name', '=ilike', brand_name)], limit=1)
           if not brand and brand_name:
                brand = self.env['fleet.vehicle.model.brand'].create({
                'name': brand_name,
                })

           model = self.env['fleet.vehicle.model'].search([('name', '=ilike', model_name)], limit=1)
           model_year=vehicle_data.get('anio', '')
           if not model:
                model = self.env['fleet.vehicle.model'].create({
                    'name': model_name,
                    'brand_id': brand.id,
                    'model_year': model_year,
                })
           self.model_id = model.id
           self.license_plate = vehicle_data.get('placa', '')  
           self.vin_sn = vehicle_data.get('vin', '')
           self.color = vehicle_data.get('color', '')
           self.model_year = model_year
           self.tipo_motor = vehicle_data.get('motor', '')
           self.serie = vehicle_data.get('serie', '')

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
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Cotización',
        copy=False,
        ondelete='set null',
        readonly=True,
    )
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

    @api.constrains('sale_order_id')
    def _check_sale_order_link(self):
        for rec in self:
            if rec.sale_order_id and rec.sale_order_id.diagnosis_id and rec.sale_order_id.diagnosis_id != rec:
                raise UserError('Esta cotización ya está vinculada a otro diagnóstico.')

    def action_draft(self):
        for rec in self:
            rec.state = 'draft'
    def generar_cotizacion(self):
        self.ensure_one()

        if self.sale_order_id:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Cotización de Venta',
                'res_model': 'sale.order',
                'res_id': self.sale_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }

        order_lines = []
        for line in self.line_ids:
            name_parts = []
            if line.system_id:
                name_parts.append(line.system_id.name)
            if line.status_id:
                name_parts.append(line.status_id.name)
            if line.notes:
                name_parts.append(line.notes)
            order_lines.append((0, 0, {
                'name': " - ".join(name_parts) or 'Servicio de diagnóstico',
                'display_type': 'line_section',
            }))
        if self.conclusion:
            order_lines.append((0, 0, {
                'name': 'Conclusión: ' + self.conclusion,
                'display_type': 'line_note',
            }))

        sale_order = self.env['sale.order'].create({
            'partner_id': self.partner_id.id,
            'origin': self.name,
            'order_line': order_lines,
        })

        if sale_order.diagnosis_id and sale_order.diagnosis_id != self:
            raise UserError('Esta cotización ya está vinculada a otro diagnóstico.')

        sale_order.write({'diagnosis_id': self.id})
        self.write({'sale_order_id': sale_order.id})

        return {
            'type': 'ir.actions.act_window',
            'name': 'Cotización de Venta',
            'res_model': 'sale.order',
            'res_id': sale_order.id,
            'view_mode': 'form',
            'target': 'current',
        }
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