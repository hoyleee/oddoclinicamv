#######################################################################################
#
#    Copyright (C) 2019-TODAY OPeru.
#    Author      :  Grupo Odoo S.A.C. (<http://www.operu.pe>)
#
#    This program is copyright property of the author mentioned above.
#    You can`t redistribute it and/or modify it.
#
#######################################################################################

from odoo import fields, models, api, _


class ResCompany(models.Model):
    _inherit = "res.company"

    l10n_pe_edi_min_amount_retention = fields.Float(string="Min Amount for Retention")
    l10n_pe_edi_min_amount_detraction = fields.Float(string="Min Amount for Detraction", default=700)
    l10n_pe_edi_detraction_payment_type_id = fields.Many2one(
        comodel_name="l10n_pe_edi.catalog.59",
        string="Detraction Payment Type",
        copy=False,
    )
    l10n_pe_edi_detraction_bank_account_id = fields.Many2one(
        comodel_name="res.partner.bank", string="National bank Account"
    )
    activate_einvoice_ticket = fields.Boolean(
        string="Activate Electronic Ticket",
        help="Enable POS electronic ticket functionality for this company"
    )
    l10n_pe_edi_einvoice_config = fields.Html(
        string="E-Invoice Configuration",
        help="HTML configuration for electronic invoices"
    )
    l10n_pe_disable_enterprise_edi = fields.Boolean(
        string="Disable Enterprise EDI",
        help="Disable native UBL EDI provider to use Odoofact instead"
    )    
    
    @api.onchange('l10n_pe_disable_enterprise_edi')
    def _onchange_l10n_pe_disable_enterprise_edi(self):
        """Disable Enterprise EDI when checkbox is marked"""
        if self.l10n_pe_disable_enterprise_edi:
            if self.country_id.code != 'PE':
                self.l10n_pe_disable_enterprise_edi = False
                return {
                    'warning': {
                        'title': "Not a Peruvian Company",
                        'message': "This action can only be performed on Peruvian companies.",
                    }
                }
            
            if hasattr(self, "l10n_pe_edi_provider"):
                field = self._fields.get("l10n_pe_edi_provider")
                if field and field.type == "selection":
                    valid_values = [value[0] for value in field.selection]
                    if "" in valid_values:
                        self.l10n_pe_edi_provider = ""
                    elif False in valid_values:
                        self.l10n_pe_edi_provider = False
                        
                return {
                    'warning': {
                        'title': "EDI Provider Disabled",
                        'message': "Native EDI provider has been disabled for this company.",
                    }
                }

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        for company in companies:
            if company.country_id and company.country_id.code == "PE":
                self.generate_shop(company)
        return companies
    
    @api.model
    def generate_shop(self, company):
        """
        This method is used for creating shop.
        :param company_id: company to generate shop for.
        :returns: True
        """
        self.env['l10n_pe_edi.shop'].create({
            'name': '%s (%s)' % (company.name, _('Shop')),
            'code': '0000',
            'company_id': company.id,
            'partner_id': company.partner_id.id,
        })
        return True
