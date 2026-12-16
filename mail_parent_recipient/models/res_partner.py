# Copyright 2026 Camptocamp
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import models


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _mail_parent_recipients(self):
        """Apply the opt-in parent fallback, preserving explicit email recipients."""
        enabled = (
            self.env["ir.config_parameter"].sudo().get_param("mail.use_parent_address")
        )
        if not enabled or self.env.context.get("no_parent_mail_recipient"):
            return self
        recipients = self.browse()
        for partner in self:
            if partner.email:
                recipients |= partner
            elif partner.commercial_partner_id.email:
                recipients |= partner.commercial_partner_id
        return recipients
