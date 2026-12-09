import subprocess
A='/home/user/novyi-kvartal-tour/s/'
sfx=[('impact',0.0,0.8),('swoop',2.6,0.7),('swoop',8.0,0.6),('zoom',13.2,0.6),('appear',16.1,0.5),('click',17.9,0.9),('appear',18.4,0.5),
     ('swoop',20.2,0.4)]+[('blip',22.9+k,0.5) for k in range(6)]+[('swoop',28.8,0.4),('appear',32.2,0.6),('click',33.5,0.9),('rise',33.8,0.5),('appear',36.9,0.8),('bell',38.0,0.4)]
ins=['-i','video.mp4','-i',A+'tour-music.mp3']
fl=['[1:a]atrim=0:40,afade=t=in:d=0.3,afade=t=out:st=37.4:d=2.5,volume=0.85[m]']
for k,(n,t,v) in enumerate(sfx):
    ins+=['-i',A+n+'.mp3']; fl.append('[%d:a]volume=%s,adelay=%d|%d[s%d]'%(k+2,v,int(t*1000),int(t*1000),k))
fl.append('[m]'+''.join('[s%d]'%k for k in range(len(sfx)))+'amix=inputs=%d:normalize=0:duration=first,volume=1.7,alimiter=limit=0.95[a]'%(len(sfx)+1))
cmd=['ffmpeg','-v','error','-y']+ins+['-filter_complex',';'.join(fl),'-map','0:v','-map','[a]','-dn','-map_metadata','-1','-map_chapters','-1','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart','-shortest','reel_final.mp4']
r=subprocess.run(cmd,capture_output=True,text=True);print(r.stderr[-800:])
