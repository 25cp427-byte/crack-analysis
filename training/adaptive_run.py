"""Hand off from the live 30-epoch job at a completed checkpoint."""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

OUT=Path('models/segformer/crackshm_v1')
ROOT=Path('datasets/processed/production')
LIMIT=100
PATIENCE=15

def decision(epoch,wait,cap):
    if wait>=PATIENCE or epoch>=LIMIT:
        return 'finished'
    if cap==30 and epoch==30:
        return 'extend'
    return 'wait'

def main():
    import msvcrt
    with (OUT/'handoff.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        print('Monitoring validation IoU. Review at 30, limit 100, patience 15.',flush=True)
        previous=None
        while True:
            last=OUT/'last_model.pth'
            if not last.exists() or last.stat().st_mtime_ns==previous:
                time.sleep(20)
                continue
            previous=last.stat().st_mtime_ns
            import torch
            from checkpoint_io import load_training_state
            state=load_training_state(last)
            config=json.loads((OUT/'training_config.json').read_text())
            if state['digest']!=config['digest'] or state['overfit'] or not math.isfinite(state['best']):
                raise ValueError('Checkpoint does not match production configuration')
            epoch,wait=state['epoch'],state['wait']
            action=decision(epoch,wait,config['epochs'])
            print('Epoch',epoch,'best IoU',state['best'],'epochs without improvement',wait,action,flush=True)
            del state
            if action=='finished':
                return
            if action=='extend':
                # The first process ends immediately after publishing the final
                # atomic checkpoint. Do not start if another resume intervened.
                time.sleep(15)
                if last.stat().st_mtime_ns!=previous or config!=json.loads((OUT/'training_config.json').read_text()):
                    raise RuntimeError('Checkpoint or config changed during handoff')
                if not torch.cuda.is_available():
                    raise RuntimeError('CUDA unavailable at handoff')
                cmd=[sys.executable,'-u','training/finetune.py',str(ROOT),str(OUT),'--resume','--epochs',str(LIMIT)]
                for k in ('seed','size','batch','accum','encoder','decoder','decay','patience','weight','threads','workers'):
                    cmd.extend(['--'+k,str(config[k])])
                subprocess.run(cmd,check=True)
                return

if __name__=='__main__':
    main()
