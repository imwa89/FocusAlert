"""Build the RU add-on from UTF-8 modules. Python 3.10+, standard library."""
from pathlib import Path
from xml.etree import ElementTree as ET
import re,zipfile,zlib,struct
from audio import skill_names
root=Path(__file__).resolve().parent
path=root/'FocusAlert.pak'
prefix='Mods/Addons/FocusAlert/'
def assemble():
    blocks=['-- FocusAlert 1.4.1, RU 18.0 / CP1251. Single private chunk.',
            'local FAEngine, FAEffects, FAUI, FAThreats']
    for name in ['combat/Engine.lua','combat/Effects.lua','combat/Threats.lua','ui/Ready/Scripts/UI.lua']:
        blocks+=['do -- '+name, (root/name).read_text(encoding="utf-8-sig"),'end']
    for name in ['core/Runtime.lua','core/VoiceList.lua','core/Names.lua','core/Cover.lua','core/Forecast.lua','core/Presenter.lua']:
        if name=='core/VoiceList.lua':blocks.append(skill_names.lua())
        blocks += [(root/name).read_text(encoding="utf-8-sig")]
    return '\r\n'.join('\n'.join(blocks).splitlines())+'\r\n'
def package():
    t={}
    for folder in ['ui/Ready/Widgets','audio/Ready/Sounds']:
        d=root/folder
        for f in d.rglob('*'):
            if f.is_file() and f.suffix in ('.xdb','.txt','.bin','.bsb','.bev'):
                t[f.relative_to(d.parent).as_posix()]=f.read_bytes()
    t["Scripts/FocusAlert.lua"]=assemble().encode('cp1251')
    t["Name.txt"]='FocusAlert'.encode('utf-16')
    t["Description.txt"]='Выбор озвучки вражеских умений, подсказки для защиты союзников, фокус, бурст и КД в PvP. Откройте настройки и выберите «Список озвучки».'.encode('utf-16')
    t['AddonDesc.(UIAddon).xdb']=b'''<?xml version="1.0" encoding="UTF-8"?>
<UIAddon>
  <Name>FocusAlert</Name>
  <AutoStart>true</AutoStart>
  <Form href="Widgets/Form.xdb#xpointer(/WidgetForm)"/>
  <widgetGroups><Item><groupName>FocusAlertEditor</groupName><widgets href="Widgets/VoiceWidgets.xdb"/></Item></widgetGroups>
  <styleSheets><Item href="Widgets/VoiceStyles.xdb"/></styleSheets>
  <ScriptFileRefs><Item href="Scripts/FocusAlert.lua"/></ScriptFileRefs>
  <soundsGroups><Item><groupName>FocusAlert</groupName><sounds href="Sounds/Sounds.xdb"/></Item></soundsGroups>
  <userAddonInfo>
    <name href="Name.txt"/>
    <description href="Description.txt"/>
    <author>FocusAlert</author>
    <version>1.4.1</version>
    <apiVersion>18000000</apiVersion>
    <useCommonScripts>false</useCommonScripts>
  </userAddonInfo>
  <localizedNameFileRef href="Name.txt"/>
  <localizedDescFileRef href="Description.txt"/>
</UIAddon>
'''
    with zipfile.ZipFile(path,'w') as f:
        for name,content in sorted(t.items()):
            info=zipfile.ZipInfo(prefix+name,(2026,12,29,0,0,0))
            info.create_system=0
            info.external_attr=0x20
            f.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return path
