# Проверка плавности: ищем повторы кадров (рывок/замирание) и скачки внутри движения.
import sys, subprocess, numpy as np, json
f = sys.argv[1]; w, h = 216, 384
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', 'scale=%d:%d,format=gray' % (w, h), '-f', 'rawvideo', '-'], capture_output=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
# только область телефона/картинки (без субтитров и подписей): центр кадра
reg = fr[:, int(h * 0.30):int(h * 0.62), :]
d = np.abs(np.diff(reg, axis=0)).mean(axis=(1, 2))
bad = []
for i in range(len(d)):
    lo, hi = max(0, i - 6), min(len(d), i + 7)
    nb = np.concatenate([d[lo:i], d[i + 1:hi]]); m = np.median(nb)
    if m > 0.8 and d[i] < 0.3 * m: bad.append(('повтор', round((i + 1) / 30, 2), round(float(d[i]), 2), round(float(m), 2)))
    elif m > 0.4 and d[i] > 4 * m and d[i] > 6: bad.append(('скачок', round((i + 1) / 30, 2), round(float(d[i]), 2), round(float(m), 2)))
print('кадров', len(fr), 'подозрительных', len(bad))
for b in bad: print(*b)
