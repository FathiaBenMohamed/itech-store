import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { patch } from "@web/core/utils/patch";

patch(PosOrder.prototype, {
    // Disable invoicing if POS invoicing is disabled in the configuration.
    setPartner(partner) {
        super.setPartner(partner);
        if (this.config?.disable_pos_invoicing) {
            this.setToInvoice(false);
        }
    }
});
