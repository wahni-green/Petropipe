# Copyright (c) 2026, Wahni IT Solutions and contributors
# For license information, please see license.txt

"""Document naming (``autoname`` hooks) and counter revert (``on_trash`` hooks).

Replaces the naming code that used to live on the Petropipe cloud site:

* the "Before Insert" Server Scripts (DN Naming Series, JV Naming series ..., Series sales
  invoice),
* the ``custom_set_naming_series`` Client Scripts (company + year -> ``naming_series``),
* the Document Naming Rules (company + date -> prefix).

Every document is named ``<series prefix>-<document>-<year>-<serial>``, e.g. MOZ-JV-2026-00001,
where

* the series prefix is the ``Series Prefix`` field of the company (custom field, see
  patches/v1/company_fields.py, entered without a hyphen), so a new company needs no code change;
  the document code (JV, SINV ...) is in ``SERIES`` below,
* the serial always has 5 digits,
* the year is never hardcoded: it is the year of the document's date (posting date, or
  transaction date for orders), so a document dated in a new year is named in the new
  year's series,
* every series starts again at 00001 in a new year (it does NOT carry on from the previous
  year, e.g. MOZ-JV-2026-01614 is followed by MOZ-JV-2027-00001),
* the serial is given back when the last document of a series is deleted, so the next
  document gets that number again.

The calendar year is used (not the fiscal year): this is what the cloud rules did
(``posting_date >= 01-01-2026``), also for Petropipe (Pty) Ltd whose fiscal year runs
March - February.

A company whose Series Prefix is blank or DEFAULT uses the default naming series of the doctype.

A company with "Compact Series Format" ticked is named ``<series prefix><compact code><year>-<serial>``
instead (e.g. AOSO2026-00001): see ``compact_code`` in ``SERIES``.

For every doctype:
	get_<doctype>_series           -> series string (``<prefix>-<document>-<year>-.#####``), no side effects
	autoname_<doctype>             -> names the document
	update_naming_counter_<doctype> -> gives the number back if the last document is deleted
"""

import re

import frappe
from frappe.model.naming import NamingSeries, make_autoname
from frappe.utils import cint, getdate, nowdate

DIGITS = 5

# Series Prefix that keeps the default naming series of the doctype (a blank prefix does too).
DEFAULT_PREFIX = "DEFAULT"

# doctype -> how its series is built
#   date                 date field the year is taken from
#   code                 document code:  <series prefix>-<code>-<year>-<serial>   (MOZ-SAL-ORD-2026-00001)
#   return_code          document code of return documents (credit notes), when it is not ``code``
#   compact_code         document code of a company with "Compact Series Format":
#                        <series prefix><compact_code><year>-<serial>              (AOSO2026-00001)
#                        (None: that doctype keeps the default naming series)
#   compact_return_code  the same for return documents
SERIES = {
	"Sales Order": {"date": "transaction_date", "code": "SAL-ORD", "compact_code": "SO"},
	"Delivery Note": {"date": "posting_date", "code": "DN", "compact_code": "DN"},
	"Sales Invoice": {
		"date": "posting_date",
		"code": "SINV",
		"return_code": "CN",
		"compact_code": "SINV",
		"compact_return_code": "SR",
	},
	"Purchase Order": {"date": "transaction_date", "code": "PUR-ORD", "compact_code": "PO"},
	"Purchase Receipt": {"date": "posting_date", "code": "PRE", "compact_code": None},
	"Purchase Invoice": {
		"date": "posting_date",
		"code": "PINV",
		"compact_code": "PUR",
		"compact_return_code": "SR",
	},
	"Payment Entry": {"date": "posting_date", "code": "PAY", "compact_code": "PAY"},
	"Journal Entry": {"date": "posting_date", "code": "JV", "compact_code": "JV"},
	"Material Request": {"date": "transaction_date", "code": "MR", "compact_code": "MR"},
}


# --- Sales Order --------------------------------------------------------------


def get_sales_order_series(doc):
	return get_company_series(doc)


def autoname_sales_order(doc, method=None):
	set_document_name(doc, get_sales_order_series(doc))


def update_naming_counter_sales_order(doc, method=None):
	revert_naming_counter(doc)


# --- Delivery Note ------------------------------------------------------------


def get_delivery_note_series(doc):
	return get_company_series(doc)


def autoname_delivery_note(doc, method=None):
	set_document_name(doc, get_delivery_note_series(doc))


def update_naming_counter_delivery_note(doc, method=None):
	revert_naming_counter(doc)


# --- Sales Invoice ------------------------------------------------------------


def get_sales_invoice_series(doc):
	return get_company_series(doc)


def autoname_sales_invoice(doc, method=None):
	set_document_name(doc, get_sales_invoice_series(doc))


def update_naming_counter_sales_invoice(doc, method=None):
	revert_naming_counter(doc)


# --- Purchase Order -----------------------------------------------------------


def get_purchase_order_series(doc):
	return get_company_series(doc)


def autoname_purchase_order(doc, method=None):
	set_document_name(doc, get_purchase_order_series(doc))


