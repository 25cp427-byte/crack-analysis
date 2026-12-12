"""Continue one active production build after verify_phase5.py succeeds."""
import os,sys,json,time,subprocess
from pathlib import Path
root=Path('datasets/processed/production')
out=Path('models/segformer/crackshm_v1')
def run(*args):
    subprocess.run([sys.executable,'-u',*args],check=True)
def main():
    print('Waiting for completed production audit',flush=True)
    while not (root/'audit.json').exists():
        time.sleep(60)
        for name in ['production.log','audit.log']:
            f=root.parent/name
            if f.exists() and 'Traceback (most recent call last)' in f.read_text(encoding='utf-16',errors='ignore')[-6000:]:
                raise RuntimeError('Check '+name)
    time.sleep(2)
    audit=json.loads((root/'audit.json').read_text())
    expected=dict(training=700,validation=150,evaluation=150)
    if audit['generator']['split_counts']!=expected or audit['split_checks']!='passed':
        raise RuntimeError('Production split checks failed')
    run('-c','import torch; assert torch.cuda.is_available();print(torch.cuda.get_device_name())')
    early=root/'validation_baseline.json'
    log=root.parent/'early_baseline.log'
    while not early.exists() and log.exists() and time.time()-log.stat().st_mtime<180:
        if 'Traceback' in log.read_text(encoding='utf-16',errors='ignore'): break
        time.sleep(5)
    if early.exists() and not (root/'baseline.json').exists():
        saved=json.loads(early.read_text())
        rows=[r for r in json.loads((root/'manifest.json').read_text()) if r['split']=='validation']
        if saved['rows']==rows and saved['result']['n']==150:
            (root/'baseline.json').write_text(json.dumps(saved['result']))
            print('Reused verified 150-image validation baseline',flush=True)
    if not (root/'baseline.json').exists(): run('training/phase5_score.py',root)
    resume=['--resume'] if (out/'last_model.pth').exists() else []
    run('training/finetune.py',root,out,'--epochs','100','--workers','4','--threads','4',*resume)
if __name__=='__main__': main()
