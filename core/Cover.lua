-- Ally assistance is advisory only. Read the player's own spellbook solely
-- for the optional shortlist. Neither targets nor spell actions are changed.
do
local classes={
    warrior="Воин", paladin="Храмовник", stalker="Разведчик", priest="Жрец", druid="Язычник", mage="Маг",
    necromancer="Некромант", psionic="Мистик", bard="Бард", engineer="Инженер", warlock="Демонолог"
}
local byKey,list,dirty,chosen,spokenAt,refreshAt
function cover.clear()
    byKey,list,dirty,chosen,spokenAt,refreshAt={}, {},true,nil,-12000,0
end
cover.clear()
function cover.invalidate()
    dirty=true
    FA.nextPaint=0
end
local function readBook()
    local entries,lookup,removed={},{},{}
    if not exists(FA.me) then byKey,list,dirty={},entries,true;return entries end
    for _,id in ipairs(avatar.GetSpellBook() or {}) do
        local p=spellLib.GetProperties(id)
        -- The client knows helpfulness but has no universal "external def"
        -- property. The user explicitly selects the abilities they use.
        if p and p.isHelpful and not p.isFairySpell and
           (p.targetType==nil or p.targetType~=SPELL_TYPE_SELF or (p.radius or 0)>0) then
            local d=spellLib.GetDescription(id)
            local name=plain(d and d.name)
            if excluded(name) then
                removed[name]=true
                if d and d.sysName then removed[d.sysName]=true end
            elseif name~="" then
                local key=type(d.sysName)=="string" and d.sysName~="" and d.sysName or name
                local prev=lookup[key]
                if not prev or (p.rank or 0)>(prev.rank or 0) then
                    lookup[key]={key=key,id=id,name=name,rank=p.rank,range=p.range,radius=p.radius,
                        selfCast=p.targetType~=nil and p.targetType==SPELL_TYPE_SELF}
                end
            end
        end
    end
    for i=#cfg.saves,1,-1 do
        if removed[cfg.saves[i]] then table.remove(cfg.saves,i) end
    end
    for _,entry in pairs(lookup) do entries[#entries+1]=entry end
    table.sort(entries,function(a,b)
        if a.name==b.name then return a.key<b.key end
        return a.name<b.name
    end)
    byKey,list,dirty,refreshAt=lookup,entries,false,nowMs()+10000
    return entries
end
function cover.options()
    local rows={}
    readBook()
    for _,key in ipairs(cfg.saves) do
        local e=byKey[key]
        rows[#rows+1]={key=key,name=e and e.name or "Нет в книге",on=true}
    end
    for _,entry in ipairs(list) do
        local on=false
        for _,key in ipairs(cfg.saves) do if key==entry.key then on=true end end
        if not on then rows[#rows+1]={key=entry.key,name=entry.name} end
    end
    return rows
end
function cover.select(key)
    for i,k in ipairs(cfg.saves) do
        if k==key then table.remove(cfg.saves,i); return end
    end
    if byKey[key] and #cfg.saves<3 then cfg.saves[#cfg.saves+1]=key end
end
local function ownDef(id,now)
    if #cfg.saves==0 then return end
    if dirty or now>=refreshAt then readBook() end
    if #cfg.saves==0 then return end
    local soon,far,unknown,inBook=nil,nil,nil,false
    local distance=object.GetDistance(id)
    for _,key in ipairs(cfg.saves) do
        local spell=byKey[key]
        if spell then
            inBook=true
            local cd=spellLib.GetCooldown(spell.id)
            local values=spellLib.GetCurrentValues(spell.id)
            local range=spell.selfCast and ((values and values.radius) or spell.radius) or
                ((values and values.range) or spell.range)
            local minRange=values and values.minRange
            local rem=cd and tonumber(cd.remainingMs)
            if distance and ((range and range>0 and distance>range) or (minRange and distance<minRange)) then
                far={state="range",hint=short(spell.name,17).." / вне радиуса"}
            elseif not rem then
                unknown={state="unknown",hint=short(spell.name,21).." / КД ?"}
            elseif rem<=0 then
                return {state="ready",hint=short(spell.name,20).." / без КД"}
            elseif not soon or rem<soon.rem then
                soon={state="cd",rem=rem,hint=short(spell.name,17).." / КД "..tenths(rem)}
            end
        end
    end
    if not inBook then return {state="unknown",hint="Проверь выбор в «Мои дефы»"} end
    return unknown or soon or far
end
local function uniqueClass(u)
    if not classes[u.class] then return "team" end
    for _,id in ipairs(FA.order) do
        if id~=FA.me and id~=u.id then
            local other=FA.units[id].class
            if not classes[other] or other==u.class then return "team" end
        end
    end
    return u.class
end
function cover.speak(class)
    if cfg.cover>=4 or not cfg.sound or cfg.profile==5 or not common.IsSoundEnabled() then return end
    local prefix=cfg.cover==1 and "male_" or "female_"
    local key=cfg.cover==3 and "cover" or prefix..(classes[class] and class or "team")
    if not FA.bank[key] then loadBank(key) end
    local sound=FA.bank[key] or FA.bank[prefix.."team"] or FA.bank.cover
    return outputSound(sound,cfg.cover==3 and .76 or .9)
end
function cover.enabled()
    return cfg.team and cfg.profile~=4 and cfg.cover<5
end
local function evaluate(u,r,now)
    local hp=u.hp
    if not r or hp<=0 or not u.maxhp or u.immune or u.shielded or
       (u.protected and (u.ward<=0 or u.ward>1100)) or
       r.directAge>1250 or r.directPct<1 or not exists(u.id) or object.IsDead(u.id) then return end
    local adjust=({-10,0,10})[cfg.sensitivity]
    local focused=r.focused and (hp<=55+adjust or u.cc or r.level==3 or r.directPct>=22-adjust*.35)
    local severe=(hp<=30+adjust*.5 and r.directPct>=8) or (hp<=45+adjust and r.directPct>=20)
    if not (focused or severe) then return end
    local state=u.protected and "fade" or "now"
    local hint
    if state=="fade" then
        hint="Защита спадёт через "..tenths(u.ward)
    else
        local own=guard("defense cooldown",ownDef,u.id,now)
        if own then
            hint=own.hint
            if own.state~="ready" then state=own.state end
        elseif #cfg.saves>0 then
            state,hint="unknown","Нет данных о выбранных КД"
        end
    end
    local reason=u.cc and "В контроле" or (r.focused and "Под фокусом" or "Мало здоровья")
    local score=(state=="now" and 300 or 0)+(state=="fade" and 30 or 0)+
        (r.focused and 14 or 0)+(u.cc and 12 or 0)+(chosen==u.id and 9 or 0)+
        math.min(40,r.directPct)+100-hp
    return {id=u.id,who=short(u.name,16),hp=hp,hint=hint,reason=reason,class=classes[u.class],
        count=r.count,state=state,score=score}
end
function cover.assess(results,now)
    if not cover.enabled() or #FA.order<2 or not exists(FA.me) or object.IsDead(FA.me) or
       FA.units[FA.me].hp<=0 or FA.demoAt then
        chosen=nil
        return
    end
    local best
    for _,id in ipairs(FA.order) do
        if id~=FA.me then
            local u=FA.units[id]
            local candidate=evaluate(u,results[id],now)
            if candidate and (not best or candidate.score>best.score) then best=candidate end
            if candidate and candidate.state=="now" then
                if not u.coverLast or now-u.coverLast>1600 then u.coverSaid=false end
                u.coverLast=now
            end
        end
    end
    chosen=best and best.id
    return best
end
-- One call per episode, with separate inter-player and same-player limits.
-- A brief pause to apply a shield must never generate repeated commands.
function cover.announce(b,now)
    if not b or b.state~="now" or cfg.cover>=4 then return end
    local u=FA.units[b.id]
    if u.coverSaid or now-spokenAt<2350 or now-(u.coverAt or -10000)<5700 then return end
    if now-FA.lastAlert<750 then return end
    if cover.speak(uniqueClass(u)) then
        u.coverAt,u.coverSaid,spokenAt,FA.lastAlert=now,true,now,now
    end
end
end
