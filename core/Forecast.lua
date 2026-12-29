-- Observed cooldowns. No dependency on another add-on or its settings.
-- predictedCooldown is an estimate based on available spell data. Never claim
-- that a spell is ready just because no use was seen. Timings are milliseconds,
-- except the optional manual cooldown overrides in seconds.
do
local manual = {
    -- ["Название умения"] = 30,
}
local enemies, chosen, scanAt, nextAlarm, serial = {},nil,0,0,0
local LOOK_AHEAD,READY_MEMORY,READY_DISPLAY=5000,30000,6000
-- Only observed effects and successful launches appear above the centre.
-- Preparations, damage ticks and estimated cooldowns never trigger this HUD.
local strong={["Берсерк"]=true,["Мания"]=true,["Тёмная мощь"]=true,["Дикая охота"]=true}
local function canonical(s)
    local key=names.foe[nameKey(s)]
    return key and names.byId[key].name or s
end
local function enemy(id)
    return exists(id) and not FA.units[id] and object.IsPlayer(id) and object.IsEnemy(id) and not object.IsDead(id)
end
local function describe(spell, fallback)
    local hint=plain(fallback)
    if excluded(hint) then return "" end
    local desc = spell and spellLib.GetDescription(spell)
    local s=plain(desc and desc.name)
    if s=="" then s=hint end
    if excluded(s) then return "" end
    return canonical(s)
end
local function register(id)
    local s=enemies[id]
    if s then return s end
    local nick=plain(object.GetName(id))
    s={name=nick~="" and nick or "Враг",book={},active={},id=id,last=nowMs()}
    enemies[id]=s
    return s
end
local function record(id,sp,name,when,kind,confirmed)
    if name=="" or excluded(name) then return end
    local e=register(id)
    local old=e.book[name]
    if old and when-old.at<1400 and not (sp and not old.cd) then return end
    if old and not confirmed and old.cd and old.at+old.cd-when>1800 then return end
    local ms=manual[name] and manual[name]*1000
    if not ms and sp then
        local v=spellLib.GetCurrentValues(sp)
        ms=v and tonumber(v.predictedCooldown)
    end
    if ms and (ms<2500 or ms>3600000) then ms=nil end
    kind=kind or FAThreats[name]
    if not kind and FAEffects.kind({isPositive=true},name)=="burst" then kind="buff" end
    if not kind and (not ms or ms<8000) then
        names.offer(e,name,nil,when,id==chosen)
        return
    end
    if not old then
        local n,first,oldest=0,nil,nil
        for key,o in pairs(e.book) do
            n=n+1
            if not oldest or o.at<oldest then first,oldest=key,o.at end
        end
        if n>=24 then e.book[first]=nil end
    end
    serial=serial+1
    e.book[name]={name=name,cd=ms,at=when,kind=kind,serial=serial,spellId=sp}
    e.last=when
    names.offer(e,name,kind,when,id==chosen)
    FA.nextPaint=0
end
function intel.hit(id,p,now)
    local s=register(id)
    s.last,s.recent=now,now
    local name=describe(p.spellId,p.ability)
    record(id,p.spellId,name,now,FAThreats[name],false)
end
local function launched(p)
    if not cfg.predict or p.sysId~="ENUM_ACTION_RESULT_SPECIAL_LAUNCHED" or not p.spellId or not enemy(p.unitId) then return end
    local name=describe(p.spellId)
    local now=nowMs()
    if strong[name] then
        local e=register(p.unitId)
        local active=false
        for _,fx in pairs(e.active) do
            if fx.name==name and fx.expires>now then active=true end
        end
        if not active then
            e.launch={name=name,expires=now+2000,started=now,cast=true}
            FA.nextPaint=0
        end
    end
    record(p.unitId,p.spellId,name,now,nil,true)
end
function intel.debuff(p)
    if not p.casterId or not enemy(p.casterId) or not object.IsValidBuff(p.buffId) then return end
    local prod=object.GetBuffProducer(p.buffId)
    if not prod or not prod.spellId or (prod.casterId and prod.casterId~=p.casterId) then return end
    local name=describe(prod.spellId,p.buffName)
    record(p.casterId,prod.spellId,name,nowMs(),nil,false)
