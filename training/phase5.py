"""Prepare Windows-compatible copies of the supplied Phase 5 scripts."""
from pathlib import Path
import json, subprocess, sys, zipfile, os
base=Path('datasets/processed').resolve()
assets=Path('training data generator')
src=base/'phase5_win'
src.mkdir(exist_ok=True)
with zipfile.ZipFile(next(assets.glob('*Phase5*zip'))) as z:
    for name in z.namelist():
        p=Path(name)
        if len(p.parts)!=2 or p.suffix not in ('.py','.json'): continue
        code=z.read(name).decode('utf-8').replace('cairosvg, fitz','cairosvg').replace('doc=fitz.open','import fitz; doc=fitz.open')
        code=code.replace("if x['dataset_split']==s and", "if x['background_id'] not in ('BG_AGG_002','BG_DMP_001','BG_DMP_002') and x['dataset_split']==s and")
        if p.name=='generate_dataset.py':
            token="'realistic':c['realistic']"
            assert code.count(token)==1
            code=code.replace(token,"'realistic':1 if s in c.get('single_final',[]) and i+1==c['parent_counts'][s] else c['realistic']")
            code=code.replace("if a.out.exists() and any(a.out.iterdir()):ap.error('Output must be empty')", """if a.out.exists() and any(a.out.iterdir()):
        if not (a.out/'resolved_config.json').exists() or p3.load(a.out/'resolved_config.json')!=c:
            ap.error('Use a fresh directory or identical configuration')
        if (a.out/'audit.json').exists(): ap.error('Already audited')""")
            code=code.replace("if c['geometry_count']:", """if (out/'geometry_masters'/'verification_report.json').exists():
        root=out/'geometry_masters'
    elif c['geometry_count']:""")
            code=code.replace("            for attempt in range(c['attempts']):", """            cache=out/'progress'/f'{sid}.json'
            if cache.exists():
                saved=p3.load(cache)
                records.extend(saved['rows'])
                measures.extend(saved['measurements'])
                rejected.extend(saved['rejections'])
                accepted+=1
                continue
            if accepted==10:
                used=sum(f.stat().st_size for split in SPLITS for f in (out/split).rglob('*') if f.is_file())
                estimate=used*(sum(c['parent_counts'].values())-accepted)/accepted
                print('Remaining bytes estimated',estimate,'free',shutil.disk_usage(out).free,flush=True)
                if estimate+3*1024**3>shutil.disk_usage(out).free:
                    raise RuntimeError('Projected dataset exceeds available storage. Move dataset and resume.')
            if shutil.disk_usage(out).free < 3*1024**3:
                raise RuntimeError('Less than 3 GiB free. Move entire dataset to larger disk and resume.')
            before=len(measures),len(records),len(rejected)
            for attempt in range(c['attempts']):""")
            code=code.replace("                    print('ACCEPT'", """                    cache.parent.mkdir(exist_ok=True)
                    p3.save(cache.with_suffix('.tmp'),dict(rows=records[before[1]:],measurements=measures[before[0]:],rejections=rejected[before[2]:]))
                    cache.with_suffix('.tmp').replace(cache)
                    print('ACCEPT'""")
            from parallel_phase5 import parallelize
            code=parallelize(code)
        if p.name=='augment_flatten.py':
            code=code.replace('cv2.setNumThreads(2);','')
        (src/p.name).write_text(code,encoding='utf8')
(src/'cairosvg.py').write_text("""from resvg_py import svg_to_bytes
def svg2png(bytestring=None,url=None,output_width=None,output_height=None,background_color=None):
    return svg_to_bytes(svg_string=bytestring.decode() if bytestring else None,svg_path=url,width=output_width,height=output_height,background=background_color,dpi=96,skip_system_fonts=True)
""")
c=json.loads((src/'config_2000_example.json').read_text())
if len(sys.argv)==1:
    c.update(parent_counts=dict(training=4,validation=2,evaluation=0),geometry_count=36,min_resolution=1536,max_resolution=1536,realistic=1)
    dest=base/'smoke'
else:
    dest=Path(sys.argv[1])
    c['geometry_seed']=42032
    if len(sys.argv)>2: c.update(json.loads(Path(sys.argv[2]).read_text(encoding='utf-8-sig')))
cfg=src/'active.json'
cfg.write_text(json.dumps(c))
os.environ['PYTHONPATH']=str(base/'deps')
subprocess.run([sys.executable,src/'generate_dataset.py','--config',cfg,'--backgrounds',next(assets.glob('*Phase1*zip')),'--out',dest],check=True)
