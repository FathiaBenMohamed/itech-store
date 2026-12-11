# -*- coding: utf-8 -*-

from odoo import fields, models, api


class ProductTemplate(models.Model):
    _inherit = "product.template"

    tax_monetary = fields.Float(compute="_compute_tax_monetary", store=True, min_display_digits='Product Price')
    
    @api.depends('taxes_id', 'list_price')
    @api.depends_context('company')
    def _compute_tax_monetary(self):
        for record in self:
            record.tax_monetary = record._construct_tax_monetary(record.list_price)

    def _construct_tax_monetary(self, price):
        currency = self.currency_id
        res = self.taxes_id._filter_taxes_by_company(self.env.company).compute_all(
            price, product=self, partner=self.env['res.partner']
        )
        included = res['total_included']
        if currency.compare_amounts(included, price):
            return included
        excluded = res['total_excluded']
        if currency.compare_amounts(excluded, price):
            return excluded
        return price
