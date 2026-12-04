# Copyright 2024 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResUsers(models.Model):

    _inherit = "res.users"

    gateway_ids = fields.Many2many("mail.gateway")

    def _init_messaging(self):
        result = super()._init_messaging()
        # sudo: mail.gateway is readable only by administrators
        result["gateways"] = self.gateway_ids.sudo().gateway_info()
        return result
