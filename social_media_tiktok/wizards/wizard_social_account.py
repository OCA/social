from odoo import fields, models, _
from odoo.exceptions import UserError


class WizardSocialAccount(models.TransientModel):
    _inherit = "wizard.social.account"

    tiktok_open_id = fields.Char(string="TikTok Open ID (Optional)")
    tiktok_access_token = fields.Char(string="TikTok Access Token")
    tiktok_account_name = fields.Char(string="Account Display Name (Optional)")

    def _connect_tiktok_account(self, existing_account=None):
        self.ensure_one()
        token = (self.tiktok_access_token or (existing_account.tiktok_access_token if existing_account else "") or "").strip()
        open_id = (self.tiktok_open_id or (existing_account.tiktok_open_id if existing_account else "") or "").strip()
        if not token:
            raise UserError(_("TikTok Access Token is required."))

        Account = self.env["social.account"].sudo()
        if existing_account:
            upd = {"tiktok_access_token": token}
            if open_id:
                upd["tiktok_open_id"] = open_id
            existing_account.sudo().write(upd)
            acc = existing_account
        else:
            acc = Account.create({
                "name": (self.tiktok_account_name or "").strip() or (f"TikTok ({open_id})" if open_id else "TikTok Account"),
                "media_id": self.media_id.id,
                "tiktok_open_id": open_id or False,
                "tiktok_access_token": token,
            })

        try:
            res = acc._tiktok_api_request(
                "GET",
                "user/info/",
                params={"fields": "open_id,display_name,follower_count"},
            )
            user_data = (res.get("data") or {}).get("user") or {}
            fetched_name = (self.tiktok_account_name or "").strip() or user_data.get("display_name")
            upd = {}
            if fetched_name:
                upd["name"] = fetched_name
            if user_data.get("open_id"):
                upd["tiktok_open_id"] = user_data["open_id"]
            if upd:
                acc.sudo().write(upd)
            acc._refresh_statistics()
        except Exception as e:
            if not existing_account:
                acc.sudo().unlink()
            raise UserError(_("Could not connect TikTok account: %s") % e)

        return {"type": "ir.actions.act_window_close"}

    def _action_add_account(self):
        if self.media_type == "tiktok":
            return self._connect_tiktok_account()
        return super()._action_add_account()

    def _update_account(self):
        if self.media_type == "tiktok":
            return self._connect_tiktok_account(existing_account=self.account_id)
        return super()._update_account()
