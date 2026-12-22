# Copyright 2026 Domatix <https://www.domatix.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Keep one account per remote reference before the unique index.

    The base did not enforce the uniqueness of the remote reference, so a
    database may carry duplicates of the same account. The index would only
    log an error and stay out, so the duplicates are resolved here: the
    active account with the lowest id keeps its reference and the rest are
    cleared, with the identifiers in the log so they can be archived by hand.
    """
    if not version:
        return
    cr.execute(
        """
        SELECT media_id, company_id, remote_ref, array_agg(id ORDER BY active DESC, id)
          FROM social_account
         WHERE remote_ref IS NOT NULL
           AND media_id IS NOT NULL
      GROUP BY media_id, company_id, remote_ref
        HAVING count(*) > 1
        """
    )
    for media_id, company_id, remote_ref, account_ids in cr.fetchall():
        keeper, *duplicates = account_ids
        _logger.warning(
            "Social media account %s keeps the remote reference %r of media %s "
            "and company %s. The reference is cleared on the duplicate accounts %s.",
            keeper,
            remote_ref,
            media_id,
            company_id,
            duplicates,
        )
        cr.execute(
            "UPDATE social_account SET remote_ref = NULL WHERE id = ANY(%s)",
            (duplicates,),
        )
