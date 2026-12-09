# Для каждой записи: какие кадры отличаются от предыдущего (повторы выкидываем).
import glob, numpy as np, sys
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
def small(f):
    im = Image.open(f).convert('L'); w, h = im.size
    return np.asarray(im.crop((0, int(h * 0.1), w, int(h * 0.88))).resize((211, 76)), np.float32)   # без строки цифр внизу и вкладок сверху
for d in sys.argv[1:]:
    F = sorted(glob.glob(d + '/f*.jpg'))
    with ProcessPoolExecutor(8) as ex: S = list(ex.map(small, F, chunksize=64))
    keep = [True] + [bool(np.abs(S[k] - S[k - 1]).mean() > 0.12) for k in range(1, len(S))]
    np.save(d + '/keep.npy', np.array(keep)); print(d, len(F), 'оставлено', sum(keep))
