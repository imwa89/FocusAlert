from emulate import base,MOCK,resources,export,svg
import zipfile
from lupa.luajit21 import LuaRuntime

def load():
    r=LuaRuntime(encoding="cp1251")
    g=r.globals()
    g._known=r.table_from({t:True for t in resources()})
    r.execute(MOCK)
    r.execute('''
    errors={}
    now=1000
    common.GetAbsTimeMs=function() return now end
    common.LogInfo=function(tag,msg) if not msg:find("API") then errors[#errors+1]=msg end end
    common.DelayedCall=function(delay,cb) tick=cb end
    common.IsSoundEnabled=function() return false end
    common.GetApiVersion=function() return 18000000 end
    userMods.GetGlobalConfigSection=function() return {} end
    userMods.SetGlobalConfigSection=function(key,c) persisted=c end
    object={IsExist=function() return false end}
    avatar={IsExist=function() return false end,GetId=function() error("too early") end}
    function click(key)
        local b
        local name="FA_"..key
        for i,v in ipairs(scene) do if v.name==name then b=v end end
        assert(b and b.shown,"inaccessible "..key)
        events.FA_Button({widget=b,sender=name})
        tick()
    end
    ''')
    with zipfile.ZipFile(base.parent/'FocusAlert.pak') as z:
        r.execute(z.read('Mods/Addons/FocusAlert/Scripts/FocusAlert.lua'))
    return r

if __name__=="__main__":
    r=load()
    g=r.globals()
    assert len(g.errors)==0, list(g.errors.values())
    g.click('settings')
    export(g.scene,'prefs')
    g.click('demo')
    for i in range(5):
        g.now=1000+i*2600
        g.tick()
        export(g.scene,f'demo{i+1}')
        assert bool(svg(g.scene, f'burst{i+1}','burst'))==(i in (2,3))
        assert bool(svg(g.scene, f'cover{i+1}','assist'))==(i==0)
    g.now=15000
    g.tick()
    assert g.scene[1].place.sizeX==144
    g.click('settings')
    g.click('stats')
    export(g.scene,'emptyReport')
    g.click('settings')
    for scale in [3,1,2]:
        g.click('scale')
        assert g.persisted.scale==scale
        for key in ['voice','team','detail','sound','compact','autoHide','profile','sensitivity','badge']:
            g.click(key)
        svg(g.scene)
    g.click('reset')
    assert g.persisted.scale==2 and g.persisted.sound and g.persisted.team
    g.click('close')
    assert len(g.errors)==0, list(g.errors.values())
    print(g.jit.version,'loaded assembled CP1251 PAK, demo, settings, reset and reports OK')
