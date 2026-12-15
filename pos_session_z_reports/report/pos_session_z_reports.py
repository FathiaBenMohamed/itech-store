from odoo import api, models


class ReportPosSessionZ(models.AbstractModel):
    _name = "report.pos_session_z_reports.report_pos_session_z"
    _description = "POS Session Z Report"

    @api.model
    def _get_report_values(self, docids, data=None):
        sessions = self.env["pos.session"].browse(docids).exists()
        sessions.check_access("read")
        return {
            "doc_ids": sessions.ids,
            "doc_model": "pos.session",
            "docs": sessions,
            "reports": [(session, session._get_z_report_data()) for session in sessions],
        }
