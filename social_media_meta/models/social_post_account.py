import logging
from odoo import models

_logger = logging.getLogger(__name__)


class SocialPostAccount(models.Model):
    _inherit = "social.post.account"

    def _action_post(self, post_id):
        res = super()._action_post(post_id)
        if any(account.media_type in ("facebook", "instagram") for account in post_id.account_ids):
            post_accounts = post_id._filter_by_media_types(["facebook", "instagram"])
            images, videos = post_id._medias_for_publication()
            for post_account in post_accounts:
                with post_account._publish_guard():
                    post_account._check_publishable()
                    acc = post_account.account_id
                    post_type = getattr(post_id, "meta_post_type", "post") or "post"
                    if acc.media_type == "facebook":
                        remote_ref, media_refs = post_account._publish_attempt(
                            acc._meta_create_facebook_post,
                            message=post_account.message,
                            image_ids=images,
                            video_ids=videos,
                            post_type=post_type,
                        )
                        post_url = f"https://www.facebook.com/{remote_ref}" if remote_ref else ""
                    else:
                        remote_ref, media_refs = post_account._publish_attempt(
                            acc._meta_create_instagram_post,
                            message=post_account.message,
                            image_ids=images,
                            video_ids=videos,
                            post_type=post_type,
                        )
                        post_url = ""
                        if remote_ref:
                            try:
                                info = acc._meta_graph_request("GET", remote_ref, params={"fields": "permalink"})
                                post_url = info.get("permalink") or ""
                            except Exception:
                                post_url = ""
                    if remote_ref:
                        post_account._register_publish_success(
                            remote_ref,
                            post_url,
                            media_refs,
                            bool(videos),
                        )
                    else:
                        post_account._register_publish_refused(
                            self.env._("Missing Meta Page/IG ID or Access Token. Please reconnect the account.")
                        )
        return res
