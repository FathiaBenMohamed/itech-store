/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { Component } from "@odoo/owl";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";

export class ZReportReceipt extends Component {
    static template = "pos_session_z_reports.ZReportReceipt";
    static props = { data: Object };

    formatAmount(value) {
        return this.env.utils.formatCurrency(value || 0);
    }
}

patch(ControlButtons.prototype, {
    setup() {
        super.setup(...arguments);
        this.printer = useService("printer");
    },

    async printZReport() {
        const sessionId = this.pos.session?.id;
        if (!sessionId) {
            this.notification.add(_t("No active POS session was found."), { type: "warning" });
            return;
        }
        try {
            const data = await this.pos.data.call(
                "pos.session",
                "get_z_report_receipt_data",
                [[sessionId]]
            );
            const result = await this.printer.print(
                ZReportReceipt,
                { data },
                { webPrintFallback: true }
            );
            if (result !== undefined) {
                this.notification.add(_t("Z Report sent to the receipt printer."), {
                    type: "success",
                });
            }
            this.props.close?.();
        } catch (error) {
            this.notification.add(
                error?.body || error?.message || _t("The Z Report could not be printed."),
                { type: "danger" }
            );
        }
    },
});
