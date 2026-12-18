import base64
import json
import logging
import time
import requests
from odoo import fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

META_GRAPH_URL = "https://graph.facebook.com/v21.0"


class SocialAccount(models.Model):
    _inherit = "social.account"

    meta_page_id = fields.Char(
        string="Meta Page / IG Account ID",
        help="Facebook Page ID or Instagram Business Account ID.",
    )
    meta_access_token = fields.Char(
        string="Meta Access Token",
        groups="social_media_base.group_social_manager,base.group_system",
    )

    def _meta_graph_request(self, method, path, params=None, data=None, files=None, access_token=None):
        self.ensure_one()
        token = (access_token or self.meta_access_token or "").strip()
        if not token:
            raise UserError(_("Missing Meta Access Token on account '%s'.") % self.name)
        url = f"{META_GRAPH_URL}/{path.lstrip('/')}"
        req_params = dict(params or {})
        req_params["access_token"] = token
        last_err = None
        for attempt in range(3):
            resp = requests.request(
                method,
                url,
                params=req_params,
                data=data,
                files=files,
                timeout=60,
            )
            try:
                payload = resp.json()
            except Exception:
                payload = {"error": {"message": resp.text}}
            if resp.status_code >= 400 or "error" in payload:
                err_obj = payload.get("error", {}) if isinstance(payload, dict) else {}
                err_code = err_obj.get("code")
                err_msg = err_obj.get("error_user_msg") or err_obj.get("message") or resp.text
                last_err = err_msg
                if err_code == 1 and attempt < 2:
                    _logger.warning(
                        "Meta Graph API transient (#1) on %s %s (attempt %s/3): %s",
                        method,
                        path,
                        attempt + 1,
                        payload,
                    )
                    time.sleep(3)
                    continue
                raise UserError(_("Meta Graph API error: %s") % err_msg)
            return payload
        raise UserError(_("Meta Graph API error: %s") % (last_err or _("Unknown error")))

    def action_validate_meta_token(self):
        self.ensure_one()
        if self.media_type not in ("facebook", "instagram"):
            return
        fields_q = "id,name,username,followers_count" if self.media_type == "instagram" else "id,name,fan_count,followers_count"
        data = self._meta_graph_request("GET", self.meta_page_id, params={"fields": fields_q})
        display_name = data.get("username") or data.get("name") or self.name
        if display_name and display_name != self.name:
            self.name = display_name
        self._notify_user_client(
            notif_type="social_form_success",
            notif_message=_("Meta token is valid for '%s'.") % display_name,
            media=self.media_type,
            account_name=display_name,
        )

    def _get_public_attachment_url(self, attachment):
        base_url = (self.env["ir.config_parameter"].sudo().get_param("web.base.url") or "").rstrip("/")
        if not base_url:
            raise UserError(_("web.base.url must be configured to publish media to Instagram."))
        if not attachment.access_token:
            attachment.sudo().generate_access_token()
        return f"{base_url}/web/content/{attachment.id}?access_token={attachment.access_token}"

    def _get_facebook_page_token(self):
        """Resolve Page Access Token from a System User / User token when possible."""
        self.ensure_one()
        token = (self.meta_access_token or "").strip()
        if not token or not self.meta_page_id:
            return token
        try:
            res = self._meta_graph_request(
                "GET",
                self.meta_page_id.strip(),
                params={"fields": "access_token"},
                access_token=token,
            )
            page_token = (res.get("access_token") or "").strip()
            if page_token:
                return page_token
        except Exception as exc:
            _logger.debug("Could not resolve page access_token from token: %s", exc)
        return token

    def _meta_create_facebook_post(self, message="", image_ids=None, video_ids=None, post_type="post"):
        self.ensure_one()
        if not self.meta_access_token or not self.meta_page_id:
            return False, []

        page_id = self.meta_page_id.strip()
        page_token = self._get_facebook_page_token()
        media_refs = []

        if post_type == "story":
            if video_ids:
                att = video_ids[0]
                raw_bytes = base64.b64decode(att.datas or b"")
                start_res = self._meta_graph_request(
                    "POST",
                    f"{page_id}/video_stories",
                    data={"upload_phase": "start"},
                    access_token=page_token,
                )
                video_id = start_res.get("video_id")
                upload_url = start_res.get("upload_url")
                if not video_id or not upload_url:
                    raise UserError(_("Failed to initialize Facebook Video Story upload."))
                up_resp = requests.post(
                    upload_url,
                    headers={
                        "Authorization": f"OAuth {page_token}",
                        "offset": "0",
                        "file_size": str(len(raw_bytes)),
                    },
                    data=raw_bytes,
                    timeout=120,
                )
                if up_resp.status_code >= 400:
                    raise UserError(_("Facebook Video Story upload failed: %s") % up_resp.text)
                time.sleep(2)
                fin_res = self._meta_graph_request(
                    "POST",
                    f"{page_id}/video_stories",
                    data={"upload_phase": "finish", "video_id": video_id},
                    access_token=page_token,
                )
                media_refs.append(str(video_id))
                story_id = fin_res.get("post_id") or fin_res.get("id") or video_id
                return str(story_id), media_refs

            if not image_ids:
                raise UserError(_("Facebook Stories require at least one image or video attachment."))
            att = image_ids[0]
            raw_bytes = base64.b64decode(att.datas or b"")
            up = self._meta_graph_request(
                "POST",
                f"{page_id}/photos",
                data={"published": "false"},
                files={"source": (att.name or "story.jpg", raw_bytes, att.mimetype or "image/jpeg")},
                access_token=page_token,
            )
            photo_id = up.get("id")
            if not photo_id:
                raise UserError(_("Failed to upload photo for Facebook Story."))
            media_refs.append(str(photo_id))
            res = self._meta_graph_request(
                "POST",
                f"{page_id}/photo_stories",
                data={"photo_id": photo_id},
                access_token=page_token,
            )
            story_id = res.get("post_id") or res.get("id") or photo_id
            return str(story_id), media_refs

        if video_ids:
            att = video_ids[0]
            raw_bytes = base64.b64decode(att.datas or b"")
            res = self._meta_graph_request(
                "POST",
                f"{page_id}/videos",
                data={"description": message or ""},
                files={"source": (att.name or "video.mp4", raw_bytes, att.mimetype or "video/mp4")},
                access_token=page_token,
            )
            vid_id = res.get("id")
            if vid_id:
                media_refs.append(str(vid_id))
            return str(vid_id), media_refs

        if image_ids:
            if len(image_ids) == 1:
                att = image_ids[0]
                raw_bytes = base64.b64decode(att.datas or b"")
                res = self._meta_graph_request(
                    "POST",
                    f"{page_id}/photos",
                    data={"caption": message or ""},
                    files={"source": (att.name or "image.jpg", raw_bytes, att.mimetype or "image/jpeg")},
                    access_token=page_token,
                )
                post_id = res.get("post_id") or res.get("id")
                media_refs.append(str(res.get("id") or post_id))
                return str(post_id), media_refs
            else:
                attached_media = []
                for att in image_ids[:10]:
                    raw_bytes = base64.b64decode(att.datas or b"")
                    up = self._meta_graph_request(
                        "POST",
                        f"{page_id}/photos",
                        data={"published": "false"},
                        files={"source": (att.name or "image.jpg", raw_bytes, att.mimetype or "image/jpeg")},
                        access_token=page_token,
                    )
                    if up.get("id"):
                        attached_media.append({"media_fbid": up["id"]})
                        media_refs.append(str(up["id"]))
                res = self._meta_graph_request(
                    "POST",
                    f"{page_id}/feed",
                    data={
                        "message": message or "",
                        "attached_media": json.dumps(attached_media),
                    },
                    access_token=page_token,
                )
                return str(res.get("id")), media_refs

        res = self._meta_graph_request(
            "POST",
            f"{page_id}/feed",
            data={"message": message or ""},
            access_token=page_token,
        )
        return str(res.get("id")), media_refs

    def _meta_wait_and_publish_ig_container(self, ig_id, creation_id, wait_for_video=False, max_wait=60):
        if wait_for_video and creation_id:
            deadline = time.time() + max_wait
            while time.time() < deadline:
                st = self._meta_graph_request("GET", str(creation_id), params={"fields": "status_code"})
                code = st.get("status_code")
                if code == "FINISHED":
                    break
                if code in ("ERROR", "EXPIRED"):
                    raise UserError(_("Instagram video processing failed (status: %s).") % code)
                time.sleep(3)
        return self._meta_graph_request(
            "POST",
            f"{ig_id}/media_publish",
            data={"creation_id": creation_id},
        )

    def _meta_create_instagram_post(self, message="", image_ids=None, video_ids=None, post_type="post"):
        self.ensure_one()
        if not self.meta_access_token or not self.meta_page_id:
            return False, []

        ig_id = self.meta_page_id.strip()
        media_refs = []

        if post_type == "story":
            if not image_ids and not video_ids:
                raise UserError(_("Instagram Stories require at least one image or video attachment."))
            if video_ids:
                vid_url = self._get_public_attachment_url(video_ids[0])
                container_data = {"media_type": "STORIES", "video_url": vid_url}
            else:
                img_url = self._get_public_attachment_url(image_ids[0])
                container_data = {"media_type": "STORIES", "image_url": img_url}
            container = self._meta_graph_request(
                "POST",
                f"{ig_id}/media",
                data=container_data,
            )
            creation_id = container.get("id")
            media_refs.append(str(creation_id))
            pub = self._meta_wait_and_publish_ig_container(ig_id, creation_id, wait_for_video=bool(video_ids))
            return str(pub.get("id")), media_refs

        if video_ids:
            vid_url = self._get_public_attachment_url(video_ids[0])
            container = self._meta_graph_request(
                "POST",
                f"{ig_id}/media",
                data={"media_type": "REELS", "video_url": vid_url, "caption": message or ""},
            )
            creation_id = container.get("id")
            media_refs.append(str(creation_id))
            pub = self._meta_wait_and_publish_ig_container(ig_id, creation_id, wait_for_video=True)
            return str(pub.get("id")), media_refs

        if not image_ids:
            raise UserError(_("Instagram requires at least one image or video attachment to publish a post."))

        if len(image_ids) == 1:
            img_url = self._get_public_attachment_url(image_ids[0])
            container = self._meta_graph_request(
                "POST",
                f"{ig_id}/media",
                data={"image_url": img_url, "caption": message or ""},
            )
            creation_id = container.get("id")
            media_refs.append(str(creation_id))
            pub = self._meta_graph_request(
                "POST",
                f"{ig_id}/media_publish",
                data={"creation_id": creation_id},
            )
            return str(pub.get("id")), media_refs

        child_ids = []
        for att in image_ids[:10]:
            img_url = self._get_public_attachment_url(att)
            item = self._meta_graph_request(
                "POST",
                f"{ig_id}/media",
                data={"image_url": img_url, "is_carousel_item": "true"},
            )
            if item.get("id"):
                child_ids.append(str(item["id"]))
                media_refs.append(str(item["id"]))
        carousel = self._meta_graph_request(
            "POST",
            f"{ig_id}/media",
            data={
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": message or "",
            },
        )
        pub = self._meta_graph_request(
            "POST",
            f"{ig_id}/media_publish",
            data={"creation_id": carousel.get("id")},
        )
        return str(pub.get("id")), media_refs

    def _refresh_statistics(self):
        meta_accounts = self.filtered(lambda account: account.media_type in ("facebook", "instagram"))
        refreshed = False
        for account in meta_accounts:
            if account._meta_refresh_statistics():
                refreshed = True
        other = self - meta_accounts
        other_refreshed = super(SocialAccount, other)._refresh_statistics() if other else False
        return refreshed or other_refreshed

    def _meta_refresh_statistics(self):
        self.ensure_one()
        if not self.meta_access_token or not self.meta_page_id:
            return False
        try:
            fields_q = "followers_count" if self.media_type == "instagram" else "fan_count,followers_count"
            data = self._meta_graph_request("GET", self.meta_page_id, params={"fields": fields_q})
            followers = data.get("followers_count") or data.get("fan_count") or 0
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
            _logger.warning("Failed refreshing Meta stats for %s: %s", self.name, e)
            return False
