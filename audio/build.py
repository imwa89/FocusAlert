from pathlib import Path
import array, math, random, wave, uuid, xml.etree.ElementTree as ET
from copy import deepcopy
from skill_names import recordings

root = Path(__file__).parent.resolve()
base = 'FocusAlertArena18'
names = ('focus', 'critical', 'switch', 'ward')
keys = names + tuple('voice_' + v for v in names) + ('forecast','voice_forecast','active','voice_active')
names += ('forecast','active')
spoken=tuple(t+'_'+c for t in ('male','female') for c in
    'team warrior paladin stalker priest druid mage necromancer psionic bard engineer warlock'.split())
spoken+=tuple(name for name,_,_ in recordings())
keys+=('cover',)+spoken
rate = 32000
(root/'build').mkdir(exist_ok=True)

def write(key, data, freq):
    a = array.array('h', (round(max(-1,min(1,k))*32767) for k in data))
    with wave.open(str(root/(key+'.wav')), 'wb') as dst:
        dst.setparams((1,2,freq,0,'NONE','not compressed'))
        dst.writeframes(a.tobytes())
    print(key, len(a), freq, round(len(a)/freq, 3), round(20*math.log10(max(map(abs,a))/32767),2), round(20*math.log10((sum(k*k for k in a)/len(a))**.5/32767),2))

for key in names+spoken:
    recording=root/('record_'+key+'.wav')
    final_name=key if key in spoken else 'voice_'+key
    if not recording.exists() and (root/(final_name+'.wav')).is_file():
        continue
    with wave.open(str(recording), 'rb') as f:
        assert f.getsampwidth()==2 and f.getnchannels()==1
        hz=f.getframerate()
        r=array.array('h',f.readframes(f.getnframes()))
    active=[j for j,s in enumerate(r) if abs(s)>80]
    r=r[max(0,active[0]-int(.026*hz)):active[-1]+int(.066*hz)]
    top=max(map(abs,r))
    processed=[]
    for j,u in enumerate(r):
        x=u/top
        env=min(1,j/(hz*.006),(len(r)-1-j)/(hz*.02))
        processed.append(.88*math.tanh(1.75*x)*env)
    if key in spoken:
        # Match perceived volume between short commands without clipping.
        rms=math.sqrt(sum(x*x for x in processed)/len(processed))
        gain=min(.90/max(map(abs,processed)),.165/rms)
        processed=[x*gain for x in processed]
    write(final_name,processed,hz)

random.seed(7921)
for key in names+('cover',):
    data=[0.0]*rate
    def beep(offset,duration,f0,f1,level,half=0.0,noise=.03,bright=.15):
        start=round(offset*rate)
        n=round(duration*rate)
        phase=0.
        last=0.
        for i in range(n):
            t=i/rate
            x=t/duration
            hz=f0*(f1/f0)**(x**.7)
            phase+=2*math.pi*hz/rate
            a=min(1,t/.004)
            body=((1-x)**1.25)*(.48+.52*math.exp(-t*14))
            e=a*body
            glass=bright*math.exp(-t*24)*math.sin(phase*2.35)
            last=.74*last+.26*random.uniform(-1,1)
            wavelet=math.sin(phase)+half*math.sin(phase*.5)+glass+noise*last
            data[i+start]+=e*level*wavelet
    if key=='focus':
        beep(0,.14,800,1020,.75,.19)
        beep(.097,.245,1130,1380,.92,.19)
    elif key=='critical':
        for off in (0,.091,.182):
            beep(off,.155,1440,840,.88,.36,.15,.19)
            beep(off,.143,265,90,.32,.11)
    elif key=='switch':
        beep(0,.12,1430,410,.86,.06,.22)
        beep(.062,.178,505,1270,.92,.12,.17)
    elif key=='forecast':
        beep(0,.285,470,1310,.78,.26,.04,.18)
        beep(.132,.195,685,1700,.45,.12,.05,.22)
    elif key=='active':
        for off in (0,.136):
            beep(off,.166,1520,1150,.84,.13,.08,.28)
            beep(off,.17,564,345,.65,.31,.06,.1)
    elif key=='cover':
        # A low metallic impact followed by a bright, softer ping.
        beep(0,.122,590,350,.64,.27,.11,.25)
        beep(.009,.17,1020,970,.50,.23,.04,.12)
        beep(.096,.31,1320,1290,.68,.18,.02,.22)
        beep(.096,.31,667,640,.37,.14,.02,.25)
    else:
        beep(0,.365,1090,442,.78,.28,.19,.3)
        beep(.07,.364,1095,442,.31,.16,.17,.2)
    end=max(k for k,y in enumerate(data) if abs(y)>.0001)
    gain=(.61 if key=='critical' else .51)/max(map(abs,data))
    write(key,[s*gain for s in data[:end+160]],rate)

