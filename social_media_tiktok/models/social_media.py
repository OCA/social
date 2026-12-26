from odoo import fields, models


class SocialMedia(models.Model):
    """Registers TikTok as an available social media channel."""

    _inherit = "social.media"

    media_type = fields.Selection(
        selection_add=[("tiktok", "TikTok")],
        ondelete={"tiktok": "cascade"},
    )

    def _get_utm_medium(self):
        self.ensure_one()
        if not self.utm_medium_id and self.media_type == "tiktok":
            return (
                self.env.ref("utm.utm_medium_tiktok", raise_if_not_found=False)
                or super()._get_utm_medium()
            )
        return super()._get_utm_medium()

    def action_open_account(self):
        res = super().action_open_account()
        if self.media_type == "tiktok":
            return {
                "res_model": "wizard.social.account",
                "views": [[False, "form"]],
                "target": "new",
                "type": "ir.actions.act_window",
                "context": {
                    "default_media_id": self.id,
                },
            }
        return res
