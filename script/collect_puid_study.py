#!/usr/bin/env python3
"""Collect the Run 2 NIsoMuon loose PUID selection study from merged ROOT files."""

import argparse
import csv
import math
from pathlib import Path
import re

ERAS = ("2016preVFP", "2016postVFP", "2017", "2018")
REGIONS = ("OS_BJet", "OS_LightJet", "SS_BJet")
SAMPLE_LISTS = Path(__file__).resolve().parents[1] / "SampleLists"


def samples(path):
    return [line.split()[0] for line in path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def sample_groups(masses):
    signal = {}
    for sample in samples(SAMPLE_LISTS / "Run2signal.txt"):
        match = re.match(r"Zp_M-(\d+)_", sample)
        if match:
            signal.setdefault(int(match[1]), []).append(sample)
    if masses and not set(masses) <= signal.keys():
        raise ValueError(f"Unknown signal masses: {sorted(set(masses) - signal.keys())}")

    mc = samples(SAMPLE_LISTS / "Run2mc.txt")
    groups = {
        "ttbar": [name for name in mc if re.fullmatch(r"TT(JJ|LJ|LL)_powheg", name)],
        "single_top": [name for name in mc if name.startswith("SingleTop_")],
        "DY": [name for name in mc if name in ("DYJets", "DYJets10to50")],
    }
    groups.update({f"signal_M{mass}": signal[mass] for mass in (masses or sorted(signal))})
    return groups


def integral(histogram, low, high):
    if not histogram:
        return 0., 0.
    axis = histogram.GetXaxis()
    first = axis.FindFixBin(low + 1.e-9)
    last = axis.FindFixBin(high - 1.e-9)
    if first > last or not (
        math.isclose(low, axis.GetBinLowEdge(first), abs_tol=1.e-8)
        and math.isclose(high, axis.GetBinUpEdge(last), abs_tol=1.e-8)
    ):
        raise ValueError(f"Window [{low}, {high}] must follow the 0.02 GeV bin edges")
    return (histogram.Integral(first, last),
            sum(histogram.GetBinError(i)**2 for i in range(first, last + 1)))


def collect_sample(root, path, regions, low, high):
    if not path.is_file():
        raise ValueError(f"Missing merged study file: {path}")
    handle = root.TFile.Open(str(path), "READ")
    if not handle or handle.IsZombie():
        raise ValueError(f"Cannot open {path}")
    try:
        if not handle.Get("PileupJetID/Processed"):
            raise ValueError(f"Missing PileupJetID/Processed in {path}")
        results = {}
        for region in regions:
            prefix = f"PileupJetID/{region}"
            off = integral(handle.Get(prefix + "_Off"), low, high)
            loose = integral(handle.Get(prefix + "_Loose"), low, high)
            match = handle.Get(prefix + "_Matching")
            counts = [match.GetBinContent(i) if match else 0. for i in range(1, 5)]
            results[region] = [*off, *loose, *counts]
        return results
    finally:
        handle.Close()


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def collect(root, base, eras, groups, low, high):
    for process, names in groups.items():
        regions = ("OS_BJet",) if process.startswith("signal_") else REGIONS
        sums = {region: [0.] * 8 for region in regions}
        for era in eras:
            totals = {region: [0.] * 8 for region in regions}
            for name in names:
                path = base / era / f"NIsoMuon_{name}.root"
                for region, values in collect_sample(root, path, regions, low, high).items():
                    totals[region] = [a + b for a, b in zip(totals[region], values)]
            for region, values in totals.items():
                sums[region] = [a + b for a, b in zip(sums[region], values)]
                yield row(era, process, region, low, high, values)
        if len(eras) > 1:
            label = "Run2" if set(eras) == set(ERAS) else "+".join(eras)
            for region, values in sums.items():
                yield row(label, process, region, low, high, values)


def row(era, process, region, low, high, values):
    off, off_var, loose, loose_var, jets, unmatched, weighted, weighted_unmatched = values
    match = region.startswith("OS_")
    return {
        "era": era, "process": process, "region": region, "low_GeV": low, "high_GeV": high,
        "off_yield": off, "off_mc_stat": math.sqrt(off_var),
        "loose_yield": loose, "loose_mc_stat": math.sqrt(loose_var),
        "loose_over_off": ratio(loose, off),
        "match_denominator_jets": int(jets) if match else None,
        "unmatched_jets": int(unmatched) if match else None,
        "unmatched_fraction": ratio(unmatched, jets) if match else None,
        "weighted_match_denominator": weighted if match else None,
        "weighted_unmatched_jets": weighted_unmatched if match else None,
        "weighted_unmatched_fraction": ratio(weighted_unmatched, weighted) if match else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path,
                        help="PileupJetIDStudy directory containing the era folders")
    parser.add_argument("--era", default="Run2", help="Run2 or comma-separated eras")
    parser.add_argument("--masses", help="Comma-separated masses. Default: all signal masses")
    parser.add_argument("--window", type=float, nargs=2, default=(11., 80.),
                        metavar=("LOW", "HIGH"), help="Yield integration window in GeV")
    parser.add_argument("--output", type=Path, default=Path("puid_study.csv"))
    args = parser.parse_args()
    eras = ERAS if args.era == "Run2" else tuple(dict.fromkeys(args.era.split(",")))
    if not set(eras) <= set(ERAS):
        parser.error("Unknown Run 2 era")
    low, high = args.window
    if not (0. <= low < high <= 150.) or any(
        not math.isclose(edge * 50, round(edge * 50), abs_tol=1.e-8) for edge in (low, high)
    ):
        parser.error("--window must span distinct edges of the 0.02 GeV bins in 0–150 GeV")
    try:
        masses = sorted({int(item) for item in args.masses.split(",")}) if args.masses else None
        groups = sample_groups(masses)
        import ROOT
        rows = list(collect(ROOT, args.base, eras, groups, low, high))
    except (ValueError, ImportError) as error:
        parser.error(str(error))
    with args.output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
