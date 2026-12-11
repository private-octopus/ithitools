# Compare duplicate statistics per CC/AS between two provider summaries,
# e.g. the 0du and 0duzx outputs of rsv_pdns_exp_file.py.
#
# A duplicate is the same query (name, RR) arriving more than once, through
# any resolver, within 30 s of the ad time (same definition as rsv_recap.py).
# Queries arriving later are zombies, counted separately. For each record type:
#   queries  = uids (each UID asks one name per record type)
#   arrivals = queries counted in the rel time slices of all providers
#   dups     = arrivals - queries
#   zombies  = zombies of all providers
#   prov     = sum_prov - queries: extra providers reached (rsv_dups_metric.py)
# With ISP4 and ISP6 merged into one ISP provider (this AS or its group):
#   providers = sum_prov - ISP4 and ISP6 first queries + uids_isp: separate providers
#   isp_q     = uids_isp: queries that reached the ISP within 30 s of the ad
#   isp_dups  = ISP4 and ISP6 arrivals - isp_q: short term ISP duplicates
#
# For each CC/AS present in both summaries, with at least min_uids UIDs in
# each, the output CSV has for each experiment label:
#   queries_<label>, dups_<label>, zombies_<label> - sums over A, AAAA, HTTPS
#   dup_rate_<label>    - dups / queries
#   dup_<rr>_<label>    - dups / queries for record type rr (A, AAAA, HTTPS)
#   zombie_rate_<label> - zombies / queries
#   prov_rate_<label>   - extra providers / queries
#   providers_<rr>_<label> - separate providers per query, ISP merged
#   isp_dup_<rr>_<label>   - isp_dups / isp_q
# plus dup_rate_diff = dup_rate_<label2> - dup_rate_<label1>.
# The first row, cc "ALL", sums over the listed CC/AS.
#
# Usage:
#   python rsv_pdns_compare.py <output.csv> <label1> <summary1.json.bz2> <label2> <summary2.json.bz2> [min_uids]

import sys
import bz2
import json
import csv

RR_NAMES = ["A", "AAAA", "HTTPS"]
COUNTS = ["queries", "dups", "zombies", "prov", "providers", "isp_q", "isp_dups"]

def bucket_count(val):
    if isinstance(val, dict):
        return val.get("count", 0)
    return val if val else 0

def rr_counts(rr_j):
    queries = rr_j.get("uids", 0)
    isp_q = rr_j.get("uids_isp", 0)
    arrivals = 0
    zombies = 0
    isp_first = 0
    isp_arrivals = 0
    for prov_name, prov_j in rr_j.get("providers", {}).items():
        prov_arrivals = sum(bucket_count(v) for v in prov_j.get("rel", {}).values())
        arrivals += prov_arrivals
        zombies += bucket_count(prov_j.get("zombies", 0))
        if prov_name in ("ISP4", "ISP6"):
            isp_first += bucket_count(prov_j.get("rel", {}).get("0ms", 0))
            isp_arrivals += prov_arrivals
    sum_prov = rr_j.get("sum_prov", 0)
    return { "queries": queries, "dups": max(arrivals - queries, 0), "zombies": zombies,
        "prov": max(sum_prov - queries, 0), "providers": sum_prov - isp_first + isp_q,
        "isp_q": isp_q, "isp_dups": max(isp_arrivals - isp_q, 0) }

def load_summary(json_file):
    if json_file.endswith(".bz2"):
        F = bz2.open(json_file, "rt")
    else:
        F = open(json_file, "r")
    with F:
        data = json.load(F)
    summary = {}
    for asn_j in data.get("asns", []):
        key = asn_j.get("cc", "ZZ") + "-" + asn_j.get("as", "AS0")
        rr = asn_j.get("rr", {})
        summary[key] = { "uids": asn_j.get("uids", 0),
            "counts": { r: rr_counts(rr.get(r, {})) for r in RR_NAMES } }
    return summary

def ratio(n, d):
    r = 0.0
    if d > 0:
        r = n / d
    return r

def columns(counts, label):
    t = { c: sum(counts[rr][c] for rr in RR_NAMES) for c in COUNTS }
    cols = {
        "queries_" + label: t["queries"],
        "dups_" + label: t["dups"],
        "zombies_" + label: t["zombies"],
        "dup_rate_" + label: ratio(t["dups"], t["queries"]),
        "zombie_rate_" + label: ratio(t["zombies"], t["queries"]),
        "prov_rate_" + label: ratio(t["prov"], t["queries"]) }
    for rr in RR_NAMES:
        cols["dup_" + rr + "_" + label] = ratio(counts[rr]["dups"], counts[rr]["queries"])
        cols["providers_" + rr + "_" + label] = ratio(counts[rr]["providers"], counts[rr]["queries"])
        cols["isp_dup_" + rr + "_" + label] = ratio(counts[rr]["isp_dups"], counts[rr]["isp_q"])
    return cols

def add_counts(total, counts):
    for rr in RR_NAMES:
        for c in COUNTS:
            total[rr][c] += counts[rr][c]

def new_counts():
    return { rr: { c: 0 for c in COUNTS } for rr in RR_NAMES }

def compare(output_file, labels, files, min_uids=0):
    s1 = load_summary(files[0])
    s2 = load_summary(files[1])
    totals = [ new_counts(), new_counts() ]
    rows = []
    for key in s1:
        if key in s2 and s1[key]["uids"] >= min_uids and s2[key]["uids"] >= min_uids:
            cc, asn = key.split("-", 1)
            row = { "cc": cc, "as": asn }
            row.update(columns(s1[key]["counts"], labels[0]))
            row.update(columns(s2[key]["counts"], labels[1]))
            row["dup_rate_diff"] = row["dup_rate_" + labels[1]] - row["dup_rate_" + labels[0]]
            rows.append(row)
            add_counts(totals[0], s1[key]["counts"])
            add_counts(totals[1], s2[key]["counts"])
    rows.sort(key=lambda r: -(r["queries_" + labels[0]] + r["queries_" + labels[1]]))
    total = { "cc": "ALL", "as": "ALL" }
    total.update(columns(totals[0], labels[0]))
    total.update(columns(totals[1], labels[1]))
    total["dup_rate_diff"] = total["dup_rate_" + labels[1]] - total["dup_rate_" + labels[0]]
    fieldnames = ["cc", "as"]
    for m in ["queries_", "dups_", "dup_rate_"] + ["dup_" + rr + "_" for rr in RR_NAMES] + \
        ["zombies_", "zombie_rate_", "prov_rate_"] + \
        [m + rr + "_" for rr in RR_NAMES for m in ("providers_", "isp_dup_")]:
        fieldnames += [m + labels[0], m + labels[1]]
    fieldnames.append("dup_rate_diff")
    with open(output_file, "w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(total)
        writer.writerows(rows)
    print("CC/AS: " + str(len(s1)) + " in " + labels[0] + ", " + str(len(s2)) + " in " + labels[1] + \
        ", " + str(len(rows)) + " in both with at least " + str(min_uids) + " uids.")
    print("Wrote " + str(len(rows) + 1) + " rows to " + output_file)

if __name__ == "__main__":
    if len(sys.argv) < 6:
        print("Usage: python rsv_pdns_compare.py <output.csv> <label1> <summary1> <label2> <summary2> [min_uids]")
        sys.exit(1)
    min_uids = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    compare(sys.argv[1], [sys.argv[2], sys.argv[4]], [sys.argv[3], sys.argv[5]], min_uids)
