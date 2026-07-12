#######################################################################################
#
#    Copyright (C) 2019-TODAY OPeru.
#    Author      :  Grupo Odoo S.A.C. (<http://www.operu.pe>)
#
#    This program is copyright property of the author mentioned above.
#    You can`t redistribute it and/or modify it.
#
#######################################################################################

from odoo import api, fields, models
from odoo.tools import float_round


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    # ==== Business fields ====
    l10n_pe_edi_free_product = fields.Boolean(
        string="Free",
        compute="_compute_l10n_pe_edi_free_product",
        help="Is free product?",
    )
    l10n_pe_edi_tax_type = fields.Many2one(
        comodel_name="l10n_pe_edi.catalog.07",
        string="Tax Type",
        compute="_compute_l10n_pe_edi_tax_type",
        store=True,
        readonly=False,
    )
    l10n_pe_edi_advance_serie = fields.Char(string="Advance Serie")
    l10n_pe_edi_advance_number = fields.Integer(string="Advance Number")

    # === Amount fields ===
    l10n_pe_edi_price_unit_excluded = fields.Float(
        string="Price unit excluded",
        digits=(12, 10),
        compute="_compute_l10n_pe_edi_amounts",
        help="Price unit without taxes",
    )
    l10n_pe_edi_price_unit_included = fields.Float(
        string="Price unit IGV included",
        digits=(12, 10),
        compute="_compute_l10n_pe_edi_amounts",
        help="Price unit with IGV included",
    )
    l10n_pe_edi_amount_discount = fields.Monetary(
        string="Amount discount before taxes",
        compute="_compute_l10n_pe_edi_amounts",
        currency_field="currency_id",
    )
    l10n_pe_edi_igv_amount = fields.Monetary(
        string="IGV amount",
        compute="_compute_l10n_pe_edi_amounts",
        currency_field="currency_id",
    )
    l10n_pe_edi_amount_free = fields.Float(
        string="Free amount",
        digits=(12, 10),
        compute="_compute_l10n_pe_edi_amounts",
        help="amount calculated if the line id for free product",
    )
    l10n_pe_edi_icbper_amount = fields.Monetary(
        string="ICBPER amount",
        compute="_compute_l10n_pe_edi_amounts",
        currency_field="currency_id",
    )
    l10n_pe_edi_name = fields.Text(compute="_compute_l10n_pe_edi_name")

    @api.depends(
        "quantity",
        "discount",
        "price_unit",
        "tax_ids",
        "currency_id",
        "l10n_pe_edi_free_product",
    )
    def _compute_l10n_pe_edi_amounts(self):
        """
        Calcula los montos necesarios para facturación electrónica según normativa SUNAT.
        
        IMPORTANTE: Para SUNAT, los valores unitarios y descuentos deben calcularse sobre
        el precio ORIGINAL (sin descuento aplicado), independientemente de si el impuesto
        está incluido o no en el precio.
        """
        for line in self:
            # Valores por defecto
            line.l10n_pe_edi_price_unit_excluded = line.price_unit
            line.l10n_pe_edi_price_unit_included = line.price_unit
            line.l10n_pe_edi_igv_amount = 0.0
            line.l10n_pe_edi_amount_discount = 0.0
            line.l10n_pe_edi_amount_free = 0.0
            line.l10n_pe_edi_icbper_amount = 0.0

            if line.display_type == "product" and line.tax_ids:
                # Calcular valores unitarios ORIGINALES usando compute_all()
                # Este método maneja correctamente:
                # - Impuestos con price_include=True (IGV incluido en precio)
                # - Impuestos con price_include=False (IGV no incluido)
                # - Múltiples monedas (PEN, USD, EUR, etc.)
                # taxes_res_original = line.tax_ids.compute_all(
                #     line.price_unit,
                #     quantity=1.0,
                #     currency=line.currency_id,
                #     product=line.product_id,
                #     partner=line.partner_id,
                #     is_refund=line.is_refund,
                # )

                # calculando precio unitario sin impuestos y con impuestos con moneda personalizada
                # Se hace con moneda personalizada para evitar problemas de redondeo por la cantidad de decimales de la moneda
                custom_currency = self.env.ref('l10n_pe_edi_odoofact.OPERU')
                taxes_res_original = line.tax_ids.compute_all(
                    line.price_unit,
                    quantity=1.0,
                    currency=custom_currency,
                    product=line.product_id,
                    partner=line.partner_id,
                    is_refund=line.is_refund,
                )
                
                # Valores ORIGINALES sin descuento (requeridos por SUNAT)
                line.l10n_pe_edi_price_unit_excluded = taxes_res_original["total_excluded"]
                line.l10n_pe_edi_price_unit_included = taxes_res_original["total_included"]
                
                # Calcular impuestos sobre el precio CON descuento aplicado
                # (para obtener el IGV correcto del subtotal)
                line_discount_price_unit = line.price_unit * (1 - (line.discount / 100.0))
                taxes_res_discounted = line.tax_ids.compute_all(
                    line_discount_price_unit,
                    quantity=line.quantity,
                    currency=line.currency_id,
                    product=line.product_id,
                    partner=line.partner_id,
                    is_refund=line.is_refund,
                )
                
                # Calcular monto de IGV sobre el subtotal (después del descuento)
                igv_taxes_ids = line.tax_ids.filtered(lambda r: r.tax_group_id.name == "IGV")
                line.l10n_pe_edi_igv_amount = sum(
                    tax_data["amount"]
                    for tax_data in taxes_res_discounted["taxes"]
                    if tax_data["id"] in igv_taxes_ids.ids
                ) if not line.l10n_pe_edi_free_product else 0.0
                
                # Calcular ICBPER (Impuesto a las bolsas plásticas)
                icbper_taxes_ids = line.tax_ids.filtered(lambda r: r.tax_group_id.name == "ICBPER")
                line.l10n_pe_edi_icbper_amount = sum(
                    tax_data["amount"]
                    for tax_data in taxes_res_discounted["taxes"]
                    if tax_data["id"] in icbper_taxes_ids.ids
                )
                
            # Calcular monto del descuento
            if not line.l10n_pe_edi_free_product:
                # Descuento = Valor unitario (sin IGV) × % descuento × cantidad
                # IMPORTANTE: Usar l10n_pe_edi_price_unit_excluded que ya fue calculado
                # correctamente por compute_all() (maneja price_include)
                line.l10n_pe_edi_amount_discount = (
                    line.l10n_pe_edi_price_unit_excluded
                    * (line.discount / 100.0)
                    * line.quantity
                )
            else:
                # Productos gratuitos: el monto libre es el precio sin impuestos
                line.l10n_pe_edi_amount_free = line.price_unit * line.quantity
                line.l10n_pe_edi_price_unit_included = line.l10n_pe_edi_price_unit_excluded

    @api.depends("tax_ids")
    def _compute_l10n_pe_edi_free_product(self):
        for line in self:
            line.l10n_pe_edi_free_product = any(tax.l10n_pe_edi_tax_code in ["9996"] for tax in line.tax_ids)

    @api.depends("tax_ids", "move_id.l10n_pe_edi_odoofact_operation_type")
    def _compute_l10n_pe_edi_tax_type(self):
        """
        Determina el tipo de afectación del IGV según catálogo 07 de SUNAT.
        
        Catálogo 07 - Tipo de afectación del IGV:
        - 10: Gravado - Operación Onerosa (con IGV)
        - 15: Gratuita (producto gratis)
        - 20: Exonerado - Operación Onerosa (sin IGV por exoneración)
        - 30: Inafecto - Operación Onerosa (sin IGV por inafectación)
        - 40: Exportación (sin IGV por exportación)
        """
        tax_type = self.env["l10n_pe_edi.catalog.07"]
        for line in self:
            # Código 9996: Gratuito (Free) -> Catálogo 07 código "15"
            # Productos o servicios entregados sin cargo
            if any(tax.l10n_pe_edi_tax_code in ["9996"] for tax in line.tax_ids):
                # the commented code can be used for the filter when showing the
                # dropdown list of igv types
                # free_tax_type = tax_type.filtered(lambda x:
                # free_tax.l10n_pe_edi_tax_code in str(x.tribute_code).split("-"))
                line.l10n_pe_edi_tax_type = tax_type.search(
                    [("code", "=", "15")], limit=1
                ).id
            
            # Código 9997: Exonerado -> Catálogo 07 código "20"
            # Operaciones exoneradas del IGV según ley
            elif any(tax.l10n_pe_edi_tax_code in ["9997"] for tax in line.tax_ids):
                line.l10n_pe_edi_tax_type = tax_type.search(
                    [("code", "=", "20")], limit=1
                ).id
            
            # Código 9998: Inafecto -> Catálogo 07 código "30" o "40"
            # Operaciones inafectas del IGV (no alcanzadas por el impuesto)
            # Si el tipo de operación es exportación (2 o 3), usa código "40"
            elif any(tax.l10n_pe_edi_tax_code in ["9998"] for tax in line.tax_ids):
                line.l10n_pe_edi_tax_type = tax_type.search(
                    [("code", "=", "30")], limit=1
                ).id
                # Operación tipo 2 o 3: Exportación -> Catálogo 07 código "40"
                if line.move_id.l10n_pe_edi_odoofact_operation_type in ["2", "3"]:
                    line.l10n_pe_edi_tax_type = tax_type.search(
                        [("code", "=", "40")], limit=1
                    ).id
            
            # Código 9995: Exportación -> Catálogo 07 código "40"
            # Ventas de exportación (fuera del país)
            elif any(tax.l10n_pe_edi_tax_code in ["9995"] for tax in line.tax_ids):
                line.l10n_pe_edi_tax_type = tax_type.search(
                    [("code", "=", "40")], limit=1
                ).id
            
            # Por defecto: Gravado -> Catálogo 07 código "10"
            # Operación gravada con IGV (caso normal)
            else:
                line.l10n_pe_edi_tax_type = tax_type.search(
                    [("code", "=", "10")], limit=1
                ).id
    
    @api.depends("name", "display_type", "product_id")
    def _compute_l10n_pe_edi_name(self):
        for line in self:
            if line.display_type == "product" and line.name and line.product_id and line.product_id.default_code:
                line.l10n_pe_edi_name = str(line.name).replace("[" + line.product_id.default_code + "]", "").strip()
            else:
                line.l10n_pe_edi_name = line.name
