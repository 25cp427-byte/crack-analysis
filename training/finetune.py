"""Fine-tune from project root. Smoke and memorization checkpoints stay isolated."""
import zipfile,io
import argparse,random,os,hashlib
from phase5_score import Path,read,load,cv2,np,torch,json,SegFormerCrackSegmentor,score
from PIL import Image
from torch.utils.data import Dataset,default_collate
from prefetch import ordered_map
from app.services.segmentation.segformer_segmentor import SEGFORMER_MEAN,SEGFORMER_STD

class Patches(Dataset):
    def __init__(self,root,net,size,fixed):
        self.root,self.transform,self.size,self.fixed=root,net._transform,size,fixed
        self.rows=[r for r in read(root/'manifest.json') if r['split']=='training']
        if fixed: self.rows=self.rows[:1]
        self.negatives=[]
        if not fixed:
            with zipfile.ZipFile(next(Path('training data generator').glob('*Phase1*zip'))) as z:
                for item in read(root/'background_registry.json'):
                    if item['dataset_split']!='training' or item['background_id'] in ('BG_DMP_001','BG_DMP_002','BG_AGG_002'): continue
                    raw=z.read(item['filename'])
                    if hashlib.sha256(raw).hexdigest()!=item['sha256']: raise ValueError('Background mismatch')
                    with Image.open(io.BytesIO(raw)) as img:
                        if min(img.size)>=size: self.negatives.append(raw)
    def __len__(self): return len(self.rows)+(max(2,len(self.rows)//10) if self.negatives else 0)
    def negative(self,i,rng):
        k=self.size
        with Image.open(io.BytesIO(rng.choice(self.negatives))) as img:
            x=rng.randint(0,img.width-k)
            y=rng.randint(0,img.height-k)
            patch=np.array(img.crop((x,y,x+k,y+k)).convert('RGB'))
        if i%2:
            side=k//4
            offset=k//2-side//2
            marker=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),i%4 if rng.random()<.5 else (i+1)%4,side)
            patch[offset-10:offset+side+10,offset-10:offset+side+10]=255
            patch[offset:offset+side,offset:offset+side]=marker[:,:,None]
        return self.transform(Image.fromarray(patch)),torch.zeros(k,k),torch.ones(k,k)
    def __getitem__(self,i):
        rng=random.Random(getattr(self,"seed",42030)*1000000+i)
        if i>=len(self.rows): return self.negative(i,rng)
        r=self.rows[i]
        im,m,v=load(self.root,r)
        y=m['visibility_masks']>0
        k=self.size
        h,w=y.shape
        if min(w,h)<k: raise ValueError('Patch exceeds native image')
        pts=np.argwhere(y&v)
        if self.fixed or i%5<3:
            if not len(pts) and self.fixed: raise ValueError('No visible pixels')
            cy,cx=pts[len(pts)//2 if self.fixed else rng.randrange(len(pts))] if len(pts) else (h//2,w//2)
        elif i%5==3:
            cx,cy=np.mean(read(self.root/r['ground_truth'])['marker']['corners_px'],0).astype(int)
        else:
            cy,cx=rng.randrange(h),rng.randrange(w)
        a,b=np.clip(cy-k//2,0,h-k),np.clip(cx-k//2,0,w-k)
        sl=np.s_[a:a+k,b:b+k]
        return self.transform(Image.fromarray(cv2.cvtColor(im[sl],cv2.COLOR_BGR2RGB))),torch.tensor(y[sl],dtype=torch.float),torch.tensor(v[sl],dtype=torch.float)

def lossfn(out,y,v,weight):
    z=out[:,1].float()-out[:,0].float()
    b=torch.nn.functional.binary_cross_entropy_with_logits(z,y,pos_weight=z.new_tensor(weight),reduction='none')
    p=z.sigmoid()
    return (v*b).sum()/v.sum().clamp_min(1)+1-(2*(p*y*v).sum()+1)/(((p+y)*v).sum()+1)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    for key,value in dict(epochs=100,seed=42030,size=512,batch=1,accum=4,encoder=1e-5,decoder=1e-4,decay=.01,patience=15,weight=12.,threads=4,workers=4).items():
        parser.add_argument('--'+key,type=type(value),default=value)
    parser.add_argument('--overfit',action='store_true')
    parser.add_argument('--resume',action='store_true')
    a=parser.parse_args()
    if not 0<=a.workers<=4: parser.error("Use 0 to 4 patch workers")
    if min(a.epochs,a.batch,a.size,a.accum,a.patience)<1: parser.error('positive settings required')
    root,out=a.root,a.out
    read(root/'baseline.json')
    read(root/'audit.json')
    out.mkdir(exist_ok=True,parents=True)
    last=out/'last_model.pth'
    if last.exists() and not a.resume: parser.error('Use --resume or a fresh output directory')
    digest=hashlib.sha256((root/'manifest.json').read_bytes()).hexdigest()
    torch.set_num_threads(a.threads)
    cv2.setNumThreads(1)
    cuda=torch.cuda.is_available()
    dev=torch.device('cuda' if cuda else 'cpu')
    torch.manual_seed(a.seed)
    net=SegFormerCrackSegmentor()
    model=net._ensure_loaded(dev)
    data=Patches(root,net,a.size,a.overfit)
    opt=torch.optim.AdamW([dict(params=model.backbone.parameters(),lr=a.encoder),dict(params=model.decode_head.parameters(),lr=a.decoder)],weight_decay=a.decay)
    sched=torch.optim.lr_scheduler.ReduceLROnPlateau(opt,mode='max',patience=4)
    scaler=torch.amp.GradScaler('cuda',enabled=cuda)
    first,best,wait=0,-float('inf'),0
    if a.resume:
        from checkpoint_io import load_training_state
        state=load_training_state(last)
        if state['digest']!=digest or state['overfit']!=a.overfit: raise ValueError('Dataset or mode mismatch')
        for name,obj in [('model',model),('optimizer',opt),('scheduler',sched),('scaler',scaler)]: obj.load_state_dict(state[name])
        first,best,wait=state['epoch'],state['best'],state['wait']
        best=float(best)
        sched.best=float(sched.best)
        del state
        if wait>=a.patience or first>=a.epochs:
            print("Training already stopped at epoch",first)
            return
    cfg=dict(vars(a),architecture='SegFormer-B0',mean=SEGFORMER_MEAN,std=SEGFORMER_STD,torch=str(torch.__version__),opencv=cv2.__version__,digest=digest)
    (out/'training_config.json').write_text(json.dumps(cfg,default=str,indent=2))
    fixed=data[0] if a.overfit else None
    for epoch in range(first+1,a.epochs+1):
        seed=a.seed+epoch
        random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
        print(f'Starting epoch {epoch}/{a.epochs} on {dev}, CPU patch workers {a.workers}',flush=True)
        model.train()
        if a.overfit: model.eval()
        data.seed=seed
        order=torch.randperm(len(data)).tolist()
        groups=[order[j:j+a.batch] for j in range(0,len(order),a.batch)]
        loader=ordered_map(lambda ids:default_collate([data[j] for j in ids]),groups,a.workers) if not a.overfit else [tuple(x[None] for x in fixed)]
        opt.zero_grad(set_to_none=True)
        running=0.
        for i,batch in enumerate(loader):
            x,y,v=[z.to(dev) for z in batch]
            count=min(a.accum,len(groups)-i//a.accum*a.accum)
            with torch.autocast(device_type=dev.type,enabled=cuda):
                loss=lossfn(model(x)['out'],y,v,a.weight)
            if not torch.isfinite(loss): raise FloatingPointError('Nonfinite loss')
            scaler.scale(loss/count).backward()
            running+=loss.item()
            if (i+1)%100==0: print(f'Epoch {epoch} batch {i+1}/{len(groups)} loss {running/(i+1):.4f}',flush=True)
            if (i+1)%a.accum==0 or i+1==len(groups):
                scaler.step(opt); scaler.update(); opt.zero_grad(set_to_none=True)
        stats=dict(epoch=epoch,train_loss=running/len(groups),peak_mb=torch.cuda.max_memory_allocated()/2**20 if cuda else 0)
        if a.overfit:
            with torch.no_grad():
                p=model(x)['out'].argmax(1)
                stats['patch_iou']=float((p*y*v).sum()/(((p+y)>0)*v).sum().clamp_min(1))
            metric=stats['patch_iou']
        else:
            stats.update(score(root,net,model,dev,weight=a.weight,thresholds=(.3,.4,.5,.6,.7,.8,.9)))
            stats={k:float(v) if isinstance(v,np.floating) else v for k,v in stats.items()}
            metric=stats['iou']
        sched.step(metric)
        improved=metric>best
        best=max(best,metric); wait=0 if improved else wait+1
        print(stats,flush=True)
        with (out/'metrics.jsonl').open('a') as f: print(json.dumps(stats),file=f)
        checkpoint=dict(model=model.state_dict(),epoch=epoch,digest=digest,overfit=a.overfit,stats=stats)
        if improved:
            torch.save(checkpoint,out/'best.tmp')
            os.replace(out/'best.tmp',out/'best_model.pth')
            (out/'model_metadata.json').write_text(json.dumps(dict(cfg,metrics=stats,limitations='Synthetic only. No field validation.'),default=str,indent=2))
        torch.save(dict(checkpoint,optimizer=opt.state_dict(),scheduler=sched.state_dict(),scaler=scaler.state_dict(),wait=wait,best=best),out/'last.tmp')
        os.replace(out/'last.tmp',last)
        if wait>=a.patience: break

if __name__=='__main__':
    try: main()
    except torch.cuda.OutOfMemoryError:
        raise SystemExit('CUDA memory exhausted. Reduce --batch or --size and use --resume if last_model.pth exists.')