end
local function heal(p)
    if not cfg.predict or p.isLifeSteal or p.sourceHasMaster or p.sourceMasterId
       or p.buffId or not p.spellId or not enemy(p.sourceId) then return end
    local name=describe(p.spellId,p.ability)
    record(p.sourceId,p.spellId,name,nowMs(),nil,false)
end
local function buffInstance(e,bid,b,initial,stamp,eventCaster)
    local old=e.active[bid]
    if old then e.active[bid]=nil; FA.nextPaint=0 end
    if not b then return end
    local name=canonical(plain(b.name))
    if excluded(name) then return end
    if name=="Петля времени" and not initial then e.book={};e.alertAt=nil end
    if not b.isPositive then return end
    local hot=FAThreats[name]=="buff" or FAEffects.kind(b,name)=="burst"
    local left=tonumber(b.remainingMs) or 0
    if hot and e.launch and e.launch.name==name then e.launch=nil end
    if hot and left>0 then
        if old and old.name~=name then old=nil end
        local duration=math.max(left,tonumber(b.durationMs) or 0,old and old.duration or 0)
        e.active[bid]={name=name,expires=stamp+left,warned=old and old.warned,
            started=old and old.started or stamp,duration=duration}
        FA.nextPaint=0
    end
    if initial or not object.IsValidBuff(bid) then return end
    local prod=object.GetBuffProducer(bid)
    local caster=prod and prod.casterId or b.casterId or eventCaster
    if (caster and caster~=e.id) or (eventCaster and eventCaster~=e.id)
       or (b.casterId and b.casterId~=e.id) then return end
    if prod and (prod.buffId or prod.mapModifierId) then return end
    local sp=prod and prod.spellId
    -- A visible buff is evidence of an effect. Only attribute its skill to a
    -- player when the caster is known. A snapshot never starts a fresh CD.
    if not caster then return end
    if sp or hot or FAThreats[name] then
        local text=describe(sp,b.name)
        record(e.id,sp,text,stamp,hot and "buff" or FAThreats[text],false)
    end
end
local function onBuff(p,adding)
    local e=enemies[p.objectId]
    if not e or not p.buffId then return end
    local info=object.IsValidBuff(p.buffId) and object.GetBuffInfo(p.buffId)
    buffInstance(e,p.buffId,info,not adding,nowMs(),p.casterId)
end
local watched={
    {"EVENT_OBJECT_BUFF_ADDED",guardedEvent("enemy buff",function(p) onBuff(p,true) end)},
    {"EVENT_OBJECT_BUFF_CHANGED",guardedEvent("enemy changed",function(p) onBuff(p,false) end)},
    {"EVENT_OBJECT_BUFF_REMOVED",guardedEvent("enemy removed",function(p)
        local e=enemies[p.objectId]
        if e and p.buffId then e.active[p.buffId]=nil; FA.nextPaint=0 end
    end)}
}
local function unwatch(e)
    -- If this opponent disappears, another cast could be missed. Keep the
    -- normal cooldown rows but don't build a new pair from stale evidence.
    e.lostSerial=serial
    if e.filter then
        for _,h in ipairs(watched) do guard("unwatch",common.UnRegisterEventHandler,h[2],h[1],e.filter) end
        guard("unwatch heal",common.UnRegisterEventHandler,intel.heal,"EVENT_UNIT_HEAL_RECEIVED",e.healFilter)
        e.filter=nil
    end
    e.active,e.launch={},nil
end
intel.heal=guardedEvent("enemy heal",heal)
local function watch(e,now)
    if e.filter or not object.HasBuffManager(e.id) then return end
    e.filter={objectId=e.id}
    e.healFilter={sourceId=e.id}
    common.RegisterEventHandler(intel.heal,"EVENT_UNIT_HEAL_RECEIVED",e.healFilter)
    for _,h in ipairs(watched) do common.RegisterEventHandler(h[2],h[1],e.filter) end
    for id,b in pairs(object.GetBuffsInfo(e.id,true,true) or {}) do buffInstance(e,id,b,true,now) end
end
function intel.clear()
    names.clear()
    for _,e in pairs(enemies) do unwatch(e) end
    enemies, chosen,scanAt,nextAlarm={},nil,0,0
    FA.timed,FA.nextPaint=false,0
