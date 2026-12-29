-- Pre-recorded RU callouts. Only observed uses go into this queue. Estimated
-- cooldown completions never create a voice line with a particular spell name.
do
local pending,spoke,repeatAt,lastClip,trial
function names.clear()
    if FA.sounding and (FA.sounding==lastClip or FA.sounding==trial) then guard("stop ability",quiet) end
    lastClip,trial=nil,nil
    pending,spoke,repeatAt=nil,-10000,{}
end
names.clear()
local function silent()
    return not cfg.sound or cfg.profile==5 or not common.IsSoundEnabled()
end
local function enemyMuted()
    return cfg.foeVoice==3 or not cfg.predict or silent()
end
local function clip(key)
    if not FA.bank[key] then loadBank(key) end
    return FA.bank[key]
end
local function allowed(key)
    if not key or not cfg.foeSet[key] then return false end
    return cfg.foeVoice==1 or (cfg.foeVoice==2 and names.byId[key].burst)
end
function names.preview(demo)
    if enemyMuted() or (not demo and exists(FA.me) and object.IsInCombat(FA.me)) then return end
    local key="berserk"
    if not allowed(key) then
        if demo then return end
        key=nil
        for _,entry in ipairs(names.catalog) do
            if allowed(entry.key) then key=entry.key;break end
        end
    end
    if not key then return end
    lastClip=clip("foe_"..key)
    return outputSound(lastClip,.86)
end
function names.finishTrial()
    if trial and FA.sounding==trial then guard("stop example",quiet) end
    trial=nil
end
function names.audition(key)
    local entry=names.byId[key]
    if not entry then return end
    if silent() then return "Звук выключен" end
    if FA.live or FA.demoAt or pending or (exists(FA.me) and object.IsInCombat(FA.me)) then
        return "Прослушивание доступно вне боя и демо"
    end
    local sample=clip("foe_"..key)
    if not sample then return "Запись недоступна" end
    trial=sample
    if outputSound(sample,.86) then return "Пример: "..entry.name end
end
function names.offer(e,name,kind,now,important)
    if cfg.foeVoice==3 or not cfg.predict or not cfg.sound or cfg.profile==5
       or FA.demoAt or (cfg.foeVoice==2 and kind~="buff") or not exists(FA.me)
       or not exists(e.id) or e.id==FA.me or FA.units[e.id] or not object.IsPlayer(e.id)
       or not object.IsEnemy(e.id) or object.IsDead(e.id) then return end
    local suffix=names.foe[nameKey(name)]
    if not allowed(suffix) or excluded(name) then return end
    local key="foe_"..suffix
    local recent=e.recent and now-e.recent<7000
    local relevant=important or recent
    if not relevant and cfg.profile==3 then return end
    if not relevant and kind~="buff" and cfg.profile~=1 then return end
    e.announced=e.announced or {}
    -- Single cast can create a launch, a buff and an impact in any order.
    if (e.announced[key] or -9000)+3000>now then return end
    e.announced[key]=now
    if (repeatAt[key] or -9000)+2100>now then return end
    local rank=(kind=="buff" and 8 or kind=="attack" and 4 or 1)+(relevant and 2 or 0)
    if not pending or pending.untilMs<=now or rank>pending.rank then
        pending={key=key,id=e.id,rank=rank,untilMs=now+(kind=="buff" and 1980 or 1300)}
    end
    FA.nextPaint=0
end
local function busy()
    return FA.sounding and FA.sounding:IsPlaying()
end
function names.update(now)
    if not pending then return end
    local p=pending
    if now>p.untilMs or enemyMuted() or FA.demoAt or not exists(p.id) or FA.units[p.id] or
        not object.IsPlayer(p.id) or not object.IsEnemy(p.id) or object.IsDead(p.id) then pending=nil;return end
    if now-spoke<1100 or now-FA.lastAlert<750 or busy() then return end
    pending=nil
    lastClip,trial=clip(p.key),nil
    if outputSound(lastClip,.86) then
        spoke,repeatAt[p.key]=now,now
    end
end
function names.playing()
    return lastClip and FA.sounding==lastClip and busy()
end
function names.busy(now)
    return cfg.foeVoice~=3 and (pending~=nil or now-spoke<1300 or names.playing())
end
end
