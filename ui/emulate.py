"""Verify XDB references + DXT and exercise the real Lua UI against a small WidgetSafe double."""
from pathlib import Path
from xml.etree import ElementTree as ET
import re,sys,zlib,struct,html,uuid
base=Path(__file__).parent.resolve()
sys.path.insert(0,str(base.parent/'combat/lib'))
from lupa.lua51 import LuaRuntime

def resources():
    root=base/'Ready'/'Widgets'
    names=set()
    files=list(root.rglob('*.xdb'))
    for path in files:
        tree=ET.parse(path)
        name=tree.findtext('Name')
        if name: names.add(name)
        for item in tree.iter():
            ref=item.get('href','')
            if not ref:continue
            ref,_,pointer=ref.partition('#')
            target=path.parent/ref
            assert target.is_file(),target
            if pointer:
                assert pointer=='xpointer(/'+ET.parse(target).getroot().tag+')',target
        if tree.getroot().tag=='UITexture':
            data=(path.parent/tree.find('binaryFile').attrib['href']).read_bytes()
            raw=zlib.decompress(data)
            assert len(data)==int(tree.findtext('binaryFileSize'))
            expected=int(tree.findtext('width'))*int(tree.findtext('height'))
            assert tree.findtext('type')=='DXT5' and len(raw)==8+expected
            assert struct.unpack_from('<II',raw)==(0,expected)
    assert ET.fromstring((root/'Text'/'Label.txt').read_text(encoding="utf-16")).find('r').attrib['name']=='value'
    return names

MOCK='''
WIDGET_ALIGN_LOW=1
local widgets={}
local function make(name,parent)
    local v={kind=name,name=name,shown=true,parent=parent}
    function v:GetName() return self.name end
    function v:GetWidgetDesc() return self.kind end
    function v:SetName(n) self.name=n end
    function v:SetPlacementPlain(p) self.place=p end
    function v:SetVal(key,value) assert(key=="value");self.text=value end
    function v:SetFormat(fmt) self.fmt=fmt end
    function v:SetFocus(active) self.focused=active end
    function v:SetText(value)
        assert(self.kind=='FAQuery')
        self.raw=type(value)=='table' and value.text or value
        if events.FA_SearchChanged then events.FA_SearchChanged({widget=self,sender=self.name}) end
    end
    function v:GetString() return self.raw or '' end
    function v:Show(state) self.shown=state end
    function v:SetBackgroundColor(c) self.c=c end
    function v:DNDRegisterGeneric() return 138 end
    function v:DNDConfirmPickAttempt() self.picked=true end
    function v:DNDConfirmDropAttempt() self.dropped=true end
    function v:CreateChildByDesc(kind)
        if kind=="FAQuery" and failEditorCreate then return nil end
        local child=make(kind,self)
        widgets[#widgets+1]=child
        return child
    end
    return v
end
mainForm=make("main")
function mainForm:GetChildChecked(name,rec)
    assert(name~='FAQuery','an input is never a mandatory form child')
    assert(_known[name],name)
    return make(name)
end
function mainForm:GetChildUnchecked(name,rec)
    if hideIcons and (name=='FACheck' or name=='FAListen') then return nil end
    if name~='FAQuery' and _known[name] then return make(name) end
end
events={}
common={
    GetAddonRelatedWidgetGroup=function(group,optional)
        assert(group=='FocusAlertEditor' and optional)
        if noEditor then return nil end
        return {HasWidget=function(self,key) return key=='Search' and not missingEditor end,
            GetWidget=function(self,key) assert(key=='Search' and _known.FAQuery);return 'FAQuery' end}
    end,
    GetPosConverterParams=function() return {fullVirtualSizeX=1920,fullVirtualSizeY=1080,realSizeX=960,realSizeY=540} end,
    RegisterReactionHandler=function(fn,name) events[name]=fn end,
    RegisterEventHandler=function(fn,name) events[name]=fn end
}
userMods={ToWString=function(s) return s end}
scene=widgets
'''
sample = {
    'demo':True,'visible':True,'title':'С воина на тебя','level':3,
    'subtitle':'3 противника • 28% урона за 1,4 с',
    'note':'Защита закончится через 0,8 с',
    'rows':[
        {'name':'Страж','hp':54,'level':1,'count':1,'tag':'Защита'},
        {'name':'Ты','hp':37,'level':3,'count':3},
        {'name':'Эллира','hp':97,'level':0,'count':0,'tag':'Контроль'}
    ],
    'attackers':[{'name':'Орион','pct':48},{'name':'Рэйна','pct':34},{'name':'Ночной','pct':18}]
}
stats={
    'stats':True,'visible':True,'title':'Итоги боя','subtitle':'Бой длился 4 мин 32 с','note':'Арена 3х3',
    'metrics':[{'name':k,'value':v} for k,v in [
        ('Пиковый урон','38% HP'),('Атакующих','3'),('Смен фокуса','14'),
        ('Под фокусом','47 с'),('Без защиты','12 с'),('Сигналов','8')]]
}
default={'profile':1,'team':True,'detail':True,'autoHide':True,'scale':2,'sensitivity':2,'sound':True,'voice':False,'compact':False,'predict':True,'badge':True,'cover':1,'foeVoice':1}