end
local function scan(now)
    scanAt=now+1200
    if not cfg.predict or not exists(FA.me) then
        if next(enemies) then intel.clear() end
        return
    end
    chosen=avatar.GetTarget()
    local wanted, n={},0
    local function add(id)
        if n>=12 or not id or wanted[id] or not enemy(id) then return end
        n=n+1
        wanted[id]=true
        local e=register(id)
        watch(e,now)
    end
    add(chosen)
    for id,s in pairs(FA.sources) do if now-s.last<6000 then add(id) end end
    if n<12 then
        for _,id in ipairs(avatar.GetUnitList() or {}) do add(id); if n>=12 then break end end
    end
    for id,e in pairs(enemies) do
        if not wanted[id] then
            if e.filter then unwatch(e) end
            if now-e.last>12000 or not enemy(id) then enemies[id]=nil end
        end
    end
    if n>0 or FA.cdPage then FA.nextPaint=0 end
end
function intel.init()
    common.RegisterEventHandler(guardedEvent("launched",launched),"EVENT_ACTION_RESULT_SPECIAL_SPELL")
    common.RegisterEventHandler(function() scanAt=0 end,"EVENT_AVATAR_TARGET_CHANGED")
    common.RegisterEventHandler(guardedEvent("zone",function()
        -- Drop cached attackers as well as their cooldowns. Otherwise the next
        -- scan immediately subscribes again to players from the previous zone.
        resetBattle()
        FA.dirty,FA.reloadEffects,FA.demoAt=true,true,nil
    end),"EVENT_AVATAR_ZONE_CHANGED")
end
function intel.update(now)
    if now>=scanAt then scan(now) end
end
local function timer(ms)
    if not ms then return "КД ?" end
    if ms<=0 then return "Готов?" end
    return "~"..math.ceil(ms/1000).." с"
end
local function compare(a,b)
    if a.priority~=b.priority then return a.priority>b.priority end
    if a.rem and b.rem and a.rem~=b.rem then return a.rem<b.rem end
    return a.key.serial>b.key.serial
end
local function better(a,b)
    if not b then return true end
    if a.rank~=b.rank then return a.rank>b.rank end
    if a.fx.started~=b.fx.started then return a.fx.started>b.fx.started end
    if a.owner.name~=b.owner.name then return a.owner.name<b.owner.name end
    return a.fx.name<b.fx.name
end
local function canBurst(spell)
    return (spell.kind=="attack" or spell.kind=="buff") and spell.cd and spell.cd>=9000
end
-- Work on one enemy's observed casts only. A shorter cooldown can finish
-- first and remain a possible partner for a later one. No guessed first cast.
local function matchPair(current,e,first,second,weight)
    if first.key.spellId and first.key.spellId==second.key.spellId then return current end
    if first.rem>second.rem or (first.rem==second.rem and first.key.serial>second.key.serial) then
        first,second=second,first
    end
    if second.rem < -READY_DISPLAY or second.rem-first.rem>READY_MEMORY then return current end
    local rank=weight+(second.rem<=0 and 30 or 0)
        +((first.key.kind=="buff" or second.key.kind=="buff") and 10 or 0)
    local recency=math.max(first.key.serial,second.key.serial)
    local other=math.min(first.key.serial,second.key.serial)
    if current then
        if rank<current.rank then return current end
        if rank==current.rank then
            if math.abs(second.rem)>math.abs(current.b.rem) then return current end
            if math.abs(second.rem)==math.abs(current.b.rem) and
               (recency<current.recency or (recency==current.recency and other<=current.other)) then return current end
        end
    end
    return {owner=e,a=first,b=second,rank=rank,recency=recency,other=other}
end
local function pairView(v,p,now)
    local a,b,e=p.a,p.b,p.owner
    v.forecast=b.rem>0 and "Скоро бурст" or "Возможен бурст"
    v.combo={who=short(e.name,17),first=short(a.key.name,28),second=short(b.key.name,28),
             firstTime=timer(a.rem),secondTime=timer(b.rem)}
    if (a.key.notified and b.key.notified) or (e.alertAt and now-e.alertAt<11000) then return end
    if now<nextAlarm or now-FA.lastAlert<=1450 or names.busy(now) then return end
    -- The general warning never speaks a guessed skill name.
    if guard("forecast",play,"forecast",false) then
        nextAlarm,e.alertAt=now+5000,now
        a.key.notified,b.key.notified=true,true
    end
