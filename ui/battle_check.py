"""Black-box integration with a deterministic 18.0 API double. Only runs the packed Lua chunk."""
from emulate import base, MOCK, resources
from lupa.luajit21 import LuaRuntime
from lupa.lua51 import LuaRuntime as Lua51
from xml.etree import ElementTree as ET
import zipfile

CLIENT = """
now,me=1000,1
units,targets,nearby,buffs,buffProducer={},{},{},{},{}
local names={[1]='Проверка',[2]='Воин',[3]='Жрец',[4]='Друид',[5]='Лучник',[6]='Приятель',
             [11]='Чёрный кот',[12]='Лёд',[13]='Астрал',[14]='Маг',[20]='Питомец'}
for id,name in pairs(names) do
    units[id]={name=name,hp=100,limit=1000,player=id~=20,enemy=id>10}
    buffs[id]={}
end
party={{id=1},{id=2},{id=3}}
function ws(s) return {text=s} end
userMods.FromWString=function(s) return assert(s.text) end
userMods.SetGlobalConfigSection=function(k,v) assert(type(k)=='string');persisted=v end
userMods.GetGlobalConfigSection=function(k) assert(type(k)=='string');return initial end
errors,sounds,subs,muted,stops={},{},{},false,{}
common.LogInfo=function(tag,msg) if not msg:find("API") then errors[#errors+1]=msg end end
function clean() assert(#errors==0,table.concat(errors,' / ')) end
common.GetAbsTimeMs=function() return now end
common.GetApiVersion=function() return 18000000 end
common.IsSoundEnabled=function() return not muted end
common.GetAddonRelatedSoundGroup=function(name)
    assert(name=='FocusAlert')
    return { HasSound=function(self,id) return soundNames[id]==true end,
             GetSound=function(self,id) assert(soundNames[id]);return id end }
end
common.CreateSound=function(id)
    assert(soundNames[id])
    return {Play=function(self) sounds[#sounds+1]=id;self.untilMs=now+(clipTimes and clipTimes[id] or 800) end,
            IsPlaying=function(self) return now<(self.untilMs or 0) end,
            Stop=function(self,immediate) assert(immediate==true);stops[#stops+1]=id;self.untilMs=0 end,
            SetVolume=function(self,v) assert(v>=0 and v<=1) end}
end
common.DelayedCall=function(delay,cb)
    assert(delay>0 and type(cb)=='function' and not tick,'duplicate or invalid timer')
    due,tick=now+delay,cb
    return 1
end
function advance(ms)
    local finish=now+ms
    assert(tick,'no timer')
    while due<=finish do
        now=due
        local fn=tick
        tick=nil
        fn()
        clean()
        assert(tick and due>now,'timer did not re-arm')
    end
    now=finish
end
local keys={EVENT_UNIT_DAMAGE_RECEIVED='targetId',EVENT_UNIT_DAMAGE_RECEIVED_UPDATE='targetId',EVENT_UNIT_HEAL_RECEIVED='sourceId',
            EVENT_OBJECT_HEALTH_CHANGED='id',EVENT_OBJECT_BUFF_ADDED='objectId',
            EVENT_OBJECT_BUFF_CHANGED='objectId',EVENT_OBJECT_BUFF_REMOVED='objectId'}
common.RegisterEventHandler=function(cb,name,filter)
    assert(type(cb)=='function' and type(name)=='string')
    if keys[name] then
        local id=assert(filter and filter[keys[name]],'missing filter '..name)
        subs[name]=subs[name] or {}
        assert(not subs[name][id],'duplicate '..name)
        subs[name][id]=cb
    else
        assert(not events[name],'duplicate '..name)
        events[name]=cb
    end
end
common.UnRegisterEventHandler=function(cb,name,filter)
    local id=assert(filter[keys[name]])
    assert(subs[name][id]==cb,'unmatched unsubscribe '..name)
    subs[name][id]=nil
end
function expectRoster(...)
    local expected={}
    for _,id in ipairs({...}) do expected[id]=true end
    for name in pairs(keys) do
        if name~='EVENT_UNIT_HEAL_RECEIVED' then
            for id in pairs(expected) do assert(subs[name] and subs[name][id],'missing '..name..' '..id) end
        end
        for id in pairs(subs[name] or {}) do assert(expected[id],'stale '..name..' '..id) end
    end
end
function emit(name,p)
    local cb=events[name]
    if keys[name] then cb=(subs[name] or {})[p[keys[name]]] end
    if cb then cb(p or {}) end
    clean()
end
ENUM_DamageSource_DOT=2
ENUM_DamageSource_BARRIER=3
ENUM_DamageSource_DAMAGEPOOL=4
function hit(src,dst,amount,extra)
    local p={sourceId=src,targetId=dst,amount=amount,damageSource=1,spellId=931,ability=ws('Выстрел')}
    for k,v in pairs(extra or {}) do p[k]=v end
    emit('EVENT_UNIT_DAMAGE_RECEIVED',p)
end
function widget(id)
    for _,w in ipairs(scene) do if w.name=='FA_'..id then return w end end
end
function label(id)
    local w=widget(id)
    return w and w.shown and w.text or ''
end
function check(id,expected)
    assert(label(id):find(expected,1,true),id..': expected '..expected..', got '..label(id))
end
function click(id)
    local b=widget(id)
    assert(b and b.shown,'inaccessible '..id)
    events.FA_Button({widget=b,sender=b.name})
    advance(100)
end
avatar={IsExist=function() return me~=nil end, GetId=function() return assert(me) end,GetTarget=function() return focusTarget end,
        GetUnitList=function() return nearby end,GetSpellBook=function() return {} end}
group={GetMembers=function() return party end}
raid={IsExist=function() return roster~=nil end,GetMembers=function() return assert(roster) end}
unit={GetPrimaryTarget=function(id) return targets[id] end}
spellLib={GetDescription=function() return nil end,GetCurrentValues=function() return nil end}
local function lookup(id)
    for _,bag in pairs(buffs) do if bag[id] then return bag[id] end end
end
object={
    IsExist=function(id) return units[id]~=nil end,
    IsPlayer=function(id) return units[id].player end,
    IsEnemy=function(id) return units[id].enemy end,
    IsDead=function(id) return units[id].hp<=0 end,
    GetDistance=function(id) return units[id].distance end,
    GetName=function(id) return ws(units[id].name) end,
    GetHealthInfo=function(id)
        local u=assert(units[id])
        if u.offline then return nil end
        return {value=u.hp*u.limit/100,limit=u.limit,valuePercents=u.hp,isInvulnerable=u.immune or false,
            additionalValue=u.shield,additionalPercents=u.absorb}
    end,
    IsInCombat=function(id) return assert(units[id]).combat or false end,
    HasBuffManager=function(id) return buffs[id]~=nil end,
    GetBuffsInfo=function(id) return assert(buffs[id]) end,
    IsValidBuff=function(id) return lookup(id)~=nil end,
    GetBuffInfo=function(id) return assert(lookup(id)) end,
    GetBuffProducer=function(id) return buffProducer[id] end
}
function buff(dst,id,name,positive,ms)
    local old=buffs[dst][id]
    buffs[dst][id]=name and {id=id,ownerId=dst,name=ws(name),isPositive=positive,durationMs=ms,remainingMs=ms,groups={}} or nil
    local op=not name and 'REMOVED' or old and 'CHANGED' or 'ADDED'
    emit('EVENT_OBJECT_BUFF_'..op,{objectId=dst,buffId=id})
end
"""

