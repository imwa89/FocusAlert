-- The picked set belongs to speech only. Never filter the enemy cast book,
-- burst badges, focus state or ally assistance by this table.
do
names.foe,names.byId={},{}
for _,entry in ipairs(names.catalog) do
    entry.search=nameKey(entry.name)
    entry.burst=FAEffects.kind({isPositive=true},entry.name)=="burst" or FAThreats[entry.name]=="buff"
    entry.def=entry.key:sub(1,2)=="d_"
    names.foe[entry.search]=entry.key
    names.byId[entry.key]=entry
end
local function apply(wanted)
    local result,n={},0
    for _,entry in ipairs(names.catalog) do
        if not wanted or wanted[entry.key]==true then
            result[entry.key]=true
            n=n+1
        end
    end
    cfg.foeSet,cfg.foeCount,cfg.foeTotal=result,n,#names.catalog
end
function names.restore(data)
    local count=data.foeParts
    -- Older installs had an implicit all-on list. Zero is an explicit mute.
    if type(count)~="number" or count<0 or count>#names.catalog or count~=math.floor(count) then
        apply(nil)
        return
    end
    local wanted={}
    for i=1,count do
        local section=data["foePart"..i]
        if type(section)=="string" and #section<=192 then
            for key in section:gmatch("[^,]+") do
                if names.byId[key] then wanted[key]=true end
            end
        end
    end
    apply(wanted)
end
function names.persist(t)
    if cfg.foeCount==#names.catalog then return end
    -- Store short, stable voice IDs. Page numbers and display order may change.
    local text,n="",0
    local function flush()
        if text~="" then
            n=n+1
            t["foePart"..n]=text
            text=""
        end
    end
    for _,entry in ipairs(names.catalog) do
        if cfg.foeSet[entry.key] then
            if #text+#entry.key+1>192 then flush() end
            text=text=="" and entry.key or text..","..entry.key
        end
    end
    flush()
    t.foeParts=n
end
local function refresh(d)
    local rows={}
    local phrase=nameKey(d.query)
    for _,item in ipairs(names.catalog) do
        local tab=d.tab
        local match=tab==1 or (tab==2 and item.burst) or (tab==3 and item.def)
            or (tab==4 and d.set[item.key])
        if match and (d.class==0 or item.roles[d.class]) and
           (phrase=="" or item.search:find(phrase,1,true)) then
            rows[#rows+1]=item
        end
    end
    d.rows=rows
    d.page=math.max(1,math.min(d.page,math.ceil(#rows/d.perPage)))
    d.note=nil
    d.changed=false
    for _,item in ipairs(names.catalog) do
        if d.set[item.key]~=cfg.foeSet[item.key] then d.changed=true;break end
    end
    return d
end
function names.draft()
    local d={set={},classes=names.classes,total=#names.catalog,count=cfg.foeCount,
             tab=1,class=0,page=1,perPage=10,query=""}
    for key in pairs(cfg.foeSet) do d.set[key]=true end
    function d:filter(tab,class,query)
        self.tab,self.class,self.query,self.page=tab or self.tab,class or self.class,query or self.query,1
        refresh(self)
    end
    function d:toggle(item)
        if not item then return end
        local key=item.key
        if self.set[key] then
            self.set[key]=nil
            self.count=self.count-1
        else
            self.set[key]=true
            self.count=self.count+1
        end
        refresh(self)
    end
    function d:bulk(on)
        -- All matched results, including other pages. Unmatched skills stay put.
        for _,item in ipairs(self.rows) do
            local key=item.key
            if on and not self.set[key] then
                self.set[key]=true
                self.count=self.count+1
            elseif not on and self.set[key] then
                self.set[key]=nil
                self.count=self.count-1
            end
        end
        refresh(self)
    end
    return refresh(d)
end
function names.commit(d)
    if type(d)~="table" or type(d.set)~="table" then return end
    local old,count=cfg.foeSet,cfg.foeCount
    apply(d.set)
    local ok,err=pcall(save)
    if not ok then
        cfg.foeSet,cfg.foeCount=old,count
        report("voice settings",err)
        return false
    end
    names.clear()
    FA.nextPaint=0
    return true
end
end
