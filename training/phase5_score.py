import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import torch,cv2,numpy as np
from verify_phase5 import read,load
from prefetch import ordered_map
from app.services.segmentation.segformer_segmentor import SegFormerCrackSegmentor

def score(root,net,model,device,split='validation',thresholds=(.5,),weight=12.,snapshot=None):
    totals=np.zeros((len(thresholds),3))
    n=0
    loss=0.
    model.eval()
    rows=[r for r in (snapshot if snapshot is not None else read(root/'manifest.json')) if r['split']==split]
    for im,m,valid in ordered_map(lambda r:load(root,r),rows,1):
        p=net._run_tiled_prob_map(model,cv2.cvtColor(im,cv2.COLOR_BGR2RGB),device,512,.25,1)
        y=m['visibility_masks']>0
        pv=np.clip(p[valid],1e-7,1-1e-7)
        yv=y[valid]
        loss+=1-(2*pv[yv].sum()+1)/(pv.sum()+yv.sum()+1)-(weight*np.log(pv[yv]).sum()+np.log1p(-pv[~yv]).sum())/len(pv)
        positives=np.count_nonzero(yv)
        for i,t in enumerate(thresholds):
            pred=p>=t
            totals[i]+=[np.count_nonzero(pred&y&valid),np.count_nonzero(pred&valid),positives]
        n+=1
        if n%10==0: print(f"{split} {n}/{len(rows)}",flush=True)
    if not n: raise ValueError('Empty '+split)
    result=[]
    for t,(tp,a,b) in zip(thresholds,totals):
        result.append(dict(n=n,val_loss=float(loss/n),threshold=t,iou=tp/max(a+b-tp,1),dice=2*tp/max(a+b,1),precision=tp/max(a,1),recall=tp/max(b,1)))
    return max(result,key=lambda x:x['iou'])

if __name__=='__main__':
    root=Path(sys.argv[1])
    assert (root/'audit.json').exists()
    torch.set_num_threads(4)
    net=SegFormerCrackSegmentor()
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    result=score(root,net,net._ensure_loaded(device),device)
    print(result)
    (root/'baseline.json').write_text(json.dumps(result))