def start():
    runtime=LuaRuntime(encoding='cp1251')
    G=runtime.globals()
    G._known=runtime.table_from({t:True for t in resources()})
    runtime.execute(MOCK)
    runtime.execute((base/'Ready'/'Scripts'/'UI.lua').read_text(encoding='utf-8'))
    G.cfg=runtime.table_from(default)
    G.defaults=runtime.table_from(default)
    G.demo=runtime.table_from(sample,recursive=True)
    G.stats=runtime.table_from(stats,recursive=True)
    runtime.execute('''
    function dispatch(key,value)
        lastKey=key
        if key=="position" then cfg.x,cfg.y=value.x,value.y
        elseif key=="demo" then FAUI.render(demo)
        elseif key=="stats" then FAUI.render(stats)
        elseif key=="reset" then
            cfg.x,cfg.y=nil,nil
            for k,v in pairs(defaults) do cfg[k]=v end
        else cfg[key]=value end
    end
    function click(key)
        events.FA_Button({sender="FA_"..key})
    end
    FAUI.init(cfg, dispatch)
    ''')
    return runtime

def colorof(item):
    return '#'+''.join(f'{round(item.c[k]*255):02x}' for k in 'rgb')

def svg(scene,prefix=None,badges=False):
    prefix=prefix or 'fa'+uuid.uuid4().hex[:12]
    root=scene[1]
    width,height=root.place.sizeX,root.place.sizeY
    outside=('FA_burst','FA_assist') if badges==True or not badges else ('FA_'+badges,)
    outdoor=[scene[i].place for i in range(1,len(scene)+1) if scene[i].shown and scene[i].name.startswith(outside)]
    if outdoor:
        x0=min(p.posX for p in outdoor)
        y0=min(p.posY for p in outdoor)
        x1=max(p.posX+p.sizeX for p in outdoor)
        y1=max(p.posY+p.sizeY for p in outdoor)
        assert 0<=x0<x1<=1920 and 0<=y0<y1<=1080
    if badges:
        if not outdoor:return ''
        width,height=x1-x0,y1-y0
    out=[f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">']
    for i in range(1,len(scene)+1):
        item=scene[i]
        if not item.shown: continue
        if badges and not item.name.startswith(outside):continue
        if not badges and item.name.startswith(outside):continue
        kind=item.kind
        p=item.place
        w,h=p.sizeX,p.sizeY
        x,y=(0,0) if i==1 else (p.posX,p.posY)
        if badges:
            assert item.parent.name=='main'
            x-=x0;y-=y0
        assert 0<=x and 0<=y and x+w<=width and y+h<=height,(item.name,x,y,w,h,width,height)
        if kind=='FALabel':
            fmt=ET.fromstring(item.fmt).attrib
            align=fmt['alignx']
            anchor=dict(right="end",center="middle",left="start")[align]
            sx=x+dict(right=w,center=w/2,left=0)[align]
            fs=int(fmt['fontsize'])
            wt=600 if fs>=16 or item.name in ('FA_brand','FA_mode') else 400
            out.append(f'<clipPath id="{prefix}tx{i}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>')
            out.append(f'<text x="{sx}" y="{y+h/2+fs*.35:.2f}" text-anchor="{anchor}" font-family="Segoe UI, sans-serif" font-weight="{wt}" font-size="{fs}" fill="#{fmt["color"][-6:]}" clip-path="url(#{prefix}tx{i})">{html.escape(item.text)}</text>')
        elif kind in ('FARoot','FARim'):
            r=6
            out.append(f'<path fill="{colorof(item)}" d="M{x+r},{y}H{x+w-r}L{x+w},{y+r}V{y+h-r}L{x+w-r},{y+h}H{x+r}L{x},{y+h-r}V{y+r}Z"/>')
        elif kind in ('FAFlat','FAHandle'):
            out.append(f'<rect fill="{colorof(item)}" x="{x}" y="{y}" width="{w}" height="{h}"/>')
        elif kind=='FAQuery':
            txt=html.escape(item.raw or '')
            out.append(f'<clipPath id="{prefix}q{i}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>')
            out.append(f'<text x="{x+1}" y="{y+h/2+4}" font-size="13" fill="#F1F4F7" font-family="Segoe UI" clip-path="url(#{prefix}q{i})">{txt}</text>')
        elif kind in ('FACheck','FAListen'):
            out.append(f'<g transform="translate({x} {y}) scale({w/32} {h/32})" stroke="{colorof(item)}" stroke-linecap="round" fill="none">')
            if kind=='FACheck':
                out.append('<path d="M7 16L13 22L26 8" stroke-width="4.2"/>')
            else:
                out.append(f'<path d="M3 12H9L15 6V26L9 20H3Z" fill="{colorof(item)}" stroke="none"/>')
                out.append('<path d="M20 11 Q25 16 20 21 M25 7 Q33 16 25 25" stroke-width="2.8"/>')
            out.append('</g>')
        elif kind=='FAShield':
            out.append(f'<g transform="translate({x} {y}) scale({w/32} {h/32})" stroke="{colorof(item)}" stroke-width="2.7" fill="none"><path d="M16 3L27.4 7V16Q27.4 23 16 28.7Q4.6 23 4.6 16V7Z"/><path stroke-width="3.3" d="M16 9V20M10.5 14.5h11"/></g>')
        elif kind in ('FATarget','FADials'):
            out.append(f'<g transform="translate({x} {y}) scale({w/32} {h/32})" stroke="{colorof(item)}" stroke-width="2.55" fill="none">')
            if kind=='FATarget':
                out.append(f'<circle cx="16" cy="16" r="10.8"/><path d="M16 0v9m0 14v9M0 16h9m14 0h9"/><path fill="{colorof(item)}" stroke="none" d="M16 12l4 4-4 4-4-4Z"/>')
            else:
                out.append('<path d="M3 7.5h26M3 16h26M3 24.5h26"/>')
                for xx,yy in ((10,7.5),(22,7.5),(16,16),(10,24.5),(22,24.5)):
                    out.append(f'<circle cx="{xx}" cy="{yy}" r="3.1" fill="{colorof(item)}" stroke="none"/>')
            out.append('</g>')
    return ''.join(out)+'</svg>'

def export(scene,name):
    (base/(name+'.svg')).write_text(svg(scene,name),encoding='utf-8')

if __name__=='__main__':
    r=start()
    g=r.globals()
    def show(name):
        export(g.scene,name)
        print(name,g.scene[1].place.sizeX,g.scene[1].place.sizeY)
    show('idle')
    g.click('demo')
    show('focus')
    g.click('stats')
    show('report')
    g.click('settings')
    show('settings')
    for n in ('voice','autoHide','sound','detail','team','compact','predict'):
        startval=g.cfg[n]
        g.click(n)
        assert g.cfg[n]!=startval
        g.click(n)
        assert g.cfg[n]==startval
    for kind,n in [('sensitivity',3),('scale',3),('profile',5),('cover',5),('foeVoice',3)]:
        for _ in range(n):
            g.click(kind)
            svg(g.scene)
        assert g.cfg[kind]==default[kind]
    g.click('close')
    g.click('demo')
    g.click('compact')
    show('compact')
    g.click('reset')
    g.demo.rows[4]=g.demo.rows[1]
    g.demo.rows[5]=g.demo.rows[2]
    g.demo.rows[6]=g.demo.rows[3]
    for i in [3,1,2]:
        g.cfg.scale=i
        g.FAUI.render(g.demo)
        svg(g.scene)
    show('six')
    count=len(g.scene)
    for i in range(1000):
        g.demo.level=i%4
        g.FAUI.render(g.demo)
    assert count==len(g.scene)
    g.click('reset')
    r.execute('''
    local beforeX,beforeY=scene[1].place.posX,scene[1].place.posY
    events.EVENT_DND_PICK_ATTEMPT({srcId=138,posX=600,posY=300})
    events.EVENT_DND_DRAG_TO({srcId=138,posX=575,posY=200})
    assert(scene[1].place.posX==beforeX-50 and scene[1].place.posY==math.max(0,beforeY-200))
    events.EVENT_DND_DRAG_CANCELLED({})
    assert(scene[1].place.posX==beforeX and scene[1].place.posY==beforeY)
    events.EVENT_DND_PICK_ATTEMPT({srcId=138,posX=600,posY=300})
    events.EVENT_DND_DRAG_TO({srcId=138,posX=575,posY=200})
    events.EVENT_DND_DROP_ATTEMPT({srcId=138})
    assert(cfg.x==beforeX-50 and cfg.y==math.max(0,beforeY-200))
    events.EVENT_POS_CONVERTER_CHANGED({})
    events.EVENT_DND_DRAG_TO({srcId=138,posX=-50,posY=-40})
    assert(scene[1].place.posX==cfg.x and scene[1].place.posY==cfg.y)
    ''')
    print('PASS UI: XDB, compression, click, DND cancellation/drop/late packets, resolution, settings, scale, 1000 updates with bounded widget count',count)
