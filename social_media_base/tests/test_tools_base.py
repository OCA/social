# Copyright 2026 Domatix <https://www.domatix.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import time

from freezegun import freeze_time

from odoo.tests import TransactionCase

from odoo.addons.social_media_base.tools import (
    is_media_attachment,
    is_media_request_valid,
    media_attachment_token,
)


class TestToolsBase(TransactionCase):
    def test_a_media_attachment_belongs_to_a_post(self):
        post = self.env["social.post"].create({"message": "Test post"})
        media = self.env["ir.attachment"].create(
            {
                "name": "photo.png",
                "datas": "dGVzdA==",
                "res_model": "social.post",
                "res_id": post.id,
            }
        )
        self.assertTrue(is_media_attachment(media))

    def test_an_attachment_of_another_model_is_not_a_media(self):
        partner = self.env["res.partner"].create({"name": "Test"})
        attachment = self.env["ir.attachment"].create(
            {
                "name": "report.pdf",
                "datas": "dGVzdA==",
                "res_model": "res.partner",
                "res_id": partner.id,
            }
        )
        self.assertFalse(is_media_attachment(attachment))

    def test_a_detached_attachment_is_not_a_media(self):
        attachment = self.env["ir.attachment"].create(
            {"name": "orphan.bin", "datas": "dGVzdA=="}
        )
        self.assertFalse(is_media_attachment(attachment))

    def test_the_token_signs_the_attachment(self):
        post = self.env["social.post"].create({"message": "Test post"})
        media = self.env["ir.attachment"].create(
            {
                "name": "photo.png",
                "datas": "dGVzdA==",
                "res_model": "social.post",
                "res_id": post.id,
            }
        )
        token = media_attachment_token(self.env, media.id)
        expires, signature = token.split(".", 1)
        self.assertTrue(expires.isdigit())
        self.assertEqual(len(signature), 32)
        self.assertTrue(is_media_request_valid(self.env, media, token))
        self.assertFalse(is_media_request_valid(self.env, media, "wrong"))

    def test_a_non_media_attachment_is_not_served_even_with_a_valid_token(self):
        post = self.env["social.post"].create({"message": "Test post"})
        media = self.env["ir.attachment"].create(
            {
                "name": "photo.png",
                "datas": "dGVzdA==",
                "res_model": "social.post",
                "res_id": post.id,
            }
        )
        partner = self.env["res.partner"].create({"name": "Test"})
        attachment = self.env["ir.attachment"].create(
            {
                "name": "report.pdf",
                "datas": "dGVzdA==",
                "res_model": "res.partner",
                "res_id": partner.id,
            }
        )
        token = media_attachment_token(self.env, attachment.id)
        self.assertFalse(is_media_request_valid(self.env, attachment, token))
        self.assertFalse(is_media_request_valid(self.env, media, ""))

    def test_the_token_accepts_an_explicit_expiration(self):
        post = self.env["social.post"].create({"message": "Test post"})
        media = self.env["ir.attachment"].create(
            {
                "name": "photo.png",
                "datas": "dGVzdA==",
                "res_model": "social.post",
                "res_id": post.id,
            }
        )
        with freeze_time("2026-01-01 12:00:00"):
            expires = int(time.time()) + 10
            token = media_attachment_token(self.env, media.id, expires=expires)
            self.assertTrue(is_media_request_valid(self.env, media, token))
        with freeze_time("2026-01-01 12:00:11"):
            self.assertFalse(is_media_request_valid(self.env, media, token))

    def test_the_token_expires(self):
        post = self.env["social.post"].create({"message": "Test post"})
        media = self.env["ir.attachment"].create(
            {
                "name": "photo.png",
                "datas": "dGVzdA==",
                "res_model": "social.post",
                "res_id": post.id,
            }
        )
        with freeze_time("2026-01-01 12:00:00"):
            token = media_attachment_token(self.env, media.id)
            self.assertTrue(is_media_request_valid(self.env, media, token))
            expires, signature = token.split(".", 1)
            self.assertFalse(
                is_media_request_valid(
                    self.env, media, f"{int(expires) + 1}.{signature}"
                )
            )
        with freeze_time("2026-01-01 13:00:01"):
            self.assertFalse(is_media_request_valid(self.env, media, token))

    def test_the_token_is_keyed_on_the_database_secret(self):
        post = self.env["social.post"].create({"message": "Test post"})
        media = self.env["ir.attachment"].create(
            {
                "name": "photo.png",
                "datas": "dGVzdA==",
                "res_model": "social.post",
                "res_id": post.id,
            }
        )
        token = media_attachment_token(self.env, media.id)
        self.env["ir.config_parameter"].sudo().set_param(
            "database.secret", "another-secret"
        )
        self.assertNotEqual(media_attachment_token(self.env, media.id), token)
