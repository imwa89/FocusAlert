-- HUD, notifications and battle report. A demo never feeds the live accumulator.
local function isTeam() return cfg.team and cfg.profile~=4 end
local function sensitivity()
    return ({1.08,1.0,0.78,1,1})[cfg.profile]*({0.8,1,1.23})[cfg.sensitivity]
end
local function rowTag(u, r)
    if u.hp<=0 then return "Погиб" end
    if u.cc then return "Контроль" end
    if u.immune then return "Неуязвим" end
    if u.shielded then return "Щит "..number(u.absorb).."%" end
    if u.ward>0 then return "Щит "..tenths(u.ward) end
    if u.protected then return "Защита" end
    if r.level==3 and r.count<2 then return "Опасно" end
    return ""
end
local function track(id, u, r, now)
    local stats=FA.stats
    local personal=id==FA.me
    local focused=(r.level>=2 and r.focused==true)
    local newly = r.from~=nil and r.from~=u.moved
    local critical = r.level==3
    local fading = u.ward>0 and u.ward<=1100 and not u.immune and not u.shielded and r.level>=1
    local cue
    if personal then
        local dt=math.min(250, math.max(0,now-FA.lastTick))
        if u.wasFocus then
            stats.focused=stats.focused+dt
            if u.exposed then stats.exposed=stats.exposed+dt end
        end
        if focused and not u.wasFocus then
            stats.episodes=stats.episodes+1
            u.focusAt,u.reacted=now,u.protected
        end
        if focused and not u.reacted and u.protected and u.focusAt then
            stats.reactions=stats.reactions+1
            stats.reaction=stats.reaction+(now-u.focusAt)
            u.reacted=true
        end
        stats.peak=math.max(stats.peak,r.pct)
        stats.maxEnemies=math.max(stats.maxEnemies,r.count)
    end
    if newly then stats.changes=stats.changes+1 end
    if critical and not u.wasCritical then cue="critical"
    elseif newly then cue="switch"
    elseif fading and not u.nearEnd then cue="ward"
    elseif focused and not u.wasFocus then cue="focus" end
    u.wasFocus,u.wasCritical,u.nearEnd,u.moved,u.exposed=focused,critical,fading,r.from,not u.protected
    return cue
