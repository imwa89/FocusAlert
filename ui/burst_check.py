"""Replay burst badge events through the packaged add-on, using the 18.0 test client.

Run python work/ui/burst_check.py [path/to/FocusAlert.pak]. Tests inspect only
the public widgets and persisted settings; each scenario starts a fresh client.
"""
import sys
from pathlib import Path
from battle_check import load, Lua51, LuaRuntime, base


FIXTURE = """
local titles={[701]='Берсерк',[702]='Штормовая стрела',[703]='Пожиратель искр',
              [704]='Неизвестный эффект'}
spellLib.GetDescription=function(id)
    if titles[id] then return {name=ws(titles[id])} end
end
spellLib.GetCurrentValues=function(id)
    if titles[id] then return {predictedCooldown=10000} end
end
function watch(...)
    nearby={...}
    advance(1400)
    assert(focusTarget==nil,'the test requires no selected target')
end
function launch(id,spell,result)
    emit('EVENT_ACTION_RESULT_SPECIAL_SPELL',
         {unitId=id,spellId=spell,sysId=result or 'ENUM_ACTION_RESULT_SPECIAL_LAUNCHED'})
end
function absent()
    for i=1,2 do
        for _,part in ipairs({'Who','Skill','Time'}) do
            local key='burst'..i..part
            assert(label(key)=='','stale badge '..key..' / '..label(key))
        end
    end
end
function timerValue(slot)
    local str=label('burst'..slot..'Time')
    local whole,frac=str:match('(%d+),(%d)')
    assert(whole and frac,'missing comma timer / '..str)
    return tonumber(whole)*10+tonumber(frac)
end
function badgePair()
    local a,b=label('burst1Who'),label('burst2Who')
    assert(a~='' and b~='' and a~=b,'two distinct attackers required / '..a..' / '..b)
    return {[a]=true,[b]=true}
end
"""

