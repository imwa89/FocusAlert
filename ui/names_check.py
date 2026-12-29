"""Enemy-only skill names, evidence, filtering, replay and audio arbitration."""
from battle_check import load,Lua51,LuaRuntime,base
import sys, wave, math
sys.path.insert(0,str(base.parent))
from audio.skill_names import ENEMY
lengths={}
for key in ENEMY:
    event='foe_'+key
    with wave.open(str(base.parent/'audio'/(event+'.wav')),'rb') as f:
        lengths[event]=math.ceil(1000*f.getnframes()/f.getframerate())
FIXTURE="""
nearby={11,12,13,20}
focusTarget=11
abilities={[90]='Кровопускание',[91]='Берсерк',[92]='Штормовая стрела',[93]='Тёмная мощь',
       [94]='Мания',[95]='Щит теней',[96]='Моя неизвестная способность',[97]='Петля времени',
       [98]='Темная мощь',[99]='КРОВОПУСКАНИЕ (ранг 3)',[100]='кровопускание',[101]='Оберег'}
spellLib.GetDescription=function(id)
    if abilities[id] then return {name=ws(abilities[id]),sysName='action_'..id} end
end
spellLib.GetCurrentValues=function(id)
    if not noDuration and abilities[id] then return {predictedCooldown=17000,range=32} end
end
function launch(id,spell,action)
    emit('EVENT_ACTION_RESULT_SPECIAL_SPELL',{unitId=id,spellId=spell,sysId=action or 'ENUM_ACTION_RESULT_SPECIAL_LAUNCHED'})
end
function none()
    assert(#sounds==0,'unexpected line '..(sounds[1] or '-'))
    assert(label('cdLine1Spell')=='' and label('riskText')=='' and label('burst1Who')=='','hidden skill resurfaced')
end
function expect(ids)
    assert(table.concat(sounds,',')==ids,'expected '..ids..' / heard '..table.concat(sounds,','))
end
function marker(which,owner,spell)
    local bid=8000+which
    buffProducer[bid]={casterId=owner,spellId=spell}
    buff(which,bid,abilities[spell],true,7000)
end
emit("EVENT_AVATAR_TARGET_CHANGED")
advance(150)
""" + "clipTimes={"+','.join(f'{key}={ms}' for key,ms in lengths.items())+"}\n"
CASES={
'blocked on launch, long cooldown, alias and later forecast':({}, """
    for _,id in ipairs({90,99,100}) do launch(11,id);advance(200);none() end
    launch(12,92);advance(12800);check('cdLine1Spell','Штормовая стрела')
    assert(label('cdLine2Spell')=='' and label('riskText')=='')
    expect('foe_storm')
"""),
'blocked on fresh effect, snapshots, changed stacks and healing':({}, """
    marker(11,11,90);advance(200);none()
    buff(11,8011,'Кровопускание',true,10500);advance(400);none()
    emit('EVENT_UNIT_HEAL_RECEIVED',{sourceId=11,spellId=90,ability=ws('Кровопускание')})
    advance(300);none()
    nearby={};focusTarget=nil;emit("EVENT_AVATAR_ZONE_CHANGED");advance(300)
    nearby={11};emit("EVENT_AVATAR_TARGET_CHANGED");advance(150);none()
"""),
'blocked debuff producer and direct damage, keep health data':({}, """
    hit(11,1,80,{spellId=90,ability=ws('Кровопускание')})
    advance(400);check('sub','8%');none()
    hit(11,1,30,{spellId=92,ability=ws('Кровопускание')});advance(200);none()
    buffProducer[620]={casterId=11,spellId=90}
    buffs[1][620]={id=620,name=ws('Раны'),isPositive=false}
    emit('EVENT_OBJECT_BUFF_ADDED',{casterId=11,objectId=1,buffId=620})
    advance(1600);none()
"""),
'blocked in own list and earlier saved id cleaned':({'def1':'action_90'}, """
    avatar.GetSpellBook=function() return {90,101} end
    spellLib.GetProperties=function(id) return {isHelpful=true,range=25} end
    click('settings');click('defs');check('pick1Text','Оберег')
    assert(label('pick2Text')=='')
    click('pick1');assert(persisted.def1=='action_101' and not persisted.def2)
    click('doneDefs');click('close');none()
"""),
'ally and self launches cannot be read as enemy cues':({}, """
    launch(1,91);launch(2,94);launch(3,95);launch(20,93)
    marker(1,1,91);marker(2,2,94)
    emit('EVENT_UNIT_HEAL_RECEIVED',{sourceId=2,spellId=95})
    advance(2000);none()
"""),
'pet and delayed owner identify damage only':({}, """
    hit(20,1,25,{spellId=92,sourceHasMaster=true,sourceMasterId=11})
    hit(20,1,25,{spellId=91,sourceHasMaster=true,sequenceId=33})
    emit('EVENT_UNIT_DAMAGE_RECEIVED_UPDATE',{sequenceId=33,targetId=1,sourceId=20,sourceMasterId=11})
    hit(nil,1,30,{spellId=92,sequenceId=34})
    emit('EVENT_UNIT_DAMAGE_RECEIVED_UPDATE',{sequenceId=34,targetId=1,sourceId=20,sourceHasMaster=true,sourceMasterId=11})
    emit('EVENT_UNIT_HEAL_RECEIVED',{sourceId=11,spellId=95,sourceMasterId=12})
    advance(300);none();check('sub','8%')
"""),
'delayed hostile player identification is valid':({}, """
    hit(nil,1,25,{spellId=92,sequenceId=35})
    emit('EVENT_UNIT_DAMAGE_RECEIVED_UPDATE',{sequenceId=35,targetId=1,sourceId=11})
    advance(300);expect('foe_storm')
"""),
'indirect damage and passive buff cannot trigger a named cue':({}, """
    emit('EVENT_UNIT_DAMAGE_RECEIVED',{targetId=1,sourceId=11,amount=35,buffId=45,ability=ws('Берсерк')})
    buffProducer[88]={casterId=11,buffId=21}
    buff(11,88,'Мания',true,7000);advance(200);expect('')
    buffProducer[89]={casterId=11,spellId=91}
    buffs[11][89]={id=89,name=ws('Берсерк'),isPositive=true,remainingMs=6000}
    emit('EVENT_OBJECT_BUFF_ADDED',{casterId=2,objectId=11,buffId=89})
    advance(1800);expect('');assert(label('cdLine1Spell')=='')
"""),
'direct enemy heal no duration and no cast message':({}, """
    noDuration=true
    emit('EVENT_UNIT_HEAL_RECEIVED',{sourceId=11,spellId=101})
    advance(250);expect('foe_d_ward')
"""),
'selected personal defense remains a class call':({'def1':'action_101'}, """
    avatar.GetSpellBook=function() return {101} end
    spellLib.GetProperties=function(id) return {isHelpful=true,range=25} end
    spellLib.GetCooldown=function(id) return {remainingMs=0} end
    party={{id=1},{id=2,className='PRIEST'}}
    emit('EVENT_GROUP_CHANGED');advance(200)
    units[2].hp=30;hit(11,2,130);hit(12,2,90);advance(500)
    check('assistSkill','Оберег / без КД');expect('male_priest')
    launch(1,101);advance(2000);expect('male_priest')
"""),
'launch + effect + hit + update do not repeat':({}, """
    launch(11,91);advance(200);marker(11,11,91)
    hit(11,1,10,{spellId=91});advance(300)
    buff(11,8011,'Берсерк',true,6600);advance(5100)
    check('burst1Skill','Берсерк');expect('foe_berserk')
    advance(13500);expect('foe_berserk')
"""),
'new buff with direct evidence, no generic cue':({}, """
    marker(11,11,94);advance(2000)
    expect('foe_mania');check('burst1Skill','Мания')
"""),
'no mistaken source, no stale effects on reconnect':({}, """
    marker(11,2,91);advance(300);check('burst1Skill','Берсерк');expect('')
    buff(11,8011,nil);buff(11,301,'Тёмная мощь',true,12800);advance(300);expect('')
    emit("EVENT_AVATAR_ZONE_CHANGED");advance(1700);expect('')
"""),
'preparing interrupted unconfirmed and delayed heal':({}, """
    launch(11,91,'ENUM_ACTION_RESULT_SPECIAL_STARTED');launch(11,93,'ENUM_ACTION_RESULT_SPECIAL_INTERRUPTED')
    hit(11,1,12,{spellId=92,damageSource=ENUM_DamageSource_DOT})
    emit("EVENT_UNIT_HEAL_RECEIVED",{sourceId=11,spellId=101,isLifeSteal=true})
    advance(400);none()
"""),
'nonperiodic direct attack identifies skill':({}, """
    hit(11,1,50,{spellId=92});advance(350);expect('foe_storm')
    hit(11,1,30,{spellId=92});advance(4000);expect('foe_storm')
"""),
'normalization and launch with no known duration':({}, """
    noDuration=true;launch(11,98);advance(350);expect('foe_dark')
    launch(11,93);advance(1500);expect('foe_dark')
    launch(11,95);advance(300);expect('foe_dark,foe_d_shadow')
"""),
'unknown and forecast-only data never generate invented name':({}, """
    launch(11,96);advance(350)
    check('cdLine1Spell','Моя неизвестная');expect('')
    advance(20000);expect('')
"""),
'simultaneous launches prefer burst':({}, """
    launch(11,92);launch(12,91);advance(2300)
    expect('foe_berserk')
"""),
'long line finishes before queued burst and stale low priority clips drop':({}, """
    abilities[150]='Благословение Покровителя'
    launch(11,150);advance(200);launch(11,92);advance(1450)
    expect('foe_d_splendor')
    launch(11,91);advance(200);expect('foe_d_splendor')
    advance(300);expect('foe_d_splendor,foe_berserk')
"""),
'basic focus alert cannot cut a name short':({}, """
    abilities[152]='Штормовое предупреждение'
    launch(11,152);advance(250)
    hit(11,1,100);hit(12,1,70);advance(400)
    check('alert','Фокус на тебе');expect('foe_tempest')
    assert(#stops==0)
"""),
'disabling enemy tracking stops current speech and pending cues':({}, """
    abilities[150]='Благословение Покровителя'
    launch(11,150);advance(200);launch(11,91)
    click('settings');click('predict');click('close')
    advance(2600);expect('foe_d_splendor')
    assert(stops[1]=='foe_d_splendor' and #stops==1)
"""),
'no obsolete cue after zone change or enemy death':({}, """
    launch(11,91);emit('EVENT_AVATAR_ZONE_CHANGED');advance(200)
    launch(11,94);units[11].hp=0;advance(500);expect('')
"""),
'burst-only mode':({'foeVoice':2}, """
    launch(11,92);launch(11,95);advance(1800);expect('')
    launch(12,93);advance(1200);expect('foe_dark')
"""),
'only enemy names, other alerts text':({'noGeneral':True,'cover':4}, """
    launch(11,91);advance(200);expect('foe_berserk')
    units[2].hp=20;hit(11,2,80);hit(12,2,130);advance(400)
    check('assistWho','Воин');expect('foe_berserk')
"""),
'disabled names keep visible cooldown':({'foeVoice':3}, """
    launch(11,91);marker(11,11,91);advance(2000)
    check('cdLine1Spell','Берсерк');expect('')
"""),
'controls and preview':({}, """
    click('settings');check('foeVoiceLabel','По списку')
    click('foeVoice');assert(persisted.foeVoice==2);expect('foe_berserk')
    click('foeVoice');assert(persisted.foeVoice==3);expect('foe_berserk')
    click('foeVoice');assert(persisted.foeVoice==1);expect('foe_berserk,foe_berserk')
    assert(persisted.cover==1 and not persisted.voice)
"""),
'ally protection takes priority over enemy sound':({}, """
    units[2].hp=20;hit(11,2,80);hit(12,2,110);advance(200)
    launch(11,92);advance(300);expect('male_team')
    advance(800);expect('male_team,foe_storm')
"""),
}
for k,value in [('sound',False),('predict',False),('profile',5)]:
    CASES['silent '+k]=({k:value},"launch(11,91);marker(11,11,91);advance(2300);expect('')")
# Each registered enemy sound must be reachable via an observed launch.
batch=[]
for idx,(key,label) in enumerate(ENEMY.items(),10000):
    batch.append("abilities[%d]='%s';launch(11,%d);advance(2200); assert(sounds[#sounds]=='foe_%s','%s');sounds={}"%(idx,label,idx,key,key))
CASES['all enemy names']=({},'noDuration=true\n'+'\n'.join(batch))
if __name__=='__main__':
    for runtime in [Lua51,LuaRuntime]:
        for title,(saved,code) in CASES.items():
            r=load(runtime,saved=saved)
            try:
                r.execute(FIXTURE)
                r.execute(code)
                r.globals().clean()
            except Exception:
                print('FAILED',runtime.__module__,title)
                raise
        print('PASS',runtime.__module__,len(CASES),'voice and exclusion tests,',len(ENEMY),'enemy recordings')
