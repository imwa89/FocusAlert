-- FocusAlert 1.4 / Russian client 18.0. All clock values are milliseconds.
-- Client integration. Only visible hostile players contribute to PvP decisions.
local FA = { config = {}, units = {}, order = {}, sources = {}, pending = {}, pendingN = 0,
    engine = FAEngine.new(), bank = {}, errors = {}, lastAlert = -10000, dirty = true,
    nextRoster = 0, lastHit = -20000, nextPaint = 0, lastTick = 0, nextSweep = 0 }
local cfg = FA.config
local defaults = { sound=true, voice=false, noGeneral=false, profile=1, team=true, detail=true, compact=false,
    autoHide=true, sensitivity=2, scale=2, predict=true, badge=true, cover=1,foeVoice=1 }
local intel,cover,names={},{},{}
local configKey = "FocusAlert_18_v1"
local function report(where, err)
    if FA.errors[where] then return end
    FA.errors[where] = true
    common.LogInfo("FocusAlert", "FocusAlert / "..where.." / "..tostring(err))
end
local function guard(where, fn, ...)
    local ok, r = pcall(fn, ...)
    if not ok then report(where, r) else return r end
end
local function nowMs() return tonumber(common.GetAbsTimeMs()) or 0 end
local function plain(s)
    if not s then return "" end
    if type(s) == "string" then return s end
    return userMods.FromWString(s) or ""
end
-- RU client Lua strings use CP1251. Do not rely on the current system locale.
local function foldChar(c)
    return string.char(string.byte(c)+32)
end
local function nameKey(s)
    return ((s or ""):gsub("[Ёё]","е"):gsub("[А-Я]",foldChar):gsub("[%s\160]+"," "):gsub("^ ",""):gsub(" $",""))
end
local function excluded(s)
    -- Check the first letter cheaply before normalizing combat-log strings.
    if not s or not s:find("[Кк]") then return false end
    local v=nameKey(s)
    return v=="кровопускание" or v:find("^кровопускание[%s%(%[%d]")~=nil
end
local function short(s, n)
    if #s <= n then return s end
    return string.sub(s,1,n-1).."."
end
local function number(n) return tostring(math.floor(n+0.5)) end
local function tenths(ms)
    local t = math.max(0,math.floor(ms / 100 + 0.5))
    return tostring(math.floor(t / 10))..","..tostring(t % 10).." с"
end
local function exists(id) return id ~= nil and object.IsExist(id) end
local function nameOf(id)
    if id == FA.me then return "Ты" end
    return (FA.units[id] or FA.sources[id] or {}).name or "Игрок"