def guid():
    return '{'+str(uuid.uuid4())+'}'
src=ET.parse(r'C:\Program Files (x86)\FMOD SoundSystem\FMOD Designer\examples\examples.fdp').getroot()
out=ET.Element('project')
def sub(p,n,v):
    el=ET.SubElement(p,n)
    el.text=str(v)
    return el
for k,v in dict(name=base,guid=guid(),version=4,eventgroup_nextid=1,soundbank_nextid=1,sounddef_nextid=len(keys),build_project=1,build_headerfile=0,build_banklists=1,build_programmerreport=0,build_applytemplate=0,build_continue_on_error=0,currentbank=base,currentlanguage='default',primarylanguage='default',language='default',templatefilename='',templatefileopen=0).items():
    sub(out,k,v)
folder=ET.SubElement(out,'sounddeffolder')
sub(folder,'name','master')
sub(folder,'guid',guid())
sub(folder,'open',0)
sd=ET.SubElement(folder,'sounddeffolder')
sub(sd,'name','__simpleevent_sounddef__')
sub(sd,'guid',guid())
sub(sd,'open',0)
group=ET.SubElement(out,'eventgroup')
for k,v in dict(name=base,guid=guid(),eventgroup_nextid=0,event_nextid=len(keys),open=1,notes='').items():
    sub(group,k,v)
bank=ET.SubElement(out,'soundbank')
for k,v in dict(name=base,guid=guid(),load_into_rsx=0,disable_seeking=0,enable_syncpoints=1,hasbuiltwithsyncpoints=0,_PC_banktype='Sample',notes='').items():
    sub(bank,k,v)
for i,key in enumerate(keys):
    fname=key+'.wav'
    with wave.open(str(root/fname),'rb') as f:
        hz=str(f.getframerate())
    asset='/__simpleevent_sounddef__/'+key+'_'+str(i)
    snd=deepcopy(next(e for e in src.findall('.//sounddef') if e.findtext('name').endswith('SimpleEvent_3')))
    snd.find('name').text=asset
    snd.find('guid').text=guid()
    snd.find('waveform/filename').text=fname
    snd.find('waveform/soundbankname').text=base
    sd.append(snd)
    evt=deepcopy(src.find('.//simpleevent'))
    evt.find('event/name').text=key
    evt.find('event/guid').text=guid()
    evt.find('event/layer/sound/name').text=asset
    evt.find('bankname').text=base
    evt.find('_PC_fixedsamplerate').text=hz
    group.append(evt)
    wav=deepcopy(src.find('soundbank/waveform'))
    wav.find('filename').text=fname
    wav.find('guid').text=guid()
    wav.find('deffreq').text=hz
    wav.find('_PC_fixedsamplerate').text=hz
    bank.append(wav)
for k,v in dict(_PC_format='VORBIS',_PC_quality=67,_PC_forcesoftware=1,_PC_maxstreams=10).items():
    sub(bank,k,v)
for k,v in dict(notes='',currentplatform='PC',_PC_encryptionkey='',_PC_builddirectory='build',_PC_audiosourcedirectory='',_PC_prebuildcommands='',_PC_postbuildcommands='',_PC_buildinteractivemusic='No',presavecommands='',postsavecommands='').items():
    sub(out,k,v)
for n in out.iter():
    if len(n): n.text='\n'
    n.tail='\n'
if (root/(base+'.fdp')).exists():
    old=ET.parse(root/(base+'.fdp')).getroot()
    for path in ('.','sounddeffolder','sounddeffolder/sounddeffolder','eventgroup','soundbank'):
        out.find(path).find('guid').text=old.find(path).findtext('guid')
    for path in ('.//sounddef','.//simpleevent/event','.//soundbank/waveform'):
        for orig,renew in zip(old.findall(path),out.findall(path)):
            if orig.findtext('name')==renew.findtext('name') and orig.findtext('filename')==renew.findtext('filename'):
                renew.find('guid').text=orig.findtext('guid')
ET.ElementTree(out).write(root/(base+'.fdp'),encoding='utf-8',xml_declaration=False,short_empty_elements=False)
