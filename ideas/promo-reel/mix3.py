import subprocess
A='/home/user/novyi-kvartal-tour/s/'
VO=[('n0',2.1,0,4.97),('park',9.8,0,8.43),('n4',22.65,2.5,7.34)]
sfx=[('impact',0.0,0.8),('click',2.49,0.8),('click',5.26,0.8),('swoop',7.1,0.5),('swoop',9.7,0.4),('appear',11.3,0.6),('blip',13.8,0.4),('blip',15.4,0.4),('blip',16.8,0.4),('swoop',18.2,0.4),('blip',19.6,0.4),('blip',21.0,0.4),('click',22.88,0.8),('click',24.46,0.8),('click',25.21,0.8)]+[('blip',27.95+k*0.8,0.45) for k in range(4)]+[('appear',32.55,0.8),('bell',33.6,0.4)]
ins=['-i','video3.mp4','-i',A+'tour-music.mp3'];fl=['[1:a]atrim=0:35,afade=t=in:d=0.3,afade=t=out:st=32.3:d=2.2,volume=0.42[m]'];lab=['[m]'];k=2
for n,t,a,b in VO:
    ins+=['-i',A+'vo/'+n+'.mp3'];fl.append('[%d:a]atrim=%s:%s,asetpts=PTS-STARTPTS,afade=t=out:st=%s:d=0.15,volume=1.5,adelay=%d|%d[v%d]'%(k,a,b,b-a-0.15,int(t*1000),int(t*1000),k));lab.append('[v%d]'%k);k+=1
for n,t,v in sfx:
    ins+=['-i',A+n+'.mp3'];fl.append('[%d:a]volume=%s,adelay=%d|%d[s%d]'%(k,v,int(t*1000),int(t*1000),k));lab.append('[s%d]'%k);k+=1
fl.append(''.join(lab)+'amix=inputs=%d:normalize=0:duration=first,volume=1.5,alimiter=limit=0.95[a]'%len(lab))
cmd=['ffmpeg','-v','error','-y']+ins+['-filter_complex',';'.join(fl),'-map','0:v','-map','[a]','-dn','-map_metadata','-1','-map_chapters','-1','-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart','-shortest','reel3_final.mp4']
r=subprocess.run(cmd,capture_output=True,text=True);print(r.stderr[-600:])
