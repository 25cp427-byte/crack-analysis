"""Adapt the archived Phase 5 parent loop to ordered, bounded concurrency."""
import textwrap

def parallelize(code):
    start=code.index('    for s in SPLITS:',code.index('def run('))
    task=code.index('            sz=sizes',start)
    body=code.index('            if shutil.disk_usage(out).free',task)
    end=code.index("    for key in ('geometry_sha256'",body)
    # Keep all per-parent seed, rendering and annotation logic from the archive.
    prepare=code[task:code.index('            if cache.exists()',task)]
    render=code[body:end]
    render=render.replace('p3.make(', 'limited(make_slots,p3.make,').replace('p4.run(', 'limited(augment_slots,p4.run,')
    worker="""
    from concurrent.futures import ThreadPoolExecutor
    import os, psutil, time
    workers=int(os.environ.get('CRACK_WORKERS','2'))
    if workers not in range(1,13): raise ValueError('Use 1 to 12 scene workers')
    from threading import BoundedSemaphore
    make_slots=BoundedSemaphore(4)
    augment_slots=BoundedSemaphore(4)
    def limited(slots,action,*args):
        with slots:
            for _ in range(120):
                if psutil.virtual_memory().available >= 4*1024**3:
                    return action(*args)
                time.sleep(1)
            raise MemoryError('Insufficient RAM to start next stage')
    cv2.setNumThreads(1)
    print('Scene workers', workers,flush=True)
    def scene(job):
        s,i,pools=job
        records=[]; measures=[]; rejected=[]; accepted=0
"""
    worker+=textwrap.indent(textwrap.dedent(prepare),'        ')
    worker+="""
        if cache.exists(): return p3.load(cache)
        for _ in range(120):
            if psutil.virtual_memory().available >= 4*1024**3:
                break
            time.sleep(1)
        else:
            raise MemoryError('Low available RAM. Resume with fewer CRACK_WORKERS.')
        started=time.perf_counter()
"""
    worker+=textwrap.indent(textwrap.dedent(render),'        ')
    worker+="""
        if not accepted: raise RuntimeError('Unresolved parent '+sid+' '+str(rejected))
        print('DONE',sid,round(time.perf_counter()-started,1),'seconds',round(psutil.Process().memory_info().rss/2**20),'MiB',flush=True)
        return p3.load(cache)
    jobs=[]
"""
    # Pools are rebuilt for each split. Results merge on the caller thread in
    # the original split and parent order regardless of completion times.
    schedule=code[start:task]+"""            jobs.append((s,i,pools))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for saved in pool.map(scene,jobs):
            records.extend(saved['rows'])
            measures.extend(saved['measurements'])
            rejected.extend(saved['rejections'])
            accepted+=1
"""
    result=code[:start]+worker+schedule+code[end:]
    compile(result,'parallel_phase5_generated','exec')
    return result
