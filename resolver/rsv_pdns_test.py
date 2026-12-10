# Validation tests for rsv_pdns: build small synthetic logs, run
# prov_parse.load_prov_log on them, and check the resulting summary.
#
# Usage: py rsv_pdns_test.py   (exit code 0 if all tests pass)

import sys
import os
import io
import json
import tempfile
import ipaddress
import ip2as
import rsv_log_parse
from rsv_pdns import prov_parse

T = 1796430000 # 2026-12-05 00:20:00 UTC, away from the midnight filter
MIDNIGHT = 1796428800

# Small BGP-style tables: (first, last, AS), sorted and non-overlapping.
TEST_RANGES_V4 = [
    ("104.22.130.0", "104.22.130.255", 14789), # inside Cloudflare's published prefixes
    ("192.0.2.0", "192.0.2.255", 7922),
    ("198.51.100.0", "198.51.100.255", 12008), # AS listed for neustar in open_rsv
    ("203.0.113.0", "203.0.113.255", 64500) ]
TEST_AS_NAMES = { "AS7922": "COMCAST -- US", "AS12008": "ULTRADNS -- US",
    "AS14789": "CLOUDFLARENET-A -- US", "AS64500": "TEST -- FR" }

def make_tables():
    ip2a4 = ip2as.ip2as_table()
    for first, last, asn in TEST_RANGES_V4:
        il = ip2as.ip2as_line()
        il.ip_first = ipaddress.ip_address(first)
        il.ip_last = ipaddress.ip_address(last)
        il.as_number = asn
        ip2a4.table.append(il)
    ip2a6 = ip2as.ip2as_table()
    as_names = ip2as.asname()
    as_names.table = dict(TEST_AS_NAMES)
    return ip2a4, ip2a6, as_names

def log_line(query_time, exp_tag, uid, query_as, ad_time, rr="A",
             resolver_ip="192.0.2.1", resolver_as=7922, resolver_cc="US"):
    # Newer log format, ending with "<AS> <CC>", which the parser must ignore.
    name = exp_tag + "-u" + uid + "-c233-a" + format(query_as, "x") + \
        "-s" + str(ad_time) + "-i00000000-0.am.dotnxdomain.net."
    return "%.6f client %s#12345: query: %s IN %s -ED () 0 0 4242 %d %s" % \
        (query_time, resolver_ip, name, rr, resolver_as, resolver_cc)

def run_log(lines, exp_tag):
    fd, path = tempfile.mkstemp(suffix=".log")
    with os.fdopen(fd, "w") as F:
        for line in lines:
            F.write(line + "\n")
    try:
        ip2a4, ip2a6, as_names = make_tables()
        pp = prov_parse(ip2a4, ip2a6, as_names)
        nb_events = pp.load_prov_log(path, exp_tag=exp_tag, check_dotnxdomain=False)
    finally:
        os.remove(path)
    F = io.StringIO()
    pp.get_summary_slice().get_json(F, compact=False)
    asns = json.loads(F.getvalue())["asns"]
    return nb_events, { x["cc"] + "-" + x["as"]: x for x in asns }

def check(name, cond, detail=""):
    if not cond:
        print("FAIL: " + name + " " + str(detail))
    return cond

def test_exp_tag_filter():
    ok = True
    lines = [
        log_line(T, "0du", "00000001", 7922, T - 1),
        log_line(T + 0.1, "0duxp", "00000002", 7922, T - 1),
        log_line(T + 0.2, "0duzx", "00000003", 7922, T - 1),
        log_line(T + 0.3, "0duzx", "00000003", 7922, T - 1, rr="DS") ]
    for tag in [ "0du", "0duxp", "0duzx" ]:
        nb, asns = run_log(lines, tag)
        ok &= check("exp_tag " + tag + " events", nb == 1, nb)
        ok &= check("exp_tag " + tag + " uids", "US-AS7922" in asns and asns["US-AS7922"]["uids"] == 1, asns.keys())
    return ok

def test_uid_across_slices():
    # uid A has queries on both sides of a 60 second slice boundary.
    lines = [
        log_line(T, "0duzx", "0000000c", 7018, T - 2),
        log_line(T + 55, "0duzx", "0000000a", 7922, T + 50),
        log_line(T + 61, "0duzx", "0000000d", 7018, T + 59),
        log_line(T + 62, "0duzx", "0000000a", 7922, T + 50, resolver_ip="192.0.2.2") ]
    nb, asns = run_log(lines, "0duzx")
    a = asns.get("US-AS7922", {})
    ok = check("slices events", nb == 4, nb)
    ok &= check("slices cc-as uids", a.get("uids") == 1, a.get("uids"))
    ok &= check("slices rr uids", a.get("rr", {}).get("A", {}).get("uids") == 1, a)
    ok &= check("slices other uids", asns.get("US-AS7018", {}).get("uids") == 2, asns.get("US-AS7018"))
    return ok