def update_naming_counter_purchase_order(doc, method=None):
	revert_naming_counter(doc)


# --- Purchase Receipt ---------------------------------------------------------


def get_purchase_receipt_series(doc):
	return get_company_series(doc)


def autoname_purchase_receipt(doc, method=None):
	set_document_name(doc, get_purchase_receipt_series(doc))


def update_naming_counter_purchase_receipt(doc, method=None):
	revert_naming_counter(doc)


# --- Purchase Invoice ---------------------------------------------------------


def get_purchase_invoice_series(doc):
	return get_company_series(doc)


def autoname_purchase_invoice(doc, method=None):
	set_document_name(doc, get_purchase_invoice_series(doc))


def update_naming_counter_purchase_invoice(doc, method=None):
	revert_naming_counter(doc)


# --- Payment Entry ------------------------------------------------------------


def get_payment_entry_series(doc):
	return get_company_series(doc)


def autoname_payment_entry(doc, method=None):
	set_document_name(doc, get_payment_entry_series(doc))


def update_naming_counter_payment_entry(doc, method=None):
	revert_naming_counter(doc)


# --- Journal Entry ------------------------------------------------------------


def get_journal_entry_series(doc):
	return get_company_series(doc)


def autoname_journal_entry(doc, method=None):
	set_document_name(doc, get_journal_entry_series(doc))


def update_naming_counter_journal_entry(doc, method=None):
	revert_naming_counter(doc)


# --- Material Request ---------------------------------------------------------


def get_material_request_series(doc):
	return get_company_series(doc)


def autoname_material_request(doc, method=None):
	set_document_name(doc, get_material_request_series(doc))


def update_naming_counter_material_request(doc, method=None):
	revert_naming_counter(doc)


# --- Helpers ------------------------------------------------------------------


def get_year(date):
	"""Calendar year of the document date (this year if there is no date)."""
	return getdate(date or nowdate()).year


def get_series_prefix(company):
	"""Series Prefix of the company (custom field of Company), ``None`` if it is blank or DEFAULT."""
	prefix = (frappe.get_cached_value("Company", company, "series_prefix") or "").strip()
	return None if not prefix or prefix.upper() == DEFAULT_PREFIX else prefix


def get_company_series(doc):
	"""Series of the document's company, ``None`` if it uses the default naming series."""
	config = SERIES.get(doc.doctype)
	company = doc.get("company")
	if not config or not company:
		return None

	prefix = get_series_prefix(company)
	if not prefix:
		return None

	is_return = cint(doc.get("is_return"))
	year = get_year(doc.get(config["date"]))

	if cint(frappe.get_cached_value("Company", company, "compact_series")):
		code = (is_return and config.get("compact_return_code")) or config["compact_code"]
		return f"{prefix}{code}{year}-.{'#' * DIGITS}" if code else None

	code = (is_return and config.get("return_code")) or config["code"]
	return f"{prefix}-{code}-{year}-.{'#' * DIGITS}"


def get_last_serial(doctype, prefix, digits):
	"""Highest serial in use in the series (0 if none).

	Serials longer than ``digits`` (e.g. 10000 in a 4 digit series) count too.
	"""
	last = frappe.db.sql(
		f"select max(cast(substring(name, {len(prefix) + 1}) as unsigned)) from `tab{doctype}` where name regexp %s",
		(f"^{re.escape(prefix)}[0-9]{{{digits},}}$",),
	)[0][0]
	return cint(last)


def set_document_name(doc, series):
	if not series:
		return

	naming_series = NamingSeries(series)
	prefix = naming_series.get_prefix()
	# width of the serial: the trailing run of # only
	digits = len(series.rsplit(".", 1)[-1])

	# New series (first document of the year, or of a series that was named by the old
	# Document Naming Rules and so has no counter yet): the serial starts after the last one in use
	# -> 00001 in a new year.
	if frappe.db.get_value("Series", prefix, "name", order_by="name") is None:
		naming_series.update_counter(get_last_serial(doc.doctype, prefix, digits))

	document_name = make_autoname(series)
	if frappe.db.exists(doc.doctype, document_name):
		# counter is behind the documents (named by other means): catch up instead of counting up one by one
		last = get_last_serial(doc.doctype, prefix, digits)
		if last > naming_series.get_current_value():
			naming_series.update_counter(last)
		document_name = make_autoname(series)

	while frappe.db.exists(doc.doctype, document_name):
		document_name = make_autoname(series)

	doc.name = document_name


def revert_naming_counter(doc):
	"""Give the number back when the last document of its series is deleted.

	The series is read from the name of the document (not worked out again from its date),
	so this also works when the date was changed after the document was created.
	"""
	match = re.fullmatch(r"(.+?)(\d+)", doc.name or "")
	if not match:
		return

	prefix, serial = match.groups()
	current = cint(frappe.db.get_value("Series", prefix, "current", order_by="name", for_update=True))
	if current and cint(serial) == current:
		Series = frappe.qb.DocType("Series")
		frappe.qb.update(Series).set(Series.current, current - 1).where(Series.name == prefix).run()
