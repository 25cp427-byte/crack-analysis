"""Fast regression checks on the generated smoke data, with no evaluation-set access."""
from pathlib import Path
import json,shutil,pytest,torch
import verify_phase5 as v
from finetune import Patches,SegFormerCrackSegmentor,lossfn
ROOT=Path(__file__).resolve().parents[1]/'datasets/processed/smoke'

@pytest.fixture
def smoke(tmp_path):
    if not ROOT.exists(): pytest.skip('Run training/phase5.py first')
    rows=v.read(ROOT/'manifest.json')
    for r in rows:
        for key in ('image','ground_truth','query'):
            r[key]=str(ROOT/r[key])
        r['masks']={k:str(ROOT/p) for k,p in r['masks'].items()}
    shutil.copy(ROOT/'verification.json',tmp_path)
    (tmp_path/'manifest.json').write_text(json.dumps(rows))
    return tmp_path,rows

@pytest.mark.parametrize('key',['background_family_id','parent_sample_id','geometry_sha256','geometry_id'])
def test_split_rejection(smoke,key):
    root,rows=smoke
    rows[-1][key]=rows[0][key]
    (root/'manifest.json').write_text(json.dumps(rows))
    with pytest.raises(AssertionError): v.audit(root)
    assert not (root/'audit.json').exists()

def test_cross_split_duplicate(smoke):
    root,rows=smoke
    rows[-1]['image']=rows[0]['image']
    rows[-1]['image_sha256']=rows[0]['image_sha256']
    (root/'manifest.json').write_text(json.dumps(rows))
    with pytest.raises(AssertionError): v.audit(root)

def test_valid_smoke(smoke):
    root,_=smoke
    v.audit(root)
    assert v.read(root/'audit.json')['counts']['training']==4

def test_ignore_pixel():
    z=torch.zeros((1,2,1,2),requires_grad=True)
    lossfn(z,torch.ones(1,1,2),torch.tensor([[[1.,0.]]]),12).backward()
    assert z.grad[...,1].abs().sum()==0 and z.grad[...,0].abs().sum()>0

def test_native_and_negative_patches(smoke):
    ds=Patches(ROOT,SegFormerCrackSegmentor(),512,False)
    assert len(ds)==6
    for i in [0,4,5]:
        x,y,vld=ds[i]
        assert x.shape==(3,512,512) and y.shape==vld.shape==(512,512)
        if i>=4: assert y.sum()==0 and vld.all()

def test_checkpoint_inference(smoke):
    checkpoint=ROOT.parent/'gpu_test/best_model.pth'
    if not checkpoint.exists(): pytest.skip('Run GPU smoke test')
    net=SegFormerCrackSegmentor(checkpoint)
    device=torch.device('cpu')
    model=net._ensure_loaded(device)
    im,_,_=v.load(ROOT,v.read(ROOT/'manifest.json')[0])
    prob=net._infer_patch_batch(model,[im[:512,:512,::-1].copy()],device)
    assert prob.shape==(1,512,512) and prob.min()>=0 and prob.max()<=1
