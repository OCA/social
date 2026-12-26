import logging
from odoo import models

_logger = logging.getLogger(__name__)


class SocialPostAccount(models.Model):
    _inherit = "social.post.account"

    def _action_post(self, post_id):
        res = super()._action_post(post_id)
        if any(account.media_type == "tiktok" for account in post_id.account_ids):
            post_accounts = post_id._filter_by_media_types(["tiktok"])
            images, videos = post_id._medias_for_publication()
            for post_account in post_accounts:
                with post_account._publish_guard():
                    post_account._check_publishable()
                    acc = post_account.account_id
                    remote_ref, media_refs = post_account._publish_attempt(
                        acc._tiktok_create_post,
                        message=post_account.message,
                        image_ids=images,
                        video_ids=videos,
                    )
                    if remote_ref:
                        post_account._register_publish_success(
                            remote_ref,
                            "",
                            media_refs,
                            bool(videos),
                        )
                    else:
                        post_account._register_publish_refused(
                            self.env._("Missing TikTok Access Token. Please reconnect the account.")
                        )
        return res
