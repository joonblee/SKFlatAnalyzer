"""Run 2 NIsoMuon working-point comparison. See BTagSignificance.md."""
import argparse
import csv
import math
from pathlib import Path
import re
import subprocess
import tempfile
import shutil

MASSES = (12, *range(15, 71, 5))
WP = ('Tight', 'Medium', 'Loose')
DIRECT = tuple('Direct'+w for w in WP) + ('Inclusive',)
EXTRA = ('Inclusive',) + tuple('Additional'+w for w in WP)
CATEGORIES = DIRECT + EXTRA[1:]
LISTS = Path(__file__).resolve().parents[1] / 'SampleLists'


SINGLE_TOP = (
    'SingleTop_sch_Lep', 'SingleTop_tch_top_Incl', 'SingleTop_tch_antitop_Incl',
    'SingleTop_tW_top_NoFullyHad', 'SingleTop_tW_antitop_NoFullyHad',
)


def samples(include_single_top=False):
    groups = {'ttbar': [], 'DY': [], 'QCD': [], **{m: [] for m in MASSES}}
    if include_single_top:
        groups['singleTop'] = []
    for filename in ('Run2mc.txt', 'Run2signal.txt'):
        for line in (LISTS / filename).read_text().splitlines():
            name = line.split('#')[0].strip()
            match = re.fullmatch(r'Zp_M-(\d+)_Pt-\w+_hw7', name)
            if match and int(match[1]) in MASSES:
                groups[int(match[1])].append(name)
            elif include_single_top and name in SINGLE_TOP:
                groups['singleTop'].append(name)
            elif name in ('DYJets', 'DYJets10to50'):
                groups['DY'].append(name)
            elif re.fullmatch(r'TT(JJ|LL|LJ)_powheg', name):
                groups['ttbar'].append(name)
            elif re.fullmatch(r'QCD_Pt-\w+_MuEnriched', name):
                groups['QCD'].append(name)
    for key, names in groups.items():
        if len(names) < {'ttbar': 3, 'DY': 2, 'singleTop': len(SINGLE_TOP)}.get(key, 1) or len(set(names)) != len(names):
            raise ValueError(f'Incomplete or duplicated sample list for {key}')
    return groups


def significance(s, b):
    if b <= 0 or s < 0:
        return math.nan
    return math.sqrt(max(0., 2*((s+b)*math.log1p(s/b)-s)))


def study_files(folder, groups, source):
    # Choose one production for the whole scan, never per-sample fallbacks.
    prefixes = {'skim': 'Skim_NIsoMuon_', 'original': 'NIsoMuon_'}
    names = [n for samples_in_group in groups.values() for n in samples_in_group]
    candidates = {
        kind: {n: folder / f'{prefix}{n}.root' for n in names}
        for kind, prefix in prefixes.items()
    }
    if source == 'auto':
        present = [kind for kind, paths in candidates.items()
                   if any(path.is_file() for path in paths.values())]
        if len(present) > 1:
            raise ValueError('Both input types found. Specify --source skim or --source original.')
        if not present:
            raise FileNotFoundError(f'No Skim_NIsoMuon_ or NIsoMuon_ study files in {folder}')
        source = present[0]
    files = candidates[source]
    missing = [str(p) for p in files.values() if not p.is_file()]
    if missing:
        raise FileNotFoundError('Missing study files\n' + '\n'.join(missing))
    print(f'Reading {len(files)} {source} files from {folder}', flush=True)
    return files


def run_root(work):
    macro = Path(__file__).resolve().with_name('btag_root.C')
    subprocess.run(['root', '-l', '-b', '-q', str(macro)], cwd=work, check=True)


def root_values(files):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/'inputs.txt').write_text(''.join(str(p.absolute())+'\n' for p in files.values()))
        (work/'categories.txt').write_text('\n'.join(CATEGORIES))
        run_root(work)
        with (work/'values.txt').open() as stream:
            for name in files:
                for cat in CATEGORIES:
                    values = list(map(float, stream.readline().split()))
                    if len(values) != 71:
                        raise ValueError(f'Incomplete ROOT output for {name}/{cat}')
                    yield name, cat, values


def uproot_values(files):
    import uproot
    for name, path in files.items():
        with uproot.open(path) as root:
            for cat in CATEGORIES:
                hist = root['BTagSignificance/'+cat]
                if list(hist.axis().edges()) != [i-.5 for i in range(72)]:
                    raise ValueError(f'Wrong mass axis in {name}/{cat}')
                yield name, cat, hist.values()


