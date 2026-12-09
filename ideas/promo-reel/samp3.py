import sys
sys.argv=['x','p']
src=open('render3.py').read().split("TAIL = open")[0]
exec(src)
pts=[(1,1.0),(2,3.0),(3,1.8),(4,0.8),(4,2.5),(4,4.8),(4,6.0),(4,7.5),(5,0.8),(5,2.1),(5,3.6),(6,1.0),(6,4.0),(7,1.2),(8,2.5)]
ims=[S[k-1][1](t,int(t*30)).convert('RGB').resize((270,480)) for k,t in pts]
c=Image.new('RGB',(8*270,2*480))
for n,im in enumerate(ims): c.paste(im,((n%8)*270,(n//8)*480))
c.save('sheet3.jpg',quality=85)
