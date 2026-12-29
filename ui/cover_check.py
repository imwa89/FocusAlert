"""Exercise the actual packed add-on. Only documented events are replayed."""
from battle_check import load, Lua51, LuaRuntime, base
from emulate import svg

FIXTURE="""
function team(a,b)
    party={{id=1,className='BARD'},{id=2,className=a or 'PRIEST'},{id=3,className=b or 'MAGE'}}
    emit('EVENT_GROUP_CHANGED')
    advance(100)
end
function health(id,hp,shield,immune)
    local u=units[id]
    u.hp,u.absorb,u.immune=hp,shield,immune
    emit('EVENT_OBJECT_HEALTH_CHANGED',{id=id})
    advance(100)
end
function attack(id,hp)
    health(id,hp or 42)
    hit(11,id,80);hit(12,id,60);advance(400)
end
function empty()
    assert(label('assistWho')=='' and label('assistCall')=='' and label('assistHP')=='','stale ally alert')
end
function coverSounds()
    local n=0
    for _,id in ipairs(sounds) do
        if id=='cover' or id:find('male_',1,true) then n=n+1 end
    end
    return n
end
SPELL_TYPE_SELF=0
book={101,102,103,104,105,106,107}
spells={
    [101]={"Барьер","barrier",25,0,true,1},
    [102]={"Оберег","ward",40,0,true,1},
    [103]={"Защита","protect",0,20,true,0},
    [104]={"Только себе","self",0,0,true,0},
    [105]={"Огонь","fire",40,0,false,1},
    [106]={"Покровитель","holy",40,0,true,1,true},
    [107]={"Барьер","barrier",25,0,true,1,false,2}
}
cooldowns={[101]=22000,[107]=0,[102]=0,[103]=0}
avatar.GetSpellBook=function() return book end
spellLib.GetDescription=function(id)
    local s=spells[id]
    if s then return {name=ws(s[1]),sysName=s[2]} end
end
spellLib.GetProperties=function(id)
    local s=spells[id]
    if s then return {isHelpful=s[5],range=s[3],radius=s[4],targetType=s[6],isFairySpell=s[7],rank=s[8] or 1} end
end
spellLib.GetCurrentValues=function(id)
    local s=spells[id]
    if s then return {range=s[3],radius=s[4],predictedCooldown=42000} end
end
spellLib.GetCooldown=function(id)
    local t=cooldowns[id]
    if t then return {remainingMs=t,durationMs=30000} end
end
function choose(key)
    click('settings'); click('defs')
    for i=1,8 do
        if label('pick'..i..'Text')==key then
            click('pick'..i)
            click('doneDefs');click('close')
            return
        end
    end
    error('spell absent '..key)
end
team()
"""
CASES={
    'ally voice only, no other audio in PvP': ({'noGeneral':True}, """
        attack(1,20);check('alert','Критический');assert(#sounds==0)
        attack(2,32);check('assistWho','Воин')
        assert(#sounds==1 and sounds[1]=='male_priest')
        nearby={11,12};focusTarget=11;emit("EVENT_AVATAR_TARGET_CHANGED");advance(2100)
        buff(11,101,'Берсерк',true,7000);advance(2000)
        check('burst1Skill','Берсерк');assert(#sounds==1)
    """),
    'cycle ordinary audio independently of ally voice': ({}, """
        click('settings');click('voice');assert(persisted.voice and not persisted.noGeneral)
        click('voice');assert(not persisted.voice and persisted.noGeneral);check('voiceLabel','Текст')
        assert(#sounds==1 and persisted.cover==1)
        click('voice');check('voiceLabel','Сигнал');assert(#sounds==2 and not persisted.noGeneral)
    """),
    'shield effects by exact name and polarity': ({}, """
        local names={'Щит теней','Щит крови','Броня Света','Броня света','Святое слово'}
        for i,k in ipairs(names) do
            buff(2,450+i,k,true,4900)
            attack(2,22);empty();assert(coverSounds()==0)
            advance(1500);buff(2,450+i,nil)
        end
        buff(2,409,'Броня света',false,1200);attack(2);check('assistCall','ПРИКРОЙ')
    """),
    'missing configured skill never assumed ready': ({'def1':'retired_ability'}, """
        attack(2,32);check('assistCall','ОПАСНО');check('assistSkill','Проверь выбор')
        assert(coverSounds()==0)
        click('settings');click('defs');check('pick1Text','Нет в книге')
        click('clearDefs');click('doneDefs');click('close')
        check('assistCall','ПРИКРОЙ')
        assert(coverSounds()==1)
    """),
    'cooldown at very low HP yields no duplicate cue': ({'def1':'barrier'}, """
        cooldowns[107]=6000
        attack(2,15);check('assistCall','ОПАСНО')
        assert(#sounds==0)
        advance(1900);empty();assert(#sounds==0)
    """),
    'fallback call with unknown class': ({'cover':2}, """
        team('NEWCLASS','PRIEST');attack(2,39)
        assert(#sounds==1 and sounds[1]=='female_team')
        check('assistWho','Воин')
    """),
    'call survives compact mode and closed enemy tracking': ({'compact':True,'predict':False}, """
        attack(2);check('assistCall','ПРИКРОЙ')
        assert(sounds[1]=='male_priest' and label('row2User')=='')
        click('settings');click('team');click('close');empty()
    """),
    'old and invalid settings use safe defaults': ({'cover':99,'def1':False,'def2':'','def3':1}, """
        attack(2);check('assistCall','ПРИКРОЙ')
        assert(sounds[1]=='male_priest' and label('assistSkill')=='')
    """),
    'single confirmed call, class, exact name, no repeats': ({}, """
        attack(2);check('assistWho','Воин');check('assistHP','42%')
        check('assistCall','ПРИКРОЙ');check('assistReason','Жрец');check('row2Tag','Прикрой')
        assert(sounds[1]=='male_priest' and #sounds==1)
        for i=1,28 do hit(11,2,80);hit(12,2,60);advance(300) end
        assert(coverSounds()==1);advance(1600);empty()
        advance(1900);attack(2);assert(coverSounds()==2)
    """),
    'two allies of same class, no ambiguous class call': ({}, """
        team('PRIEST','PRIEST');attack(3)
        check('assistWho','Жрец');assert(sounds[1]=='male_team')
    """),
    'no direct damage, low HP and critical DoTs': ({}, """
        health(2,12);advance(1000);empty()
        hit(11,2,230,{damageSource=ENUM_DamageSource_DOT})
        hit(12,2,200,{damageSource=ENUM_DamageSource_DOT});advance(400)
        empty();assert(coverSounds()==0)
    """),
    'area strikes do not cause external defense prompts': ({}, """
        health(2,17);health(3,31)
        for _,id in ipairs({11,12}) do
            hit(id,2,210);hit(id,3,200)
        end
        advance(400);empty();assert(coverSounds()==0)
    """),
    'self, friendly fire, out of group': ({}, """
        attack(1,24);empty();assert(sounds[1]=='critical')
        hit(1,2,300);hit(3,2,200);hit(11,4,500);advance(450)
        empty();assert(coverSounds()==0)
    """),
    'existing defense then physical removal': ({}, """
        buff(2,220,'Акустический барьер',true,7000)
        attack(2,24);empty();assert(coverSounds()==0)
        advance(600);buff(2,220,nil);advance(100)
        check('assistCall','ПРИКРОЙ');assert(coverSounds()==1)
        buff(2,221,'Оберег',true,5000);advance(100);empty()
    """),
    'ending, refreshed and expired shield': ({}, """
        buff(2,222,'Оберег',true,900);attack(2,30)
        check('assistCall','СКОРО');check('assistSkill','Защита спадёт');assert(#sounds==0)
        buff(2,222,'Оберег',true,5500);advance(100);empty()
        buff(2,222,'Оберег',true,200);advance(300)
        check('assistCall','ПРИКРОЙ');assert(coverSounds()==1)
    """),
    'unknown duration, removal and short gap': ({}, """
        buff(2,225,'Оберег',true,0);attack(2,21);empty()
        advance(700);buff(2,225,nil);advance(100);check('assistWho','Воин')
        buff(2,225,'Оберег',true,300);advance(100);empty()
        hit(11,2,90);hit(12,2,100);advance(400)
        check('assistWho','Воин');assert(coverSounds()==1)
    """),
    'invulnerability or significant shield blocks call': ({}, """
        health(2,23,nil,true);hit(11,2,120);hit(12,2,80);advance(400)
        empty();check('row2Tag','Неуязвим')
        health(2,24,18,false);empty();check('row2Tag','Щит 18%')
        units[2].shield=120;health(2,24);empty()
        units[2].shield=0;health(2,24,1);check('assistCall','ПРИКРОЙ')
        health(2,25,25);empty()
    """),
    'one direct heavy attacker on a low ally': ({}, """
        health(3,21);hit(12,3,110);advance(400)
        check('assistReason','Мало здоровья');check('assistHP','21%')
        assert(sounds[1]=='male_mage')
    """),
    'healthy ally requires serious damage or control': ({}, """
        attack(2,100);empty()
        buff(2,222,'Оглушение',false,1200);advance(200)
        check('assistCall','ПРИКРОЙ');check('assistReason','В контроле')
        assert(coverSounds()==0);advance(550);assert(coverSounds()==1)
    """),
    'two allies, choose one in trouble and avoid simultaneous voices': ({}, """
        health(2,37);health(3,15)
        hit(11,2,80);hit(12,2,100);hit(13,3,100);hit(14,3,140);advance(400)
        check('assistWho','Жрец');assert(#sounds==1 and sounds[1]=='male_mage')
        health(3,0);check('assistWho','Воин');assert(coverSounds()==1)
        team('BARD','BARD');party={{id=1},{id=3}};emit('EVENT_GROUP_CHANGED')
        advance(100);empty()
    """),
    'self critical takes audio priority during simultaneous focus': ({}, """
        health(1,14);health(2,15)
        hit(11,1,100);hit(12,1,140);hit(13,2,80);hit(14,2,100)
        advance(400);check('assistWho','Воин')
        assert(#sounds==1 and sounds[1]=='critical')
    """),
    'no prompt when avatar dies': ({}, """
        health(1,0);attack(3,21);empty();assert(coverSounds()==0)
    """),
    'no prompt without target health': ({}, """
        units[2].offline=true;attack(2,21);empty();assert(coverSounds()==0)
    """),
    'quiet profile and cover visible': ({'profile':5}, """
        attack(2);check('assistWho','Воин');assert(#sounds==0)
    """),
    'sound off keeps the text': ({'sound':False}, """
        attack(2);check('assistWho','Воин');assert(#sounds==0)
    """),
    'voice 2': ({'cover':2}, """
        attack(2);check('assistWho','Воин');assert(sounds[1]=='female_priest')
    """),
    'nonverbal ping': ({'cover':3}, """
        attack(2);check('assistWho','Воин');assert(sounds[1]=='cover')
    """),
    'visual only': ({'cover':4}, """
        attack(2);check('assistWho','Воин');assert(#sounds==0)
    """),
    'disabled': ({'cover':5}, """
        attack(2);empty();assert(coverSounds()==0)
    """),
    'hidden party': ({'team':False}, """
        attack(2);empty();assert(#sounds==0)
    """),
    'personal profile': ({'profile':4}, """
        attack(2);empty();assert(#sounds==0)
    """),
    'voice mode cycling and preview sound stop': ({}, """
        click('settings');check('coverLabel','Муж.')
        click('cover');check('coverLabel','Жен.');assert(sounds[1]=='female_team')
        click('cover');assert(stops[1]=='female_team' and sounds[2]=='cover')
        click('cover');assert(#stops==2 and #sounds==2)
        click('cover');assert(persisted.cover==5)
        click('cover');assert(sounds[3]=='male_team' and persisted.cover==1)
        click('sound');assert(stops[3]=='male_team')
        click('cover');assert(#sounds==3)
    """),
    'choose, exclude self and hostile spells, use highest rank': ({}, """
        click('settings'); click('defs')
        assert(label('pick4Text')=='')
        check('pick1Text','Барьер');click('pick1');assert(persisted.def1=='barrier')
        click('doneDefs');check('defsLabel','1/3');click('close')
        attack(2);check('assistCall','ПРИКРОЙ');check('assistSkill','Барьер / без КД')
        assert(coverSounds()==1)
    """),
    'own cooldown never estimated, silent until ready': ({'def1':'barrier'}, """
        cooldowns[107]=4300;attack(2);check('assistCall','ОПАСНО');check('assistSkill','КД 4,3 с')
        assert(#sounds==0);cooldowns[107]=0;advance(200);check('assistCall','ПРИКРОЙ')
        assert(sounds[1]=='male_priest')
    """),
    'second selected spell ready, recovery on zone and book change': ({'def1':'barrier','def2':'ward'}, """
        cooldowns[107]=14000;attack(2);check('assistSkill','Оберег / без КД')
        book={101,107};emit("EVENT_SPELLBOOK_CHANGED");advance(100)
        check('assistSkill','КД 14,0 с')
        book={101,107,102};emit("EVENT_SPELLBOOK_ELEMENT_ADDED",{id=101});advance(100)
        check('assistSkill','Оберег / без КД')
    """),
    'range, missing cd, ready and shield': ({'def1':'protect'}, """
        units[2].distance=27;attack(2);check('assistSkill','вне радиуса');assert(#sounds==0)
        units[2].distance=20;cooldowns[103]=nil;advance(200)
        check('assistSkill','КД ?');assert(#sounds==0)
        cooldowns[103]=0;advance(200);check('assistSkill','без КД');assert(coverSounds()==1)
        buff(2,119,"Защита",true,5000);advance(100);empty()
    """),
    'pager, bounded selection, clear selection and immediate save': ({}, """
        for i=1,12 do
            spells[200+i]={'Помощь '..i,'heal_'..i,40,0,true,1}
            book[#book+1]=200+i
        end
        click('settings');click('defs');check('page','1 / 2');click('nextPage')
        check('page','2 / 2');click('pick1');click('pick2');click('pick3')
        local last=persisted.def3;click('pick4');assert(last and last==persisted.def3)
        click('pick2');assert(not persisted.def3)
        click('prevPage');click('clearDefs');assert(not persisted.def1)
        click('doneDefs');click('close')
    """),
    'central alert and burst stack are separate, movable main panel': ({}, """
        nearby={11,12};focusTarget=11;emit("EVENT_AVATAR_TARGET_CHANGED");advance(200)
        attack(2);buff(11,101,'Берсерк',true,3200);buff(12,102,'Мания',true,5000)
        advance(200);check('assistCall','ПРИКРОЙ');check('burst1Skill','Берсерк')
        for i=1,3 do
            click('settings'); click('scale'); click('close')
            if label('assistWho')~='' then
                local p,q=widget('assistEdge').place,widget('burst1Edge').place
                assert(p.posY+p.sizeY<q.posY)
                assert(math.abs(p.posX+p.sizeX/2-960)<1)
            end
        end
    """),
    'party support in raid only in own subgroup': ({}, """
        roster={{{id=2}},{{id=1},{id=3,className='WARLOCK'}}}
        emit("EVENT_RAID_CHANGED");advance(200)
        attack(2);empty();attack(3);check('assistWho','Жрец')
        assert(sounds[1]=='male_warlock')
    """),
    'demo voice, real danger cancels demo and no fake statistics': ({}, """
        click('settings');click('demo')
        check('assistWho','Север');assert(sounds[1]=='male_priest')
        attack(3,15);check('assistWho','Жрец');assert(sounds[2]=='male_mage')
        click('stats');check('sub','ударов: 2')
    """),
}
for cls in 'warrior paladin stalker priest druid mage necromancer psionic bard engineer warlock'.split():
    code="team('"+cls.upper()+"','BARD'); if '"+cls+"'=='bard' then team('BARD','PRIEST') end; attack(2);"
    for idx,voice in enumerate(('male','female'),1):
        CASES[voice+' '+cls]=({'cover':idx},code+"assert(sounds[1]=='"+voice+"_"+cls+"')")
if __name__=='__main__':
    for runtime in [Lua51,LuaRuntime]:
        for title,(saved,case) in CASES.items():
            r=load(runtime,saved=saved)
            try:
                r.execute(FIXTURE)
                r.execute(case)
                r.globals().clean()
                svg(r.globals().scene)
                svg(r.globals().scene,badges=True)
            except Exception:
                print('FAILED',runtime.__module__,title)
                raise
        print('PASS',runtime.__module__,len(CASES),'ally protection tests')