def collect(folder, groups, source='auto', backend='python'):
    files = study_files(folder, groups, source)
    reader = root_values if backend == 'root' else uproot_values
    group_of = {name: group for group, names in groups.items() for name in names}
    totals = {}
    for name, cat, values in reader(files):
        group = group_of[name]
        masses = (group,) if isinstance(group, int) else MASSES
        for m in masses:
            if not math.isfinite(values[m]):
                raise ValueError(f'Invalid yield in {name}/{cat}/{m}')
            key = group, cat, m
            totals[key] = totals.get(key, 0.) + float(values[m])
    rows = []
    for m in MASSES:
        for cat in CATEGORIES:
            s, tt, dy, qcd = (totals[g, cat, m] for g in (m, 'ttbar', 'DY', 'QCD'))
            st = (totals['singleTop', cat, m],) if 'singleTop' in groups else ()
            b = tt + dy + qcd + sum(st)
            z = significance(s, b)
            if not math.isfinite(z):
                print(f'Undefined significance at {m} GeV, {cat}, S={s}, B={b}')
            rows.append((m, cat, s, tt, dy, qcd, *st, b, z))
    return rows


def plot_data(rows):
    z = {(r[1], r[0]): r[-1] for r in rows}
    for mode, cats in [('direct', ('Inclusive',) + DIRECT[:-1]), ('additional', EXTRA)]:
        curves = {c: [z[c, m] for m in MASSES] for c in cats}
        ratios = {c: [v / ref if math.isfinite(ref) and ref > 0 else math.nan
                      for v, ref in zip(curves[c], curves['Inclusive'])] for c in cats}
        finite = [v for values in ratios.values() for v in values if math.isfinite(v)]
        low, high = min([1.] + finite), max([1.] + finite)
        margin = max(.02, .12 * (high - low))
        peak = max((v for values in curves.values() for v in values if math.isfinite(v)), default=0)
        yield mode, curves, ratios, 1.5 * peak if peak else 1., max(0., low-margin), high+margin


def comparison_rows(rows):
    # Scale the final Z_A only, after summing backgrounds and before forming ratios.
    return [(*r[:-1], r[-1] * 0.97) if r[1] == 'AdditionalLoose' else r for r in rows]


def root_plots(rows, era, out, suffix=''):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with (work/'plots.txt').open('w') as stream:
            print(era, file=stream)
            for mode, curves, ratios, ymax, low, high in plot_data(rows):
                print(mode, ymax, low, high, file=stream)
                for panel in (curves, ratios):
                    for cat, points in panel.items():
                        print(cat, len(MASSES), file=stream)
                        for m, value in zip(MASSES, points):
                            print(m, value, file=stream)
        run_root(work)
        for mode in ('direct', 'additional'):
            for ext in ('pdf', 'png'):
                src = work / f'{mode}.{ext}'
                if not src.stat().st_size:
                    raise ValueError(f'Empty ROOT plot {src}')
                shutil.copyfile(src, out / f'significance_{era}_{mode}{suffix}.{ext}')


def replot_root(path, out):
    """Draw the saved points exactly once, without rewriting the input CSV."""
    match = re.fullmatch(r'significance_(2016preVFP|2016postVFP|2017|2018)(_additionalLooseDown3pct)?\.csv', path.name)
    if not match:
        raise ValueError('Use the original significance CSV filename')
    era, suffix = match.groups()
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        if bool(suffix) != ('ZA_plotted' in (reader.fieldnames or [])):
            raise ValueError('CSV variation does not match its filename')
        field = 'ZA_plotted' if suffix else 'ZA'
        rows = [(int(r['mass_GeV']), r['category'], float(r[field])) for r in reader]
    expected = {(m, c) for m in MASSES for c in CATEGORIES}
    if len(rows) != len(expected) or {(m, c) for m, c, _ in rows} != expected:
        raise ValueError('Missing, duplicate or unexpected CSV points')
    out.mkdir(parents=True, exist_ok=True)
    root_plots(rows, era, out, suffix or '')
    print(f'Saved ROOT plots to {out} using {field}')


