from collections import defaultdict

from odoo import _, fields, models
from odoo.exceptions import AccessError


class PosSession(models.Model):
    _inherit = "pos.session"

    def action_print_z_report(self):
        """Print the Z report for one or many selected sessions."""
        if not self:
            return False
        self.check_access("read")
        return self.env.ref("pos_session_z_reports.action_report_pos_session_z").report_action(self)

    def _z_report_orders(self):
        self.ensure_one()
        # Draft/cancelled orders are not final session sales.
        return self.order_ids.filtered(lambda o: o.state not in ("draft", "cancel"))

    def _z_report_tax_rows(self, lines):
        """Build tax rows from stored POS line totals.

        POS stores reliable tax-inclusive/exclusive line totals. For a line with
        multiple taxes we allocate the stored tax total proportionally using
        account.tax.compute_all(), preserving the POS line's actual total.
        """
        rows = defaultdict(lambda: {"base": 0.0, "tax": 0.0})
        currency = self.currency_id
        for line in lines:
            line_tax = line.price_subtotal_incl - line.price_subtotal
            taxes = line.tax_ids
            if not taxes:
                continue
            computed = taxes.compute_all(
                line.price_unit * (1 - (line.discount or 0.0) / 100.0),
                currency=currency,
                quantity=line.qty,
                product=line.product_id,
                partner=line.order_id.partner_id,
            )
            computed_taxes = computed.get("taxes", [])
            computed_total_tax = sum(t.get("amount", 0.0) for t in computed_taxes)
            if currency.is_zero(computed_total_tax):
                share = line_tax / len(taxes)
                for tax in taxes:
                    rows[tax]["base"] += line.price_subtotal / len(taxes)
                    rows[tax]["tax"] += share
                continue
            for tax_data in computed_taxes:
                tax = self.env["account.tax"].browse(tax_data["id"])
                ratio = tax_data.get("amount", 0.0) / computed_total_tax
                rows[tax]["base"] += line.price_subtotal * ratio
                rows[tax]["tax"] += line_tax * ratio
        return [
            {"name": tax.display_name, "base": vals["base"], "tax": vals["tax"]}
            for tax, vals in sorted(rows.items(), key=lambda item: item[0].display_name or "")
        ]

    def _get_z_report_data(self):
        self.ensure_one()
        self.check_access("read")

        orders = self._z_report_orders()
        lines = orders.lines
        currency = self.currency_id

        # Sales metrics are based on stored POS line subtotals. Positive lines
        # are sales; negative lines are refunds. Gross is tax-exclusive before
        # explicit line discount when recoverable from the stored subtotal.
        gross_sales = 0.0
        discount_total = 0.0
        refund_total = 0.0
        net_untaxed = sum(lines.mapped("price_subtotal"))
        tax_total = sum(line.price_subtotal_incl - line.price_subtotal for line in lines)
        total_sales = sum(lines.mapped("price_subtotal_incl"))

        product_rows = defaultdict(
            lambda: {
                "qty": 0.0,
                "gross": 0.0,
                "discount": 0.0,
                "untaxed": 0.0,
                "tax": 0.0,
                "total": 0.0,
            }
        )
        category_rows = defaultdict(
            lambda: {
                "qty": 0.0,
                "gross": 0.0,
                "discount": 0.0,
                "untaxed": 0.0,
                "tax": 0.0,
                "total": 0.0,
            }
        )

        for line in lines:
            disc_rate = (line.discount or 0.0) / 100.0
            if disc_rate < 1.0:
                gross_excl = line.price_subtotal / (1.0 - disc_rate)
            else:
                # For a 100% discount the stored subtotal is zero. Price unit
                # is the best available source for showing pre-discount value.
                gross_excl = line.price_unit * line.qty
            discount_excl = gross_excl - line.price_subtotal
            line_tax = line.price_subtotal_incl - line.price_subtotal

            if line.price_subtotal_incl >= 0:
                gross_sales += gross_excl
                discount_total += discount_excl
            else:
                refund_total += abs(line.price_subtotal_incl)

            product_key = line.product_id
            category_key = line.product_id.categ_id
            for bucket, key in (
                (product_rows, product_key),
                (category_rows, category_key),
            ):
                vals = bucket[key]
                vals["qty"] += line.qty
                vals["gross"] += gross_excl
                vals["discount"] += discount_excl
                vals["untaxed"] += line.price_subtotal
                vals["tax"] += line_tax
                vals["total"] += line.price_subtotal_incl

        product_data = [
            {
                "name": product.display_name,
                **vals,  # noqa: E999
            }
            for product, vals in sorted(product_rows.items(), key=lambda item: item[0].display_name or "")
        ]

        category_data = [
            {
                "name": category.display_name or _("Uncategorized"),
                **vals,
            }
            for category, vals in sorted(category_rows.items(), key=lambda item: item[0].display_name or "")
        ]

        payment_rows = defaultdict(lambda: {"count": 0, "amount": 0.0, "is_cash": False})
        payments = orders.payment_ids.filtered(lambda p: p.payment_method_id.type != "pay_later")
        for payment in payments:
            vals = payment_rows[payment.payment_method_id]
            vals["count"] += 1
            vals["amount"] += payment.amount
            vals["is_cash"] = bool(payment.payment_method_id.is_cash_count)
        payment_data = [
            {
                "name": method.display_name,
                **vals,
            }
            for method, vals in sorted(payment_rows.items(), key=lambda item: item[0].display_name or "")
        ]

        pricelist_rows = defaultdict(lambda: {"orders": 0, "amount": 0.0})
        for order in orders:
            vals = pricelist_rows[order.pricelist_id]
            vals["orders"] += 1
            vals["amount"] += order.amount_total
        pricelist_data = [
            {
                "name": pricelist.display_name if pricelist else _("Default Pricelist"),
                **vals,
            }
            for pricelist, vals in sorted(
                pricelist_rows.items(),
                key=lambda item: item[0].display_name if item[0] else "",
            )
        ]

        cash_movements = []
        cash_in = cash_out = 0.0
        for movement in self.statement_line_ids.sorted("create_date"):
            amount = movement.amount
            if amount >= 0:
                cash_in += amount
            else:
                cash_out += abs(amount)
            cash_movements.append(
                {
                    "date": movement.create_date,
                    "type": _("Cash In") if amount >= 0 else _("Cash Out"),
                    "reason": movement.payment_ref or movement.ref or movement.name or "-",
                    "user": movement.create_uid.display_name,
                    "amount": amount,
                }
            )

        cash_payment_amount = sum(p.amount for p in payments if p.payment_method_id.is_cash_count)
        expected_cash = self.cash_register_balance_end if self.cash_control else 0.0
        counted_cash = self.cash_register_balance_end_real if self.cash_control else 0.0
        cash_difference = self.cash_register_difference if self.cash_control else 0.0

        customers = orders.mapped("partner_id")
        positive_orders = orders.filtered(lambda o: o.amount_total >= 0)
        refund_orders = orders.filtered(lambda o: o.amount_total < 0 or o.is_refund)
        avg_order = (
            sum(positive_orders.mapped("amount_total")) / len(positive_orders) if positive_orders else 0.0
        )

        return {
            "session": self,
            "company": self.company_id,
            "currency": currency,
            "printed_at": fields.Datetime.now(),
            "printed_by": self.env.user,
            "summary": {
                "gross_sales": gross_sales,
                "discount": discount_total,
                "net_untaxed": net_untaxed,
                "tax": tax_total,
                "total_sales": total_sales,
                "refunds": refund_total,
            },
            "payments": payment_data,
            "pricelists": pricelist_data,
            "products": product_data,
            "categories": category_data,
            "taxes": self._z_report_tax_rows(lines),
            "cash_movements": cash_movements,
            "cash": {
                "opening": (self.cash_register_balance_start if self.cash_control else 0.0),
                "cash_sales": cash_payment_amount,
                "cash_in": cash_in,
                "cash_out": cash_out,
                "expected": expected_cash,
                "counted": counted_cash,
                "difference": cash_difference,
                "has_control": self.cash_control,
            },
            "orders": [
                {
                    "name": order.name,
                    "date": order.date_order,
                    "customer": order.partner_id.display_name or "-",
                    "cashier": order.user_id.display_name or "-",
                    "total": order.amount_total,
                    "state": order.state,
                }
                for order in orders.sorted("date_order")
            ],
            "order_summary": {
                "orders": len(orders),
                "sales_orders": len(positive_orders),
                "refund_orders": len(refund_orders),
                "lines": len(lines),
                "customers": len(customers),
                "average_order": avg_order,
            },
        }

    def get_z_report_action_from_pos(self):
        """RPC endpoint used by the POS UI button.

        Only a POS user may request it and the session must be readable in the
        user's current company/access context.
        """
        self.ensure_one()
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("You do not have access to POS Z reports."))
        return self.action_print_z_report()

    def get_z_report_receipt_data(self):
        """Return JSON-safe Z totals for the POS receipt printer."""
        self.ensure_one()
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("You do not have access to POS Z reports."))
        self.check_access("read")
        report = self._get_z_report_data()
        opened_at = fields.Datetime.context_timestamp(self, self.start_at) if self.start_at else False
        printed_at = fields.Datetime.context_timestamp(self, report["printed_at"])
        return {
            "session_name": self.name,
            "pos_name": self.config_id.display_name,
            "company_name": self.company_id.display_name,
            "cashier": self.user_id.display_name,
            "opened_at": opened_at.strftime("%Y-%m-%d %H:%M:%S") if opened_at else "-",
            "printed_at": printed_at.strftime("%Y-%m-%d %H:%M:%S"),
            "printed_by": report["printed_by"].display_name,
            "summary": report["summary"],
            "cash": report["cash"],
            "payments": [{"name": row["name"], "amount": row["amount"]} for row in report["payments"]],
            "categories": [{"name": row["name"], "total": row["total"]} for row in report["categories"]],
            "taxes": [{"name": row["name"], "tax": row["tax"]} for row in report["taxes"]],
            "order_summary": report["order_summary"],
        }
