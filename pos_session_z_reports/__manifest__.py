{
    "name": "POS Session Z Report",
    "version": "19.0.1.0.0",
    "category": "Point of Sale",
    "summary": "Always-available POS session Z report with sales, payments, taxes and cash reconciliation",
    "author": "Mitchel Admin",
    "maintainer": "Mitchel Admin",
    "support": "erpmitchellodoo@gmail.com",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "report/pos_session_z_reports_action.xml",
        "report/pos_session_z_reports_template.xml",
        "views/pos_session_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "pos_session_z_reports/static/src/app/z_report_button.js",
            "pos_session_z_reports/static/src/app/z_report_button.xml",
        ],
    },
    "installable": True,
    "application": False,
    "images": ["static/description/banner.png"],
}
