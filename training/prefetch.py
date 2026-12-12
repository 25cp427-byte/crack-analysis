"""Bounded, ordered thread prefetch. No CUDA calls on producer threads."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from itertools import islice

def ordered_map(fn, items, workers):
    if workers<=0:
        yield from map(fn, items)
        return
    iterator=iter(items)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        work=deque(pool.submit(fn,x) for x in islice(iterator,workers))
        while work:
            result=work.popleft().result()
            for x in iterator:
                work.append(pool.submit(fn,x))
                break
            yield result
            del result
