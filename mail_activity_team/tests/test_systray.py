# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo.tests.common import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestSystray(HttpCase):
    def test_systray(self):
        self.browser_js("/web/tests?module=mail_activity_team", "", login="admin")
