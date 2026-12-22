"""Inspect ADB-published IATI data via the official IATI Bulk Data Service."""
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from collections import Counter
import json
import hashlib

URL="https://bulk-data.iatistandard.org/asdb/asdb-bd.xml"
def fetch(url,limit=40000000):
    with urlopen(Request(url,headers={"User-Agent":"IndependentResearchPortfolio/1.0"}),timeout=60) as r:
        if urlsplit(r.geturl()).hostname!="bulk-data.iatistandard.org":raise ValueError("Unexpected host")
        raw=r.read(limit+1)
        if len(raw)>limit:raise ValueError("File too large")
        return raw
if __name__=="__main__":
    raw=fetch(URL)
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():raise ValueError("DTD not supported")
    root=ET.fromstring(raw);a=root.findall("iati-activity")
    print("METADATA",json.dumps({"root":root.tag,"attrs":root.attrib,"count":len(a),"sha256":hashlib.sha256(raw).hexdigest()}))
    print("ORG",Counter(x.find("reporting-org").get("ref") for x in a))
    print("COUNTRIES",Counter(tuple(y.get("code") for y in x.findall("recipient-country")) for x in a))
    print("TYPES",Counter(y.find("transaction-type").get("code") for x in a for y in x.findall("transaction")))
    print("SAMPLE",json.dumps([{ "id":x.findtext("iati-identifier"),"default_currency":x.get("default-currency"),"dates":[y.attrib for y in x.findall("activity-date")],"transaction_sample":[{"ref":y.get("ref"),"type":y.find("transaction-type").attrib,"date":y.find("transaction-date").attrib,"value":y.find("value").attrib,"amount":y.findtext("value")} for y in x.findall("transaction")[:2]]} for x in a[:3]]))
