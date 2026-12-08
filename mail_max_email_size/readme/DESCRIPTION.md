Backport of the Odoo 18.0 behavior that sends heavy attachments as download
links instead of attaching them to the outgoing email.

Mail providers reject messages above their size limit (for example, Mailgun
rejects emails larger than 52.4 MiB with `SMTPDataError 421 DATA length
exceeds`), so chatter messages with large files, such as phone videos on a
helpdesk ticket, could not be delivered.

- Before sending an email, its total size is estimated from the body and all
  its attachments, including the base64 encoding overhead.
- When the total exceeds the configured maximum, every attachment owned by a
  business record (a ticket, an order, a partner, ...) is removed from the
  email and a download link with an access token is added at the end of the
  body, not only the heaviest one.
- Attachments owned by `mail.message` are always kept as attachments, because
  they are deleted together with the message and their link would stop
  working. Because of them, the email may still exceed the limit.
- Attachments already linked in the body are not linked twice.
