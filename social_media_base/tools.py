# Copyright 2026 Domatix <https://www.domatix.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

"""Helpers shared by the connector modules of *Social Media Base*."""

import hmac
import time

from odoo.tools.misc import hmac as hmac_sign

MEDIA_MODELS = ("social.post", "social.post.account")
MEDIA_ATTACHMENT_URL_TTL = 3600


def _media_attachment_signature(env, attachment_id, expires):
    return hmac_sign(
        env["ir.config_parameter"].sudo().env,
        "social_media_base.media_attachment",
        f"{attachment_id}:{expires}",
    )[:32]


def is_media_attachment(attachment):
    """Return whether an attachment is a media of a social post.

    Connectors expose public endpoints so the social networks can fetch the
    images and videos of a post while publishing it. Those endpoints must not
    hand out any other attachment of the database, so the record the
    attachment is anchored to is what tells them apart.

    :param attachment: the ``ir.attachment`` to check.
    :rtype: bool
    """
    return bool(
        attachment.exists()
        and attachment.res_id
        and attachment.res_model in MEDIA_MODELS
    )


def media_attachment_token(env, attachment_id, expires=None):
    """Return the signed token a public media endpoint asks for.

    The endpoints are public so the social networks can download the media,
    but an unsigned id is enumerable and would leak the media of posts that
    were never published. The token carries its expiration date and is keyed
    on ``database.secret``, a value that never leaves the instance, so only
    the addresses the instance itself generated are served, and only until
    they expire.

    :param env: the Odoo environment, to read the database secret.
    :param int attachment_id: the ``ir.attachment`` id being signed.
    :param int expires: optional expiration timestamp, by default one hour.
    :rtype: str
    """
    if expires is None:
        expires = int(time.time()) + MEDIA_ATTACHMENT_URL_TTL
    expires = int(expires)
    signature = _media_attachment_signature(env, attachment_id, expires)
    return f"{expires}.{signature}"


def is_media_request_valid(env, attachment, token):
    """Return whether a public media request may be served.

    :param env: the Odoo environment.
    :param attachment: the ``ir.attachment`` being asked for.
    :param str token: the signed token the request carries.
    :rtype: bool
    """
    if not is_media_attachment(attachment):
        return False
    try:
        expires, signature = str(token or "").split(".", 1)
        expires = int(expires)
    except ValueError:
        return False
    if expires < int(time.time()):
        return False
    expected = _media_attachment_signature(env, attachment.id, expires)
    return hmac.compare_digest(signature.encode(), expected.encode())
