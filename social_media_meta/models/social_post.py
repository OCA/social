from odoo import fields, models


class SocialPost(models.Model):
    _inherit = "social.post"

    meta_post_type = fields.Selection(
        [
            ("post", "Normal Post"),
            ("story", "Story"),
        ],
        string="Post Type",
        default="post",
        required=True,
        help="Choose whether to publish as a normal feed post or a 24-hour Story (Facebook & Instagram).",
    )
