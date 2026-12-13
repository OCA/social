# Copyright 2026 Jarsa
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl.html).

import re

from odoo import models, tools


class MailMail(models.Model):
    _inherit = "mail.mail"

    def _prepare_outgoing_body(self):
        """Backport of Odoo 18.0: when the email would exceed
        ``base.default_max_email_size`` (MB), append download links for the
        attachments owned by a business record. The core then drops the linked
        attachments from the outgoing email."""
        body = super()._prepare_outgoing_body()
        # sudo: the sender may not read every attachment, and adding the
        # access token writes on them, same as the 18.0 implementation.
        attachments = self.attachment_ids.sudo()
        if body:
            link_ids = {
                int(link)
                for link in re.findall(r"/web/(?:content|image)/([0-9]+)", body)
            }
            attachments -= attachments.browse(link_ids)
        # mail.message attachments are deleted with the message (404 link)
        record_owned = attachments.filtered(
            lambda a: a.res_model and a.res_id and a.res_model != "mail.message"
        )
        if not record_owned:
            return body
        estimated_size = (
            len(body.encode(errors="ignore"))
            + sum(attachments.mapped("file_size")) * 8 / 6
            + 10 * 1024
        )
        max_size = (
            float(
                self.env["ir.config_parameter"]
                .sudo()
                .get_param("base.default_max_email_size", "10")
            )
            * 1024
            * 1024
        )
        if estimated_size <= max_size:
            return body
        record_owned.generate_access_token()
        links = self.env["ir.qweb"]._render(
            "mail_max_email_size.mail_attachment_links",
            {"attachments": record_owned},
        )
        return tools.append_content_to_html(body, links, plaintext=False)