end
local function restore(data)
    if type(data) ~= "table" then data = {} end
    for k, v in pairs(defaults) do
        cfg[k] = v
        if type(data[k]) == type(v) then
            if type(v) == "boolean" then cfg[k] = data[k]
            elseif data[k] >= 1 and data[k] <= ((k=="profile" or k=="cover") and 5 or 3) then cfg[k] = math.floor(data[k]) end
        end
    end
    for _, k in ipairs({"x","y"}) do
        local v = data[k]
        cfg[k] = type(v) == "number" and v >= 0 and v <= 32000 and math.floor(v) or nil
    end
    cfg.saves={}
    names.restore(data)
    local seen={}
    for i=1,3 do
        local key=data["def"..i]
        if type(key)=="string" and #key>0 and #key<400 and not seen[key] and not excluded(key) then
            cfg.saves[#cfg.saves+1]=key
            seen[key]=true
        end
    end
end
local function save()
    local t = { x=cfg.x, y=cfg.y }
    for k in pairs(defaults) do t[k] = cfg[k] end
    for i,key in ipairs(cfg.saves) do t["def"..i]=key end
    names.persist(t)
    userMods.SetGlobalConfigSection(configKey,t)
end
local function loadBank(extra)
    if not common.IsSoundEnabled() then return end
    local g = common.GetAddonRelatedSoundGroup("FocusAlert",true)
    if not g then return end
    for _, key in ipairs({"focus","critical","switch","ward","voice_focus","voice_critical","voice_switch","voice_ward",
        "forecast","voice_forecast","active","voice_active","cover","male_team","female_team",extra}) do
        if not FA.bank[key] and g:HasSound(key) then
            FA.bank[key] = common.CreateSound(g:GetSound(key))
        end
    end
end
local function quiet()
    if FA.sounding then
        local a=FA.sounding
        FA.sounding=nil
        a:Stop(true)
    end
end
local function outputSound(a,volume)
    if not a then return end
    if FA.sounding then guard("stop sound",quiet) end
    a:Play()
    FA.sounding=a
    a:SetVolume(volume)
    return true
end
local function play(k, ally)
    if not cfg.sound or cfg.noGeneral or cfg.profile == 5 or not common.IsSoundEnabled() then return end
    if not FA.bank[k] then loadBank() end
    local voice = cfg.voice and not (k == "focus" and ally)
    local a = (voice and FA.bank["voice_"..k]) or FA.bank[k]
    return outputSound(a,voice and 0.85 or 0.68)
end

-- One local report per engagement. Values never include demo events.
local function newReport()
    return {hits=0, episodes=0, changes=0, focused=0, exposed=0, peak=0,
        maxEnemies=0, reaction=0, reactions=0, lastAt=0, started=0}
end
FA.stats = newReport()
local function resetBattle()
    intel.clear()
    cover.clear()
    FA.engine, FA.sources, FA.pending, FA.pendingN = FAEngine.new(), {}, {}, 0
    FA.lastHit, FA.lastAlert, FA.lastAlertId, FA.live = -20000, -10000, nil, false
    for _, u in pairs(FA.units) do
        u.focusAt,u.moved,u.wasFocus,u.wasCritical,u.nearEnd,u.reacted = nil,nil,nil,nil,nil,nil
        u.coverLast,u.coverAt,u.coverSaid=nil,nil,nil
    end
end

-- Timers for the longest known protective effect and control are maintained from
-- incremental buff notifications. No deprecated polling of every buff each frame.
local function rememberBuff(u, id, b, now)
    if not b or not id then return end
    local kind = FAEffects.kind(b,plain(b.name))
    if kind == "ward" or kind == "cc" then
        local left = tonumber(b.remainingMs) or 0
        if left > 0 or (b.durationMs or 0) <= 0 then
            u.effects[id] = {kind=kind, untilMs = left>0 and now+left or false}
            return
        end
    end
    u.effects[id] = nil
end
local function initialBuffs(u, now)
    if not exists(u.id) or not object.HasBuffManager(u.id) then return end
    for id,b in pairs(object.GetBuffsInfo(u.id,true,true) or {}) do rememberBuff(u,id,b,now) end
end
local function buffChanged(p)
    local u = FA.units[p.objectId]
    if u and p.buffId and object.IsValidBuff(p.buffId) then
        rememberBuff(u,p.buffId,object.GetBuffInfo(p.buffId),nowMs())
    end
end
local function buffAdded(p)
    buffChanged(p)
    if cfg.predict and FA.units[p.objectId] and p.buffId then intel.debuff(p) end
end
local function buffRemoved(p)
    local u = FA.units[p.objectId]
    if u and p.buffId then u.effects[p.buffId] = nil end
end
local function refreshHealth(u)
    if not exists(u.id) then u.hp,u.maxhp=0,nil; FA.dirty=true; return end
    local h = object.GetHealthInfo(u.id)
    if not h then u.maxhp,u.absorb,u.immune=nil,0,false; return end
    local limit = h.limit
    if (not limit or limit<=0) and h.value and h.valuePercents and h.valuePercents>0 then
        limit = h.value*100/h.valuePercents
    end
    u.maxhp = limit
    u.hp = h.valuePercents or (limit and limit>0 and h.value and 100*h.value/limit) or 0
    u.hp = math.max(0,math.min(100,math.floor(u.hp+0.5)))
    u.immune = h.isInvulnerable == true
    local shield=h.additionalPercents or (limit and limit>0 and h.additionalValue and h.additionalValue*100/limit)
    u.absorb=math.max(0,tonumber(shield) or 0)
    u.refresh = false
end
local function healthChanged(p)
    if FA.units[p.id] then FA.units[p.id].refresh=true end
end
local function status(u, now)
    if u.refresh or now >= (u.checkAt or 0) then
        refreshHealth(u)
        u.checkAt = now + 800
    end
    local ward, cc, indefinite = 0,false,false
    for id, b in pairs(u.effects) do
        if b.untilMs and b.untilMs <= now then u.effects[id]=nil
        elseif b.kind=="cc" then cc=true
        elseif b.untilMs then ward=math.max(ward,b.untilMs-now)
        else indefinite=true end
    end
    u.shielded=(u.absorb or 0)>=12
    u.cc, u.protected = cc, u.immune or indefinite or ward>0 or u.shielded
    u.ward = not indefinite and ward or 0
end

local function sourceFor(p, now)
    local id = p.sourceMasterId or p.sourceId
    if p.sourceHasMaster and not p.sourceMasterId then return nil end
    if not id or FA.units[id] or not exists(id) then return nil end
    local s = FA.sources[id]
    if not s or now >= s.verifyAt then
        if not object.IsPlayer(id) or not object.IsEnemy(id) then return nil end
        if not s then
            local name=plain(object.GetName(id))
            if name=="" then name=plain(p.sourceMasterId and p.sourceMasterName or p.sourceName) end
            s={name=name~="" and name or "Противник"}
            FA.sources[id]=s
        end
        s.verifyAt=now+800
    end
    s.last=now
    return id
end
local function feed(p, src, now)
    if not FA.units[p.targetId] then return end
    FA.units[p.targetId].refresh=true
    if now-FA.lastHit>10000 then
        FA.stats=newReport()
        FA.stats.started=now
    end
    local r=FA.stats
    r.hits,r.lastAt = r.hits+1,now
    FA.lastHit,FA.demoAt,FA.showStats,FA.live=now,nil,false,true
    local periodic = p.damageSource==ENUM_DamageSource_DOT
    local key = p.spellId or p.abilityId or p.buffId or plain(p.ability)
    FA.engine:hit(now,src,p.targetId,p.amount,key,periodic)
    -- A pet's damage contributes to pressure. It is not a cast by its master.
    if cfg.predict and not periodic and not p.sourceHasMaster and not p.sourceMasterId
       and not p.buffId and (p.spellId or p.abilityId) then
        guard("observe hit",intel.hit,src,p,now)
    end
end
local function damage(p)
    if not p or not FA.units[p.targetId] or type(p.amount)~="number" or p.amount<=0
        or p.isFall or p.isExploit or p.isAstralHit or p.isMiss or p.isDodge or p.mapModifierId
        or p.damageSource==ENUM_DamageSource_BARRIER or p.damageSource==ENUM_DamageSource_DAMAGEPOOL then return end
    local now=nowMs()
    local src=sourceFor(p,now)
    if src then
        feed(p,src,now)
    elseif p.sequenceId ~= nil and FA.pendingN<256 and not FA.pending[p.sequenceId] then
        -- Store only what is needed if the game supplies the attacker later.
        FA.pending[p.sequenceId]={time=now,targetId=p.targetId, amount=p.amount,damageSource=p.damageSource,
            spellId=p.spellId,abilityId=p.abilityId,buffId=p.buffId,ability=p.ability,
            sourceHasMaster=p.sourceHasMaster or p.sourceMasterId~=nil}
        FA.pendingN = FA.pendingN+1
    end
end
local function damageUpdate(p)
    local entry = p and FA.pending[p.sequenceId]
    if not entry or entry.targetId~=p.targetId then return end
    local now=nowMs()
    local src=now-entry.time<=500 and sourceFor(p,now)
    if src or p.isFinalEvent or now-entry.time>500 then
        FA.pending[p.sequenceId]=nil
        FA.pendingN=FA.pendingN-1
        if src then
            entry.sourceHasMaster=entry.sourceHasMaster or p.sourceHasMaster or p.sourceMasterId~=nil
            feed(entry,src,now)
        end
    end
end
local function sweep(now)
    for k,p in pairs(FA.pending) do
        if now-p.time>500 then FA.pending[k]=nil; FA.pendingN=FA.pendingN-1 end
    end
    for k,s in pairs(FA.sources) do if now-s.last>8000 then FA.sources[k]=nil end end
    FA.nextSweep=now+600
end

local function guardedEvent(tag, fn)
    return function(p) guard(tag,fn,p) end
end
local hooks={
    {"EVENT_UNIT_DAMAGE_RECEIVED","targetId",damage},
    {"EVENT_UNIT_DAMAGE_RECEIVED_UPDATE","targetId",damageUpdate},
    {"EVENT_OBJECT_HEALTH_CHANGED","id",healthChanged},
    {"EVENT_OBJECT_BUFF_ADDED","objectId",buffAdded},
    {"EVENT_OBJECT_BUFF_CHANGED","objectId",buffChanged},
    {"EVENT_OBJECT_BUFF_REMOVED","objectId",buffRemoved}
}
for _,h in ipairs(hooks) do h[3]=guardedEvent(h[1],h[3]) end
local function subscribe(u)
    u.bindings={}
    for i, h in ipairs(hooks) do
        local filter = {[h[2]]=u.id}
        local ok,err=pcall(common.RegisterEventHandler,h[3],h[1],filter)
        if ok then u.bindings[i]=filter else report(h[1],err) end
    end
end
local function unsubscribe(u)
    for i,filter in pairs(u.bindings) do
        local h=hooks[i]
        guard("remove "..h[1],common.UnRegisterEventHandler,h[3],h[1],filter)
    end
end
local function roster(now)
    local me = avatar.IsExist() and avatar.GetId() or nil
    if not exists(me) then me=nil end
    if me~=FA.me then
        for _, u in pairs(FA.units) do unsubscribe(u) end
        FA.me,FA.units,FA.order=me,{},{}
        resetBattle()
        FA.stats=newReport()
    end
    FA.nextRoster,FA.dirty=now+1800,false
    if not me then return end
    local members
    if raid.IsExist() then
        for _,part in ipairs(raid.GetMembers() or {}) do
            for _,m in ipairs(part) do if m.id==me then members=part; break end end
            if members then break end
        end
    else members=group.GetMembers() end
    local seen,order={},{}
    local function add(id, name, className)
        if #order>=6 or not id or seen[id] or not exists(id) or not object.IsPlayer(id) then return end
        seen[id]=true
        order[#order+1]=id
        if not FA.units[id] then
            local text = id==me and "Ты" or plain(name or object.GetName(id))
            local u={id=id,name=text~="" and text or "Союзник",effects={},hp=0,refresh=true}
            FA.units[id]=u
            subscribe(u)
            guard("health",refreshHealth,u)
            guard("effects",initialBuffs,u,now)
        elseif FA.reloadEffects then
            local u=FA.units[id]
            u.effects,u.refresh={},true
            guard("effects",initialBuffs,u,now)
        end
        FA.units[id].class=type(className)=="string" and string.lower(className) or nil
    end
    add(me)
    for _,m in ipairs(members or {}) do add(m.id,m.name,m.className) end
    for id,u in pairs(FA.units) do
        if not seen[id] then unsubscribe(u); FA.units[id]=nil end
    end
    FA.order=order
    FA.reloadEffects=false
end
