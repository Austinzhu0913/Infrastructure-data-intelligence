"""Discover and inspect the open ADB sovereign project dataset."""
import argparse
import csv
from html.parser import HTMLParser
import io
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen
import re
import json

CATALOG="https://data.adb.org/dataset/adb-sovereign-projects"
LICENSE="https://creativecommons.org/licenses/by/3.0/igo/"

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.current=None
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            self.current=[dict(attrs).get("href",""),""]
    def handle_data(self,data):
        if self.current is not None:self.current[1]+=data
    def handle_endtag(self,tag):
        if tag=="a" and self.current is not None:
            self.links.append(tuple(self.current));self.current=None

def fetch(url, limit=30000000):
    with urlopen(Request(url,headers={"User-Agent":"IndependentResearchPortfolio/1.0"}),timeout=45) as r:
        if urlsplit(r.geturl()).hostname not in ("data.adb.org","www.adb.org","adb.org"):
            raise ValueError("Unexpected download host")
        data=r.read(limit+1)
        if len(data)>limit:raise ValueError("Source exceeds size limit")
        return data

def discover():
    p=Links();p.feed(fetch(CATALOG).decode("utf-8"))
    links=[(urljoin(CATALOG,u),t.strip()) for u,t in p.links if "csv" in (u+" "+t).lower()]
    print("CSV_LINKS",json.dumps(links[:30]))
    choices=[u for u,t in links if "sovereign projects" in t.lower() and "csv" in t.lower()]
    if len(set(choices))!=1:raise ValueError("CSV link not unique")
    url=choices[0]
    if urlsplit(url).hostname!="data.adb.org" or urlsplit(url).scheme!="https":raise ValueError("Invalid source link")
    return url

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--probe",action="store_true");a=p.parse_args()
    url=discover();data=fetch(url)
    print("SOURCE",url,"BYTES",len(data))
    txt=data.decode("utf-8-sig")
    rows=list(csv.reader(io.StringIO(txt)))
    print("HEADERS",json.dumps(rows[0]))
    print("FIRST_ROWS",json.dumps([row[:9]+row[10:12] for row in rows[1:4]]))
    print("NROWS",len(rows)-1)
