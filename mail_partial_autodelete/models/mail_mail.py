# Copyright 2021 Akretion (http://www.akretion.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import models


class MailMail(models.Model):
    _inherit = "mail.mail"

    def _postprocess_sent_message(
        self, success_pids, failure_reason=False, failure_type=None
    ):
        to_keep = self.filtered("auto_delete")
        if (
            not self.env["ir.config_parameter"]
            .sudo()
            .get_param("mail_partial_autodelete_debugmode")
        ):
            to_keep = to_keep.filtered(lambda m: m.state == "sent")
            to_keep.filtered(lambda m: not m.is_notification).write(
                {"body_html": "", "body": ""}
            )
        to_keep.auto_delete = False
        return super()._postprocess_sent_message(
            success_pids, failure_reason=failure_reason, failure_type=failure_type
        )