CASES = {
    'confirmed launch upgraded to a real effect, then dispelled': """
        watch(11)
        launch(11,701)
        advance(200)
        check('burst1Tag','НАЖАЛ')
        buff(11,101,'Берсерк',true,7000)
        advance(200)
        check('burst1Tag','БУРСТ')
        assert(timerValue(1)>60)
        buff(11,101,nil)
        advance(200)
        absent()
        check('cdLine1Spell','Берсерк')
    """,
    'active effect changed to zero remaining time': """
        watch(11)
        buff(11,101,'Мания',true,14000)
        advance(300)
        check('burst1Tag','БУРСТ')
        buff(11,101,'Мания',true,0)
        advance(300)
        absent()
    """,
    'strong before secondary, aliases and clear on zone': """
        watch(11)
        buff(11,101,'Темная мощь',true,3700)
        buff(11,102,'Превосходство',true,17000)
        advance(300)
        check('burst1Skill','Тёмная мощь')
        check('burst1Tag','БУРСТ')
        buff(11,101,nil)
        advance(300)
        check('burst1Tag','БАФ')
        check('burst1Skill','Превосходство')
        nearby={}
        emit("EVENT_AVATAR_ZONE_CHANGED")
        advance(200)
        absent()
    """,
    'many spectators cannot trigger a cooldown cluster': """
        watch(11,12,13,14)
        launch(11,702)
        launch(11,703)
        advance(6200)
        assert(label('riskText')=='')
        absent()
    """,
    'badge coordinates, click-through and widget reuse': """
        watch(11,12)
        buff(11,101,'Берсерк',true,140000)
        buff(12,102,'Мания',true,135000)
        advance(500)
        for i=1,3 do
            click('settings'); click('scale'); click('close')
            local edge=widget('burst1Edge')
            assert(edge.parent==mainForm and edge.shown)
            assert(math.abs(edge.place.posX+edge.place.sizeX/2-960)<1)
            for _,w in ipairs(scene) do
                if w.shown and w.name:find('FA_burst',1,true) then
                    assert(w.kind=='FARim' or w.kind=='FALabel' or w.kind=='FAFlat')
                    assert(w.place.posX>=0 and w.place.posY>=0 and w.place.posX+w.place.sizeX<=1920 and w.place.posY+w.place.sizeY<=1080)
                end
            end
        end
        local n=#scene
        advance(100000)
        badgePair()
        assert(#scene==n,'widget leak')
    """,
    'nearby effect, countdown, removal': """
        watch(11)
        absent()
        buff(11,101,'Берсерк',true,5800)
        advance(400)
        check('burst1Who','Чёрный кот')
        check('burst1Skill','Берсерк')
        assert(label('burst2Who')=='')
        local first=timerValue(1)
        assert(first>0 and first<=58,'timer must reflect the actual remaining duration')
        advance(700)
        assert(timerValue(1)<first,'effect timer is frozen')
        buff(11,101,nil)
        advance(400)
        absent()
    """,
    'pre-existing effect and target death': """
        buff(11,101,'Берсерк',true,10000)
        watch(11)
        check('burst1Who','Чёрный кот')
        check('burst1Skill','Берсерк')
        timerValue(1)
        units[11].hp=0
        advance(1400)
        absent()
    """,
    'effect expires without removal notification': """
        watch(11)
        buff(11,104,'Берсерк',true,1200)
        advance(400)
        check('burst1Skill','Берсерк')
        advance(1400)
        absent()
    """,
    'exclude unknown, negative, allied and nonplayer effects': """
        watch(11,12,2,6,20)
        buff(11,101,'Берсерк',false,12000)
        buff(12,102,'Неизвестный эффект',true,12000)
        buff(2,103,'Берсерк',true,12000)
        buff(6,104,'Берсерк',true,12000)
        buff(20,105,'Берсерк',true,12000)
        advance(1400)
        absent()
    """,
    'one row per attacker, two rows maximum': """
        watch(11,12,13)
        buff(11,101,'Берсерк',true,9800)
        buff(11,102,'Мания',true,8200)
        advance(400)
        check('burst1Who','Чёрный кот')
        assert(label('burst2Who')=='','duplicate attacker in second row')
        buff(12,103,'Берсерк',true,7500)
        advance(400)
        local pair=badgePair()
        assert(pair['Чёрный кот'] and pair['Лёд'],'expected both nearby players')
        timerValue(1);timerValue(2)
        buff(13,104,'Берсерк',true,8800)
        advance(400)
        badgePair()
        assert(label('burst3Who')=='','unexpected third row')
        buff(11,101,nil);buff(11,102,nil)
        advance(400)
        pair=badgePair()
        assert(pair['Лёд'] and pair['Астрал'],'remaining enemies must fill both slots')
    """,
    'confirmed launch without a buff has a short untimed badge': """
        watch(11)
        launch(11,701,'ENUM_ACTION_RESULT_SPECIAL_INTERRUPTED')
        advance(400)
        absent()
        launch(11,701)
        advance(400)
        check('burst1Who','Чёрный кот')
        check('burst1Skill','Берсерк')
        assert(label('burst1Time')=='','no inferred duration for a launch')
        advance(1200)
        check('burst1Skill','Берсерк')
        advance(800)
        absent()
        advance(7000)
        absent()
    """,
    'two estimated attack cooldowns never count as an active buff': """
        watch(11,12)
        launch(11,702)
        launch(11,703)
        advance(6300)
        assert(label('riskText')~='','test requires a real cooldown forecast')
        absent()
        advance(3700)
        absent()
    """,
    'badge setting independent of live information': """
        watch(11)
        buff(11,101,'Берсерк',true,15000)
        advance(400)
        check('burst1Skill','Берсерк')
        click('settings');click('badge')
        assert(persisted.badge==false and persisted.predict==true,'badge toggle changed predictor')
        click('close')
        advance(400)
        absent()
        hit(11,1,80);hit(12,1,80);advance(400)
        check('alert','Фокус на тебе')
        assert(label('riskText')~='','badge off must leave the forecast available')
        absent()
        click('settings');click('badge');click('close')
        assert(persisted.badge==true and persisted.predict==true)
        advance(400)
        check('burst1Skill','Берсерк')
    """,
}


def run(path=base.parent/'FocusAlert.pak'):
    for runtime in (Lua51, LuaRuntime):
        for name, scenario in CASES.items():
            r = load(runtime, path)
            r.execute(FIXTURE)
            try:
                r.execute(scenario)
                r.globals().clean()
            except Exception:
                print("FAILED",runtime.__module__,name,flush=True)
                raise
            print("PASS",runtime.__module__,name)


if __name__ == '__main__':
    run(*[Path(p) for p in sys.argv[1:]])
