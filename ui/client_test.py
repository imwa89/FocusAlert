"""Run the exact packaged Lua on the LuaJIT binary supplied with Allods SDK.
The client API remains a deterministic stub. No files are installed in the game."""
from pathlib import Path
import tempfile,subprocess,sys,zipfile
from xml.etree import ElementTree as ET
from battle_check import CLIENT,CASES as combat
from cover_check import FIXTURE,CASES as cover
from burst_check import FIXTURE as foe, CASES as burst
from names_check import FIXTURE as abilities, CASES as speech
from pool_check import FIXTURE as pool_setup, CASES as pool
from emulate import base, MOCK, resources

def lua(obj):
    if isinstance(obj,dict):
        return "{"+",".join('['+lua(k)+']='+lua(v) for k,v in obj.items())+"}"
    if isinstance(obj,str):
        return '"'+obj.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(obj,bool):
        return str(obj).lower()
    return str(obj)
def run(exe):
    exe=Path(exe).resolve(strict=True)
    tests=[(title,{},foe+'\n'+code) for title,code in burst.items()]
    tests+=[(title,{'voice':True,'sound':False,'profile':2} if title=='saved config' else {},code) for title,code in combat.items()]
    tests+=[(title,saved,FIXTURE+'\n'+code) for title,(saved,code) in cover.items()]
    tests+=[(title,saved,abilities+'\n'+code) for title,(saved,code) in speech.items()]
    tests+=[(title,saved,pool_setup+'\n'+code) for title,(saved,code) in pool.items()]
    with tempfile.TemporaryDirectory(dir=base.parent) as temp:
        path=Path(temp)
        with zipfile.ZipFile(base.parent/'FocusAlert.pak') as z:
            folder='Mods/Addons/FocusAlert/'
            (path/'addon.lua').write_bytes(z.read(folder+'Scripts/FocusAlert.lua'))
            keys=ET.fromstring(z.read(folder+'Sounds/Sounds.xdb')).findall('Items/Item')
        fixture='_known='+lua({k:True for k in sorted(resources())})+'\nsoundNames='+lua({e.findtext('name'):True for e in keys})+'\n'+MOCK+'\n'+CLIENT
        (path/'mock.lua').write_bytes(fixture.encode('cp1251'))
        statements=['local addon=assert(loadfile("addon.lua"))','local init=assert(loadfile("mock.lua"))']
        for title,saved,script in tests:
            statements+=['do','local env=setmetatable({initial='+lua(saved)+'},{__index=_G})',
                'setfenv(init,env)();setfenv(addon,env)();env.clean()',
                'local case=assert(loadstring([==['+script+']==],'+lua(title)+'))',
                'setfenv(case,env)();env.clean()','end']
        statements+=['print(jit.version,"SDK replay: '+str(len(tests))+' passed")']
        (path/'cases.lua').write_bytes('\n'.join(statements).encode('cp1251'))
        subprocess.run([str(exe),'cases.lua'],cwd=path,check=True)
if __name__=="__main__":
    run(sys.argv[1] if len(sys.argv)>1 else base.parent/'docs/ModdingDocuments/LuaCompiler/luajit.exe')
