#ifndef NIsoMuon_h
#define NIsoMuon_h

#include "JBAnalyzerCore.h"

class NIsoMuon : public JBAnalyzerCore {

public:

  enum class AnalysisMode {
    NIsoDimuon,
    MuonIDEfficiency,
    TriggerEfficiency
  };

  void initializeAnalyzer();
  void executeEventFromParameter(AnalyzerParameter param, JBAnalyzerParameter option);

  double MC_Weight(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam);
  double Muon_Weight(AnalyzerParameter param, vector<Lepton*> muons);

  void NIsoDimuon(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam, vector<Muon> muons, vector<Jet> jets, vector<Jet> alljets);
  void MuonIDEfficiency(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam, vector<Muon> denominatorMuons, vector<Jet> jets, vector<Jet> alljets);
  void TriggerEfficiency(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam, vector<Muon> muons, vector<Jet> jets, vector<Jet> alljets);
  void IsoEfficiency(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam, vector<Muon> muons, vector<Jet> jets, vector<Jet> alljets);
  void SingleMuonIsoEfficiency(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam, vector<Muon> muons, vector<Jet> jets, vector<Jet> alljets);
  void GenLevelAnalysis(Event ev, AnalyzerParameter param, JBAnalyzerParameter JBparam);

  void executeEvent();

  ///////////////////////////////
  // --- InitialAnalyzer() --- //
  ///////////////////////////////
  AnalysisMode analysisMode;
  bool RunSyst, RunXSecSyst;
  bool RunCutflow = false;
  bool RunJetVetoStudy = false;
  bool runJMEReview = false;
  bool runJetFractionStudy = false;
  bool runNoiseFilterEfficiency = false;
  vector<Jet> reviewCandidateJets;  // Used only for the 2016 map-key comparison.
  void FillJetFractions(const TString &prefix, const Jet &jet, double weight);
  void FillReviewCandidate(const TString &region, const TString &state,
                           const Jet &dimuon, const Jet *tag, double weight, bool probe);

  bool RunConvenerStudy, RunDYValidationDRStudy;
  bool MCAnalysis;

  vector<TString> MuonID1s, MuonID2s;
  TString  MuonIDSFKey, MuonISOSFKey;

  vector<TString> DileptonSigns;

  vector<TString> JetIDs;

  //JetTagging::Tagger BTagger;
  //vector<JetTagging::WP> BTaggingWPs;
  vector<JetTagging::Parameters> jtps;
  vector<TString> BTagNames;

  vector<double> METCuts;
  vector<TString> METCutNames;

  /////////////////////
  // --- Trigger --- //
  /////////////////////
  vector<TString> TriggerName;
  TString TriggerNameForSF_Muon;
  double Leading_Muon_Pt, Subleading_Muon_Pt;

  // /////////////////////////
  // --- executeEvent() --- //
  ////////////////////////////
  vector<Muon> AllMuons;
  vector<Electron> AllElectrons;
  vector<Tau> AllTaus;
  vector<Jet> AllJets;
  vector<FatJet> AllFatJets;

  double weight_Prefire;


  NIsoMuon();
  ~NIsoMuon();

private:
  void SetupFiducialGenJets();
  bool HasFiducialGenJets() const;
  vector<Jet> GetFiducialGenJets() const;
  void FillRecoCutflow(int step);
  void FillFiducialTruth(const vector<Gen> &particles, const vector<Jet> &jets);
  void FillFiducialReco(double dimuonMass, double weight, double lumi);
  void FillTruthMap(const TString &name, double weight);

  bool hasFiducialGenJets = false;
  int fiducialTreeNumber = -1;
  vector<float> *genJetPt = nullptr;
  vector<float> *genJetEta = nullptr;
  vector<float> *genJetPhi = nullptr;
  vector<float> *genJetMass = nullptr;
  vector<int> *genJetHadronFlavour = nullptr;

  bool fiducialEvent = false;
  double truthDimuonPt = 0.;
  double truthDimuonJetDR = -1.;
};



#endif

