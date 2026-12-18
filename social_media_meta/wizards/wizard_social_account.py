from odoo import fields, models, _
from odoo.exceptions import UserError


class WizardSocialAccount(models.TransientModel):
    _inherit = "wizard.social.account"

    meta_page_id = fields.Char(string="Meta Page / IG Account ID")
    meta_access_token = fields.Char(string="Meta Access Token")
    meta_account_name = fields.Char(string="Account Display Name (Optional)")

    def _connect_meta_account(self, existing_account=None):
        self.ensure_one()
        page_id = (self.meta_page_id or (existing_account.meta_page_id if existing_account else "") or "").strip()
        token = (self.meta_access_token or (existing_account.meta_access_token if existing_account else "") or "").strip()
        if not page_id or not token:
            raise UserError(_("Both Meta Page / IG Account ID and Access Token are required."))

        Account = self.env["social.account"].sudo()
        temp_acc = existing_account or Account.new({
            "media_id": self.media_id.id,
            "meta_page_id": page_id,
            "meta_access_token": token,
        })
        temp_acc_vals = {"meta_page_id": page_id, "meta_access_token": token}
        if existing_account:
            existing_account.sudo().write(temp_acc_vals)
            acc = existing_account
        else:
            acc = Account.create({
                "name": (self.meta_account_name or "").strip() or f"{self.media_id.name} ({page_id})",
                "media_id": self.media_id.id,
                "meta_page_id": page_id,
                "meta_access_token": token,
            })

        # Validate token and fetch real page/IG name
        try:
            fields_q = "id,name,username" if self.media_type == "instagram" else "id,name"
            info = acc._meta_graph_request("GET", page_id, params={"fields": fields_q})
            fetched_name = (self.meta_account_name or "").strip() or info.get("username") or info.get("name")
            if fetched_name:
                acc.sudo().write({"name": fetched_name})
            acc._refresh_statistics()
        except Exception as e:
            if not existing_account:
                acc.sudo().unlink()
            raise UserError(_("Could not connect Meta account: %s") % e)

        return {"type": "ir.actions.act_window_close"}

    def _action_add_account(self):
        if self.media_type in ("facebook", "instagram"):
            return self._connect_meta_account()
        return super()._action_add_account()

    def _update_account(self):
        if self.media_type in ("facebook", "instagram"):
            return self._connect_meta_account(existing_account=self.account_id)
        return super()._update_account()
