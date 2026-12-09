import subprocess
A='/home/user/novyi-kvartal-tour/s/'
VO=[('n0',2.6,0,9),('yard',11.3,0,5.0),('n2',16.5,0,5.15),('n4',21.8,0,8)]
sfx=[('impact',0.0,0.8),('click',2.89,0.8),('click',8.8,0.8),('swoop',9.2,0.4),('click',24.7,0.8),('click',26.4,0.8),('click',27.19,0.8)]+[('blip',30.08+k*0.9,0.45) for k in range(4)]+[('appear',35.1,0.8),('bell',36.2,0.4)]
ins=['-i','video2.mp4','-i',A+'tour-music.mp3'];fl=['[1:a]atrim=0:38,afade=t=in:d=0.3,afade=t=out:st=35.2:d=2.3,volume=0.42[m]'];lab=['[m]'];k=2
for n,t,a,b in VO:
    ins+=['-i',A+'vo/'+n+'.mp3'];fl.append('[%d:a]atrim=%s:%s,asetpts=PTS-STARTPTS,afade=t=out:st=%s:d=0.15,volume=1.5,adelay=%d|%d[v%d]'%(k,a,b,b-a-0.15,int(t*1000),int(t*1000),k));lab.append('[v%d]'%k);k+=1
for n,t,v in sfx:
    ins+=['-i',A+n+'.mp3'];fl.append('[%d:a]volume=%s,adelay=%d|%d[s%d]'%(k,v,int(t*1000),int(t*1000),k));lab.append('[s%d]'%k);k+=1
fl.append(''.join(lab)+'amix=inputs=%d:normalize=0:duration=first,volume=1.5,alimiter=limit=0.95[a]'%len(lab))
cmd=['ffmpeg','-v','error','-y']+ins+['-filter_complex',';'.join(fl),'-map','0:v','-map','[a]','-dn','-map_metadata','-1','-map_chapters','-1','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart','-shortest','reel2_final.mp4']
r=subprocess.run(cmd,capture_output=True,text=True);print(r.stderr[-600:])
