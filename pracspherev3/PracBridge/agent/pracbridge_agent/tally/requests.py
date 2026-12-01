"""Tally export requests (reads). Ported from the TDL collections Suvit's engine uses (docs/reference/suvit-working-plan.md
section 2.4), with GUID / MASTERID / ALTERID always fetched so every object can be matched and synced incrementally.

* One collection per object type; `AlterIdFilter` (`$AlterID > n`) returns only objects changed since the last sync.
* A light `MASTERID`-only request per type lists what still exists, so deletions can be found.
* Dates are `YYYYMMDD`; the company goes in `SVCURRENTCOMPANY`.
"""
from __future__ import annotations

from dataclasses import dataclass
from xml.sax.saxutils import escape


@dataclass(frozen=True)
class MasterSpec:
    record_type: str  # PracBridge record type
    tally_type: str  # TDL object type
    fetch: str
    parent_tag: str = "PARENT"
    amount_tag: str = ""


BASE = "NAME,GUID,MASTERID,ALTERID"

# Order matters for a first sync (groups before ledgers, units before items), as in Suvit's MASTER_DATA.
MASTERS: tuple[MasterSpec, ...] = (
    MasterSpec("group", "Group", BASE + ",PARENT,RESERVEDNAME,ISREVENUE,AFFECTSGROSSPROFIT,ISDEEMEDPOSITIVE,ISSUBLEDGER,"
               "ISBILLWISEON,ISADDABLE,GSTDETAILS.LIST,HSNDETAILS.LIST"),
    MasterSpec("ledger", "Ledger", BASE + ",PARENT,DESCRIPTION,OPENINGBALANCE,CLOSINGBALANCE,LANGUAGENAME.LIST,PARTYGSTIN,"
               "ADDRESS.LIST,EMAIL,LEDGERPHONE,LEDGERMOBILE,LEDSTATENAME,COUNTRYNAME,GSTREGISTRATIONTYPE,CREDITLIMIT,"
               "BANKDETAILS,IFSCODE,BANKINGCONFIGBANK,BANKACCHOLDERNAME,TAXTYPE,GSTDUTYHEAD,RATEOFTAXCALCULATION,"
               "ROUNDINGMETHOD,GSTAPPLICABLE,APPROPRIATEFOR,GSTTYPEOFSUPPLY,GSTDETAILS.LIST,TDSAPPLICABLE,TCSAPPLICABLE,"
               "TDSCATEGORYDETAILS.LIST,ISBILLWISEON,BILLCREDITPERIOD,AFFECTSSTOCK,HSNDETAILS.LIST,MAILINGNAME.LIST,"
               "INCOMETAXNUMBER,PINCODE,LEDMAILINGDETAILS.LIST,LEDGSTREGDETAILS.LIST", amount_tag="CLOSINGBALANCE"),
    MasterSpec("cost_centre", "CostCentre", BASE + ",PARENT,LANGUAGENAME.LIST,REVENUELEDFOROPBAL,FORJOBCOSTING"),
    MasterSpec("stock_group", "StockGroup", BASE + ",PARENT,LANGUAGENAME.LIST,GSTDETAILS.LIST,HSNDETAILS.LIST"),
    MasterSpec("stock_category", "StockCategory", BASE + ",PARENT"),
    MasterSpec("unit", "Unit", BASE + ",ORIGINALNAME,GSTREPUOM,DECIMALPLACES,BASEUNITS,ADDITIONALUNITS,CONVERSION,"
               "ISSIMPLEUNIT,REPORTINGUQCDETAILS.LIST", parent_tag=""),
    MasterSpec("godown", "Godown", BASE + ",PARENT,LANGUAGENAME.LIST,ISINTERNAL,ISEXTERNAL,HASNOSPACE,ADDRESS.LIST"),
    MasterSpec("stock_item", "StockItem", BASE + ",PARENT,CATEGORY,DESCRIPTION,LANGUAGENAME.LIST,GSTTYPEOFSUPPLY,BASEUNITS,"
               "ADDITIONALUNITS,CONVERSION,GSTDETAILS.LIST,HSNDETAILS.LIST,OPENINGBALANCE,OPENINGRATE,OPENINGVALUE,"
               "CLOSINGBALANCE,CLOSINGRATE,CLOSINGVALUE,GSTAPPLICABLE,MRPDETAILS.LIST,STANDARDCOSTLIST.LIST,"
               "STANDARDPRICELIST.LIST,INCLUSIVETAX,ISBATCHWISEON,ISPERISHABLEON,HASMFGDATE", amount_tag="CLOSINGVALUE"),
    MasterSpec("voucher_type", "VoucherType", BASE + ",PARENT,MAILINGNAME,NUMBERINGMETHOD,BEGINNINGNUMBER,LANGUAGENAME.LIST,"
               "RESERVEDNAME,ISOPTIONAL,PREFIXLIST.LIST,SUFFIXLIST.LIST,VOUCHERNUMBERSERIES.LIST"),
)
MASTER_BY_TYPE = {m.record_type: m for m in MASTERS}

