# POS Session Z Report - Odoo 19

An always-available Z Report for Odoo 19 Point of Sale.

## Features
- Session form **Print Z Report** button.
- Standard report binding on `pos.session`, enabling Print from session records/list selections.
- POS frontend **Z Report** button.
- Sales, discount, tax and refund summary.
- Product and product-category breakdowns.
- Tax and pricelist breakdowns.
- Payment-method breakdown.
- Odoo-native opening, theoretical closing, counted closing and cash difference.
- Multi-session PDF output (one page/report per session).
- No enable/disable field in `pos.config` or Settings.

## Accounting/data design
The module does not copy POS financial data into custom tables. It reads the selected `pos.session`, its final orders, order lines, payments and cash statement lines at report time.

## Odoo 19 notes
Cash reconciliation uses `pos.session.cash_register_balance_start`, `cash_register_balance_end`, `cash_register_balance_end_real`, `cash_register_difference`, and `statement_line_ids`, matching Odoo 19's native session model.
