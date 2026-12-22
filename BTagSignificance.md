# NIsoMuon DeepJet significance study

Use the Run2UL_v3 environment and rebuild the analyzer first. For skimmed MC add `--skim SkimTree_NIsoMuon` to the submission below. The skim does not require an additional jet or a b tag. Run from the repository root on TAMSA.

```bash
era=2016preVFP
python3 script/btag_significance.py --list > btag_samples.txt &&
SKFlat.py -a NIsoMuon -t HighPtMuon -e "$era" -n 20 --nmax 4000 \
  --userflags BTagSignificance -l btag_samples.txt
```

After all per-sample merges complete, run with Python 3, uproot 5 and matplotlib.
Use the same checkout for submission and plotting. Repeat separately for 2016postVFP, 2017 and 2018.

```bash
base=${SKFlatOutputDir:-/data6/Users/$USER/SKOutput}
python3 script/btag_significance.py \
  --input "$base/Run2UL_v3_Run3_v13/NIsoMuon/BTagSignificance/$era"
```

The plotter detects `Skim_NIsoMuon_<sample>.root` (skim) or `NIsoMuon_<sample>.root` (original). If both are present, pass `--source skim` or `--source original` to the plotting command. All samples must use the selected prefix. Existing merged per-sample outputs can be used directly. It excludes merged files, alternate DY generators and single top.
It sums the three POWHEG ttbar channels, both nominal DY samples and muon-enriched QCD slices. Each hypothesis uses only the matching signal mass, summed over its generated pT slices. No extra signal rescaling is applied.

Both comparisons use the nominal OS POG Medium dimuon selection inside one tight-ID jet. Inclusive has no b-tag requirement. Direct requires DeepJet on that jet. Additional requires a separate DeepJet jet at delta R > 0.4 and leaves the dimuon jet unrestricted. Each working point selects at most one pair per event. MC and muon weights include the era luminosity. This optimisation uses raw DeepJet decisions without b-tag SF for all curves.

Each histogram bin at integer mass h stores the weighted yield for 0.95 h < m(mumu) < 1.05 h. Windows can overlap. The expected counting significance is sqrt(2 ((S+B) ln(1+S/B) - S)) with known background and no systematic uncertainties. Nonpositive B or negative S gives NaN and a gap in the curve. Check the CSV for low MC statistics before interpreting large values.

Outputs in plots/BTagSignificance include per-era direct and additional PDF/PNG plots and a CSV of all seven selections with individual yields.

## Standalone ROOT backend

If the Python scientific stack crashes, use the ROOT executable on PATH. This route uses only the Python standard library and two batch ROOT invocations. No job resubmission is needed.

```bash
python3 -u script/btag_significance.py --source skim --backend root \
  --input "$base/Run2UL_v3_Run3_v13/NIsoMuon/BTagSignificance/$era"
```

Each input path is printed before opening it. The CSV is saved before drawing, using the same yield aggregation and significance formula for both backends.
