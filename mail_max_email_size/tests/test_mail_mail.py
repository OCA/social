# Copyright 2026 Jarsa
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl.html).

from odoo.tests import TransactionCase


class TestMailMaxEmailSize(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Ticket owner"})

    def _set_max_size(self, size):
        self.env["ir.config_parameter"].sudo().set_param(
            "base.default_max_email_size", size
        )

    def _create_attachment(
        self, name, res_model=None, res_id=None, raw=b"video content"
    ):
        return self.env["ir.attachment"].create(
            {
                "name": name,
                "raw": raw,
                "res_model": res_model or self.partner._name,
                "res_id": res_id or self.partner.id,
            }
        )

    def _prepare_emails(self, attachments, body="<p>Video attached</p>", **values):
        mail = self.env["mail.mail"].create(
            {
                "body_html": body,
                "email_to": "customer@example.com",
                "attachment_ids": [(6, 0, attachments.ids)],
                **values,
            }
        )
        return mail._prepare_outgoing_list()

    def _prepare_email(self, attachments, body="<p>Video attached</p>"):
        return self._prepare_emails(attachments, body)[0]

    def test_heavy_record_attachment_sent_as_link(self):
        self._set_max_size("0.001")
        attachment = self._create_attachment("video.mp4")
        email = self._prepare_email(attachment)
        self.assertFalse(email["attachments"])
        self.assertTrue(attachment.access_token)
        self.assertIn(
            f"/web/content/{attachment.id}?download=1&amp;access_token={attachment.access_token}",
            email["body"],
        )
        self.assertIn("video.mp4", email["body"])

    def test_heavy_record_attachment_with_empty_body(self):
        self._set_max_size("0.001")
        attachment = self._create_attachment("video.mp4")
        email = self._prepare_email(attachment, body="")
        self.assertFalse(email["attachments"])
        self.assertIn(f"access_token={attachment.access_token}", email["body"])

    def test_light_attachment_kept(self):
        self._set_max_size("10")
        attachment = self._create_attachment("photo.jpg")
        email = self._prepare_email(attachment)
        self.assertEqual(len(email["attachments"]), 1)
        self.assertNotIn("access_token", email["body"])
        self.assertFalse(attachment.access_token)

    def test_message_attachment_kept(self):
        self._set_max_size("0.001")
        message = self.partner.message_post(body="Message")
        attachment = self._create_attachment(
            "video.mp4", res_model="mail.message", res_id=message.id
        )
        email = self._prepare_email(attachment)
        self.assertEqual(len(email["attachments"]), 1)
        self.assertNotIn("access_token", email["body"])

    def test_linked_attachment_not_duplicated(self):
        self._set_max_size("0.001")
        linked = self._create_attachment("linked.pdf")
        heavy = self._create_attachment("video.mp4")
        email = self._prepare_email(
            linked | heavy,
            body=f'<p><a href="/web/content/{linked.id}">linked.pdf</a></p>',
        )
        self.assertFalse(email["attachments"])
        self.assertEqual(email["body"].count(f'/web/content/{linked.id}"'), 1)
        self.assertFalse(linked.access_token)
        self.assertIn(f"access_token={heavy.access_token}", email["body"])

    def test_size_includes_base64_overhead(self):
        # 0.03 MB = 31,457 bytes: 18,000 bytes only exceed it once base64
        # encoded (24,000 + 10,240 margin); 5,000 bytes never do.
        self._set_max_size("0.03")
        heavy = self._create_attachment("video.mp4", raw=b"x" * 18000)
        email = self._prepare_email(heavy)
        self.assertFalse(email["attachments"])
        self.assertIn(f"access_token={heavy.access_token}", email["body"])
        light = self._create_attachment("photo.jpg", raw=b"x" * 5000)
        email = self._prepare_email(light)
        self.assertEqual(len(email["attachments"]), 1)
        self.assertFalse(light.access_token)

    def test_mixed_attachments_over_limit(self):
        self._set_max_size("0.001")
        message = self.partner.message_post(body="Message")
        message_attachment = self._create_attachment(
            "photo.jpg", res_model="mail.message", res_id=message.id
        )
        record_attachment = self._create_attachment("video.mp4")
        email = self._prepare_email(message_attachment | record_attachment)
        self.assertEqual(
            [attachment[0] for attachment in email["attachments"]], ["photo.jpg"]
        )
        self.assertIn(f"access_token={record_attachment.access_token}", email["body"])
        self.assertFalse(message_attachment.access_token)

    def test_links_sent_to_every_recipient(self):
        self._set_max_size("0.001")
        attachment = self._create_attachment("video.mp4")
        partners = self.env["res.partner"].create(
            [
                {"name": "Follower 1", "email": "follower1@example.com"},
                {"name": "Follower 2", "email": "follower2@example.com"},
            ]
        )
        emails = self._prepare_emails(attachment, recipient_ids=[(6, 0, partners.ids)])
        self.assertEqual(len(emails), 3)
        for email in emails:
            self.assertFalse(email["attachments"])
            self.assertIn(f"access_token={attachment.access_token}", email["body"])
