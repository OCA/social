from odoo.exceptions import ValidationError
from odoo.tests import Form
from odoo.tests.common import TransactionCase


class TestMailActivityDefaultAssignee(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = (
            cls.env["res.partner"]
            .with_user(cls.env.ref("base.user_admin"))
            .create({"name": "Default assignee test"})
        )
        create_uid = cls.env["ir.model.fields"].search(
            [("name", "=", "create_uid"), ("model", "=", "res.partner")], limit=1
        )
        cls.todo_act_type = cls.env["mail.activity.type"].create(
            {
                "name": "Custom To-Do",
                "category": "default",
                "res_model": "res.partner",
                "default_user_field_id": create_uid.id,
            }
        )

    def test_mail_activity_default_assignee(self):
        creator = self.partner.create_uid
        wizard_form = Form(
            self.env["mail.activity.schedule"]
            .with_context(
                active_ids=self.partner.ids,
                active_id=self.partner.id,
                active_model="res.partner",
            )
            .create(
                {
                    "activity_type_id": self.todo_act_type.id,
                }
            )
        )
        self.assertEqual(wizard_form.activity_user_id, creator)

    def test_explicit_default_user_takes_precedence(self):
        user = self.env.ref("base.user_admin")
        self.todo_act_type.default_user_id = user
        wizard = (
            self.env["mail.activity.schedule"]
            .with_context(
                active_ids=self.partner.ids,
                active_model="res.partner",
            )
            .create({"activity_type_id": self.todo_act_type.id})
        )
        self.assertEqual(wizard.activity_user_id, user)

    def test_clear_default_user_field(self):
        self.todo_act_type.default_user_field_id = False
        wizard = (
            self.env["mail.activity.schedule"]
            .with_context(
                active_ids=self.partner.ids,
                active_model="res.partner",
            )
            .create({"activity_type_id": self.todo_act_type.id})
        )
        self.assertEqual(wizard.activity_user_id, self.env.user)

    def test_wrong_model_field(self):
        field = self.env["ir.model.fields"]._get("res.users", "create_uid")
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.todo_act_type.default_user_field_id = field
