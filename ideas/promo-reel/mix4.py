# Пересвести звук ролика v4 по cues4X.json: python3 mix4.py A
import sys, json, subprocess
D = '/tmp/claude-0/-home-user-Abdullah/966a1dd2-f5d1-5355-bd00-a5bfdbd6c51e/scratchpad/promo/'
VAR = sys.argv[1]; J = json.load(open(D + 'cues4%s.json' % VAR)); TL = [J['total']]
CUES = [tuple(c) for c in J['cues']]
CUES = [((c[0] + 0.5,) + c[1:]) if (c[3] == 'k1a' and abs(c[2] - 0.5) < 1e-6) else c for c in CUES]   # фраза про двери — после фразы про окно

A = '/home/user/novyi-kvartal-tour/s/'; tot = TL[0]
ins = ['-i', D + 'video4%s.mp4' % VAR, '-i', A + 'tour-music.mp3']
fl = ['[1:a]atrim=0:%.2f,afade=t=in:d=0.3,afade=t=out:st=%.2f:d=2.2,volume=0.4[m]' % (tot + 1, tot - 2.3)]; lab = ['[m]']; k = 2
for (t, kind, _t, n, a, b, v) in CUES:
    if kind == 'vo':
        ins += ['-i', A + 'vo/' + n + '.mp3']
        fl.append('[%d:a]atrim=%s:%s,asetpts=PTS-STARTPTS,afade=t=out:st=%.2f:d=0.12,volume=%s,adelay=%d|%d[x%d]' % (k, a, b, b - a - 0.12, v, int(t * 1000), int(t * 1000), k))
    else:
        ins += ['-i', A + n + '.mp3']; fl.append('[%d:a]volume=%s,adelay=%d|%d[x%d]' % (k, v, int(t * 1000), int(t * 1000), k))
    lab.append('[x%d]' % k); k += 1
fl.append(''.join(lab) + 'amix=inputs=%d:normalize=0:duration=first,volume=1.5,alimiter=limit=0.95[a]' % len(lab))
r = subprocess.run(['ffmpeg', '-v', 'error', '-y'] + ins + ['-filter_complex', ';'.join(fl), '-map', '0:v', '-map', '[a]', '-dn', '-map_metadata', '-1',
                    '-map_chapters', '-1', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest',
                    D + 'reel4%s_final.mp4' % VAR], capture_output=True, text=True)
print('звук', r.stderr[-500:], file=sys.stderr)
