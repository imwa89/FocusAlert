"""Build and run all offline tests. Python 3.10+ and lupa required."""
import argparse, sys, subprocess
from pathlib import Path
import build
root=Path(__file__).parent.resolve()
sys.path.insert(0,str(root/'combat/lib'))
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as JIT

def run():
    args=argparse.ArgumentParser()
    args.add_argument("--docs", type=Path, help="Local 18.0 ModdingDocuments/LuaApi directory")
    docs=args.parse_args().docs
    build.package()
    build.verify()
    subprocess.run([sys.executable,str(root/'audio'/'check.py')],check=True)
    for runtime in (Lua51,JIT):
        r=runtime(encoding="cp1251")
        for name in ['Engine','Effects']:
            r.execute((root/'combat'/(name+'.lua')).read_text(encoding="utf-8-sig"))
            result=r.execute((root/'combat'/(name+'Tests.lua')).read_text(encoding="utf-8-sig"))
            print("PASS",runtime.__module__,name,result,flush=True)
    for file in ('emulate','demo_check','battle_check','cooldown_check','burst_check','cover_check','names_check','pool_check','stress_check'):
        subprocess.run([sys.executable,str(root/'ui'/(file+'.py'))],check=True)
    if docs is None and (root/"docs"/"ModdingDocuments"/"LuaApi").is_dir():
        docs=root/"docs"/"ModdingDocuments"/"LuaApi"
    if docs:
        subprocess.run([sys.executable,str(root/'combat'/'check_api.py'),'--docs',str(docs)],check=True)
    else:
        print("API audit skipped. Specify --docs with the local LuaApi path.")
    print("PASS offline suite")
if __name__=="__main__":
    run()
