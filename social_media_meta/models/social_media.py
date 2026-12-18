from odoo import fields, models


class SocialMedia(models.Model):
    """Registers Facebook and Instagram as available social media channels."""

    _inherit = "social.media"

    media_type = fields.Selection(
        selection_add=[
            ("facebook", "Facebook"),
            ("instagram", "Instagram"),
        ],
        ondelete={
            "facebook": "cascade",
            "instagram": "cascade",
        },
    )

    def _get_utm_medium(self):
        self.ensure_one()
        if not self.utm_medium_id:
            if self.media_type == "facebook":
                return (
                    self.env.ref("utm.utm_medium_facebook", raise_if_not_found=False)
                    or super()._get_utm_medium()
                )
            if self.media_type == "instagram":
                return (
                    self.env.ref("utm.utm_medium_instagram", raise_if_not_found=False)
                    or super()._get_utm_medium()
                )
        return super()._get_utm_medium()

    def action_open_account(self):
        res = super().action_open_account()
        if self.media_type in ("facebook", "instagram"):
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
