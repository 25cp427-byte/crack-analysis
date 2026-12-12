"""Read local model checkpoints, including first-run NumPy float64 metrics."""
import numpy as np
import torch

def load_training_state(path):
    with torch.serialization.safe_globals([np._core.multiarray.scalar,np.dtype,type(np.dtype('float64'))]):
        return torch.load(path,map_location='cpu',weights_only=True)
