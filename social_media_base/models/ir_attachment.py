# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    social_cover_attachment_id = fields.Many2one(
        "ir.attachment",
        string="Social Video Cover Photo",
        ondelete="set null",
        copy=False,
    )

    @api.model
    def _register_hook(self):
        super()._register_hook()
        try:
            self.env.cr.execute(
                "ALTER TABLE ir_attachment ADD COLUMN IF NOT EXISTS social_cover_attachment_id INTEGER;"
            )
            self.env.cr.commit()
        except Exception as exc:
            _logger.warning(
                "Could not auto-ensure social_cover_attachment_id on ir_attachment: %s",
                exc,
            )
