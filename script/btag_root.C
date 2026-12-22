// Invoked in a private temporary directory by btag_significance.py.
#include <TFile.h>
#include <TH1.h>
#include <TCanvas.h>
#include <TPad.h>
#include <TLine.h>
#include <TGraph.h>
#include <TLegend.h>
#include <TLatex.h>
#include <TStyle.h>
#include <fstream>
#include <iostream>
#include <memory>
#include <iomanip>
#include <stdexcept>
#include <cmath>
#include <vector>

void btag_root() {
  std::ifstream inputs("inputs.txt");
  if (inputs) {
    std::ofstream output("values.txt");
    output << std::setprecision(17);
    std::string path, category;
    while (std::getline(inputs, path)) {
      std::cerr << "Reading " << path << std::endl;
      std::unique_ptr<TFile> f(TFile::Open(path.c_str()));
      if (!f || f->IsZombie()) throw std::runtime_error(path);
      std::ifstream cats("categories.txt");
      while (cats >> category) {
        TH1 *hist = nullptr;
        f->GetObject(("BTagSignificance/" + category).c_str(), hist);
        if (!hist || hist->GetDimension()!=1 || hist->GetNbinsX()!=71)
          throw std::runtime_error(path + " missing or invalid " + category);
        for (int i=1; i<=72; ++i) {
          if (hist->GetBinLowEdge(i)!=i-1.5) throw std::runtime_error("Wrong mass axis in "+path);
          if (i<=71) output << hist->GetBinContent(i) << ' ';
        }
        output << '\n';
      }
    }
    return;
  }

  gStyle->SetOptStat(0);
  std::ifstream plots("plots.txt");
  std::string era, mode;
  plots >> era;
  while (plots >> mode) {
    double ymax, low, high;
    plots >> ymax >> low >> high;
    TCanvas canvas("comparison","",1000,940);
    // Divide creates canvas-owned pads. Clear them while graphs and legend
    // are alive, without a second stack destructor for either pad.
    canvas.Divide(1,2);
    auto &top = *static_cast<TPad*>(canvas.GetPad(1));
    auto &ratio = *static_cast<TPad*>(canvas.GetPad(2));
    top.SetPad(0.,.31,1.,1.);
    ratio.SetPad(0.,0.,1.,.31);
    top.SetMargin(.14,.04,.025,.095);
    ratio.SetMargin(.14,.04,.31,.035);
    for (auto pad : {&top,&ratio}) {
      pad->SetTicks(1,1);
    }
    ratio.cd();
    auto lower = ratio.DrawFrame(9.,low,73.,high);
    lower->SetXTitle("m_{Z'} [GeV]");
    lower->SetYTitle("Z_{A} / Z_{A}^{incl.}");
    lower->GetYaxis()->SetNdivisions(505);
    for (auto axis : {lower->GetXaxis(),lower->GetYaxis()}) {
      axis->SetLabelSize(.09);
      axis->SetTitleSize(.105);
    }
    lower->GetXaxis()->SetTitleOffset(1.12);
    lower->GetYaxis()->SetTitleOffset(.56);
    TLine unity(9.,1.,73.,1.);
    unity.SetLineStyle(2);
    unity.Draw();
    top.cd();
    auto frame = top.DrawFrame(9.,0.,73.,ymax);
    frame->GetXaxis()->SetLabelSize(0.);
    frame->SetYTitle("Asimov significance Z_{A}");
    frame->GetYaxis()->SetLabelSize(.04);
    frame->GetYaxis()->SetTitleSize(.047);
    frame->GetYaxis()->SetTitleOffset(1.25);
    TLatex title;
    title.SetNDC();
    title.SetTextSize(.038);
    title.DrawLatex(.13,.935,"#bf{CMS}  #it{Simulation Internal}");
    title.SetTextAlign(31);
    title.DrawLatex(.96,.935,(era+" (13 TeV)").c_str());
    TLegend legend(.44,.65,.95,.90);
    legend.SetBorderSize(0);
    legend.SetFillStyle(0);
    legend.SetTextSize(.03);
    legend.SetHeader(mode=="direct" ? "POG Medium muons" :
                     "POG Medium muons, #DeltaR(j_{#mu#mu},j_{2}) > 0.4");
    const int colours[] = {kBlack,kRed+1,kBlue+1,kGreen+2};
    std::vector<std::unique_ptr<TGraph>> graphs;
    for (auto pad : {&top,&ratio}) {
      pad->cd();
      for (int j=0;j<4;++j) {
        std::string cat;
        int n;
        if (!(plots >> cat >> n)) throw std::runtime_error("Missing curve");
        std::string label="j_{#mu#mu} inclusive";
        if (cat.find("Direct")==0) label="j_{#mu#mu} DeepJet "+cat.substr(6);
        if (cat.find("Additional")==0) label+=" + j_{2} DeepJet "+cat.substr(10);
        TGraph *graph=nullptr;
        for (int i=0;i<n;++i) {
          double m;
          std::string value;
          if (!(plots >> m >> value)) throw std::runtime_error("Missing point");
          if (!graph) {
            graphs.emplace_back(new TGraph());
            graph=graphs.back().get();
            graph->SetLineColor(colours[j]);
            graph->SetMarkerColor(colours[j]);
            graph->SetLineWidth(2);
            graph->SetMarkerStyle(20+j);
            if (i==0 && pad==&top) legend.AddEntry(graph,label.c_str(),"lp");
          }
          double z=std::stod(value);
          if (std::isfinite(z)) graph->SetPoint(graph->GetN(),m,z);
          if (!std::isfinite(z) || i==n-1) {
            if (graph->GetN() && (pad==&top || j!=0)) graph->Draw("LP SAME");
            graph=nullptr;
          }
        }
      }
    }
    top.cd();
    legend.Draw();
    canvas.cd();
    for (auto ext : {".pdf",".png"}) canvas.SaveAs((mode+ext).c_str());
    canvas.Clear();
  }
}
