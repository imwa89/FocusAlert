"""High event-rate test on the packaged scripts. Synthetic input, no client access."""
from cover_check import FIXTURE
from names_check import FIXTURE as VOICE, ENEMY
from battle_check import load, Lua51, LuaRuntime, base
from emulate import svg
from pathlib import Path
import time,sys
loadtest="""
local rand=math.random
math.randomseed(2277)
for i=15,22 do
    units[i]={name='Противник'..i,hp=100,limit=1000,player=true,enemy=true}
    buffs[i]={}
end
party={{id=1,className='BARD'},{id=2,className='PRIEST'},{id=3,className='MAGE'},
    {id=4,className='WARRIOR'},{id=5,className='PALADIN'},{id=6,className='ENGINEER'}}
nearby={11,12,13,14,15,16,17,18,19,20,21,22}
emit('EVENT_GROUP_CHANGED')
emit('EVENT_AVATAR_TARGET_CHANGED')
advance(500)
local realGet=spellLib.GetDescription
spellLib.GetDescription=function(id)
    if id>=1000 then return {name=ws('Атака '..id)} end
    return realGet(id)
end
local realValues=spellLib.GetCurrentValues
spellLib.GetCurrentValues=function(id)
    if id>=1000 then return {predictedCooldown=10000+(id%10)*3000} end
    return realValues(id)
end
local checkSize=0
local nextTest=0
for cycle=1,frames do
    local primary=2+math.floor(cycle/24)%5
    local second=2+math.floor(cycle/13)%5
    if cycle%39==0 then
        local id=rand(11,22)
        buff(id,id*100,'Берсерк',true,3500)
    end
    if cycle%7==1 then
        for id=1,6 do
            units[id].hp=rand(14,99)
            units[id].absorb=rand(0,6)==0 and 15 or nil
            units[id].distance=rand(7,40)
            emit('EVENT_OBJECT_HEALTH_CHANGED',{id=id})
        end
        cooldowns[107]=rand(0,2)==0 and 2200 or 0
        cooldowns[102]=rand(0,2)==0 and 2000 or 0
        if cycle%2==0 then buff(primary,100+primary,'Щит крови',true,1100)
        else buff(primary,100+primary,nil) end
    end
    if cycle%65==0 then
        focusTarget=rand(11,22)
        emit('EVENT_AVATAR_TARGET_CHANGED')
        emit('EVENT_GROUP_CHANGED')
    end
    if cycle%500==0 then
        emit('EVENT_AVATAR_ZONE_CHANGED')
        emit('EVENT_SPELLBOOK_CHANGED')
    end
    for j=1,12 do
        local src=10+j
        local target=(j<=3 and primary or j<=5 and second or rand(1,6))
        local spell=1000+rand(1,50)
        hit(src,target,rand(14,110),{spellId=spell})
        hit(src,target,rand(4,20),{spellId=spell,damageSource=ENUM_DamageSource_DOT})
    end
    advance(100)
    if cycle==500 then checkSize=#scene end
    if cycle%100==0 then
        local w=widget('assistWho')
        if w and w.shown then assert(widget('assistEdge').shown) end
        if cycle>500 then assert(#scene<=checkSize+15,'unbounded HUD size') end
    end
end
local seen={}
for i,v in ipairs(scene) do
    assert(not seen[v.name],'duplicate widget '..v.name)
    seen[v.name]=true
end
assert(#scene<300)
local size=#scene
local n=#sounds
nearby={}
focusTarget=nil
emit('EVENT_AVATAR_ZONE_CHANGED')
advance(4000)
empty()
assert(label('burst1Who')=='' and label('cdLine1Spell')=='' and label('alert')=='')
for id=11,22 do
    assert(subs.EVENT_OBJECT_BUFF_ADDED[id]==nil and subs.EVENT_UNIT_HEAL_RECEIVED[id]==nil)
end
me=nil;emit('EVENT_AVATAR_CREATED');advance(100)
expectRoster()
clean()
return size,n
"""
def test(runtime, count):
    r=load(runtime,saved={'def1':'barrier','def2':'ward','cover':2})
    r.execute(FIXTURE)
    r.globals().frames=count
    start=time.perf_counter()
    stats=r.execute(loadtest)
    print(runtime.__module__, count, 'frames', count*24, 'events, widgets and tones',stats,'elapsed',round(time.perf_counter()-start,2),flush=True)

def voice_load(runtime,count):
    """Interleave real clip durations, enemy launches, blocked spells and allied noise."""
    r=load(runtime,saved={'cover':4,'noGeneral':True})
    r.execute(VOICE)
    r.globals().frames=count
    r.globals().total=len(ENEMY)
    r.globals().voiceKeys=r.table()
    for i,(key,name) in enumerate(ENEMY.items(),1001):
        r.globals().abilities[i]=name
        r.globals().voiceKeys[i]='foe_'+key
    lines,sequence=r.execute("""
        local used,playing,lastPlay,created={},0,-5000,{}
        local new=common.CreateSound
        common.CreateSound=function(key)
            assert(not created[key],'duplicate sound object: '..key)
            created[key]=true
            local clip=new(key)
            local play=clip.Play
            clip.Play=function(self)
                assert(used[key] and now-used[key]<=1980,'unexpected or late sound '..key)
                assert(now>=playing and now-lastPlay>=1100,'overlap '..key)
                playing,lastPlay=now+clipTimes[key],now
                play(self)
            end
            return clip
        end
        local keys=voiceKeys
        for frame=1,frames do
            local src=11+frame%3
            local id=1001+(frame*37)%total
            used[keys[id]]=now
            launch(src,id)
            launch(src,90)
            launch(1,1001+(frame*7+1)%total)
            launch(2,1001+(frame*11+7)%total)
            launch(20,1001+(frame*13+2)%total)
            launch(src,1001+(frame*29+19)%total,'ENUM_ACTION_RESULT_SPECIAL_STARTED')
            advance(100)
        end
        advance(4000)
        clean()
        assert(#sounds>frames/30 and #sounds<frames/9+2,'speech rate')
        return #sounds,table.concat(sounds,',')
    """)
    print(runtime.__module__,count*6,'mixed casts, valid lines',lines,flush=True)
    return sequence
if __name__=='__main__':
    count=int(sys.argv[1]) if len(sys.argv)>1 else 1200
    seq=[]
    for runtime in [LuaRuntime,Lua51]:
        test(runtime,count)
        seq.append(voice_load(runtime,count))
    assert seq[0]==seq[1],'divergent spoken names'