def load(runtime=LuaRuntime,path=base.parent/'FocusAlert.pak',saved=None,muted=False):
    r=runtime(encoding='cp1251')
    g=r.globals()
    g._known=r.table_from({t:True for t in resources()})
    g.initial=r.table_from(saved or {})
    r.execute(MOCK)
    r.execute(CLIENT)
    g.muted=muted
    prefix='Mods/Addons/FocusAlert/'
    with zipfile.ZipFile(path) as z:
        bank=ET.fromstring(z.read(prefix+'Sounds/Sounds.xdb'))
        g.soundNames=r.table_from({e.findtext('name'):True for e in bank.findall('Items/Item')})
        r.execute(z.read(prefix+'Scripts/FocusAlert.lua'))
    g.clean()
    return r

CASES={
'splash, periodic and anti-spam':"""
for _,dst in ipairs({1,2,3}) do
    hit(11,dst,110);hit(12,dst,100)
end
advance(500)
assert(label('alert')=='' and #sounds==0)
advance(2000)
hit(11,1,80,{damageSource=ENUM_DamageSource_DOT})
hit(12,1,90,{damageSource=ENUM_DamageSource_DOT})
advance(500);assert(#sounds==0)
advance(2000)
for i=1,7 do
    hit(11,1,20);hit(12,1,20)
    advance(100)
end
assert(sounds[1]=='focus' and #sounds==1)
advance(2000);assert(label('alert')=='')
""",
'expiry, drag and reset':"""
buff(1,72,'Черепаха',true,700)
hit(11,1,200);hit(12,1,170);advance(300)
check('note','Защита');check('alert','Фокус')
advance(600);check('alert','Критический')
emit('EVENT_DND_PICK_ATTEMPT',{srcId=138,posX=600,posY=300})
emit('EVENT_DND_DRAG_TO',{srcId=138,posX=550,posY=250})
emit('EVENT_DND_DROP_ATTEMPT',{srcId=138})
assert(persisted.x==scene[1].place.posX and persisted.y==scene[1].place.posY)
click('settings');click('reset');assert(persisted.x==nil and persisted.y==nil)
""",
'roster':"""
expectRoster(1,2,3)
party={{id=1},{id=2},{id=4},{id=20},{id=nil},{id=2}}
emit('EVENT_GROUP_CHANGED');advance(100);expectRoster(1,2,4)
roster={{{id=2},{id=4}},{{id=3},{id=1},{id=5}}}
emit('EVENT_RAID_CHANGED');advance(100);expectRoster(1,3,5)
party,roster=nil,nil
emit('EVENT_RAID_CHANGED');advance(100);expectRoster(1)
me=nil
advance(2000);expectRoster()
me=1
emit('EVENT_AVATAR_CREATED');advance(100);expectRoster(1)
hit(11,1,100);hit(12,1,70);advance(400)
check('alert','Фокус на тебе')
""",
'source resolution':"""
hit(2,1,500);hit(6,1,900);hit(20,1,800);hit(nil,1,300)
hit(20,1,200,{sourceHasMaster=true})
hit(11,1,500,{isDodge=true});hit(11,1,800,{damageSource=ENUM_DamageSource_BARRIER})
hit(nil,1,200,{sequenceId=5})
advance(700)
local update='EVENT_UNIT_DAMAGE_RECEIVED_UPDATE'
emit(update,{sequenceId=5,sourceId=11,targetId=1})
advance(300);assert(label('alert')=='' and #sounds==0)
hit(nil,1,80,{sequenceId=7})
advance(100)
emit(update,{sequenceId=7,targetId=2,sourceId=13})
emit(update,{sequenceId=7,targetId=1,sourceId=11})
emit(update,{sequenceId=7,targetId=1,sourceId=11,isFinalEvent=true})
hit(20,1,30,{sourceHasMaster=true,sourceMasterId=11})
advance(300)
check('sub','11%');check('sub','Атакуют: 1')
check('foe1Who','Чёрный кот');check('foe1Value','100%')
hit(12,1,90,{sequenceId=99})
emit(update,{sequenceId=99,targetId=1,sourceId=12,isFinalEvent=true})
advance(300)
check('sub','20%');check('sub','Атакуют: 2');check('foe2Who','Лёд')
check('alert','Фокус на тебе');assert(sounds[1]=='focus' and #sounds==1)
click('stats');check('sub','ударов: 3')
""",
'switch':"""
hit(11,2,90);hit(12,2,80);advance(300)
check('alert','Воин');check('row2Hits','2');assert(sounds[1]=='focus')
advance(800)
hit(11,1,120);hit(12,1,80);advance(300)
check('alert','Воин');check('alert','Ты');check('row1Hits','2')
assert(sounds[2]=='switch' and #sounds==2)
advance(300);assert(#sounds==2)
click('stats');check('stat6Value','1')
""",
'defense':"""
buff(1,51,'Черепаха',true,3000)
buff(1,52,'Оглушение',false,1200)
hit(11,1,200);hit(12,1,180)
advance(300)
check('alert','Фокус');check('note','Защита');check('note','Контроль')
buff(1,51,'Черепаха',true,900);advance(100);check('note','спадает')
buff(1,52,nil);advance(100);assert(not label('note'):find('Контроль'))
buff(1,51,nil);advance(100);check('alert','Критический')
assert(label('note'):find('Защита')==nil)
""",
'health and sound':"""
click('settings');click('voice');assert(persisted.voice and sounds[1]=='voice_focus')
click('close')
advance(2500)
units[1].hp=24
emit('EVENT_OBJECT_HEALTH_CHANGED',{id=1})
hit(11,1,80);hit(12,1,90);advance(400)
check('alert','Критический');check('row1Value','24%')
assert(sounds[2]=='voice_critical')
advance(2000);click('settings');click('sound');assert(not persisted.sound)
click('close');hit(11,1,100);hit(12,1,100);advance(500)
assert(#sounds==2)
""",
'saved config':"""
click('settings')
check('voiceLabel','Голос');check('soundLabel','Выкл')
check('profileLabel','Арена 6х6')
click('reset');assert(persisted.profile==1 and persisted.sound and not persisted.voice)
""",
}

if __name__=='__main__':
    for runtime in [Lua51,LuaRuntime]:
        for name,case in CASES.items():
            saved={'voice':True,'sound':False,'profile':2} if name=='saved config' else None
            r=load(runtime,saved=saved)
            r.execute(case)
            r.globals().clean()
            print('PASS',runtime.__module__,name)
