from pathlib import Path
import json, hashlib, sys, collections
import cv2, numpy as np

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def load(root,r):
    im=cv2.imread(str(root/r['image']))
    m={k:cv2.imread(str(root/v),0) for k,v in r['masks'].items()}
    vis=m['visibility_coverage']
    valid=(m['valid_plane_masks']==255)&((vis>=192)|(m['geometry_coverage']<=32))
    return im,m,valid

def audit(root):
    rows=read(root/'manifest.json')
    assert rows and read(root/'verification.json')['complete']
    seen={}
    fingerprints=[]
    counts=collections.Counter()
    from prefetch import ordered_map
    cv2.setNumThreads(1)
    def fetch(row):
        return row,load(root,row)
    corrected={}
    for index,(r,(im,m,_)) in enumerate(ordered_map(fetch,rows,3)):
        if index%50==0: print('Audited',index,'of',len(rows),flush=True)
        gt=read(root/r['ground_truth'])
        assert hashlib.sha256((root/r['image']).read_bytes()).hexdigest()==r['image_sha256']
        assert gt['sample_id']==r['sample_id'] and gt['marker']['side_mm']==r['marker_size_mm']
        assert all(v.shape==im.shape[:2] for v in m.values())
        for k in ['geometry','visibility']:
            assert np.array_equal(m[k+'_masks'],(m[k+'_coverage']>=128)*255)
        assert seen.setdefault(('family',gt['geometry_family_id']),r['split'])==r['split']
        assert cv2.countNonZero(cv2.inRange(m['valid_plane_masks'],1,254))==0
        assert r['marker_id'] in range(4) and r['marker_size_mm'] in (20,50)
        assert read(root/r['query'])['marker_size_mm']==r['marker_size_mm']
        for key in ['geometry_sha256','parent_sample_id','background_family_id','image_sha256','geometry_id']:
            assert seen.setdefault((key,r[key]),r['split'])==r['split']
        tiny=cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(17,16),interpolation=cv2.INTER_AREA)
        h=int.from_bytes(np.packbits(tiny[:,1:]>tiny[:,:-1]),'big')
        for s,other in fingerprints:
            if s!=r['split'] and (h^other).bit_count()<9: raise ValueError('Review near duplicate '+r['sample_id'])
        fingerprints.append((r['split'],h))
        # resvg-py 0.5.0 scales the 96 dpi SVG viewport by the requested
        # raster width divided by its rounded intrinsic pixel width.
        intrinsic=gt['scene_mm'][0]*96/25.4
        factor=intrinsic/round(intrinsic)
        matrix=np.array(gt['H_mm_to_image_px'])@np.diag([factor,factor,1.])
        def project(points):
            return cv2.perspectiveTransform(np.array([points],np.float64),matrix)[0]
        sections=[]
        corrected[r['sample_id']]=dict(H_mm_to_image_px=matrix.tolist(),
            H_image_px_to_mm_exact=np.linalg.inv(matrix).tolist(),
            marker_corners_px=project(gt['marker']['corners_mm']).tolist(),measurements=sections)
        for q in gt['measurements']:
            corners=np.array([q['left_px'],q['right_px']])
            xy=cv2.perspectiveTransform(corners[None],np.array(gt['H_image_px_to_mm_exact']))[0]
            assert abs(np.linalg.norm(xy[0]-xy[1])-q['width_mm'])<.001
            center,left,right=project([q['center_mm'],q['left_mm'],q['right_mm']])
            width=float(np.linalg.norm(left-right))
            x,y=np.rint(center).astype(int)
            if width>=5:
                assert m['geometry_masks'][y,x],(r['sample_id'],q['point_id'])
            eligible=bool(q['measurement_candidate'] and width>=5)
            sections.append(dict(point_id=q['point_id'],center_px=center.tolist(),left_px=left.tolist(),
                right_px=right.tolist(),projected_width_px=width,width_mm=q['width_mm'],measurement_candidate=eligible))
            counts['eligible' if eligible else 'robustness']+=1
        counts[r['split']]+=1
    (root/'corrected_projection.json').write_text(json.dumps(corrected,allow_nan=False))
    result=dict(projection='corrected_projection.json',counts=counts,split_checks='passed',near_check='256 bit dHash, distance <9 across splits',generator=read(root/'verification.json'))
    (root/'audit.json').write_text(json.dumps(result,indent=2))
    print(result)

if __name__=='__main__':
    root=Path(sys.argv[1])
    audit(root)
