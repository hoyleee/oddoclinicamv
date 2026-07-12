###############################################################################
#
#    Copyright (C) 2019-TODAY OPeru.
#    Author      :  Grupo Odoo S.A.C. (<http://www.operu.pe>)
#
#    This program is copyright property of the author mentioned above.
#    You can`t redistribute it and/or modify it.
#
###############################################################################

import base64
import logging

import requests

from odoo import api, models

_logger = logging.getLogger(__name__)


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    def _get_default_mail_attachments_widget(self, move, mail_template, **kwargs):
        """Override to add XML attachment for Peruvian electronic invoicing"""
        # Get default attachments from parent
        res = super()._get_default_mail_attachments_widget(move, mail_template, **kwargs)
        
        # Only apply to Peruvian companies using this specific EDI module
        # This ensures compatibility with standard Odoo Enterprise EDI
        if not (move.company_id.country_code == 'PE' and 
                move.l10n_pe_edi_is_einvoice and
                hasattr(move, 'l10n_pe_edi_request_id') and
                move.l10n_pe_edi_request_id and 
                move.l10n_pe_edi_request_id.link_xml):
            return res
        
        try:
            # Download the XML content from OdooFact provider
            r = requests.get(move.l10n_pe_edi_request_id.link_xml, timeout=10)
            r.raise_for_status()
            
            # Check if attachment already exists
            xml_filename = f'{move.name}.xml'
            existing_attachment = self.env['ir.attachment'].search([
                ('name', '=', xml_filename),
                ('res_model', '=', 'account.move'),
                ('res_id', '=', move.id),
            ], limit=1)
            
            if existing_attachment:
                attachment = existing_attachment
            else:
                # Create ir.attachment record for the XML
                attachment = self.env['ir.attachment'].create({
                    'name': xml_filename,
                    'datas': base64.b64encode(r.content),
                    'res_model': 'account.move',
                    'res_id': move.id,
                    'mimetype': 'application/xml',
                    'type': 'binary',
                })
            
            # Add attachment to widget using the real attachment ID
            xml_attachment_data = {
                'id': attachment.id,
                'name': attachment.name,
                'mimetype': 'application/xml',
                'size': len(r.content),
                'manual': False,
                'placeholder': False,
                'protect_from_deletion': True,
            }
            
            # Check if XML is not already in the list
            xml_exists = any(att.get('name', '') == xml_filename for att in res)
            
            if not xml_exists:
                res = res + [xml_attachment_data]
                
        except Exception as e:
            # If download fails, continue without the XML attachment
            # This ensures the wizard still works even if the XML is unavailable
            _logger.warning("PE EDI: Error downloading or processing XML: %s", str(e))
        
        return res
