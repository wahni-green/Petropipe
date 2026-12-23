# Copyright (c) 2026, Wahni IT Solutions and contributors
# For license information, please see license.txt


from frappe.custom.doctype.custom_field.custom_field import (
	create_custom_fields,
)


def execute():
	create_custom_fields(
		{
			"Company": [
				{
					"fieldname": "series_prefix",
					"fieldtype": "Data",
					"label": "Series Prefix",
					"insert_after": "default_holiday_list",
					"reqd": 1,
				}
			],
		}
	)