def verify():
    from posixpath import normpath,join,dirname
    with zipfile.ZipFile(path) as f:
        assert not f.testzip()
        assert all(n.startswith(prefix) for n in f.namelist())
        assert len(set(n.lower() for n in f.namelist()))==len(f.namelist())
        contents={n[len(prefix):]: f.read(n) for n in f.namelist()}
    seen=set()
    def visit(name):
        if name in seen:return
        seen.add(name)
        data=contents[name]
        if name.endswith('.txt'):
            assert data.startswith(b'\xff\xfe');data.decode('utf-16')
        if not name.endswith('.xdb'):return
        x=ET.fromstring(data)
        for tag in x.iter():
            ref=tag.get('href')
            if not ref:continue
            key,_,pointer=ref.partition('#')
            key=normpath(join(dirname(name),key))
            assert key in contents,(name,key)
            if pointer:assert pointer==f'xpointer(/{ET.fromstring(contents[key]).tag})'
            visit(key)
        if x.tag=='UITexture':
            data=contents[normpath(join(dirname(name),x.find('binaryFile').attrib['href']))]
            assert len(data)==int(x.findtext('binaryFileSize'))
            raw=zlib.decompress(data)
            expected=int(x.findtext("width"))*int(x.findtext("height"))
            assert struct.unpack_from('<II',raw)==(0,expected) and len(raw)==8+expected
    visit('AddonDesc.(UIAddon).xdb')
    assert set(contents)==seen,set(contents)-seen
    desc=ET.fromstring(contents['AddonDesc.(UIAddon).xdb'])
    editor=desc.find("widgetGroups/Item")
    assert editor.findtext("groupName")=="FocusAlertEditor"
    group=ET.fromstring(contents[editor.find("widgets").attrib["href"]])
    assert group.tag=="UIRelatedWidgets"
    entry=group.find("items/Item")
    assert entry.findtext("name")=="Search"
    edit=ET.fromstring(contents["Widgets/"+entry.find("widget").attrib["href"]])
    assert edit.tag=="WidgetEditLine" and edit.findtext("ReactionChanged")=="FA_SearchChanged"
    styles=ET.fromstring(contents[desc.find("styleSheets/Item").attrib["href"]])
    classes={item.findtext("Name") for item in styles.findall("Selectors/Item")}
    assert {edit.findtext("globalClassName"),edit.findtext("selectionClassName")}<=classes
    templates=ET.fromstring(contents['Widgets/Templates.xdb'])
    children={ET.fromstring(contents['Widgets/'+w.get('href').split('#')[0]]).findtext('Name')
              for w in templates.findall('Children/Item')}
    assert 'FAQuery' not in children
    assert {'FARoot','FAFlat','FARim','FATarget','FADials','FAHandle','FAButton','FALabel','FAShield','FACheck','FAListen'}<=children
    keys=set()
    for entry in ET.fromstring(contents['Sounds/Sounds.xdb']).findall('Items/Item'):
        keys.add(entry.findtext("name"))
        project=ET.fromstring(contents['Sounds/'+entry.find('resource/project').attrib['href']])
        assert '/'+entry.findtext('resource/name') in [i.text for i in project.findall('eventsInfo/Item/eventName')]
    original={p+s for p in ('voice_','') for s in ('focus','switch','critical','ward','forecast','active')}
    voices={p+s for p in ('male_','female_') for s in 'team warrior paladin stalker priest druid mage necromancer psionic bard engineer warlock'.split()}
    cues={key for key,_,_ in skill_names.recordings()}
    assert keys==original|voices|{'cover'}|cues
    fold=lambda s:s.lower().replace("ё","е")
    threats=re.findall(r'\["([^"]+)"\]\s*=',(root/'combat/Threats.lua').read_text(encoding="utf-8"))
    assert set(map(fold,threats))<=set(map(fold,skill_names.ENEMY.values()))
    assert 'кровопускание' not in {fold(text) for _,_,text in skill_names.recordings()}
    bank=zlib.decompress(contents['Sounds/FocusAlertArena18.bsb'])
    ev=zlib.decompress(contents['Sounds/FocusAlertArena18.bev'])
    assert bank[4:8]==b'FSB5' and struct.unpack_from('<I',bank,12)[0]==len(keys)
    assert ev[16:20]==b'RIFF' and ev[24:28]==b'FEV '
    assert all(k.encode('ascii') in bank and k.encode('ascii') in ev for k in keys)
    assert contents['Scripts/FocusAlert.lua'].decode('cp1251')==assemble()
    print('PAK verified:',len(seen),'entries,',sum(n.endswith('.xdb') for n in seen),'XDB,',len(keys),'FMOD events,',path.stat().st_size,'bytes')
if __name__=='__main__':
    package()
    verify()
