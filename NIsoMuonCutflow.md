# NIsoMuon cutflow and DY jet-veto-map study

Run from the repository root after the usual environment setup.

```bash
bash run.sh --era Run2 --flags Cutflow,JetVetoMapStudy --dry-run
bash run.sh --era Run2 --cutflow --memory 4096
bash run.sh --era Run2 --jet-veto-map-study --memory 8192
```

`--cutflow` (or `cutflow`) submits the signal list alone. The new modes use
pre-skim inputs and their own output directories. Each submission has a
unique run-log directory. If a merge fails, the per-job ROOT files remain in
that directory. For a larger Condor memory request, pass
`--memory 8192` (in MiB) to `run.sh`. Each era's signal list
includes all 13 masses and the corresponding hard-process pT slices.

On TAMSA, both Run 2 studies publish merged ROOT files under
`/data6/Users/$USER/SKOutput/Run2UL_v3_Run3_v13/NIsoMuon/<study>/<era>/`.
This location takes precedence over `SKFlatOutputV` and `-o` for these studies.
Each rerun submits the full selected sample list. Successful merges replace
the corresponding final ROOT files, including the 2017 DYJets10to50 output.
Finish the rerun before collecting the campaign with SKPlotMaker.

`Cutflow/Reco` contains the cumulative, nominal generator-normalised weights.
The bin centres are 0 (input), 1 (trigger and event quality), 2 (two separated
tight AK4 jets), 3 (DeepJet Medium tag), 4 (OS muon kinematics and Medium ID),
5 (both muons in the other jet, with the nominal pair mass floor), and 6
(nominal candidate in the 11–80 GeV fit range). `Cutflow/RecoNominalYield`
has the fully corrected yield at step 6 for the nominal template check.

With gen-jet-enabled input, Cutflow also writes `Truth`, `RecoFiducial`,
`FiducialMass`, `OutOfFiducialMass`, and the 1D and 2D `AcceptanceDen`,
`Fiducial`, `EfficiencyNum` and `EfficiencyNumSF` histograms. The fiducial
definition and histogram binning match SKNanoAnalyzer. The acceptance
denominator refers to the GEN-filtered signal sample.

Existing Run 2 SKFlat ntuples have reco jets and generator particles but
lack the full AK4 gen-jet collection. To make fiducial inputs, apply
`script/patches/SKFlatMaker_Run2UltraLegacy_v3_fiducial_genjets.patch` in
the CMSSNU/SKFlatMaker checkout at tag `Run2UltraLegacy_v3` with
`git apply /path/to/SKFlatMaker_Run2UltraLegacy_v3_fiducial_genjets.patch`,
then rebuild with `scram b`. In the existing Run 2 signal production
configuration, set `process.recoTree.StoreFiducialGenJets = cms.untracked.bool(True)`
and keep `StoreGENFlag` and `KeepAllGen` true. Run only the SKFlatMaker
step on the original signal MiniAODv2 and point the SKFlatAnalyzer input
lists to the resulting ntuples. The patch stores the AK4 gen jets from
`slimmedGenJets` and uses the NanoAOD matching prescription for
`slimmedGenJetsFlavourInfos`.

Old ntuples still produce the reco-only cutflow. Use a consistent input
schema across all jobs for each cutflow campaign.

`--jet-veto-map-study` submits the two nominal DY samples alone. The two
branches of the study run on the same input events and use the nominal
trigger, cleaning filters, candidate selection and scale-factor prescriptions.
The map-on branch removes flagged jets before candidate selection. The
map-off branch passes the uncleaned collection to the same selection.
The mass spectra are `JetVetoMap/BJet_on`, `JetVetoMap/BJet_off`,
`JetVetoMap/LightJet_on` and `JetVetoMap/LightJet_off`. Add the nominal DY
slices within each era before computing the absolute yield and on/off ratio.
For Run-level yield per luminosity, divide the sum of the era yields by the
sum of their luminosities.

## Run 2 pileup jet ID study

Run from the repository root after the usual SKFlatAnalyzer setup.

```bash
bash run.sh --era 2018 --puid-study --puid-masses 12,40,70 --dry-run
bash run.sh --era Run2 --puid-study --puid-masses 12,40,70
python3 script/collect_puid_study.py \
  --base "/data6/Users/$USER/SKOutput/Run2UL_v3_Run3_v13/NIsoMuon/PileupJetIDStudy" \
  --masses 12,40,70 --output puid_study.csv
```

Omit `--puid-masses` at submission and `--masses` at collection to use all signal
masses. The study uses pre-skim Run 2 signal, top and nominal DY MC. Its merged
outputs are separated from nominal production. On TAMSA the study uses the
fixed Run 2 output campaign. The collector requires merged files for every
listed sample and era in the requested selection.

The same events enter the baseline and loose-PUID selection. The loose
selection removes failing analysis jets with JEC-corrected pT below 50 GeV
before building the dimuon candidate, selecting the DeepJet tag jet and
evaluating the light-jet veto and its weight. This comparison uses the
stored PUID discriminator and the existing Run 2 loose thresholds.

`PileupJetID/<sign>_<category>_{Off,Loose}` stores the paired dimuon mass
spectra. The CSV integrates 11–80 GeV by default. Use `--window LOW HIGH`
for a yield comparison in another window on the 0.02 GeV histogram edges.
The MC statistical errors describe each yield separately.

The baseline matching counters always use the 11–80 GeV mass range and the
nominal analysis jet pT between 30 and 50 GeV. In OS BJet they count the
selected independent tag jet. In OS LightJet they count all jets entering
the Method-1a weight. The four bins of `PileupJetID/OS_<category>_Matching`
contain the jet count, unmatched count, weighted jet count and weighted
unmatched count. The stored GenJet match uses the SKFlatMaker JER criterion
of delta R below 0.2 and absolute pT difference within three JER resolutions.

The loose branch is a selection-only MC diagnostic. A scale-factor-corrected
comparison and a blinded expected-limit comparison require PUID scale
factors and phase-space efficiencies, with corresponding control-region
inputs and background templates.
