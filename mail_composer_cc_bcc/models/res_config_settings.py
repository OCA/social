# @author: Sylvain LE GAL
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    company_default_partner_cc_ids = fields.Many2many(
        related="company_id.default_partner_cc_ids", readonly=False
    )

    company_default_partner_bcc_ids = fields.Many2many(
        related="company_id.default_partner_bcc_ids", readonly=False
    )
