import numpy as np
import pytest
from app.services.measurement.subpixel import local_width


def stripe(width):
    coverage = np.clip(width/2 + .5 - abs(np.arange(81)-40), 0, 1)
    im = np.tile((220 - 160*coverage).astype(np.uint8)[None,:,None], (81,1,3))
    return im, im[:,:,0] < 180


@pytest.mark.parametrize("width", [2.5, 4.5, 7.5])
def test_fractional_stripe(width):
    im, mask = stripe(width)
    result = local_width(im, mask, 40, 40, .1)
    assert result["apparent_width_mm"] == pytest.approx(.1*width, abs=.025)


def test_unresolved_stripe():
    im, mask = stripe(.8)
    assert local_width(im, mask, 40, 40, .1)["apparent_width_mm"] == pytest.approx(.1)


def test_invalid_profiles():
    im, mask = stripe(4)
    for args in [(im, mask, 40, 40, None), (im, mask, 40, 1, .1),
                 (im, mask*0, 40, 40, .1), (im*0, mask, 40, 40, .1)]:
        with pytest.raises(ValueError):
            local_width(*args)
