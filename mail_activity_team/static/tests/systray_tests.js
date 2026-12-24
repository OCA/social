/* global QUnit */
/* Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
   License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html). */
odoo.define("mail_activity_team.systray.ActivityMenuTests", function (require) {
    "use strict";

    const {
        afterEach,
        beforeEach,
        start,
    } = require("mail/static/src/utils/test_utils.js");
    const ActivityMenu = require("mail.systray.ActivityMenu");
    const session = require("web.session");
    const testUtils = require("web.test_utils");

    QUnit.module("mail_activity_team", {}, function () {
        QUnit.module("ActivityMenu", {
            beforeEach() {
                beforeEach(this);
            },
            afterEach() {
                afterEach(this);
            },
        });

        QUnit.test("team tab opens the records in the team context", async function (
            assert
        ) {
            assert.expect(5);

            const {widget} = await start({
                data: this.data,
                mockRPC: function (route, args) {
                    if (args.method === "systray_get_activities") {
                        const count = args.kwargs.context.team_activities ? 2 : 1;
                        return Promise.resolve([
                            {
                                name: "Contact",
                                model: "res.partner",
                                type: "activity",
                                planned_count: 0,
                                today_count: 0,
                                overdue_count: count,
                                total_count: count,
                            },
                        ]);
                    }
                    return this._super(route, args);
                },
            });
            const activityMenu = new ActivityMenu(widget);
            await activityMenu.appendTo($("#qunit-fixture"));
            testUtils.mock.intercept(
                activityMenu,
                "do_action",
                function (event) {
                    assert.deepEqual(event.data.action.context, {
                        team_activities: 1,
                        search_default_activities_overdue: 1,
                    });
                    assert.notOk("team_activities" in session.user_context);
                },
                true
            );
            await testUtils.dom.click(activityMenu.$(".dropdown-toggle"));
            await testUtils.dom.click(activityMenu.$(".team_activities"));
            assert.strictEqual(activityMenu.$(".o_notification_counter").text(), "2");
            const $overdue = activityMenu.$(".o_activity_filter_button");
            assert.strictEqual(parseInt($overdue.text(), 10), 2);
            await testUtils.dom.click($overdue);
            assert.strictEqual(activityMenu.$(".o_notification_counter").text(), "1");
            widget.destroy();
        });
    });
});
