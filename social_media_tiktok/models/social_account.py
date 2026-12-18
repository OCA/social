import logging
import requests
from odoo import fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

TIKTOK_API_URL = "https://open.tiktokapis.com/v2"


class SocialAccount(models.Model):
    _inherit = "social.account"

    tiktok_open_id = fields.Char(
        string="TikTok Open ID",
        help="TikTok Open ID / Account identifier returned by TikTok Open API.",
    )
    tiktok_access_token = fields.Char(
        string="TikTok Access Token",
        groups="social_media_base.group_social_manager,base.group_system",
    )

    def _tiktok_api_request(self, method, path, params=None, json_body=None):
        self.ensure_one()
        token = (self.tiktok_access_token or "").strip()
        if not token:
            raise UserError(_("Missing TikTok Access Token on account '%s'.") % self.name)
        url = f"{TIKTOK_API_URL}/{path.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
        }
        resp = requests.request(
            method,
            url,
            headers=headers,
            params=params,
            json=json_body,
            timeout=30,
        )
        try:
            payload = resp.json()
        except Exception:
            payload = {"error": {"message": resp.text}}
        err_obj = payload.get("error") or {}
        if resp.status_code >= 400 or (isinstance(err_obj, dict) and err_obj.get("code") not in (None, "ok")):
            err_msg = err_obj.get("message") or resp.text
            raise UserError(_("TikTok API error: %s") % err_msg)
        return payload

    def action_validate_tiktok_token(self):
        self.ensure_one()
        if self.media_type != "tiktok":
            return
        res = self._tiktok_api_request(
            "GET",
            "user/info/",
            params={"fields": "open_id,display_name,follower_count"},
        )
        user_data = (res.get("data") or {}).get("user") or {}
        display_name = user_data.get("display_name") or self.name
        vals = {}
        if display_name and display_name != self.name:
            vals["name"] = display_name
        if user_data.get("open_id") and not self.tiktok_open_id:
            vals["tiktok_open_id"] = user_data["open_id"]
        if vals:
            self.write(vals)
        self._notify_user_client(
            notif_type="social_form_success",
            notif_message=_("TikTok token is valid for '%s'.") % display_name,
            media=self.media_type,
            account_name=display_name,
        )

    def _get_public_attachment_url(self, attachment):
        base_url = (self.env["ir.config_parameter"].sudo().get_param("web.base.url") or "").rstrip("/")
        if not base_url:
            raise UserError(_("web.base.url must be configured to publish media to TikTok."))
        if not attachment.access_token:
            attachment.sudo().generate_access_token()
        return f"{base_url}/web/content/{attachment.id}?access_token={attachment.access_token}"

    def _tiktok_create_post(self, message="", image_ids=None, video_ids=None):
        self.ensure_one()
        if not self.tiktok_access_token:
            return False, []
        if not video_ids and not image_ids:
            raise UserError(_("TikTok requires a video or at least one image attachment to publish."))

        media_refs = []
        if video_ids:
            vid_url = self._get_public_attachment_url(video_ids[0])
            res = self._tiktok_api_request(
                "POST",
                "post/publish/video/init/",
                json_body={
                    "post_info": {
                        "title": (message or "")[:2200],
                        "privacy_level": "PUBLIC_TO_EVERYONE",
                    },
                    "source_info": {
                        "source": "PULL_FROM_URL",
                        "video_url": vid_url,
                    },
                },
            )
            pub_id = (res.get("data") or {}).get("publish_id")
            if pub_id:
                media_refs.append(str(pub_id))
            return str(pub_id or ""), media_refs

        photo_urls = [self._get_public_attachment_url(att) for att in image_ids[:35]]
        res = self._tiktok_api_request(
            "POST",
            "post/publish/content/init/",
            json_body={
                "post_info": {
                    "title": (message or "")[:2200],
                    "privacy_level": "PUBLIC_TO_EVERYONE",
                },
                "source_info": {
                    "source": "PULL_FROM_URL",
                    "photo_cover_index": 0,
                    "photo_images": photo_urls,
                },
                "post_mode": "DIRECT_POST",
                "media_type": "PHOTO",
            },
        )
        pub_id = (res.get("data") or {}).get("publish_id")
        if pub_id:
            media_refs.append(str(pub_id))
        return str(pub_id or ""), media_refs

    def _refresh_statistics(self):
        tiktok_accounts = self.filtered(lambda account: account.media_type == "tiktok")
        refreshed = False
        for account in tiktok_accounts:
            if account._tiktok_refresh_statistics():
                refreshed = True
        other = self - tiktok_accounts
        other_refreshed = super(SocialAccount, other)._refresh_statistics() if other else False
        return refreshed or other_refreshed

    def _tiktok_refresh_statistics(self):
        self.ensure_one()
        if not self.tiktok_access_token:
            return False
        try:
            res = self._tiktok_api_request(
                "GET",
                "user/info/",
                params={"fields": "open_id,display_name,follower_count"},
            )
            user_data = (res.get("data") or {}).get("user") or {}
            followers = user_data.get("follower_count") or 0
            today = fields.Date.context_today(self)
            Stat = self.env["social.account.statistics"].sudo()
            existing = Stat.search([("account_id", "=", self.id), ("date", "=", today)], limit=1)
            vals = {"account_id": self.id, "date": today, "followers": int(followers)}
            if existing:
                existing.write(vals)
            else:
                Stat.create(vals)
            return True
        except Exception as e:
            _logger.warning("Failed refreshing TikTok stats for %s: %s", self.name, e)
            return False
