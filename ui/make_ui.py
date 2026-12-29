"""Build FocusAlert's native XDB widgets and original alpha masks."""
from math import hypot
from pathlib import Path
import struct
import zlib
from xml.etree import ElementTree as ET

root = Path(__file__).parent / "Ready" / "Widgets"
(root / "Art").mkdir(parents=True, exist_ok=True)
(root / "Text").mkdir(exist_ok=True)
(root.parent / "Scripts").mkdir(exist_ok=True)

def xdb(path, payload):
    p = root / (path + ".xdb")
    tree = ET.fromstring(payload)
    ET.indent(tree, space="  ")
    p.write_text('<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(tree,encoding="unicode")+'\n',encoding="utf-8")

def alpha5(image, side):
    # One mip, DXT5: interpolated alpha, constant white RGB, tinted by the UI.
    steps = [255, 0] + [round(255 * i / 7) for i in range(6,0,-1)]
    data = bytearray()
    for y in range(0,side,4):
        for x in range(0,side,4):
            bits = 0
            for j in range(16):
                pix = image[(y+j//4)*side+x+j%4]
                bits |= min(range(8), key=lambda k:abs(pix - steps[k])) << (3*j)
            data.extend(b'\xff\x00' + bits.to_bytes(6,'little') + struct.pack('<HHI',65535,0,0))
    return zlib.compress(struct.pack('<II',0,len(data)) + data, 9)

def texture(key, side, mask, symmetric=True,mirror_x=True):
    aa = 4
    flip=abs if symmetric else lambda x:x
    ax=abs if mirror_x else lambda x:x
    image = [round(255*sum(mask(ax(x+(i+.5)/aa-side/2),flip(y+(j+.5)/aa-side/2))
                    for i in range(aa) for j in range(aa)) / (aa*aa))
             for y in range(side) for x in range(side)]
    packed = alpha5(image,side)
    (root/'Art'/f'{key}.(UITexture).bin').write_bytes(packed)
    xdb('Art/'+key+'.(UITexture)',f"""
    <UITexture>
      <mipSW>-1</mipSW><mipsNumber>1</mipsNumber><generateMipChain>false</generateMipChain>
      <type>DXT5</type><width>{side}</width><height>{side}</height>
      <realWidth>{side}</realWidth><realHeight>{side}</realHeight>
      <disableLODControl>false</disableLODControl><alphaTex>true</alphaTex>
      <binaryFileSize>{len(packed)}</binaryFileSize><binaryFile href="{key}.(UITexture).bin"/>
      <binaryFileSize2>0</binaryFileSize2><binaryFile2 href=""/><wrap>false</wrap>
      <atlasPart>true</atlasPart><pool>UNDEFINED</pool>
    </UITexture>""")
    xdb('Art/'+key+'.(UISingleTexture)',f"""
        <UISingleTexture><singleTexture href="{key}.(UITexture).xdb#xpointer(/UITexture)"/>
        <permanentCache>0</permanentCache></UISingleTexture>""")

def layer(name, image, side, border=0, opacity=255):
    middle=side-2*border
    xdb(f'Art/{name}.(WidgetLayerTiledTexture)',f"""
    <WidgetLayerTiledTexture>
      <Color>0x{opacity:02x}ffffff</Color><Grayed>false</Grayed>
      <BlendEffect>BLEND_EFFECT_ALPHABLND</BlendEffect><flatPlacement>false</flatPlacement><lazyLoad>false</lazyLoad>
      <textureItem href="{image}.(UISingleTexture).xdb#xpointer(/UISingleTexture)"/>
      <Layout><LeftX>{border}</LeftX><MiddleX>{middle}</MiddleX><RightX>{border}</RightX>
      <TopY>{border}</TopY><MiddleY>{middle}</MiddleY><BottomY>{border}</BottomY></Layout>
      <layoutTypeX>WIDGET_LAYER_TILED_LAYOUT_TYPE_SCALED</layoutTypeX>
      <layoutTypeY>WIDGET_LAYER_TILED_LAYOUT_TYPE_SCALED</layoutTypeY>
    </WidgetLayerTiledTexture>""")

texture("Tile",8,lambda x,y:1)
layer('Flat','Tile',8)
texture("Cut",32,lambda x,y:x+y<25.5)
layer('Rim','Cut',32,8)
texture("Crosshair",32,lambda x,y: (9.5<=hypot(x,y)<=12.1 and min(x,y)>2.6) or
                                      (min(x,y)<1.25 and 7<=max(x,y)<=15.8) or x+y<4.2)
layer('Target','Crosshair',32)
texture("Dials",32,lambda x,y: ((abs(y-8.5)<1.3 and x<13) or (y<1.35 and x<13) or
                                  (hypot(x-6,y-8.5)<3.6) or hypot(x,y)<3.5))
layer('Dials','Dials',32)
def shield(x,y):
    def inside(x,y):
        return x<12.5 and y>=-14+.33*x and y<=14-.5*x-.052*x*x
    return (inside(x,y) and not inside(1.235*x,1.255*y)) or (max(x,abs(y+1.5))<5.7 and min(x,abs(y+1.5))<1.6)
texture("Shield",32,shield,False)
layer('Shield','Shield',32)
def stroke(x,y,x0,y0,x1,y1,r):
    a,b=x1-x0,y1-y0
    t=max(0,min(1,((x-x0)*a+(y-y0)*b)/(a*a+b*b)))
    return hypot(x-x0-t*a,y-y0-t*b)<=r
texture("Check",32,lambda x,y: stroke(x,y,-9,0,-3,6,2.1) or stroke(x,y,-3,6,10,-8,2.1),False,False)
layer("Check","Check",32)
texture("Listen",32,lambda x,y: (-13<=x<=-7 and y<=4.2) or (-7<=x<=-1 and y<=x+11)
    or (x>=2 and y<=5.4 and 6.5<=hypot(x+1.5,y)<=9.3)
    or (x>=6 and y<=9.5 and 12<=hypot(x+1.5,y)<=14.8),True,False)
layer("Listen","Listen",32)
for kind,alpha in [('Mark',85),('CursorLight',240),('CursorDim',20)]:
    xdb('Art/'+kind+'.(WidgetLayerSimpleTexture)', f'''
       <WidgetLayerSimpleTexture><Color>0x{alpha:02x}ffffff</Color>
       <BlendEffect>BLEND_EFFECT_ALPHABLND</BlendEffect></WidgetLayerSimpleTexture>''')
for name,alpha in [('Click',5),('Hover',34),('Push',60)]:
    layer(name,'Cut',32,7,alpha)

placement = ('<Placement><X><Align>WIDGET_ALIGN_LOW</Align><Pos>0</Pos><Size>120</Size></X>'
             '<Y><Align>WIDGET_ALIGN_LOW</Align><Pos>0</Pos><Size>24</Size></Y></Placement>')
names=[]
def widget(key,body,kind='WidgetPanel'):
    names.append((key,kind))
    xdb(key, f'<{kind}><Name>FA{key}</Name>{placement}{body}</{kind}>')
for kind in ['Root','Rim','Flat','Target','Dials','Shield','Handle','Check','Listen']:
    material = {'Root':'Rim','Handle':'Flat'}.get(kind,kind)
    role={'Root':'<PickChildrenOnly>true</PickChildrenOnly>',
          'Handle':'<TransparentInput>false</TransparentInput>'}.get(kind,'<TransparentInput>true</TransparentInput>')
    widget(kind, f'<BackLayer href="Art/{material}.(WidgetLayerTiledTexture).xdb"/>{role}')

(root/'Text'/'Label.txt').write_text('<html fontname="AllodsWest" fontsize="13" color="0xfff0f3f5" aligny="middle" alignx="left"><r name="value"/></html>',encoding='utf-16')
widget('Label','''<TransparentInput>true</TransparentInput>
  <FormatFileRef href="Text/Label.txt"/>
  <TextStyle><ellipsis>true</ellipsis><multiline>false</multiline><Align>ALIGNY_MIDDLE</Align></TextStyle>''','WidgetTextView')
widget('Query','''
    <TransparentInput>false</TransparentInput>
    <Cursor1Layer href="Art/CursorLight.(WidgetLayerSimpleTexture).xdb"/>
    <Cursor2Layer href="Art/CursorDim.(WidgetLayerSimpleTexture).xdb"/>
    <CursorWidth>1</CursorWidth><CursorChangeTimeMs>500</CursorChangeTimeMs>
    <ReactionChanged>FA_SearchChanged</ReactionChanged>
    <ReactionEnter>FA_SearchDone</ReactionEnter><ReactionEsc>FA_SearchDone</ReactionEsc>
    <maxSymbolsCount>32</maxSymbolsCount>
    <TextStyle><ellipsis>false</ellipsis><wrapText>false</wrapText>
      <multiline>false</multiline><Align>ALIGNY_MIDDLE</Align></TextStyle>
    <globalClassName>FAQueryText</globalClassName>
    <selectionClassName>FAQuerySelected</selectionClassName>
    <selectionLayer href="Art/Mark.(WidgetLayerSimpleTexture).xdb"/>''','WidgetEditLine')
# Text inputs are created from the add-on widget group. Their descriptor is
# independent of any initial children materialized by the main form.
names.remove(('Query','WidgetEditLine'))
xdb('VoiceWidgets','''<UIRelatedWidgets><items><Item><name>Search</name>
      <widget href="Query.xdb"/></Item></items></UIRelatedWidgets>''')
def style(name,ink):
    values={'fontname':'AllodsWest','fontsize':'13','alignx':'left','color':'0xff'+ink}
    pairs=''.join(f'<Item><Key>{k}</Key><Value>{v}</Value></Item>' for k,v in values.items())
    return f'<Item><Name>{name}</Name><Items>{pairs}</Items></Item>'
xdb('VoiceStyles','<WidgetCss><Id>FocusAlertVoiceStyles</Id><Selectors>'+
    style('FAQueryText','f1f4f7')+style('FAQuerySelected','ffffff')+'</Selectors></WidgetCss>')
widget('Button','''
    <IgnoreDblClick>true</IgnoreDblClick>
    <Variants><Item><PushedOffset x="0" y="0"/>
      <StateNormal><LayerMain href="Art/Click.(WidgetLayerTiledTexture).xdb"/></StateNormal>
      <StateHighlighted><LayerMain href="Art/Hover.(WidgetLayerTiledTexture).xdb"/></StateHighlighted>
      <StatePushed><LayerMain href="Art/Push.(WidgetLayerTiledTexture).xdb"/></StatePushed>
      <Reaction>FA_Button</Reaction><ReactionOnUp>true</ReactionOnUp>
    </Item></Variants>''','WidgetButton')
xdb('Templates','<WidgetPanel><Name>FATemplates</Name><Children>'+
    ''.join(f'<Item href="{name}.xdb#xpointer(/{kind})"/>' for name,kind in names)+
    '</Children>'+placement+'<Visible>false</Visible><TransparentInput>true</TransparentInput></WidgetPanel>')
xdb('Form','''<WidgetForm>
    <Name>FocusAlert</Name><Priority>5250</Priority>
    <Children><Item href="Templates.xdb#xpointer(/WidgetPanel)"/></Children>
    <Placement><QuantumScale>false</QuantumScale>
      <X><Align>WIDGET_ALIGN_BOTH</Align><Pos>0</Pos><HighPos>0</HighPos></X>
      <Y><Align>WIDGET_ALIGN_BOTH</Align><Pos>0</Pos><HighPos>0</HighPos></Y>
    </Placement><Visible>true</Visible><Enabled>true</Enabled>
    <TransparentInput>false</TransparentInput><PickChildrenOnly>true</PickChildrenOnly>
    </WidgetForm>''')
print(len(list(root.rglob('*.xdb'))),'resources')
