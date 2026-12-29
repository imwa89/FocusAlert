"""Audit levels of clean source recordings and make voice previews."""
from pathlib import Path
import math, wave, array, struct, zipfile, zlib
from xml.etree import ElementTree as ET
from skill_names import recordings
d=Path(__file__).absolute().parent
def read(k, hz):
    with wave.open(str(d/(k+'.wav')),'rb') as f:
        assert f.getframerate()==hz and f.getsampwidth()==2 and f.getnchannels()==1
        data=f.readframes(f.getnframes())
        m=array.array('h',data)
        assert (.20 if hz==32000 else .3) < len(m)/hz < 2.5, k
        assert max(map(abs,m))<31000
        assert .07<math.sqrt(sum(i*i for i in m)/len(m))/32768<.24
        return data
def write(dst,keys):
    with wave.open(str(dst),'wb') as f:
        f.setparams((1,2,22050,0,'NONE','not compressed'))
        for key in keys:
            f.writeframes(read(key,22050))
            f.writeframes(bytes(2*4500))
def check_bank():
    """Verify every clip in the actual 18.0 bank, not only the FMOD event strings."""
    pak=d.parent/'FocusAlert.pak'
    prefix='Mods/Addons/FocusAlert/Sounds/'
    with zipfile.ZipFile(pak) as archive:
        catalog=ET.fromstring(archive.read(prefix+'Sounds.xdb'))
        blob=zlib.decompress(archive.read(prefix+'FocusAlertArena18.bsb'))
    assert struct.unpack_from('<I',blob)[0]==len(blob)-4
    data=blob[4:]
    magic,version,count,headers,strings,pcm,codec=struct.unpack_from('<4s6I',data)
    assert (magic,version,codec)==(b'FSB5',1,15)
    pos=60
    names=pos+headers
    audio=names+strings
    assert audio+pcm==len(data)
    keys=set()
    previous=-1
    for i in range(count):
        adr=names+struct.unpack_from('<I',data,names+4*i)[0]
        assert names+4*count<=adr<audio
        key=data[adr:data.index(b'\0',adr,audio)].decode('ascii')
        assert key not in keys and key.replace('_','').isalnum()
        keys.add(key)
        info=struct.unpack_from('<Q',data,pos)[0]
        pos+=8
        offset=((info>>6)&0xfffffff)*16
        assert previous<offset<pcm
        previous=offset
        with wave.open(str(d/(key+'.wav')),'rb') as src:
            assert src.getnchannels()==1 and not (info & 32)
            assert src.getframerate()=={5:22050,7:32000}[(info>>1)&15],key
            assert src.getnframes()==info>>34,key
        more=info&1
        while more:
            tag=struct.unpack_from('<I',data,pos)[0]
            pos+=4+((tag>>1)&0xffffff)
            more=tag&1
        assert pos<=names
    assert pos==names
    assert keys=={x.findtext('name') for x in catalog.findall('Items/Item')}
    project=ET.parse(d/'FocusAlertArena18.fdp')
    files={item.findtext('name'):item.findtext('waveform/filename') for item in project.findall('.//sounddef')}
    linked={e.findtext('event/name'):files[e.findtext('event/layer/sound/name')] for e in project.findall('.//simpleevent')}
    assert linked=={key:key+'.wav' for key in keys}
    print('Packed FSB5 names, samples, rates and event mapping OK',count)
if __name__=="__main__":
    if (d.parent/'FocusAlert.pak').is_file():
        check_bank()
    for key in ('male','female'):
        items=[key+'_'+k for k in 'team priest warrior paladin mage bard druid engineer warlock stalker necromancer psionic'.split()]
        write(d/('record_audit_'+key+'.wav'),items)
    for plain in 'active critical focus forecast switch ward'.split():
        read('voice_'+plain,22050)
        read(plain,32000)
    read('cover',32000)
    for k,_,_ in recordings():
        read(k,22050)
    write(d.parent/'ability_preview.wav',['foe_berserk','foe_dark','foe_hunt','foe_storm','foe_mania','foe_psy'])
    write(d.parent/'voice_preview.wav',['male_priest','male_warrior','male_team','female_priest','female_warrior','female_team'])
    print("Audio assets OK")
