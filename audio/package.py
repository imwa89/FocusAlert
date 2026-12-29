from pathlib import Path
from xml.etree import ElementTree as ET
import re, shutil, struct, zlib
from skill_names import recordings

root=Path(__file__).parent.resolve()
build=root/'build'
out=root/'Ready'/'Sounds'
base='FocusAlertArena18'
names=('focus','critical','switch','ward')
keys=names+tuple('voice_'+k for k in names)+('forecast','voice_forecast','active','voice_active')
keys+=('cover',)+tuple(t+'_'+c for t in ('male','female') for c in
    'team warrior paladin stalker priest druid mage necromancer psionic bard engineer warlock'.split())
keys+=tuple(name for name,_,_ in recordings())
report=(build/(base+'.txt')).read_text()
lines=re.findall(r'^Name\s*:\s*/'+base+r'/(\w+)\s*$',report,re.M)
assert tuple(lines)==keys,lines
for ext,n in (('ev',16),('sb',4)):
    game=build/(base+'.b'+ext)
    stream=zlib.decompress(game.read_bytes())
    source=(build/(base+'.f'+ext)).read_bytes()
    assert stream[n:]==source
    if ext=='ev':
        assert struct.unpack_from('<I',stream,4)[0]==len(stream)-8
    else:
        assert struct.unpack_from('<I',stream,0)[0]==len(source)
    if ext=='sb':
        assert source[:4]==b'FSB5'
        assert struct.unpack_from('<I',source,8)[0]==len(keys)
        assert len(source)<4*1024*1024
        assert all(k.encode('ascii') in source for k in keys)
    else:
        assert source[:4]==b'RIFF' and source[8:12]==b'FEV '
        assert base.encode('ascii') in source
        assert all(k.encode('ascii') in source for k in keys)
    shutil.copyfile(game,out/game.name)

def element(parent,key,text):
    child=ET.SubElement(parent,key)
    child.text=text
    return child
def save(tree,fn):
    ET.indent(tree,space='  ')
    ET.ElementTree(tree).write(out/fn,encoding='utf-8',xml_declaration=True)
    ET.parse(out/fn)

project=ET.Element('FMODProject')
ET.SubElement(project,'fmodProject',href=base+'.bev')
ET.SubElement(ET.SubElement(project,'fmodBanks'),'Item',href=base+'.bsb')
events=ET.SubElement(project,'eventsInfo')
sounds=ET.Element('UIRelatedSounds')
items=ET.SubElement(sounds,'Items')
for key in keys:
    event=ET.SubElement(events,'Item')
    element(event,'eventName','/'+base+'/'+key)
    element(ET.SubElement(event,'bankNames'),'Item',base+'.bsb')
    item=ET.SubElement(items,'Item')
    element(item,'name',key)
    resource=ET.SubElement(item,'resource')
    ET.SubElement(resource,'project',href=base+'.xdb')
    element(resource,'name',base+'/'+key)
save(project,base+'.xdb')
save(sounds,'Sounds.xdb')
for doc in (project,sounds):
    for node in doc.iter():
        if 'href' in node.attrib:
            assert (out/node.get('href')).is_file()
assert [it.findtext('resource/name') for it in items]==[it.findtext('eventName')[1:] for it in events]
print('OK',len(keys),'event IDs, FEV & FSB streams, XML names and all references.')
