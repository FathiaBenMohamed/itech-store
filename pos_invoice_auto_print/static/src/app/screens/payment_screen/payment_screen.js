import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { patch } from "@web/core/utils/patch";

patch(PaymentScreen.prototype, {
    // Disable invoicing for the current order if POS invoicing is disabled.
    onMounted() {
        super.onMounted();
        if (this.pos.config.disable_pos_invoicing) {
            this.currentOrder.setToInvoice(false);
        }
    },
});