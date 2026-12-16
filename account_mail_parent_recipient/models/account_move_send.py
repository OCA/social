# Copyright 2026 Camptocamp
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, models


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    @api.model
    def _get_default_mail_partner_ids(self, move, mail_template, mail_lang):
        # Core filters empty-email contacts before returning them. Keep them until
        # the fallback has run, then restore the caller's filtering contract.
        partners = super(
            AccountMoveSend, self.with_context(allow_partners_without_mail=True)
        )._get_default_mail_partner_ids(move, mail_template, mail_lang)
        partners = partners._mail_parent_recipients()
        return (
            partners
            if self.env.context.get("allow_partners_without_mail")
            else partners.filtered("email")
        )
