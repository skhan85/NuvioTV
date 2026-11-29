from PIL import Image, ImageDraw, ImageFilter, ImageFont
import math
S=4; W=H=480*S
def P(pts): return [(x*S,y*S) for x,y in pts]
gold=(214,186,128,255); goldd=(150,120,70,255)
def grad_fill(poly, c1, c2):
    m=Image.new('L',(W,H),0); ImageDraw.Draw(m).polygon(P(poly),fill=255)
    g=Image.new('RGBA',(W,H))
    gd=ImageDraw.Draw(g)
    for y in range(H):
        t=y/H; gd.line([(0,y),(W,y)],fill=tuple(int(c1[i]+(c2[i]-c1[i])*t) for i in range(3))+(255,))
    out=Image.new('RGBA',(W,H),(0,0,0,0)); out.paste(g,(0,0),m); return out
def outline(img, poly, col, w):
    ImageDraw.Draw(img).line(P(poly+[poly[0]]),fill=col,width=w*S,joint='curve')
img=Image.new('RGBA',(W,H),(0,0,0,0))
# outer play triangle (outline only, purple->violet), right tip hidden behind the K
d=ImageDraw.Draw(img)
outer=[(62,38),(62,438),(262,238)]
outline(img, outer, (120,100,200,255), 13)
# inner small triangle: gold outline, violet fill
inner=[(108,118),(108,300),(222,205)]
img.alpha_composite(grad_fill(inner,(70,60,150),(40,30,100)))
outline(img, inner, gold, 7)
# K lower arm
lower=[(222,240),(292,240),(425,405),(352,405)]
img.alpha_composite(grad_fill(lower,(95,75,185),(50,35,120)))
outline(img, lower, gold, 7)
# K upper arm (band from lower-left to upper-right)
upper=[(108,292),(328,100),(420,100),(160,345),(108,345)]
img.alpha_composite(grad_fill(upper,(110,90,200),(55,40,130)))
outline(img, upper, gold, 7)
img=img.resize((480*2,460*2),Image.LANCZOS)
img.save('mark-vector.png')
bg=Image.new('RGBA',img.size,(20,20,24,255)); bg.alpha_composite(img); bg.convert('RGB').resize((480,460)).save('mark-dark.png')