VOUCHER_FETCH = ("GUID,MASTERID,ALTERID,DATE,VOUCHERTYPENAME,VOUCHERNUMBER,REFERENCE,REFERENCEDATE,PARTYLEDGERNAME,"
                 "PARTYNAME,PARTYMAILINGNAME,PARTYGSTIN,PLACEOFSUPPLY,GSTREGISTRATIONTYPE,NARRATION,ISCANCELLED,ISOPTIONAL,"
                 "ISINVOICE,PERSISTEDVIEW,VCHENTRYMODE,BASICBUYERNAME,BASICBUYERADDRESS.LIST,ADDRESS.LIST,"
                 "ALLLEDGERENTRIES.LIST,ALLLEDGERENTRIES.BANKALLOCATIONS,ALLLEDGERENTRIES.RATEDETAILS,"
                 "ALLINVENTORYENTRIES.LIST,ALLINVENTORYENTRIES.BATCHALLOCATIONS.ORDERDUEDATE,ALLINVENTORYENTRIES.RATEDETAILS.*,"
                 "ALLINVENTORYENTRIES.ACCOUNTINGALLOCATIONS.RATEDETAILS,INVENTORYENTRIES.LIST,INVOICEORDERLIST.LIST,"
                 "BASICDUEDATEOFPYMT,BASICORDERREF,BASICSHIPPEDBY,BASICFINALDESTINATION,BILLOFLADINGNO,BILLOFLADINGDATE,"
                 "SHIPPINGBILLNO,SHIPPINGBILLDATE,PORTCODE,ISREVERSECHARGEAPPLICABLE,BILLOFENTRYNO,BILLOFENTRYDATE,IRN,"
                 "COSTCENTRENAME,CMPGSTIN")


def esc(value: str) -> str:
    return escape(value or "", {"'": "&apos;", '"': "&quot;"})


def _export(coll: str, body: str, company: str = "", from_date: str = "", to_date: str = "") -> str:
    sv = "<SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>"
    if company:
        sv += f"<SVCURRENTCOMPANY>{esc(company)}</SVCURRENTCOMPANY>"
    if from_date:
        sv += f'<SVFROMDATE TYPE="Date">{from_date}</SVFROMDATE>'
    if to_date:
        sv += f'<SVTODATE TYPE="Date">{to_date}</SVTODATE>'
    return ("<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE>"
            f"<ID>{coll}</ID></HEADER><BODY><DESC><STATICVARIABLES>{sv}</STATICVARIABLES><TDL><TDLMESSAGE>{body}"
            "</TDLMESSAGE></TDL></DESC></BODY></ENVELOPE>")


def _collection(name: str, tally_type: str, fetch: str, alter_id: int | None) -> str:
    filt = ""
    if alter_id:
        filt = (f"<FILTER>PBAlterIdFilter</FILTER></COLLECTION>"
                f'<SYSTEM TYPE="Formulae" NAME="PBAlterIdFilter">$AlterID &gt; {int(alter_id)}</SYSTEM>')
    else:
        filt = "</COLLECTION>"
    return (f'<COLLECTION ISMODIFY="No" ISFIXED="No" ISINITIALIZE="Yes" ISOPTION="No" ISINTERNAL="No" NAME="{name}">'
            f"<TYPE>{tally_type}</TYPE><FETCH>{fetch}</FETCH>{filt}")