def test_out_of_order_first_time():
    # The second log line is the earliest query: delays count from it.
    lines = [
        log_line(T + 1.0, "0duzx", "0000000e", 7922, T),
        log_line(T + 0.5, "0duzx", "0000000e", 7922, T) ]
    nb, asns = run_log(lines, "0duzx")
    rel = asns["US-AS7922"]["rr"]["A"]["providers"]["ISP4"]["rel"]
    ok = check("first_time 0ms", rel["0ms"] == 1, rel)
    ok &= check("first_time u10ms", rel["u10ms"] == 0, rel)
    ok &= check("first_time u1s", rel["u1s"] == 1, rel)
    return ok

def test_results_ignored():
    # "results" queries are reports from the client script, not resolutions of the ad URL.
    results = log_line(T + 10, "0du", "00000012", 7922, T, resolver_ip="203.0.113.9").replace(
        "0du-u00000012", "0du-results-u00000012").replace("-0.am.", "-10.am.")
    lines = [ log_line(T, "0du", "00000012", 7922, T), results ]
    nb, asns = run_log(lines, "0du")
    ok = check("results events", nb == 1, nb)
    a = asns.get("US-AS7922", {})
    ok &= check("results providers", list(a.get("rr", {}).get("A", {}).get("providers", {}).keys()) == ["ISP4"], a)
    ok &= check("results rel", a["rr"]["A"]["providers"]["ISP4"]["rel"]["u10s"] == 0, a)
    return ok

def test_midnight_drop():
    lines = [ log_line(MIDNIGHT + 12, "0duzx", "0000000f", 7922, MIDNIGHT + 10) ]
    nb, asns = run_log(lines, "0duzx")
    ok = check("midnight events", nb == 1, nb)
    ok &= check("midnight dropped", len(asns) == 0, asns.keys())
    return ok

def resolver_of(resolver_ip, query_as=7922, trailing_as=7922):
    ip2a4, ip2a6, as_names = make_tables()
    x = rsv_log_parse.rsv_log_line()
    x.parse_line(log_line(T, "0duzx", "00000010", query_as, T,
        resolver_ip=resolver_ip, resolver_as=trailing_as))
    x.set_resolver_AS(ip2a4, ip2a6, as_names)
    return x

def test_resolver_mapping():
    ok = True
    # 1. resolver IP in a public resolver prefix, whatever its BGP AS
    x = resolver_of("104.22.130.69")
    ok &= check("map provider IP", x.resolver_tag == "cloudflare" and x.resolver_AS == "AS14789", x.resolver_tag + " " + x.resolver_AS)
    # 2a. BGP AS assigned to a public resolver
    x = resolver_of("198.51.100.7")
    ok &= check("map provider AS", x.resolver_tag == "neustar", x.resolver_tag)
    # 2b. otherwise the BGP AS: same as the client ISP, or another country
    x = resolver_of("192.0.2.1", trailing_as=13335)
    ok &= check("map BGP AS", x.resolver_AS == "AS7922" and x.resolver_cc == "US" and x.resolver_tag == "Same_AS",
        x.resolver_AS + " " + x.resolver_cc + " " + x.resolver_tag)
    x = resolver_of("203.0.113.9")
    ok &= check("map other cc", x.resolver_AS == "AS64500" and x.resolver_tag == "Other_cc", x.resolver_AS + " " + x.resolver_tag)
    # the trailing "<AS> <CC>" is not part of EDNS
    ok &= check("edns", x.query_edns == "-ED () 0 0 4242", x.query_edns)
    # address not in the BGP table: AS0, dropped by load_prov_log
    nb, asns = run_log([ log_line(T, "0duzx", "00000011", 7922, T, resolver_ip="100.64.0.1") ], "0duzx")
    ok &= check("unrouted dropped", nb == 1 and len(asns) == 0, asns.keys())
    return ok

if __name__ == "__main__":
    tests = [ test_exp_tag_filter, test_uid_across_slices, test_out_of_order_first_time,
              test_midnight_drop, test_results_ignored, test_resolver_mapping ]
    nb_fail = 0
    for t in tests:
        if t():
            print("pass: " + t.__name__)
        else:
            print("FAIL: " + t.__name__)
            nb_fail += 1
    print(str(len(tests) - nb_fail) + " of " + str(len(tests)) + " tests pass.")
    sys.exit(1 if nb_fail > 0 else 0)
