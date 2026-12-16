# Copyright 2026 Camptocamp
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestInvoiceRecipients(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].set_param("mail.use_parent_address", True)
        cls.parent = cls.env["res.partner"].create(
            {
                "name": "Invoice parent",
                "is_company": True,
                "email": "parent@example.com",
            }
        )
        cls.child = cls.env["res.partner"].create(
            {"name": "Invoice contact", "parent_id": cls.parent.id, "email": False}
        )
        cls.invoice = cls._create_invoice(partner_id=cls.child.id, post=True)
        cls.template = cls.env["mail.template"].create(
            {
                "name": "Invoice recipients",
                "model_id": cls.env["ir.model"]._get_id("account.move"),
                "partner_to": "{{ object.partner_id.id }}",
                "use_default_to": False,
                "subject": "Invoice",
                "body_html": "<p>Invoice</p>",
            }
        )
        cls.sender = cls.env["account.move.send"]

    def _recipients(self):
        return self.sender._get_default_mail_partner_ids(
            self.invoice, self.template, "en_US"
        )

    def test_invoice_parent_fallback(self):
        self.assertEqual(self._recipients(), self.parent)

    def test_send_print_wizard(self):
        wizard = self.env["account.move.send.wizard"].create(
            {"move_id": self.invoice.id, "template_id": self.template.id}
        )
        self.assertEqual(wizard.mail_partner_ids, self.parent)

    def test_contact_email_preserved(self):
        self.child.email = "contact@example.com"
        self.assertEqual(self._recipients(), self.child)

    def test_parent_not_duplicated(self):
        self.template.partner_to = f"{self.child.id},{self.parent.id}"
        self.assertEqual(self._recipients(), self.parent)

    def test_default_recipients(self):
        self.template.use_default_to = True
        self.assertEqual(self._recipients(), self.parent)

    def test_setting_disabled(self):
        self.env["ir.config_parameter"].set_param("mail.use_parent_address", False)
        self.assertFalse(self._recipients())

    def test_context_opt_out(self):
        self.sender = self.sender.with_context(no_parent_mail_recipient=True)
        self.assertFalse(self._recipients())

    def test_allow_partners_without_mail(self):
        self.sender = self.sender.with_context(
            no_parent_mail_recipient=True, allow_partners_without_mail=True
        )
        self.assertEqual(self._recipients(), self.child)

    def test_no_parent_email(self):
        self.parent.email = False
        self.assertFalse(self._recipients())

    def test_explicit_email_preserved(self):
        self.template.partner_to = False
        self.template.email_to = "explicit@example.com"
        self.assertEqual(self._recipients().mapped("email"), ["explicit@example.com"])
