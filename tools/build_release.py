#!/usr/bin/env python3
"""Prepare deterministic, allowlisted local review archives; never publish."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
SOURCE_FIXED=('README.md','CHANGELOG.md','LICENSE','pyproject.toml',
              '.github/workflows/tests.yml')
SOURCE_PATTERNS=('src/etf_backtest/*.py','stata/*.py','stata/*.do','tests/*.py',
                 'tools/*.py','examples/*.py','.agents/skills/cross-asset-etf-research/SKILL.md',
                 '.agents/skills/cross-asset-etf-research/agents/openai.yaml',
                 '.agents/skills/cross-asset-etf-research/references/*.md',
                 '.agents/skills/cross-asset-etf-research/scripts/*.py')
DOCS=('research-report.md','research-report.html','research-report.pdf',
      'executive-summary.md','executive-summary.html','executive-summary.pdf',
      'resume-project.md','release-notes-v1.0.0.md','installation.md','stata-guide.md',
      'case-study.md','holdout-drawdown.png','phase8.md','phase8.pdf','phase8_monthly.csv',
      'report-manifest.json','acceptance-v1.0.0.md','acceptance-v1.0.0.json',
      'skill-behavior-verification.json','skill-behavior-local-2026-12-27.json',
      'publication-validation.json')
DERIVED=('performance.csv','tail_summary.csv','regime_tail.csv','same_day_summary.csv',
         'same_day_floor.csv','extreme_days.csv','prior_trial_recheck.csv','stata_tail.csv',
         'stata_same_day.csv','stata_performance.csv','verification.json',
         'independent-verification.json','manifest.json')


def checked(root,path):
    if path.is_symlink() or any(p.is_symlink() for p in path.parents if p!=root and p.is_relative_to(root)):
        raise ValueError(f'Symlink cannot be exported: {path.name}')
    if not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError(f'Missing or unsafe release file: {path.name}')
    if path.suffix in ('.py','.do','.md','.json','.csv','.yaml','.toml','.html','.yml'):
        text=path.read_text(encoding='utf-8')
        if ('/'+'Users/') in text or ('/'+'private/tmp/') in text:
            raise ValueError(f'Private absolute path in release file: {path.relative_to(root)}')
    return path


def deterministic_zip(target,files,root,prefix):
    entries={str(path.relative_to(root)):path.read_bytes() for path in files}
    manifest={'version':'1.0.0','status':'local_review_only','published':False,
              'files':{name:{'bytes':len(data),'sha256':sha256(data).hexdigest()}
                       for name,data in sorted(entries.items())}}
    entries['RELEASE-MANIFEST.json']=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
    with ZipFile(target,'w',compression=ZIP_DEFLATED) as archive:
        for name,data in sorted(entries.items()):
            info=ZipInfo(prefix+'/'+name,date_time=(1980,1,1,0,0,0))
            info.compress_type=ZIP_DEFLATED;info.external_attr=0o100644<<16
            archive.writestr(info,data)
    return manifest


def build(destination,*,root=ROOT,skill_bundle=None):
    root=Path(root).resolve();destination=Path(destination).absolute()
    if destination.exists() or destination.is_symlink():raise FileExistsError('Release destination already exists')
    if destination.resolve().is_relative_to(root/'src') or not destination.parent.is_dir():
        raise ValueError('Use a fresh destination with an existing parent outside source folders')
    if skill_bundle is None:
        raise ValueError('Pass the independently evaluated Skill ZIP with --skill-bundle')
    skill_bytes=Path(skill_bundle).read_bytes()
    evaluation=json.loads((root/'docs/skill-behavior-verification.json').read_text())
    if evaluation.get('status')!='passed' or sha256(skill_bytes).hexdigest()!=evaluation['evaluated_artifact']['zip_sha256']:
        raise ValueError('Skill artifact differs from the independently evaluated package')
    files={checked(root,root/p) for p in SOURCE_FIXED}
    for pattern in SOURCE_PATTERNS:
        files.update(checked(root,p) for p in root.glob(pattern))
    document_files={checked(root,root/'docs'/name) for name in DOCS}
    document_files.update(checked(root,root/'docs/data'/name) for name in DERIVED)
    document_files.add(checked(root,root/'docs/assets/tail-risk-overview.svg'))
    files.update(document_files)
    with TemporaryDirectory(prefix='.release-',dir=destination.parent) as folder:
        staged=Path(folder)
        deterministic_zip(staged/'cross-asset-etf-research-v1.0.0-source.zip',sorted(files),root,'cross-asset-etf-research')
        deterministic_zip(staged/'cross-asset-etf-research-v1.0.0-report.zip',sorted(document_files),root,'cross-asset-etf-research')
        (staged/'cross-asset-etf-research-v1.0.0-skill.zip').write_bytes(skill_bytes)
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(staged.iterdir())}
        (staged/'SHA256SUMS').write_text(''.join(f'{digest}  {name}\n' for name,digest in hashes.items()))
        (staged/'release-status.json').write_text(json.dumps({'version':'1.0.0','status':'local_review_only',
            'published':False,'pushed':False,'tag_created':False,'archives':hashes},indent=2)+'\n')
        staged.rename(destination)
    return destination


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('destination',type=Path)
    parser.add_argument('--skill-bundle',type=Path,required=True,help='independently evaluated Skill ZIP')
    args=parser.parse_args(argv)
    try:print(build(args.destination,skill_bundle=args.skill_bundle))
    except (OSError,ValueError) as error:parser.exit(1,f'Release preparation stopped: {error}\n')


if __name__=='__main__':main()
