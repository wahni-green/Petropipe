# Copyright (c) 2026, Wahni IT Solutions and contributors
# For license information, please see license.txt

"""Document naming (``autoname`` hooks) and counter revert (``on_trash`` hooks).

Replaces the naming code that used to live on the Petropipe cloud site:

* the "Before Insert" Server Scripts (DN Naming Series, JV Naming series ..., Series sales
  invoice, Naming quotation based on sales person),
* the ``custom_set_naming_series`` Client Scripts (company + year -> ``naming_series``),
* the Document Naming Rules (company + date -> prefix).

Every document is named ``<series prefix><year>-<serial>`` where

* the series prefix depends on the company (see ``COMPANIES`` and ``SERIES`` below),
* the year is never hardcoded: it is the year of the document's date (posting date, or
  transaction date for orders), so a document dated in a new year is named in the new
  year's series,
* every series starts again at 00001 in a new year (it does NOT carry on from the previous
  year, e.g. ACC-JV-2026-01614 is followed by ACC-JV-2027-00001),
* the serial is given back when the last document of a series is deleted, so the next
  document gets that number again.

The calendar year is used (not the fiscal year): this is what the cloud rules did
(``posting_date >= 01-01-2026``), also for Petropipe (Pty) Ltd whose fiscal year runs
March - February.

Companies / doctypes that are not listed keep the standard Frappe naming.

For every doctype:
	get_<doctype>_series           -> series string (``<prefix>.#####``), no side effects
	autoname_<doctype>             -> names the document
	update_naming_counter_<doctype> -> gives the number back if the last document is deleted
"""

import re

import frappe
from frappe import _
from frappe.model.naming import NamingSeries, make_autoname
from frappe.utils import cint, getdate, nowdate

DIGITS = 5

# Petropipe FZE uses the ERPNext default prefixes (ACC-JV-, SAL-ORD-, MAT-DN- ...).
FZE = "Petropipe FZE"

# Group companies: <CODE>-<TYPE>-<year>-<serial>, e.g. MOZ-JV-2026-00001
GROUP_COMPANIES = {
	"Petropipe Electronic Valves Trading LLC - OPC": "PEVT",
	"Petropipe LDA": "MOZ",
	"OOO Petropipe Oil & Gas": "UZB",
	"Petropipe Trading QFZ LLC": "PQFZ",
	"Petro Pipe Trading One Person": "PPTOP",
}

# Subsidiaries: <CODE><TYPE><year>-<serial>, e.g. AOJV2026-00001
SUBSIDIARIES = {
	"Petropiping Solutions Lda": "AO",
	"Petropipe (Pty) Ltd": "SA",
	"Petropipe FZE Zambia Limited": "ZM",
	"Petropipe Zimbabwe (Private) Limited": "ZW",
	"Petropipe Oil And Gas Solutions Limited": "NG",
	"Petropipe Congo Sarl": "CG",
	"Petropipe Botswana Proprietary Limited": "BW",
	"Petropipe Unipessoal Lda": "PT",
}

# Credit note code of a group company when it differs from its company code.
RETURN_CODES = {"OOO Petropipe Oil & Gas": "UZK"}

# (doctype, company) -> number of digits of the serial, when it is not DIGITS.
SERIAL_DIGITS = {("Sales Order", "Petropiping Solutions Lda"): 4}

# doctype -> how its series is built
#   date          date field the year is taken from
#   fze           prefix of Petropipe FZE            -> <fze>-<year>-
#   group         type of the group companies        -> <CODE>-<group>-<year>-
#   sub           type of the subsidiaries           -> <CODE><sub><year>-   (None: standard naming)
#   return_fze / return_group / return_sub: the same for return documents
SERIES = {
	"Sales Order": {"date": "transaction_date", "fze": "SAL-ORD", "group": "SAL-ORD", "sub": "SO"},
	"Delivery Note": {"date": "posting_date", "fze": "MAT-DN", "group": "DN", "sub": "DN"},
	"Sales Invoice": {
		"date": "posting_date",
		"fze": "ACC-SINV",
		"group": "SINV",
		"sub": "SINV",
		"return_fze": "PPFZE-CN",
		"return_group": "CN",
		"return_sub": "SR",
	},
	"Purchase Order": {"date": "transaction_date", "fze": "PUR-ORD", "group": "PUR-ORD", "sub": "PO"},
	"Purchase Receipt": {"date": "posting_date", "fze": "MAT-PRE", "group": "PRE", "sub": None},
	"Purchase Invoice": {
		"date": "posting_date",
		"fze": "ACC-PINV",
		"group": "PINV",
		"sub": "PUR",
		"return_sub": "SR",
	},
	"Payment Entry": {"date": "posting_date", "fze": "ACC-PAY", "group": "PAY", "sub": "PAY"},
	"Journal Entry": {"date": "posting_date", "fze": "ACC-JV", "group": "JV", "sub": "JV"},
	"Material Request": {"date": "transaction_date", "fze": "MAT-MR", "group": "MR", "sub": "MR"},
}

QUOTATION_DATE_FIELD = "transaction_date"


# --- Quotation ----------------------------------------------------------------


def get_quotation_series(doc):
	"""<sales person prefix>/<year>-<serial>, e.g. PIP/2026-00001 (the sales person decides the prefix)."""
	# the sales person is a custom field of the Petropipe site
	if not doc.meta.has_field("sales_person"):
		return None

	if not doc.get("sales_person"):
		frappe.throw(_("Sales Person is mandatory"))

	prefix = (
		frappe.db.get_value("Sales Person", doc.sales_person, "prefix")
		if frappe.get_meta("Sales Person").has_field("prefix")
		else None
	)
	if not prefix:
		frappe.throw(_("Please set Prefix in Sales Person"))

	# these have a meaning in a naming series (# = serial, . = separator, {} = field): a prefix
	# containing them would give a different name than the one intended
	if re.search(r"[#.{}]", prefix):
		frappe.throw(_("Prefix {0} of Sales Person {1} cannot contain # . {{ or }}").format(prefix, doc.sales_person))

	return f"{prefix}/{get_year(doc.get(QUOTATION_DATE_FIELD))}-.{'#' * DIGITS}"


def autoname_quotation(doc, method=None):
	set_document_name(doc, get_quotation_series(doc))


def update_naming_counter_quotation(doc, method=None):
	revert_naming_counter(doc)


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


def get_company_series(doc):
	"""Series of the document's company, ``None`` if it keeps the standard naming."""
	config = SERIES.get(doc.doctype)
	company = doc.get("company")
	if not config or not company:
		return None

	prefix = get_prefix(config, company, cint(doc.get("is_return")), get_year(doc.get(config["date"])))
	if not prefix:
		return None

	digits = SERIAL_DIGITS.get((doc.doctype, company), DIGITS)
	return f"{prefix}.{'#' * digits}"


def get_prefix(config, company, is_return, year):
	"""``<prefix><year>-`` of the company's series (the counter prefix, without the serial)."""
	if company == FZE:
		return f"{(is_return and config.get('return_fze')) or config['fze']}-{year}-"

	if company in GROUP_COMPANIES:
		if is_return and config.get("return_group"):
			code = RETURN_CODES.get(company, GROUP_COMPANIES[company])
			return f"{code}-{config['return_group']}-{year}-"
		return f"{GROUP_COMPANIES[company]}-{config['group']}-{year}-"

	if company in SUBSIDIARIES:
		doc_type = (is_return and config.get("return_sub")) or config["sub"]
		if doc_type:
			return f"{SUBSIDIARIES[company]}{doc_type}{year}-"

	return None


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
