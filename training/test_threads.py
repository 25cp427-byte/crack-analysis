from prefetch import ordered_map
from pathlib import Path
import pytest,torch
from finetune import Patches,SegFormerCrackSegmentor

def test_order():
    assert list(ordered_map(lambda n:n*n,range(21),4))==[n*n for n in range(21)]

def test_thread_error():
    with pytest.raises(ZeroDivisionError):
        list(ordered_map(lambda n:1/n,[1,0,2],2))

def test_serial_matches_threaded():
    root=Path(__file__).resolve().parents[1]/'datasets/processed/smoke'
    if not root.is_dir(): pytest.skip('Requires smoke data')
    ds=Patches(root,SegFormerCrackSegmentor(),512,False)
    ds.seed=42031
    for i,result in enumerate(ordered_map(ds.__getitem__,range(len(ds)),2)):
        for threaded,serial in zip(result,ds[i]):
            assert torch.equal(threaded,serial)
