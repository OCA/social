# Copyright 2022 CreuBlanca
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

from markupsafe import Markup

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, RecordCapturer
from odoo.tests.common import new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.mail_gateway.tests.common import MailGatewayTestCase


@tagged("-at_install", "post_install")
class TestMailGatewayWhatsApp(MailGatewayTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.webhook = "demo_hook"
        cls.user = new_test_user(
            cls.env,
            login="gateway_test_user",
            groups="base.group_user,mail_gateway.gateway_user",
        )
        cls.webhook_user = new_test_user(
            cls.env, login="webhook_test_user", groups="base.group_user"
        )
        cls.gateway = cls.env["mail.gateway"].create(
            {
                "name": "gateway",
                "gateway_type": "whatsapp",
                "token": "token",
                "whatsapp_security_key": "key",
                "webhook_secret": "MY-SECRET",
                "webhook_user_id": cls.user.id,
                "member_ids": [(4, cls.user.id)],
            }
        )
        cls.ws_template = cls.env["mail.whatsapp.template"].create(
            {
                "name": "New template",
                "category": "marketing",
                "language": "es",
                "body": "Demo template",
                "state": "approved",
                "is_supported": True,
                "gateway_id": cls.gateway.id,
            }
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Partner", "mobile": "+34 600 000 000"}
        )
        cls.password = "my_new_password"
        cls.message_01 = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
                    "changes": [
                        {
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {
                                    "display_phone_number": "1234",
                                    "phone_number_id": "34699999999",
                                },
                                "contacts": [
                                    {
                                        "profile": {"name": "NAME"},
                                        "wa_id": "34699999999",
                                    }
                                ],
                                "messages": [
                                    {
                                        "from": "34699999999",
                                        "id": "wamid.ID",
                                        "timestamp": "1234",
                                        "text": {"body": "MESSAGE_BODY"},
                                        "type": "text",
                                    }
                                ],
                            },
                            "field": "messages",
                        }
                    ],
                }
            ],
        }
        cls.message_02 = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "WHATSAPP_BUSINESS_ACCOUNT_ID",
                    "changes": [
                        {
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {
                                    "display_phone_number": "1234",
                                    "phone_number_id": "1234",
                                },
                                "contacts": [
                                    {"profile": {"name": "NAME"}, "wa_id": "1234"}
                                ],
                                "messages": [
                                    {
                                        "from": "1234",
                                        "id": "wamid.ID",
                                        "timestamp": "1234",
                                        "type": "image",
                                        "image": {
                                            "caption": "CAPTION",
                                            "mime_type": "image/jpeg",
                                            "sha256": "IMAGE_HASH",
                                            "id": "12356",
                                        },
                                    }
                                ],
                            },
                            "field": "messages",
                        }
                    ],
                }
            ],
        }

    def test_webhook_management(self):
        self.gateway.webhook_key = self.webhook
        self.assertTrue(self.gateway.can_set_webhook)
        self.gateway.set_webhook()
        self.assertEqual(self.gateway.integrated_webhook_state, "pending")
        self.gateway.remove_webhook()
        self.assertFalse(self.gateway.integrated_webhook_state)
        self.gateway.set_webhook()
        self.assertEqual(self.gateway.integrated_webhook_state, "pending")
        self.url_open(
            "/gateway/{}/{}/update?hub.verify_token={}&hub.challenge={}".format(
                self.gateway.gateway_type,
                self.webhook,
                self.gateway.whatsapp_security_key + "12",
                "22",
            ),
        ).raise_for_status()
        self.assertEqual(self.gateway.integrated_webhook_state, "pending")
        self.integrate_webhook()
        self.assertEqual(self.gateway.integrated_webhook_state, "integrated")
        self.gateway.remove_webhook()
        self.assertFalse(self.gateway.integrated_webhook_state)

    def test_gateway_map_by_state(self):
        self.gateway.webhook_key = self.webhook
        self.gateway.integrated_webhook_state = "integrated"
        gateway_model = self.env["mail.gateway"]
        # A verification request looks for the pending gateways first...
        self.assertFalse(
            gateway_model._get_gateway(
                self.webhook, state="pending", gateway_type="whatsapp"
            )
        )
        # ...and the messages must still find the integrated gateway.
        self.assertTrue(
            gateway_model._get_gateway(
                self.webhook, state="integrated", gateway_type="whatsapp"
            )
        )

    def integrate_webhook(self):
        self.url_open(
            "/gateway/{}/{}/update?hub.verify_token={}&hub.challenge={}".format(
                self.gateway.gateway_type,
                self.webhook,
                self.gateway.whatsapp_security_key,
                "22",
            ),
        ).raise_for_status()

    def set_message(self, message, webhook, headers=True):
        data = json.dumps(message)
        headers_dict = {"Content-Type": "application/json"}
        if headers:
            headers_dict["x-hub-signature-256"] = (
                "sha256=%s"
                % hmac.new(
                    self.gateway.webhook_secret.encode(),
                    data.encode(),
                    hashlib.sha256,
                ).hexdigest()
            )
        self.url_open(
            f"/gateway/{self.gateway.gateway_type}/{webhook}/update",
            data=data,
            headers=headers_dict,
        ).raise_for_status()

    def receive_message(self, message):
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        self.set_message(message, self.webhook)
        chat = self.env["discuss.channel"].search(
            [("gateway_id", "=", self.gateway.id)]
        )
        self.assertTrue(chat)
        self.assertTrue(chat.message_ids)
        return chat.message_ids

    def test_receive_message_01(self):
        message = self.receive_message(self.message_01)
        self.assertFalse(message.author_id)

    def test_receive_message_02(self):
        # Check that the partner is assigned automatically
        partner = self.env["res.partner"].create(
            {"name": "DEMO", "phone": "+34699999999"}
        )
        message = self.receive_message(self.message_01)
        self.assertEqual(message.author_id, partner)

    def test_receive_message_03(self):
        class GetImageResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"url": "http://demo.url", "mime_type": "image/png"}

            content = b"binary_data"

        with patch("requests.get") as get_mock:
            get_mock.return_value = GetImageResponse()
            self.receive_message(self.message_02)

    def test_post_no_signature_no_message(self):
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        self.set_message(self.message_01, self.webhook, False)
        self.assertFalse(
            self.env["discuss.channel"].search([("gateway_id", "=", self.gateway.id)])
        )

    def test_post_wrong_signature_no_message(self):
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        data = json.dumps(self.message_01)
        headers = {
            "Content-Type": "application/json",
            "x-hub-signature-256": (
                "sha256=1234%s"
                % hmac.new(
                    self.gateway.webhook_secret.encode(),
                    data.encode(),
                    hashlib.sha256,
                ).hexdigest()
            ),
        }
        self.url_open(
            f"/gateway/{self.gateway.gateway_type}/{self.webhook}/update",
            data=data,
            headers=headers,
        ).raise_for_status()
        self.assertFalse(
            self.env["discuss.channel"].search([("gateway_id", "=", self.gateway.id)])
        )

    def test_send_image(self):
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        composer = self.env["whatsapp.composer"].create(
            {
                "res_model": self.partner._name,
                "res_id": self.partner.id,
                "number_field_name": "mobile",
                "gateway_id": self.gateway.id,
            }
        )
        composer.action_view_whatsapp()
        channel = self.env["discuss.channel"].search(
            [("gateway_id", "=", self.gateway.id)]
        )

        with patch("requests.post") as post_mock:
            post_mock.return_value = MagicMock()
            channel.message_post(
                attachments=[("demo.png", b"IMAGE")],
                subtype_xmlid="mail.mt_comment",
                message_type="comment",
            )
            post_mock.assert_called()
            self.assertEqual(post_mock.call_count, 2)

    def test_send_document_error(self):
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        composer = self.env["whatsapp.composer"].create(
            {
                "res_model": self.partner._name,
                "res_id": self.partner.id,
                "number_field_name": "mobile",
                "gateway_id": self.gateway.id,
            }
        )
        composer.action_view_whatsapp()
        channel = self.env["discuss.channel"].search(
            [("gateway_id", "=", self.gateway.id)]
        )
        with mute_logger(
            "odoo.addons.mail_gateway_whatsapp.models.mail_gateway_whatsapp"
        ):
            message = channel.message_post(
                attachments=[("demo.xml", b"IMAGE")],
                subtype_xmlid="mail.mt_comment",
                message_type="comment",
            )
        self.assertEqual(message.notification_ids.notification_status, "exception")

    def test_send_message_text(self):
        """
        Test that the message is sent correctly
        - First message need a template
        - Second message does not need a template
        """
        ctx = {
            "default_res_model": self.partner._name,
            "default_res_id": self.partner.id,
            "default_number_field_name": "mobile",
            "default_composition_mode": "comment",
            "default_gateway_id": self.gateway.id,
        }
        self.gateway.whatsapp_account_id = "123456"
        form_composer = Form(self.env["whatsapp.composer"].with_context(**ctx))
        form_composer.body = "Body test"
        self.assertTrue(form_composer.is_required_template)
        self.assertTrue(form_composer._get_modifier("template_id", "required"))
        form_composer.template_id = self.ws_template
        composer = form_composer.save()
        self.assertEqual(composer.body, "Demo template")
        channel = self.partner._whatsapp_get_channel(
            composer.number_field_name, composer.gateway_id
        )
        message_domain = [
            ("gateway_type", "=", "whatsapp"),
            ("model", "=", channel._name),
            ("res_id", "=", channel.id),
        ]
        with RecordCapturer(self.env["mail.message"], message_domain) as capture, patch(
            "requests.post"
        ) as post_mock:
            post_mock.return_value = MagicMock()
            composer.action_send_whatsapp()
        self.assertEqual(len(capture.records), 1)
        self.assertEqual(capture.records.body, Markup("<p>Demo template</p>"))
        # second message
        form_composer = Form(self.env["whatsapp.composer"].with_context(**ctx))
        form_composer.body = "Body test"
        self.assertFalse(form_composer.is_required_template)
        self.assertFalse(form_composer._get_modifier("template_id", "required"))
        composer = form_composer.save()
        self.assertEqual(composer.body, "Body test")
        channel = self.partner._whatsapp_get_channel(
            composer.number_field_name, composer.gateway_id
        )
        message_domain = [
            ("gateway_type", "=", "whatsapp"),
            ("model", "=", channel._name),
            ("res_id", "=", channel.id),
        ]
        with RecordCapturer(self.env["mail.message"], message_domain) as capture, patch(
            "requests.post"
        ) as post_mock:
            post_mock.return_value = MagicMock()
            composer.action_send_whatsapp()
        self.assertEqual(len(capture.records), 1)
        self.assertEqual(capture.records.body, Markup("<p>Body test</p>"))

    def test_compose(self):
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        composer = self.env["whatsapp.composer"].create(
            {
                "res_model": self.partner._name,
                "res_id": self.partner.id,
                "number_field_name": "mobile",
                "gateway_id": self.gateway.id,
            }
        )
        composer.action_view_whatsapp()
        channel = self.env["discuss.channel"].search(
            [("gateway_id", "=", self.gateway.id)]
        )
        self.assertTrue(channel)
        self.assertFalse(channel.message_ids)
        with self.assertRaises(UserError):
            composer.action_send_whatsapp()
        composer.body = "DEMO"
        with patch("requests.post") as post_mock:
            post_mock.return_value = MagicMock()
            composer.action_send_whatsapp()
            post_mock.assert_called()
        channel.invalidate_recordset()
        self.assertTrue(channel.message_ids)

    def test_compose_as_gateway_user(self):
        # mail.gateway is only readable by administrators
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        composer = (
            self.env["whatsapp.composer"]
            .with_user(self.user)
            .with_context(
                default_res_model=self.partner._name,
                default_res_id=self.partner.id,
                default_number_field_name="phone",
            )
            .create({"body": "DEMO"})
        )
        self.assertEqual(composer.gateway_id, self.gateway)
        self.assertTrue(composer.is_required_template)
        composer.action_view_whatsapp()
        channel = self.env["discuss.channel"].search(
            [("gateway_id", "=", self.gateway.id)]
        )
        self.assertTrue(channel)
        self.assertTrue(channel.with_user(self.user)._generate_avatar_gateway())
        composer.is_required_template = False
        with patch("requests.post") as post_mock:
            post_mock.return_value = MagicMock()
            composer.action_send_whatsapp()
            post_mock.assert_called()
        self.assertEqual(channel.message_ids.author_id, self.user.partner_id)

    def test_channel_message_post_as_gateway_user(self):
        # mail.gateway is only readable by administrators, and the
        # /mail/message/post route posts on the channel as the current user
        self.gateway.webhook_key = self.webhook
        self.gateway.set_webhook()
        self.integrate_webhook()
        channel = self.partner._whatsapp_get_channel("phone", self.gateway)
        self.env.invalidate_all()
        with patch("requests.post") as post_mock:
            post_mock.return_value = MagicMock()
            message = channel.with_user(self.user).message_post(
                body="HELLO",
                message_type="comment",
                subtype_xmlid="mail.mt_comment",
            )
            post_mock.assert_called()
        self.assertEqual(message.gateway_type, "whatsapp")
        self.assertEqual(message.author_id, self.user.partner_id)
        self.assertTrue(message.gateway_notification_ids)

    def test_send_message_with_variable(self):
        ctx = {
            "default_res_model": self.partner._name,
            "default_res_id": self.partner.id,
            "default_number_field_name": "mobile",
            "default_composition_mode": "comment",
            "default_gateway_id": self.gateway.id,
        }
        tmpl_with_vars = self.env["mail.whatsapp.template"].create(
            {
                "name": "Partner Vars",
                "category": "utility",
                "language": "es",
                "header": "Hi {{1}}",
                "body": "Name: {{1}} · Tel: {{2}}",
                "gateway_id": self.gateway.id,
                "variable_ids": [Command.clear()],
                "state": "approved",
                "is_supported": True,
                "model_id": self.env["ir.model"]._get("res.partner").id,
            }
        )
        self.env["mail.whatsapp.template.variable"].create(
            {
                "name": "{{1}}",
                "line_type": "header",
                "template_id": tmpl_with_vars.id,
                "field_name": "name",
            }
        )
        self.env["mail.whatsapp.template.variable"].create(
            {
                "name": "{{1}}",
                "line_type": "body",
                "template_id": tmpl_with_vars.id,
                "field_name": "name",
            }
        )
        self.env["mail.whatsapp.template.variable"].create(
            {
                "name": "{{2}}",
                "line_type": "body",
                "template_id": tmpl_with_vars.id,
                "field_name": "mobile",
            }
        )
        self.env["mail.whatsapp.template.button"].create(
            {
                "name": "mobile",
                "button_type": "phone_number",
                "template_id": tmpl_with_vars.id,
                "call_number": "+34666555444",
            }
        )
        self.assertEqual(len(tmpl_with_vars.variable_ids), 3)
        self.assertEqual(len(tmpl_with_vars.button_ids), 1)
        self.gateway.whatsapp_account_id = "123456"
        form_composer = Form(self.env["whatsapp.composer"].with_context(**ctx))
        form_composer.template_id = tmpl_with_vars
        self.assertTrue(form_composer.is_required_template)
        self.assertTrue(form_composer._get_modifier("template_id", "required"))
        composer = form_composer.save()
        channel = self.partner._whatsapp_get_channel(
            composer.number_field_name, composer.gateway_id
        )
        message_domain = [
            ("gateway_type", "=", "whatsapp"),
            ("model", "=", channel._name),
            ("res_id", "=", channel.id),
        ]
        with RecordCapturer(self.env["mail.message"], message_domain) as capture, patch(
            "requests.post"
        ) as post_mock:
            post_mock.return_value = MagicMock()
            composer.action_send_whatsapp()
        # Assertions
        self.assertEqual(len(capture.records), 1)
        channel.invalidate_recordset()
        self.assertTrue(channel.message_ids)

    def test_send_message_with_dynamic_button(self):
        ctx = {
            "default_res_model": self.partner._name,
            "default_res_id": self.partner.id,
            "default_number_field_name": "mobile",
            "default_composition_mode": "comment",
            "default_gateway_id": self.gateway.id,
        }
        tmpl_with_vars_dynamic = self.env["mail.whatsapp.template"].create(
            {
                "name": "Dynamic Button",
                "category": "utility",
                "language": "es",
                "body": "Name: {{1}} · Tel: {{2}}",
                "gateway_id": self.gateway.id,
                "variable_ids": [Command.clear()],
                "state": "approved",
                "is_supported": True,
                "model_id": self.env["ir.model"]._get("res.partner").id,
            }
        )
        self.assertEqual(len(tmpl_with_vars_dynamic.variable_ids), 0)
        self.env["mail.whatsapp.template.variable"].create(
            {
                "name": "{{1}}",
                "line_type": "body",
                "template_id": tmpl_with_vars_dynamic.id,
                "field_name": "name",
            }
        )
        self.env["mail.whatsapp.template.variable"].create(
            {
                "name": "{{2}}",
                "line_type": "body",
                "template_id": tmpl_with_vars_dynamic.id,
                "field_name": "mobile",
            }
        )
        self.env["mail.whatsapp.template.button"].create(
            {
                "name": "1",
                "button_type": "url",
                "url_type": "dynamic",
                "template_id": tmpl_with_vars_dynamic.id,
                "website_url": "https://www.odoo.com",
            }
        )
        self.assertEqual(len(tmpl_with_vars_dynamic.variable_ids), 3)
        button = tmpl_with_vars_dynamic.variable_ids.search(
            [
                ("line_type", "=", "button"),
                ("template_id", "=", tmpl_with_vars_dynamic.id),
            ]
        )
        button.field_name = "name"
        self.gateway.whatsapp_account_id = "123456"
        form_composer = Form(self.env["whatsapp.composer"].with_context(**ctx))
        form_composer.template_id = tmpl_with_vars_dynamic
        self.assertTrue(form_composer.is_required_template)
        self.assertTrue(form_composer._get_modifier("template_id", "required"))
        composer = form_composer.save()
        channel = self.partner._whatsapp_get_channel(
            composer.number_field_name, composer.gateway_id
        )
        message_domain = [
            ("gateway_type", "=", "whatsapp"),
            ("model", "=", channel._name),
            ("res_id", "=", channel.id),
        ]
        with RecordCapturer(self.env["mail.message"], message_domain) as capture, patch(
            "requests.post"
        ) as post_mock:
            post_mock.return_value = MagicMock()
            composer.action_send_whatsapp()
        # Assertions
        self.assertEqual(len(capture.records), 1)
        channel.invalidate_recordset()
        self.assertTrue(channel.message_ids)
