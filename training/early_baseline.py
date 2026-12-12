from phase5_score import Path,torch,SegFormerCrackSegmentor,read,json,score
import hashlib
root=Path('datasets/processed/production')
rows=[r for f in sorted((root/'progress').glob('P5_val_*.json')) for r in read(f)['rows']]
assert len(rows)==len({r['sample_id'] for r in rows})==150
assert all(r['split']=='validation' for r in rows)
torch.set_num_threads(3)
device=torch.device('cuda')
net=SegFormerCrackSegmentor()
model=net._ensure_loaded(device)
print('Baseline GPU',torch.cuda.get_device_name(),len(rows),flush=True)
for r in rows:
    assert hashlib.sha256((root/r['image']).read_bytes()).hexdigest()==r['image_sha256']
result=score(root,net,model,device,snapshot=rows)
print(result)
tmp=root/'validation_baseline.tmp'
tmp.write_text(json.dumps(dict(rows=rows,result=result)))
tmp.replace(root/'validation_baseline.json')