def companies() -> str:
    """Companies loaded in Tally, with GUID + number (a renamed copy keeps neither) and GST/state details."""
    body = ('<COLLECTION NAME="PBCompanies" ISINITIALIZE="Yes"><TYPE>Company</TYPE><BELONGSTO>Yes</BELONGSTO>'
            "<FETCH>NAME,GUID,COMPANYNUMBER,MAILINGNAME,BASICCOMPANYFORMALNAME,ADDRESS.LIST,PHONENUMBER,MOBILENUMBERS,"
            "EMAIL,PINCODE,STATENAME,GSTREGNUMBER,GSTREGISTRATIONNUMBER,STARTINGFROM,BOOKSFROM,DECIMALPLACES,"
            "ISBATCHWISEON,ISPERISHABLEON</FETCH></COLLECTION>")
    return _export("PBCompanies", body)


def masters(spec: MasterSpec, company: str, alter_id: int | None = None) -> str:
    coll = f"PB{spec.tally_type}"
    return _export(coll, _collection(coll, spec.tally_type, spec.fetch, alter_id), company)


def master_ids(tally_type: str, company: str) -> str:
    coll = f"PB{tally_type}Ids"
    return _export(coll, _collection(coll, tally_type, "MASTERID", None), company)


def vouchers(company: str, from_date: str, to_date: str, alter_id: int | None = None) -> str:
    return _export("PBVouchers", _collection("PBVouchers", "Voucher", VOUCHER_FETCH, alter_id), company, from_date, to_date)


def voucher_ids(company: str, from_date: str, to_date: str) -> str:
    return _export("PBVoucherIds", _collection("PBVoucherIds", "Voucher", "MASTERID", None), company, from_date, to_date)


def license_info() -> str:
    """Serial number, Educational mode and product version (Suvit: getTallyDataXML)."""
    fields = {
        "SERIALNUMBER": "$$LicenseInfo:SerialNumber",
        "ISEDUCATIONALMODE": "$$LicenseInfo:IsEducationalMode",
        "ISREMOTEACCESSMODE": "$$LicenseInfo:IsRemoteAccessMode",
        "APPLICATIONPATH": "$$SysInfo:ApplicationPath",
        "DATAPATH": "##SVCurrentPath",
        "TALLYVERSION": ("$$SPrintf:@@CapProductDetails:@@VersionReleaseString:@@VersionBuildString:@@ProductBitnessStr:"
                         '($$String:@@MajorReleaseeFormula):($$String:@@MinorReleaseFormula):"0":@@CapBuildNumberFormula'),
    }
    line = "".join(f"<FIELDS>{k}</FIELDS>" for k in fields)
    defs = "".join(f'<FIELD NAME="{k}"><SET>{v}</SET><XMLTAG>{k}</XMLTAG></FIELD>' for k, v in fields.items())
    return ('<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Data</TYPE>'
            "<ID>PBLicenseInfo</ID></HEADER><BODY><DESC><STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>"
            '</STATICVARIABLES><TDL><TDLMESSAGE><REPORT NAME="PBLicenseInfo"><FORMS>PBLicenseInfo</FORMS></REPORT>'
            '<FORM NAME="PBLicenseInfo"><TOPPARTS>PBLicenseInfo</TOPPARTS><XMLTAG>LICENSEINFO</XMLTAG></FORM>'
            '<PART NAME="PBLicenseInfo"><TOPLINES>PBLicenseInfo</TOPLINES><SCROLLED>Vertical</SCROLLED></PART>'
            f'<LINE NAME="PBLicenseInfo">{line}</LINE>{defs}</TDLMESSAGE></TDL></DESC></BODY></ENVELOPE>')
