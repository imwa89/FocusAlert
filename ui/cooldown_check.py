"""Exercise the RU package against deterministic spell events, without online play."""
from battle_check import load,Lua51,LuaRuntime,base
from emulate import svg
setup="""
nearby={11,12,13,20}
focusTarget=11
spellLib.GetDescription=function(id)
    local names={[1]="Штормовая стрела",[2]="Берсерк",[3]="Психоз",[4]="Защита",[5]="Рывок",[6]="Телепорт"}
    if names[id] then return {name=ws(names[id])} end
end
spellLib.GetCurrentValues=function(id)
    local t={[1]=18000,[2]=16000,[3]=nil,[4]=10000,[5]=1250,[6]=13000}
    if t[id] then return {predictedCooldown=t[id]} end
end
function launch(id,spell)
    emit('EVENT_ACTION_RESULT_SPECIAL_SPELL',{unitId=id,spellId=spell,sysId='ENUM_ACTION_RESULT_SPECIAL_LAUNCHED'})
end
emit("EVENT_AVATAR_TARGET_CHANGED")
advance(150)
"""
cases={
"heal, leech and real debuff producer":"""
emit('EVENT_UNIT_HEAL_RECEIVED',{sourceId=11,spellId=6,isLifeSteal=true})
advance(200);assert(label('cdLine1Spell')=='')
emit('EVENT_UNIT_HEAL_RECEIVED',{sourceId=11,spellId=6})
advance(300);check('cdLine1Spell','Телепорт')
buffProducer[302]={casterId=11,spellId=1}
buffs[1][302]={id=302,name=ws('Раны'),isPositive=false}
emit('EVENT_OBJECT_BUFF_ADDED',{casterId=11,objectId=1,buffId=302})
advance(300);check('cdLine1Spell','Штормовая стрела')
""",
"cooldown pane and empty state":"""
click('settings'); click('cd');check('alert','КД противников');check('sub','пока не видно')
launch(11,1);advance(200)
check('cdLine1Player','Чёрный кот'); check('cdLine1Spell','Штормовая стрела'); check('cdLine1Time','18 с')
advance(3500);check('cdLine1Time','15 с')
click('cd'); click('settings');click('predict');click('close')
advance(200);assert(label('cdLine1Spell')=='')
""",
"ignore missed casts and unknown":"""
emit('EVENT_ACTION_RESULT_SPECIAL_SPELL',{unitId=11,spellId=1,sysId='ENUM_ACTION_RESULT_SPECIAL_STARTED'})
launch(2,1);launch(20,1);advance(200)
assert(label('cdLine1Time')=='' and #sounds==0)
launch(11,5);advance(400)
assert(label('cdLine1Time')=='' and #sounds==1 and sounds[1]=='foe_x_rush')
launch(11,3);advance(300);check('cdLine1Time','КД ?');advance(10000);assert(label('cdLine1Time')=='')
""",
"same enemy cooldown collision":"""
launch(11,1);launch(11,2);advance(12000)
assert(#sounds==1 and sounds[1]=='foe_berserk')
advance(1600);check('riskText','Скоро бурст');check('riskOwner','Чёрный кот');assert(#sounds==2 and sounds[2]=='forecast')
advance(3000);assert(#sounds==2)
advance(2000);check('cdLine1Time','Готов?');check('riskText','Возможен бурст');assert(#sounds==2)
advance(10500);assert(label('cdLine1Time')=='')
""",
"cross-enemy cooldowns stay visible but never forecast":"""
launch(11,1);launch(12,2);advance(13600)
check('cdLine1Spell','Штормовая стрела');check('cdLine2Spell','Берсерк')
assert(label('riskText')=='');advance(5000);assert(label('riskText')=='')
assert(#sounds==1 and sounds[1]=='foe_berserk')
""",
"buff producer and no duplicate tone":"""
buffProducer[55]={casterId=11,spellId=2}
buff(11,55,'Берсерк',true,7000)
advance(400);check('riskText','Усиление');check('cdLine1Time','16 с');assert(sounds[1]=='foe_berserk')
advance(3800);buff(11,55,'Берсерк',true,4000);advance(500)
assert(#sounds==1);check('cdLine1Time','12 с')
buff(11,55,nil);advance(300);assert(label('riskText')=='')
buff(11,66,'Петля времени',true,1800);advance(500)
assert(label('cdLine1Spell')=='')
""",
"skill data and repeated hits":"""
hit(11,1,100,{spellId=1});advance(2000)
hit(11,1,90,{spellId=1}); advance(400)
check('cdLine1Time','16 с');assert(label('cdLine2Spell')=='')
launch(11,1);advance(300);check('cdLine1Time','18 с')
launch(12,6);advance(500);check('cdLine2Spell','Телепорт')
emit('EVENT_AVATAR_ZONE_CHANGED');advance(1600);assert(label('cdLine1Time')=='')
""",
"silent mode":"""
click('settings');click('sound');click('close')
launch(11,1);launch(11,2);advance(13400)
check('riskText','бурст');assert(#sounds==0)
""",
"no synthesis when effect already present":"""
buff(12,34,'Берсерк',true,6000);advance(300);assert(label('cdLine1Spell')=='')
units[11].hp=0;launch(11,1);advance(2000);assert(label('cdLine1Spell')=='')
""",
"seven visible rows":"""
launch(11,1);launch(11,2);launch(11,3);launch(11,4);launch(11,6)
launch(12,1);launch(13,1);launch(14,1);advance(500)
click('cd');advance(300);assert(label('cdLine7Spell')~='')
"""
}
for runtime in [Lua51,LuaRuntime]:
    for k,case in cases.items():
        r=load(runtime)
        r.execute(setup)
        r.execute(case)
        r.globals().clean()
        svg(r.globals().scene)
        print("PASS",runtime.__module__,k)
    r=load(runtime,muted=True)
    r.execute("muted=false; hit(11,1,100); hit(12,1,70); advance(400); assert(#sounds==1)")
    print("PASS",runtime.__module__,"start muted")