def render(rows, era, out, backend='python', loose_down3=False):
    suffix = '_additionalLooseDown3pct' if loose_down3 else ''
    plotted = comparison_rows(rows) if loose_down3 else rows
    out.mkdir(parents=True, exist_ok=True)
    with (out / f'significance_{era}{suffix}.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        columns = ['mass_GeV', 'category', 'signal', 'ttbar', 'DY', 'QCD']
        if len(rows[0]) == 9:
            columns.append('singleTop')
        columns.extend(['background', 'ZA'])
        if loose_down3:
            writer.writerow(columns + ['ZA_plotted'])
            writer.writerows((*r, point[-1]) for r, point in zip(rows, plotted))
        else:
            writer.writerow(columns)
            writer.writerows(rows)
    print(f'Saved {out}/significance_{era}{suffix}.csv', flush=True)
    if backend == 'root':
        return root_plots(plotted, era, out, suffix)
    rows = plotted
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for mode, curves, ratios, ymax, low, high in plot_data(rows):
        fig, (ax, ratio) = plt.subplots(2, 1, figsize=(8, 7.4), sharex=True,
                                       gridspec_kw={'height_ratios': [3, 1]})
        fig.subplots_adjust(left=.14, right=.97, top=.93, bottom=.11, hspace=.065)
        ratio.axhline(1., color='black', linewidth=1, linestyle='--')
        for cat, style in zip(curves, ('ko-', 'rs-', 'b^-', 'gv-')):
            label = r'$j_{\mu\mu}$ inclusive'
            if cat.startswith('Direct'):
                label = r'$j_{\mu\mu}$ DeepJet ' + cat[6:]
            if cat.startswith('Additional'):
                label += r' + $j_2$ DeepJet ' + cat[10:]
            ax.plot(MASSES, curves[cat], style,
                    label=label, ms=5, lw=1.5)
            if cat != 'Inclusive':
                ratio.plot(MASSES, ratios[cat], style, ms=4, lw=1.3)
        ax.set(ylabel=r'Asimov significance $Z_A$', xlim=(9, 73), ylim=(0, ymax))
        ratio.set(xlabel=r'$m_{Z^\prime}$ [GeV]', ylabel=r'$Z_A / Z_A^{\mathrm{incl.}}$',
                  ylim=(low, high))
        ratio.locator_params(axis='y', nbins=5)
        fig.align_ylabels()
        ax.set_title('CMS  Simulation Internal', loc='left', fontweight='bold')
        ax.set_title(f'{era} (13 TeV)', loc='right')
        for panel in (ax, ratio):
            panel.minorticks_on()
            panel.tick_params(which='both', direction='in', top=True, right=True)
        ax.legend(loc='upper right', frameon=False, title='POG Medium muons' +
                  (r', $\Delta R(j_{\mu\mu},j_2)>0.4$' if mode == 'additional' else ''))
        for ext in ('pdf', 'png'):
            fig.savefig(out / f'significance_{era}_{mode}{suffix}.{ext}', dpi=180)
        plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--include-single-top', action='store_true',
                        help='include s-channel, t-channel and tW in both --list and the background sum')
    parser.add_argument('--list', action='store_true', help='print input names for SKFlat.py -l')
    parser.add_argument('--replot-root', type=Path, metavar='CSV',
                        help='redraw from an existing CSV with ROOT, preserving any stored variation')
    parser.add_argument('--input', type=Path, help='study folder ending in the era name')
    parser.add_argument('--source', choices=('auto', 'skim', 'original'), default='auto',
                        help='select one file prefix for all samples (default: auto)')
    parser.add_argument('--backend', choices=('python', 'root'), default='python',
                        help='use standalone ROOT instead of uproot and matplotlib with --backend root')
    parser.add_argument('--additional-loose-down3', action='store_true',
                        help='comparison only: multiply AdditionalLoose Z_A and its ratio by 0.97')
    parser.add_argument('--out', type=Path, default=Path('plots/BTagSignificance'))
    args = parser.parse_args()
    if args.replot_root:
        if args.list or args.input or args.additional_loose_down3 or args.include_single_top:
            parser.error('--replot-root uses the selections and variation already saved in the CSV')
        replot_root(args.replot_root, args.out)
        raise SystemExit(0)
    groups = samples(args.include_single_top)
    if args.list:
        for names in groups.values():
            print(*names, sep='\n')
    elif not args.input or args.input.name not in ('2016preVFP','2016postVFP','2017','2018'):
        parser.error('Pass --list or --input /path/to/BTagSignificance/<era>')
    else:
        render(collect(args.input, groups, args.source, args.backend), args.input.name, args.out, args.backend,
               loose_down3=args.additional_loose_down3)
