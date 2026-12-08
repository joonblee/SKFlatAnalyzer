#!/usr/bin/env python3
"""Collect the Run 2 NIsoMuon loose PUID selection study from merged ROOT files."""

import argparse
import csv
import math
from pathlib import Path
import re

ERAS = ("2016preVFP", "2016postVFP", "2017", "2018")
FULL_WINDOW = (11., 80.)
REGIONS = ("OS_BJet", "OS_LightJet", "SS_BJet")
SAMPLE_LISTS = Path(__file__).resolve().parents[1] / "SampleLists"


def samples(path):
    return [line.split()[0] for line in path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def sample_groups(masses, include_dy_mg):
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
    if include_dy_mg:
        groups["DY_aMC"] = groups.pop("DY")
        groups["DY_MG"] = [name for name in mc if name in ("DYJets_MG", "DYJets10to50_MG")]
        if len(groups["DY_MG"]) != 2:
            raise ValueError("Both Run 2 DY MadGraph MLM samples are required")
    groups.update({f"signal_M{mass}": signal[mass] for mass in (masses or sorted(signal))})
    return groups


def mass_bins(histogram, low, high):
    axis = histogram.GetXaxis()
    first = axis.FindFixBin(low + 1.e-9)
    last = axis.FindFixBin(high - 1.e-9)
    if first > last or not (
        math.isclose(low, axis.GetBinLowEdge(first), abs_tol=1.e-8)
        and math.isclose(high, axis.GetBinUpEdge(last), abs_tol=1.e-8)
    ):
        raise ValueError(f"Window [{low}, {high}] must follow the 0.02 GeV bin edges")
    return first, last


def integral(histogram, low, high):
    if not histogram:
        return 0., 0.
    first, last = mass_bins(histogram, low, high)
    return (histogram.Integral(first, last),
            sum(histogram.GetBinError(i)**2 for i in range(first, last + 1)))


def collect_sample(root, path, regions, windows):
    if not path.is_file():
        raise ValueError(f"Missing merged study file: {path}")
    handle = root.TFile.Open(str(path), "READ")
    if not handle or handle.IsZombie():
        raise ValueError(f"Cannot open {path}")
    try:
        if not handle.Get("PileupJetID/Processed"):
            raise ValueError(f"Missing PileupJetID/Processed in {path}")
        if any(window != FULL_WINDOW for window in windows):
            if not handle.Get("PileupJetID/ProcessedMassBins"):
                raise ValueError(f"Missing mass-binned matching counters in {path}; rerun the updated study")
        results = {}
        for region in regions:
            prefix = f"PileupJetID/{region}"
            off_hist = handle.Get(prefix + "_Off")
            loose_hist = handle.Get(prefix + "_Loose")
            match = handle.Get(prefix + "_Matching")
            match_by_mass = handle.Get(prefix + "_MatchingVsMass")
            for low, high in windows:
                off = integral(off_hist, low, high)
                loose = integral(loose_hist, low, high)
                if match_by_mass:
                    first, last = mass_bins(match_by_mass, low, high)
                    counts = [match_by_mass.Integral(first, last, i, i) for i in range(1, 5)]
                elif match:
                    if (low, high) != FULL_WINDOW:
                        raise ValueError(f"Missing {prefix}_MatchingVsMass in {path}")
                    counts = [match.GetBinContent(i) for i in range(1, 5)]
                else:
                    counts = [0.] * 4
                results[(region, low, high)] = [*off, *loose, *counts]
        return results
    finally:
        handle.Close()


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def collect(root, base, eras, groups, windows, skim):
    prefix, suffix = ("Skim_NIsoMuon", "_puid_massbins") if skim else ("NIsoMuon", "")
    for process, names in groups.items():
        regions = ("OS_BJet",) if process.startswith("signal_") else REGIONS
        keys = [(region, low, high) for region in regions for low, high in windows]
        sums = {key: [0.] * 8 for key in keys}
        for era in eras:
            totals = {key: [0.] * 8 for key in keys}
            for name in names:
                path = base / era / f"{prefix}_{name}{suffix}.root"
                for key, values in collect_sample(root, path, regions, windows).items():
                    totals[key] = [a + b for a, b in zip(totals[key], values)]
            for key, values in totals.items():
                sums[key] = [a + b for a, b in zip(sums[key], values)]
                yield row(era, process, *key, values)
        if len(eras) > 1:
            label = "Run2" if set(eras) == set(ERAS) else "+".join(eras)
            for key, values in sums.items():
                yield row(label, process, *key, values)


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
    parser.add_argument("--window", type=float, nargs=2, action="append",
                        metavar=("LOW", "HIGH"),
                        help="Mass window in GeV; repeat for several windows (default: 11 80)")
    parser.add_argument("--skim", action="store_true",
                        help="Read the tagged outputs of run.sh --puid-study --puid-skim")
    parser.add_argument("--include-dy-mg", action="store_true",
                        help="Report MadGraph MLM and aMC@NLO FXFX as separate DY groups")
    parser.add_argument("--output", type=Path, default=Path("puid_study.csv"))
    args = parser.parse_args()
    eras = ERAS if args.era == "Run2" else tuple(dict.fromkeys(args.era.split(",")))
    if not set(eras) <= set(ERAS):
        parser.error("Unknown Run 2 era")
    windows = tuple(dict.fromkeys(map(tuple, args.window or (FULL_WINDOW,))))
    for low, high in windows:
        if not (11. <= low < high <= 80.) or any(
            not math.isclose(edge * 50, round(edge * 50), abs_tol=1.e-8) for edge in (low, high)
        ):
            parser.error("Window edges must align with the 0.02 GeV bins within 11–80 GeV")
    try:
        masses = sorted({int(item) for item in args.masses.split(",")}) if args.masses else None
        groups = sample_groups(masses, args.include_dy_mg)
        import ROOT
        rows = list(collect(ROOT, args.base, eras, groups, windows, args.skim))
    except (ValueError, ImportError) as error:
        parser.error(str(error))
    with args.output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