end
function intel.decorate(v,now)
    if not cfg.predict or not FA.me then return end
    local timers,hot,hotOwner={},nil,nil
    local pair
    local badges={}
    local watchedCount=0
    for _,e in pairs(enemies) do if e.filter then watchedCount=watchedCount+1 end end
    for id,e in pairs(enemies) do
        if enemy(id) then
            local relevant=chosen==id or (e.recent and now-e.recent<8000)
            local best
            local function consider(fx)
                local rank=(strong[fx.name] and 16 or 0)+(chosen==id and 8 or 0)
                    +(relevant and 4 or 0)+(fx.cast and 0 or 2)
                local row={owner=e,fx=fx,rank=rank}
                if better(row,best) then best=row end
                if not fx.cast and relevant and better(row,hot) then hot=row end
            end
            for bid,fx in pairs(e.active) do
                if fx.expires<=now then e.active[bid]=nil
                else consider(fx) end
            end
            if e.launch then
                if e.launch.expires>now then consider(e.launch) else e.launch=nil end
            end
            if best then badges[#badges+1]=best end
            local eligible=not best and e.filter and (relevant or (cfg.profile==1 and watchedCount<=3))
            local candidates
            local weight=(id==chosen and 90 or 0)+(relevant and 45 or 0)
            for key,spell in pairs(e.book) do
                local rem=spell.cd and spell.at+spell.cd-now
                local danger=canBurst(spell)
                if (rem and rem < -(danger and READY_MEMORY or 9000)) or (not rem and now-spell.at>8500) then
                    e.book[key]=nil
                else
                    local near=rem and rem<=LOOK_AHEAD and rem>=-1200 and spell.cd>=9000 and spell.kind
                    local priority=(id==chosen and 8 or 0)+(near and 6 or 0)+(spell.kind and 3 or 0)+(rem and 1 or 0)
                    local item={key=spell,who=e.name,rem=rem,priority=priority}
                    if not rem or rem>=-9000 then timers[#timers+1]=item end
                    if eligible and danger and rem<=LOOK_AHEAD and spell.serial>(e.lostSerial or 0) then
                        candidates=candidates or {}
                        for _,prior in ipairs(candidates) do pair=matchPair(pair,e,prior,item,weight) end
                        candidates[#candidates+1]=item
                    end
                end
            end
        end
    end
    if not next(enemies) and not FA.cdPage then FA.timed=false; return end
    if #timers>1 then table.sort(timers,compare) end
    if cfg.badge and #badges>0 then
        if #badges>1 then table.sort(badges,better) end
        v.bursts={}
        for i=1,math.min(2,#badges) do
            local row=badges[i]
            local fx=row.fx
            local left=fx.expires-now
            v.bursts[i]={who=short(row.owner.name,15),skill=short(fx.name,27),
                time=fx.cast and "" or tenths(left),fill=fx.cast and 0 or math.min(1,left/fx.duration),
                tag=fx.cast and "НАЖАЛ" or (strong[fx.name] and "БУРСТ" or "БАФ")}
        end
    end
    if hot then
        hotOwner,hot=hot.owner,hot.fx
        v.forecast="Усиление: "..short(hotOwner.name,17)
        v.skill=short(hot.name,26).." / "..tenths(hot.expires-now)
        v.danger=true
    elseif pair then
        pairView(v,pair,now)
    end
    v.cooldowns={}
    v.cdPage=FA.cdPage
    for i=1,math.min(FA.cdPage and 7 or 3,#timers) do
        local t=timers[i]
        v.cooldowns[i]={name=short(t.who,11),ability=short(t.key.name,20),time=timer(t.rem),
            soon=t.rem~=nil and t.rem<=5000,fill=t.rem and math.max(0,math.min(1,t.rem/t.key.cd)) or 0}
    end
    if FA.cdPage or v.forecast or #timers>0 then
        v.visible=true
        if v.level==0 then
            v.title=hot and "Враг усилился" or "КД противников"
            v.subtitle=#timers>0 and "Отсчёт от замеченного применения" or
                (hot and "Активный эффект противника" or "Применений пока не видно")
            v.note=FA.cdPage and "Знак ~ означает примерное время" or nil
        end
    end
    FA.timed=#timers>0 or hot~=nil or pair~=nil or v.bursts~=nil
end
end
