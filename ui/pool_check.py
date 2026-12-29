"""Voice allowlist editor and one-owner forecast regression tests (packaged build)."""
from names_check import FIXTURE as BASE,ENEMY
from battle_check import load,Lua51,LuaRuntime,base
from emulate import svg
FIXTURE=BASE+"""
function openPool() click('settings');click('foePool') end
function typeQuery(text)
    local q=widget('poolQuery')
    assert(q and q.shown)
    q:SetFocus(true);q:SetText(ws(text));advance(120)
end
function exactRows(n)
    assert(label('poolSub')=='Найдено '..n,'expected '..n..' matches, got '..label('poolSub'))
end
function picked(n)
    assert(label('poolCount')==n..' из 200',label('poolCount'))
end
function noPair()
    assert(label('riskText')=='' and label('riskOwner')=='' and label('riskSecond')=='','unexpected combo')
end
function noBadge()
    assert(label('burst1Who')=='','an estimate appeared as a burst')
end
function named(k) local n=0 for _,s in ipairs(sounds) do if s==k then n=n+1 end end return n end
local function newSpell(id,name,ms)
    abilities[id]=name
    cooldownsTest[id]=ms
end
cooldownsTest={}
local normal=spellLib.GetCurrentValues
spellLib.GetCurrentValues=function(id)
    if cooldownsTest[id]==0 then return nil end
    return cooldownsTest[id] and {predictedCooldown=cooldownsTest[id]} or normal(id)
end
newSpell(201,'Смертельный выпад',10000)
newSpell(202,'Берсерк',28000)
newSpell(203,'Бойня',28000)
newSpell(204,'Щит крови',28000)
newSpell(205,'Штормовая стрела',0)
newSpell(206,'Психоз',6100)
newSpell(207,'Касание смерти',58000)
newSpell(208,'Частица Света',13000)
newSpell(209,'Частица света',13000)
newSpell(210,'Град стрел',13000)
newSpell(211,'Смертельный выстрел',13000)
"""
CASES={
    'missing FAQuery as seen in client, no overlay, letters and save work':({}, """
        noEditor=true;hideIcons=true
        openPool();picked(200);exactRows(200)
        assert(not widget('foePool').shown and not widget('profile').shown and not widget('cd').shown)
        assert(widget('poolKeyboard').shown and widget('poolRow1').shown and widget('poolRow10').shown)
        assert(widget('poolRow1CheckPlain').shown and widget('poolRow1IconPlain').shown)
        click('poolNone');click('poolKeyboard')
        assert(not widget('poolRow1').shown and widget('poolLetter32').shown)
        click('poolLetter2');click('poolLetter6');click('poolLetter17');click('poolLetter18')
        exactRows(1);click('poolDelete');click('poolLetter18');click('poolResults')
        check('poolRow1Text','Берсерк');click('poolRow1');picked(1)
        click('poolSave');check('foePoolLabel','1 / 200')
        assert(not widget('poolHeading').shown and not widget('poolRow1').shown and widget('profile').shown)
        click('close');assert(persisted.foePart1=='berserk')
        launch(11,91);advance(250);expect('foe_berserk')
    """),
    'missing template inside existing group still allows class filters':({}, """
        missingEditor=true;openPool();click('poolTab2');exactRows(7)
        click('poolClass');click('poolRole2');exactRows(1)
        check('poolRow1Text','Берсерк');click('poolListen1');expect('foe_berserk')
        click('poolCancel');check('foePoolLabel','200 / 200')
    """),
    'failed creation can never break the rest of the picker':({}, """
        failEditorCreate=true;openPool();click('poolNone');picked(0)
        click('poolKeyboard');click('poolLetter2');click('poolSpace');click('poolDelete');click('poolClear')
        exactRows(200);click('poolTab2');click('poolAll');picked(7);click('poolSave')
        click('foePool');click('poolTab4');exactRows(7);click('settings')
        assert(not widget('poolHeading').shown)
    """),
    'initial state, search and disabled unrelated actors':({}, """
        openPool();picked(200);exactRows(200);check('poolPageNo','1 / 20')
        click('poolNone');picked(0)
        typeQuery('  ТЕМНАЯ   моЩЬ  ');exactRows(1);check('poolRow1Text','Тёмная мощь')
        events.FA_SearchDone({widget=widget('poolQuery')});assert(not widget('poolQuery').focused)
        click('poolRow1');picked(1);expect('')
        click('poolSave');check('foePoolLabel','1 / 200');click('close')
        assert(persisted.foeParts==1 and persisted.foePart1=='dark')
        launch(11,91);advance(200);expect('');check('cdLine1Spell','Берсерк');check('burst1Skill','Берсерк')
        launch(1,93);launch(2,93);launch(20,93);advance(200);expect('')
        launch(11,98);advance(200);expect('foe_dark')
    """),
    'filter by class and group, select all pages without affecting outsiders':({}, """
        openPool();click('poolNone')
        click('poolClass');click('poolRole2');check('poolClassLabel','Воин');exactRows(18)
        click('poolNext');check('poolPageNo','2 / 2');click('poolAll');picked(18)
        click('poolTab2');exactRows(1);check('poolRow1Text','Берсерк');click('poolNone');picked(17)
        click('poolClass');click('poolRole0');exactRows(7);click('poolAll');picked(24)
        click('poolTab4');exactRows(24);click('poolNext');check('poolPageNo','2 / 3')
        click('poolSave');click('close');assert(persisted.foeParts>=1)
    """),
    'draft cancel and gear exit leave saved settings unchanged':({'foeParts':1,'foePart1':'berserk'}, """
        openPool();picked(1);click('poolAll');picked(200);click('poolCancel')
        check('foePoolLabel','1 / 200');click('foePool')
        typeQuery('ман');click('poolAll');click('settings');assert(not widget('poolQuery').shown)
        openPool();picked(1);exactRows(200);assert(widget('poolQuery'):GetString()=='')
        click('poolCancel');click('close');launch(11,94);advance(300);expect('')
        launch(11,91);advance(500);expect('foe_berserk')
    """),
    'preview unselected, stop on exit and refuse in combat':({}, """
        openPool();click('poolNone');typeQuery('Берсерк');click('poolListen1');expect('foe_berserk');picked(0)
        click('poolCancel');assert(stops[1]=='foe_berserk')
        units[1].combat=true;click('foePool');typeQuery('мания');click('poolListen1')
        check('poolHint','вне боя');expect('foe_berserk')
    """),
    'global mute suppresses manual preview':({'sound':False}, """
        openPool();click('poolListen1');check('poolHint','Звук выключен');expect('')
    """),
    'empty whitelist is persistent and does not erase visual effects':({'foeParts':0}, """
        openPool();picked(0);click('poolTab4');exactRows(0);check('poolEmpty','Нет отмеченных')
        click('poolResetView');exactRows(200);click('poolSave');click('scale');click('close')
        assert(persisted.foeParts==0);launch(11,91);advance(150);check('burst1Skill','Берсерк')
        check('cdLine1Spell','Берсерк');expect('')
    """),
    'full selection and global reset restore all names':({'foeParts':1,'foePart1':'dark,missing,dark'}, """
        openPool();picked(1);click('poolAll');click('poolSave');assert(not persisted.foeParts)
        click('foePool');click('poolNone');click('poolSave');assert(persisted.foeParts==0)
        click('reset');click('foePool');picked(200);exactRows(200)
    """),
    'partial saved list, malformed input, duplicates and obsolete ids':({'foeParts':4,'foePart1':'dark,,no_name,dark','foePart2':True,'foePart4':'mania'}, """
        openPool();picked(2);typeQuery('кровопускание');exactRows(0)
        typeQuery('%[]+');exactRows(0);click('poolResetView');exactRows(200)
        click('poolTab4');exactRows(2);click('poolRow1');picked(1);exactRows(1)
        click('poolRow1');picked(0);exactRows(0);click('poolSave');assert(persisted.foeParts==0)
    """),
    'saved custom voice list narrows the burst-only mode too':({'foeVoice':2,'foeParts':1,'foePart1':'dark,storm'}, """
        launch(11,91);advance(150);launch(11,92);advance(300);expect('')
        launch(11,93);advance(300);expect('foe_dark')
        click('settings');click('foePool');picked(2);check('poolHint','только отмеченные бурсты')
    """),
    'unselected and stale queued cues cannot displace selected line':({'foeParts':1,'foePart1':'storm'}, """
        launch(11,91);launch(11,92);advance(200);expect('foe_storm')
        check('burst1Skill','Берсерк')
        openPool();click('poolNone');click('poolSave');click('close')
        assert(persisted.foeParts==0);launch(12,92);advance(1500);expect('foe_storm')
    """),
    'same character ready far earlier, both ready, one overall warning':({'foeParts':0}, """
        launch(11,201);launch(11,202);advance(22000);noPair();noBadge()
        assert(label('cdLine2Spell')=='','ordinary row should have timed out')
        advance(1450);check('riskText','Скоро бурст');check('riskOwner','Чёрный кот')
        check('riskSkill','Смертельный выпад');check('riskTime1','Готов?');check('riskSecond','Берсерк')
        assert(label('riskTime2'):find('~'));noBadge();expect('forecast')
        advance(4900);check('riskText','Возможен бурст');check('riskTime2','Готов?');expect('forecast');noBadge()
        advance(6500);noPair();expect('forecast')
    """),
    'two enemies do not combine even with the same nickname':({'foeParts':0}, """
        units[12].name=units[11].name;emit('EVENT_AVATAR_ZONE_CHANGED');advance(200)
        launch(11,210);launch(12,211);advance(8600);noPair();advance(5500);noPair();expect('')
        check('cdLine1Spell','Град стрел');check('cdLine2Spell','Смертельный выстрел')
    """),
    'one skill only, alias, setup, defense, unknown and short cooldown never qualify':({'foeParts':0}, """
        launch(11,208);launch(11,209);launch(11,205);launch(11,206)
        launch(12,202);launch(12,203);launch(12,204)
        advance(9000);noPair();advance(15500);noPair();expect('')
    """),
    'new use ends forecast, refreshed pair can warn on next cycle':({'foeParts':0}, """
        launch(11,210);launch(11,211);advance(8400);check('riskText','Скоро бурст');expect('forecast')
        launch(11,210);advance(250);noPair();advance(8200);check('riskText','Скоро бурст')
        advance(3200);expect('forecast,forecast')
    """),
    'no use of stale readiness beyond memory interval':({'foeParts':0}, """
        launch(11,201);launch(11,207);advance(54400);noPair();advance(4500);noPair();expect('')
    """),
    'death and zone remove a forecast':({'foeParts':0}, """
        launch(11,210);launch(11,211);advance(8800);check('riskOwner','Чёрный кот')
        units[11].hp=0;advance(1500);noPair()
        units[11].hp=100;advance(1600);noPair()
        launch(11,210);launch(11,211);advance(8800);check('riskOwner','Чёрный кот')
        emit('EVENT_AVATAR_ZONE_CHANGED');advance(200);noPair()
    """),
    'leaving sight invalidates old observations even after a return':({'foeParts':0}, """
        launch(11,210);launch(11,211);advance(4100)
        nearby={};focusTarget=nil;emit("EVENT_AVATAR_TARGET_CHANGED");advance(1800)
        nearby={11};focusTarget=11;emit("EVENT_AVATAR_TARGET_CHANGED");advance(3100);noPair();expect('')
    """),
    'cooldown reset clears pair, cross-owner candidates stay separate':({'foeParts':0}, """
        launch(11,210);launch(11,211);advance(8300);check('riskText','Скоро бурст')
        buff(11,901,'Петля времени',true,3500);advance(300);noPair()
        launch(11,210);launch(12,211);advance(8500);noPair();expect('forecast')
    """),
    'two separate complete pairs prioritize selected enemy and no mixed labels':({'foeParts':0}, """
        launch(12,201);launch(12,208);launch(11,210);launch(11,211);advance(8600)
        check('riskOwner','Чёрный кот');check('riskSkill','Град стрел');check('riskSecond','Смертельный выстрел')
        focusTarget=12;emit("EVENT_AVATAR_TARGET_CHANGED");advance(300)
        check('riskOwner','Лёд');check('riskSkill','Смертельный выпад');check('riskSecond','Частица Света');expect('forecast')
    """),
    'muted general alerts and compact mode still show pair':({'noGeneral':True,'compact':True,'badge':False}, """
        launch(11,210);advance(2000);launch(11,211);advance(8700)
        check('riskText','Скоро бурст');check('riskOwner','Чёрный кот');noBadge();expect('foe_hail,foe_shot')
        assert(label('cdLine1Spell')=='')
    """),
    'voice mode uses generic warning and never guesses a name':({'foeParts':0,'voice':True}, """
        launch(11,201);launch(11,202);advance(24000)
        check('riskText','Скоро бурст');expect('voice_forecast')
        marker(11,11,91);advance(300);check('riskText','Усиление');check('burst1Who','Чёрный кот')
        assert(label('riskSecond')=='');expect('voice_forecast')
    """),
}
def run():
    for runtime in [Lua51,LuaRuntime]:
        for title,(saved,code) in CASES.items():
            r=load(runtime,saved=saved)
            try:
                r.execute(FIXTURE)
                r.execute(code)
                r.globals().clean()
                svg(r.globals().scene)
            except Exception:
                print('FAILED',runtime.__module__,title)
                raise
        # Reopen the packed code in a new VM with just the serialized config.
        r=load(runtime,saved={'profile':2,'cover':2,'scale':1,'def1':'ward'})
        r.execute(FIXTURE)
        r.execute("""openPool();typeQuery('берсерк');click('poolNone');picked(199);click('poolSave');click('close')""")
        saved=dict(r.globals().persisted.items())
        assert saved['foeParts']>1
        assert all(isinstance(v,(bool,float,int,str)) for v in saved.values())
        fresh=load(runtime,saved=saved)
        fresh.execute(FIXTURE)
        fresh.execute("""openPool();picked(199);click('poolTab4');typeQuery('берсерк');exactRows(0)
            click('poolClear');click('poolCancel');click('close');launch(11,91);advance(200);expect('')
            launch(11,94);advance(200);expect('foe_mania')""")
        assert saved['profile']==2 and saved['cover']==2 and saved['scale']==1 and saved['def1']=='ward'
        print('PASS',runtime.__module__,len(CASES),'pool and pair checks, plus cold restore')
if __name__=='__main__':run()
