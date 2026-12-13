The maximum size is read from the system parameter
`base.default_max_email_size`. Its value must be a number of MB, such as `10`
or `25.5`: as in Odoo 18.0, any other value makes sending fail. When the
parameter does not exist the default is `10`.

To change it:

1. Activate the developer mode.
2. Go to *Settings > Technical > Parameters > System Parameters*.
3. Create or edit the `base.default_max_email_size` parameter.