end
local function liveView(now)
    for _,id in ipairs(FA.order) do status(FA.units[id],now) end
    local rows, results = {},FA.engine:step(now,FA.units,sensitivity())
    local assist=guard("ally selection",cover.assess,results,now)
    local best,rank,cue=nil,-1,nil
    for _, id in ipairs(FA.order) do
        local u,r = FA.units[id],results[id]
        local alarm=track(id,u,r,now)
        if id==FA.me or isTeam() then
            local weight=r.level*1000 + (r.from and 300 or 0) + (id==FA.me and 120 or 0) + math.min(100,r.pct)
            if weight>rank then best,rank,cue=id,weight,alarm end
        end
        if isTeam() and #FA.order>1 then
            local prompt=assist and assist.id==id and assist.state=="now"
            rows[#rows+1]={name=short(u.name,14),hp=u.hp,count=r.count,level=r.level,
                cover=prompt,tag=prompt and "Прикрой" or rowTag(u,r)}
        end
    end
    local v={level=0,visible=false,rows=rows,attackers={},cover=assist,title="Угрозы нет",
        subtitle=FA.me and "Ожидание PvP" or "Ожидание персонажа"}
    if not best or results[best].level==0 then return v end
    local u,r = FA.units[best],results[best]
    local personal=best==FA.me
    if not personal and cover.enabled() and u.protected then cue=nil end
    -- One voice at a time. Self-critical damage takes priority, and the
    -- teammate's visual call stays visible even in that case.
    local selfDanger=results[FA.me] and results[FA.me].level==3
    if assist and (not selfDanger or cfg.noGeneral) then
        guard("cover voice",cover.announce,assist,now)
        if not personal or assist.state=="now" then cue=nil end
    end
    local who=personal and "тебя" or short(u.name,13)
    v.visible,v.level=true,r.level
    if r.from and r.focused then
        v.title=short(nameOf(r.from),10).."  >  "..(personal and "Ты" or short(u.name,11))
    elseif r.level==3 then v.title=personal and "Критический урон" or "Опасность: "..who
    elseif r.level==2 then v.title=personal and "Фокус на тебе" or "Фокус: "..who
    else v.title=personal and "Тебя атакуют" or "Под ударом: "..who end
    v.subtitle="Атакуют: "..r.count.."   /   Урон "..number(r.pct).."% за 1,5 с"
    for i=1,math.min(3,#r.attackers) do
        local e=r.attackers[i]
        v.attackers[i]={name=short(nameOf(e.id),16),pct=e.pct}
    end
    local tags={}
    if u.immune then tags[#tags+1]="Неуязвимость"
    elseif u.shielded then tags[#tags+1]="Поглощение: "..number(u.absorb).."%"
    elseif u.ward>0 then
        tags[#tags+1]=(u.ward<=1100 and "Защита спадает: " or "Защита: ")..tenths(u.ward)
    elseif u.protected then tags[#tags+1]="Под защитой" end
    if u.cc then tags[#tags+1]="Контроль" end
    if #tags==0 then
        if r.from then tags[1]="Сменили цель: "..r.switched
        elseif r.level==3 then tags[1]="Здоровье: "..u.hp.."%"
        elseif not r.focused and r.count==1 then tags[1]="Атакует "..short(nameOf(r.attackers[1].id),18) end
    end
    v.note=short(table.concat(tags,"  /  "),40)
    local since=now-FA.lastAlert
    -- Let the current name finish unless the alert calls for urgent action.
    if cue=="focus" and names.playing() then cue=nil end
    if cue and (since>=2200 or (since>=950 and (cue=="critical" or (cue=="switch" and personal)))) then
        if guard("alert",play,cue,not personal) then FA.lastAlert=now end
    end
    return v
end
local function summary()
    local r=FA.stats
    local reaction=r.reactions>0 and tenths(r.reaction/r.reactions) or "-"
    return {visible=true,stats=true,level=0,title="Итоги столкновения",
        subtitle=r.hits>0 and ("По группе  /  "..tenths(r.lastAt-r.started).."  /  ударов: "..r.hits) or "Ещё нет данных о PvP",
        note="Личный отчёт и смены цели в группе",
        metrics={
            {name="Фокус на тебе",value=tostring(r.episodes)},
            {name="Время под фокусом",value=tenths(r.focused)},
            {name="Из него без защиты",value=tenths(r.exposed)},
            {name="Пик урона за 1,5 с",value=number(r.peak).."% HP"},
            {name="До появления защиты",value=reaction},
            {name="Смены цели в группе",value=tostring(r.changes)}
        }}
end
local previews={
    {2,"Фокус: Север","Атакуют: 2   /   Урон 22% за 1,5 с","Союзник в контроле","focus",true},
    {2,"Север  >  Ты","Атакуют: 2   /   Урон 18% за 1,5 с","Сменили цель: 2","switch"},
    {2,"Фокус на тебе","Атакуют: 3   /   Урон 27% за 1,5 с","Защита спадает: 0,9 с  /  Бурст","ward"},
    {3,"Критический урон","Атакуют: 3   /   Урон 34% за 1,5 с","Контроль  /  Бурст","critical"},
    {0,"Угрозы нет","Урон по всей группе","Массовый удар без сигнала"}
}
local function demoView(now)
    local i=math.floor((now-FA.demoAt)/2600)+1
    local s=previews[i]
    if not s then FA.demoAt=nil; return end
    if i~=FA.demoFrame then
        FA.demoFrame=i
        if i==1 and cover.enabled() then guard("demo cover",cover.speak,"priest")
        elseif i==2 and cfg.predict then guard("demo forecast",play,"forecast",false)
        elseif i==3 and cfg.predict and cfg.foeVoice~=3 then guard("demo burst",names.preview,true)
        elseif s[5] then guard("demo sound",play,s[5],s[6]) end
    end
    local count=({2,2,3,3,0})[i]
    local enemies={}
    if count>0 then
        enemies={{name="Астрал",pct=count==2 and 62 or 46},{name="Ворон",pct=count==2 and 38 or 32}}
        if count==3 then enemies[3]={name="Гром",pct=22} end
    end
    local v={visible=true,level=s[1],demo=true,title=s[2],subtitle=s[3],note=s[4],attackers=enemies,rows={
        {name="Ты",hp=({100,82,55,21,92})[i],level=i==1 and 0 or s[1],count=i==1 and 0 or count,tag=i==3 and "Щит 0,9 с" or i==4 and "Контроль" or ""},
        {name="Север",hp=i==5 and 76 or 38,level=i==1 and 2 or 0,count=i==1 and 2 or 0,
            tag=i==1 and (cover.enabled() and "Прикрой" or "Контроль") or (i==2 and "Щит 2,8 с" or ""),
            cover=i==1 and cover.enabled()},
        {name="Воин",hp=96,level=0,count=0}
    }}
    if i==1 and cover.enabled() then
        v.cover={who="Север",hp=38,count=2,state="now",reason="В контроле",class="Жрец",hint="Оберег / без КД"}
    end
    if cfg.predict and i<5 then
        local remain=math.max(0,5.2-(now-FA.demoAt)/1000)
        local function cd(n,skill,t,all)
            return {name=n,ability=skill,time=t<=0 and "Готов?" or "~"..math.ceil(t).." с",fill=math.max(0,t/all),soon=t<=5}
        end
        v.cooldowns={cd("Ворон","Смертельный выпад",math.max(0,remain-2.6),22),cd("Ворон","Берсерк",remain,19)}
        if i==2 then
            v.forecast="Скоро бурст"
            v.combo={who="Ворон",first="Смертельный выпад",second="Берсерк",firstTime="Готов?",secondTime=v.cooldowns[2].time}
        elseif i>=3 then
            local left=10400-(now-FA.demoAt)
            v.forecast="Усиление: Ворон"; v.skill="Берсерк / "..tenths(left); v.danger=true
            v.bursts={{tag="БУРСТ",who="Ворон",skill="Берсерк",time=tenths(left),fill=left/5200}}
            if i==4 then v.bursts[2]={tag="БУРСТ",who="Астрал",skill="Дикая охота",time=tenths(left),fill=left/2600} end
            v.cooldowns[2]=cd("Ворон","Берсерк",24+remain,30)
        end
    end
    return v
end
local function draw(now)
    local live=liveView(now)
    local demo=FA.demoAt and demoView(now)
    if not demo then guard("cooldowns",intel.decorate,live,now) end
    local view=demo or (FA.showStats and summary()) or live
    if view.stats then view.bursts,view.cover=live.bursts,live.cover end
    FAUI.render(view)
    FA.nextPaint=now+((FA.live or FA.demoAt or live.bursts) and 90 or FA.timed and 250 or (cfg.autoHide and 1500 or 400))
end
local function action(key,value)
    if key=="openPool" then return names.draft()
    elseif key=="savePool" then return names.commit(value)
    elseif key=="poolAudio" then return names.audition(value)
    elseif key=="poolExit" then return names.finishTrial()
    elseif key=="defList" then return cover.options()
    elseif key=="cd" then
        FA.demoAt,FA.showStats,FA.cdPage=nil,false,not FA.cdPage
    elseif key=="demo" then
        guard("stop sound",quiet)
        names.clear()
        if FA.demoAt then FA.demoAt=nil else FA.demoAt=nowMs(); FA.demoFrame=nil end
        FA.showStats=false; FA.cdPage=false
    elseif key=="stats" then FA.showStats=not FA.showStats; FA.demoAt=nil
    else
        if key=="position" then cfg.x,cfg.y=value.x,value.y
        elseif key=="reset" then restore({}); cover.clear()
        elseif key=="defPick" then cover.select(value)
        elseif key=="defClear" then cfg.saves={}
        elseif key=="voice" then
            -- Three positions without breaking preferences saved by 1.1.
            if cfg.noGeneral then cfg.noGeneral,cfg.voice=false,false
            elseif cfg.voice then cfg.noGeneral,cfg.voice=true,false
            else cfg.voice=true end
        elseif defaults[key]~=nil then cfg[key]=value
        else return end
        guard("settings",save)
        if key=="voice" or key=="cover" or key=="sound" or key=="profile" or key=="reset" or key=="team" or key=="foeVoice" then
            names.clear()
            guard("mute",quiet)
        end
        if not FA.live and key=="foeVoice" then guard("ability preview",names.preview) end
        if key=="cover" and cover.enabled() and not FA.live then guard("preview cover",cover.speak,"team") end
        if key=="predict" or key=="reset" then intel.clear(); FA.cdPage=false; FA.timed=false end
        if not FA.live and (key=="voice" or (key=="sound" and cfg.sound)) then
            if cfg.noGeneral and key=="sound" and cover.enabled() then guard("preview cover",cover.speak,"team")
            else guard("sound preview",play,"focus",false) end
        end
    end
    FA.nextPaint=0
end
local function update()
    local now=nowMs()
    if now<FA.lastTick then
        resetBattle()
        FA.dirty, FA.demoAt, FA.nextPaint, FA.nextSweep=true,nil,0,0
    end
    if FA.dirty or now>=FA.nextRoster then roster(now) end
    guard("cooldown updates",intel.update,now)
    if now>=FA.nextSweep then sweep(now) end
    if FA.live and now-FA.lastHit>1750 then FA.live=false; FA.nextPaint=0 end
    if now>=FA.nextPaint or (FA.live and FA.nextPaint>now+110) then draw(now) end
    guard("ability voice",names.update,now)
    FA.lastTick=now
end
local function tick()
    guard("update",update)
    common.DelayedCall(100,tick)
end
local function changed() FA.dirty,FA.nextPaint=true,0 end
local function init()
    restore(guard("read settings",userMods.GetGlobalConfigSection,configKey))
    guard("sounds",loadBank)
    FAUI.init(cfg,function(key,value) return guard("button",action,key,value) end)
    guard("cooldown events",intel.init)
    common.RegisterEventHandler(cover.invalidate,"EVENT_SPELLBOOK_CHANGED")
    common.RegisterEventHandler(cover.invalidate,"EVENT_SPELLBOOK_ELEMENT_ADDED")
    for _,event in ipairs({"EVENT_AVATAR_CREATED","EVENT_GROUP_CHANGED","EVENT_GROUP_MEMBER_CHANGED",
        "EVENT_RAID_CHANGED","EVENT_RAID_MEMBER_CHANGED"}) do
        common.RegisterEventHandler(changed,event)
    end
    common.LogInfo("FocusAlert","1.4.1, API "..tostring(common.GetApiVersion()))
    tick()
end
guard("init",init)
