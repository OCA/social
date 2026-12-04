# Copyright 2024 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).


from odoo.tests import new_test_user, tagged

from .common import MailGatewayTestCase


@tagged("post_install", "-at_install")
class TestMailGateway(MailGatewayTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.gateway = cls.env["mail.gateway"].create(
            {
                "name": "Test Gateway",
                "token": "test-token-001",
                "gateway_type": cls.GATEWAY_TYPE,
                "webhook_key": "test-wh-key-001",
            }
        )
        cls.partner = cls.env["res.partner"].create({"name": "GW Test Partner"})
        # Gateway user without administration rights: mail.gateway is only
        # readable by administrators.
        cls.gateway_user = new_test_user(
            cls.env,
            login="gateway_access_user",
            groups="base.group_user,mail_gateway.gateway_user",
        )

    # ── mail.gateway ──────────────────────────────────────────────────────────

    def test_guest_manage_merge_partner_as_gateway_user(self):
        guest = self.env["mail.guest"].create(
            {
                "name": "Merge Guest",
                "gateway_id": self.gateway.id,
                "gateway_token": "guest-merge-user-tok",
            }
        )
        target = self.env["res.partner"].create({"name": "Merge Target"})
        wizard = (
            self.env["mail.guest.manage"]
            .with_user(self.gateway_user)
            .create({"guest_id": guest.id, "partner_id": target.id})
        )
        wizard.merge_partner()
        gw_channel = self.env["res.partner.gateway.channel"].search(
            [
                ("partner_id", "=", target.id),
                ("gateway_id", "=", self.gateway.id),
            ]
        )
        self.assertEqual(gw_channel.gateway_token, "guest-merge-user-tok")

    def test_gateway_link_target_models_as_gateway_user(self):
        target_models = dict(
            self.env["mail.message.gateway.link"]
            .with_user(self.gateway_user)
            ._selection_target_model()
        )
        self.assertIn("res.partner", target_models)

    def test_init_messaging_as_gateway_member(self):
        self.gateway.member_ids = [(4, self.gateway_user.id)]
        result = self.gateway_user.with_user(self.gateway_user)._init_messaging()
        self.assertEqual(
            result["gateways"],
            [
                {
                    "id": self.gateway.id,
                    "name": "Test Gateway",
                    "type": self.GATEWAY_TYPE,
                }
            ],
        )
