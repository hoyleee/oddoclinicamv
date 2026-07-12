#######################################################################################
#
#    Copyright (C) 2019-TODAY OPeru.
#    Author      :  Grupo Odoo S.A.C. (<http://www.operu.pe>)
#
#    This program is copyright property of the author mentioned above.
#    You can`t redistribute it and/or modify it.
#
#######################################################################################

from datetime import timedelta

from odoo import fields, models, _
from odoo.exceptions import UserError


class L10nPeEdiMoveCancel(models.TransientModel):
    _name = "l10n_pe_edi.move.cancel"
    _description = "Send invoice cancel"

    description = fields.Char(string="Reason")

    def send_invoice_cancel(self):
        active_ids = self.env.context.get("active_ids", [])
        moves = self.env["account.move"].browse(active_ids)
        today = fields.Date.today()
        for move in moves:
            if not move.invoice_date:
                continue

            limit_date = move.invoice_date + timedelta(days=7)
            if today > limit_date:
                raise UserError(_(
                    "It is not possible to cancel the document %(move_name)s through "
                    "the SUNAT voiding process because it exceeded the 7-business-day "
                    "limit established by SUNAT.\n\n"
                    "As an alternative, you must issue a Credit Note linked to "
                    "the document in order to void it."
                ) % {
                    'move_name': move.name,
                })
        moves.write({
            "l10n_pe_edi_cancel_reason": self.description,
        })

        moves.action_document_cancel()
