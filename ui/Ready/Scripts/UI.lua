-- FocusAlert / Allods Online 18.0. All positions are in virtual UI units.
-- Reuse native widgets, update only changed properties, and let the game
-- handle clicks through the noninteractive parts of the alert.
FAUI = {}
local cfg, dispatch, shell, drag, dndID, screen
local controls, templates, tones = {}, {}, {}
local last, settingsOpen, stamp, zoom = {}, false, 0, 1
local width, height, left, top = 0, 0, 0, 0
local badgeX,badgeY=0,0
local selecting,page,choices=false,1,{}
local pool,writingQuery
local queryUnavailable=false
local optionalFailed={}
local profiles = { "Арена 3х3", "Арена 6х6", "Массовый", "Личный", "Тихий" }
local sensitivities = { "Низкая", "Обычная", "Высокая" }
local sizes = { "Мелкий", "Обычный", "Крупный" }
local modes = { "Муж. голос", "Жен. голос", "Сигнал", "Текст", "Выкл" }
local scales = { .88, 1, 1.18 }
local levelColor = { [0]="5DDFCE", "F0C87C", "FF994C", "FF666C" }
local levelBg = { [0]="172E36", "332F26", "402C25", "41222E" }
local levelText = { [0]="", "Давление", "Фокус", "Критично" }
local base, front, secondary, mute, teal = "101924", "F1F4F7", "C3D0DD", "94ACBF", "77E4D4"
local configRows = {
    {"profile","Профиль",profiles}, {"sensitivity","Чувствительность",sensitivities},
    {"scale","Размер интерфейса",sizes}, {"sound","Звук"},
    {"voice","Прочие события"}, {"cover","Прикрыть своих",modes},
    {"defs","Мои дефы"}, {"predict","КД врагов и бурст"},
    {"foeVoice","Умения врага вслух",{"По списку","Бурсты","Выкл"}},
    {"foePool","Список озвучки"},
    {"badge","Плашка бурста"},
    {"team","Союзники"}, {"detail","Атакующие"},
    {"compact","Компактный вид"}, {"autoHide","Сворачивать без угрозы"}
}
local function number(n, low, high)
    return math.max(low, math.min(high, math.floor((tonumber(n) or 0) + .5)))
end
local function rgb(hex)
    local c = tones[hex]
    if not c then
        c = { r=tonumber(hex:sub(1,2),16)/255, g=tonumber(hex:sub(3,4),16)/255,
              b=tonumber(hex:sub(5,6),16)/255, a=1 }
        tones[hex] = c
    end
    return c
end
local function size(n) return math.floor(n*zoom + .5) end
local function copy(parent, key, kind)
    if not templates[kind] then
        templates[kind] = mainForm:GetChildChecked("FA"..kind,true):GetWidgetDesc()
    end
    local item = parent:CreateChildByDesc(templates[kind])
    item:SetName("FA_"..key)
    return item
end
local function place(w,x,y,sx,sy)
    w:SetPlacementPlain({alignX=WIDGET_ALIGN_LOW,alignY=WIDGET_ALIGN_LOW,
        posX=x,posY=y,sizeX=sx,sizeY=sy})
end
local function part(id,kind,x,y,w,h,hex)
    local p=controls[id]
    local badge=id:sub(1,5)=="burst" or id:sub(1,6)=="assist"
    if not p then
        p={widget=copy(badge and mainForm or shell,id,kind)}
        controls[id]=p
    end
    p.stamp=stamp
    local ax,ay=size(x),size(y)
    local aw,ah=math.max(1,size(x+w)-ax),math.max(1,size(y+h)-ay)
    if badge then ax,ay=ax+badgeX,ay+badgeY end
    if p.x~=ax or p.y~=ay or p.w~=aw or p.h~=ah then
        place(p.widget,ax,ay,aw,ah)
        p.x,p.y,p.w,p.h=ax,ay,aw,ah
    end
    if hex and p.tint~=hex then
        p.widget:SetBackgroundColor(rgb(hex))
        p.tint=hex
    end
    if not p.shown then p.widget:Show(true); p.shown=true end
    return p
end
local function slab(id,x,y,w,h,hex)
    return part(id,"Flat",x,y,w,h,hex)
end
local function label(id,x,y,w,h,value,font,hex,align)
    local p=part(id,"Label",x,y,w,h)
    local f=math.max(11,size(font))
    local content=tostring(value or "")
    if p.font~=f or p.ink~=hex or p.align~=align then
        -- Only constant styling is formatted. Player text always goes to SetVal.
        local fmt='<html fontname="AllodsWest" fontsize="'..f..'" color="0xff'..hex..
            '" aligny="middle" alignx="'..(align or 'left')..'"><r name="value"/></html>'
        p.widget:SetFormat(fmt)
        p.font,p.ink,p.align,p.text=f,hex,align,nil
    end
    if p.text~=content then
        p.widget:SetVal("value",userMods.ToWString(content))
        p.text=content
    end
end
local function button(id,x,y,w,h,title,active)
    part(id.."Plate","Rim",x,y,w,h,active and "21504F" or "223342")
    if title then label(id.."Label",x+2,y,w-4,h,title,13,active and teal or front,"center") end
    part(id,"Button",x,y,w,h)
end
local function screenSize()
    screen=common.GetPosConverterParams()
end
local function move(x,y,force)
    local sw,sh=screen.fullVirtualSizeX,screen.fullVirtualSizeY
    local px=number(x or math.min(sw*.648,sw-size(340)-16), 0,sw-width)
    local py=number(y or (sh*.172), 0,sh-height)
    if force or px~=left or py~=top then
        place(shell,px,py,width,height)
        left,top=px,py
    end
end
local function header(v,open,w,ink)
    -- Only the header accepts drag. No screen-wide catch-all handler.
    part("grip","Handle",4,4,open and 165 or 106,25,base)
    part("reticle","Target",10,6,21,21,ink)
    label("brand",36,3,80,27,"FocusAlert",14,front)
    if open then
        local mode=settingsOpen and "Настройки" or v.demo and "ДЕМО" or
                   v.stats and "ИТОГИ" or profiles[cfg.profile] or profiles[1]
        if pool then
            label("mode",119,4,126,25,"Выбор умений",12,teal,"left")
        elseif not cfg.predict then
            label("mode",119,4,83,25,mode,12,settingsOpen and teal or mute,"center")
        else
            label("mode",110,4,56,25,settingsOpen and "" or v.demo and "ДЕМО" or v.stats and "ИТОГИ" or ({"3х3","6х6","Масса","Личный","Тихий"})[cfg.profile],12,mute,"center")
            button("cd",169,5,33,23,"КД",v.cdPage)
        end
        if not pool then
            button("demo",206,5,47,23,v.demo and "Стоп" or "Демо",v.demo)
            button("stats",257,5,48,23,v.stats and "Назад" or "Итоги",v.stats)
        end
        slab("separator",9,32,322,1,"293947")
    end
    button("settings",w-31,5,25,23,nil,settingsOpen)
    part("gear","Dials",w-27,8,17,17,settingsOpen and teal or secondary)
end
local function preference(i,row)
    local key,text,choices=row[1],row[2],row[3]
    local y=40+(i-1)*31
    local active=cfg[key]
    local caption
    if key=="defs" then
        local n=#(cfg.saves or {})
        caption=n==0 and "Выбрать" or "Выбрано "..n.."/3"
    elseif key=="foePool" then
        caption=(cfg.foeCount or 200).." / "..(cfg.foeTotal or 200)
    elseif choices then
        caption=choices[active] or choices[1]
    elseif key=="voice" then
        caption=cfg.noGeneral and "Текст" or active and "Голос" or "Сигнал"
    else
        caption=active and "Вкл" or "Выкл"
    end
    if i%2==1 then slab("stripe"..i,10,y,320,29,"152230") end
    label(key.."Title",17,y,182,29,text,13,secondary)
    button(key,204,y+2,121,25,caption,active==true or (key=="cover" and active~=5) or key=="foePool")
    if choices or key=="defs" or key=="voice" or key=="foePool" then label(key.."Next",301,y+2,18,25,">",13,mute,"right") end
end
local function defensePage()
    local pages=math.max(1,math.ceil(#choices/8))
    page=number(page,1,pages)
    local n=#(cfg.saves or {})
    label("pickerHeading",15,39,230,25,"Мои защитные умения",16,teal)
    label("pickerCount",250,39,72,25,n.." из 3",13,front,"right")
    label("pickerInfo",15,66,312,21,"Выбери умения для помощи союзникам",13,secondary)
    label("pickerTip",15,87,312,20,"Список взят из книги умений",12,mute)
    if #choices==0 then
        label("pickerEmpty",15,132,308,22,"Нет доступных умений поддержки",13,mute,"center")
    end
    for i=1,8 do
        local entry=choices[(page-1)*8+i]
        if entry then
            local k,y="pick"..i,115+(i-1)*32
            local enabled=entry.on or n<3
            button(k,13,y,314,28,nil,entry.on)
            label(k.."Text",24,y,239,28,entry.name,13,entry.on and teal or enabled and front or mute)
            label(k.."Mark",262,y,54,28,entry.on and "Снять" or enabled and "+" or "-",13,entry.on and teal or mute,"right")
        end
    end
    if page>1 then button("prevPage",13,376,80,25,"< Назад") end
    if page<pages then button("nextPage",247,376,80,25,"Далее >") end
    label("page",93,376,154,25,page.." / "..pages,13,secondary,"center")
    button("clearDefs",13,412,140,27,"Очистить")
    button("doneDefs",161,412,166,27,"Готово",true)
    return 451
end
local tabTitles={"Все","Бурсты","Защита","Выбрано"}
local tabX={13,71,150,230,331}
local alphabet="АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
local function optionalIcon(key,kind,x,y,side,hex,mark)
    if not optionalFailed[kind] then
        if not templates[kind] then
            local sample=mainForm:GetChildUnchecked("FA"..kind,true)
            if sample then templates[kind]=sample:GetWidgetDesc() end
        end
        if templates[kind] and pcall(part,key,kind,x,y,side,side,hex) then return end
        optionalFailed[kind]=true
    end
    label(key.."Plain",x,y,side,side,mark,13,hex,"center")
end
local function showQuery()
    if not templates.Query then
        local group=common.GetAddonRelatedWidgetGroup("FocusAlertEditor",true)
        if not group or not group:HasWidget("Search") then return false end
        templates.Query=group:GetWidget("Search")
        if not templates.Query then return false end
    end
    local q=part("poolQuery","Query",73,69,212,26)
    return q and q.widget~=nil
end
local function searchControl(d)
    if not queryUnavailable then
        local ok,available=pcall(showQuery)
        if ok and available then return end
        queryUnavailable=true
    end
    -- If the optional native edit line is unavailable the entire picker,
    -- including search, stays usable with just the standard button template.
    local value=d.query~="" and d.query or "По названию  >"
    if #value>20 then value="..."..value:sub(-18) end
    button("poolKeyboard",69,69,219,26,value,d.keyboard)
end
local function keyboardPage(d)
    label("poolSub",182,132,141,25,"Найдено "..#d.rows,13,secondary,"right")
    for i=1,#alphabet do
        local x=13+((i-1)%8)*40
        local y=174+math.floor((i-1)/8)*41
        button("poolLetter"..i,x,y,34,35,alphabet:sub(i,i))
    end
    button("poolSpace",13,345,151,31,"Пробел")
    button("poolDelete",169,345,158,31,"Стереть букву")
    button("poolResults",13,387,314,32,"К списку ("..#d.rows..")",true)
    label("poolKeyTip",12,437,316,24,"Нажимай буквы для поиска. Ё = Е.",12,mute,"center")
end
local function poolPage()
    local d=pool
    local pages=math.max(1,math.ceil(#d.rows/d.perPage))
    label("poolHeading",15,38,202,26,"Список озвучки",16,teal)
    label("poolCount",217,38,108,26,d.count.." из "..d.total,14,front,"right")
    slab("poolSearchPane",13,68,279,28,"1C2D3C")
    label("poolSearchText",21,68,49,28,"Поиск",12,mute)
    slab("poolSearchEdge",65,74,1,16,"436072")
    searchControl(d)
    button("poolClear",296,68,31,28,"х")
    for i,title in ipairs(tabTitles) do
        button("poolTab"..i,tabX[i],101,tabX[i+1]-tabX[i]-4,26,title,d.tab==i)
    end
    button("poolClass",13,132,165,25,d.classOpen and "Закрыть" or (d.classes[d.class] or "Все классы").."  >",d.classOpen or d.class~=0)
    if d.keyboard then
        keyboardPage(d)
    elseif d.classOpen then
        label("poolSub",182,132,141,25,"Выбери класс",13,secondary,"right")
        for idx=0,#d.classes do
            local x=13+idx%2*159
            local y=167+math.floor(idx/2)*37
            button("poolRole"..idx,x,y,idx==#d.classes and 314 or 155,32,d.classes[idx] or "Все классы",d.class==idx)
        end
        label("poolClassTip",14,443,312,21,"Класс служит фильтром для поиска.",12,secondary,"center")
        label("poolClassTip2",14,465,312,21,"У общего умения одна галочка для всех.",12,mute,"center")
    else
        label("poolSub",182,132,141,25,"Найдено "..#d.rows,13,secondary,"right")
        if #d.rows==0 then
            label("poolEmpty",15,240,310,30,d.tab==4 and "Нет отмеченных умений" or "Ничего не найдено",15,front,"center")
            button("poolResetView",70,280,200,30,"Показать весь список")
        end
        for i=1,d.perPage do
            local row=d.rows[(d.page-1)*d.perPage+i]
            if row then
                local y,k=163+(i-1)*28,"poolRow"..i
                local on=d.set[row.key]
                slab(k.."Bg",13,y,278,26,on and "183B40" or i%2==1 and "1A2939" or "152332")
                slab(k.."Edge",20,y+5,16,16,on and teal or "496475")
                slab(k.."Box",21,y+6,14,14,on and teal or base)
                if on then optionalIcon(k.."Check","Check",20,y+5,16,"103530","+") end
                label(k.."Text",45,y,239,26,row.name,13,on and "BDF7EA" or secondary)
                part(k,"Button",13,y,278,26)
                slab(k.."Sample",294,y,33,26,"203346")
                optionalIcon(k.."Icon","Listen",301,y+4,18,mute,">")
                part("poolListen"..i,"Button",294,y,33,26)
            end
        end
        if d.page>1 then button("poolBack",13,447,88,26,"< Назад") end
        if d.page<pages then button("poolNext",239,447,88,26,"Далее >") end
        if #d.rows>0 then
            label("poolPageNo",102,447,136,26,d.page.." / "..pages,13,secondary,"center")
            button("poolAll",13,479,155,27,"Выбрать все ("..#d.rows..")")
            button("poolNone",172,479,155,27,"Снять все ("..#d.rows..")")
        end
    end
    local hint=d.note
    if not hint then
        if d.count==0 then hint="Названия умений звучать не будут"
        elseif not cfg.sound or cfg.profile==5 then hint="Звук выключен"
        elseif not cfg.predict then hint="Отключено наблюдение за КД"
        elseif cfg.foeVoice==3 then hint="Озвучка умений отключена"
        elseif cfg.foeVoice==2 then hint="Звучат только отмеченные бурсты"
        else hint="Выбор меняет только озвучку" end
    end
    label("poolHint",12,509,316,22,hint,12,d.note and teal or mute,"center")
    button("poolCancel",13,535,132,28,"Отмена")
    button("poolSave",149,535,178,28,d.changed and "Сохранить" or "Готово",true)
    return 575
end
local function releaseQuery()
    local q=controls.poolQuery
    if not queryUnavailable and q and q.shown then pcall(function() q.widget:SetFocus(false) end) end
end
local function emptyQuery()
    local q=controls.poolQuery
    if not queryUnavailable and q then
        writingQuery=true
        if not pcall(function() q.widget:SetText(userMods.ToWString("")) end) then queryUnavailable=true end
        writingQuery=false
    end
end
local function endPool()
    if not pool then return end
    releaseQuery()
    pool=nil
    emptyQuery()
    dispatch("poolExit")
end
local function queryChanged()
    if writingQuery or queryUnavailable or not pool then return end
    local q=controls.poolQuery
    if not q or not q.shown then return end
    local ok,query=pcall(function() return q.widget:GetString() or "" end)
    if not ok then
        releaseQuery()
        queryUnavailable=true
        FAUI.render(last)
        return
    end
    if pool.query~=query then
        pool.classOpen=false
        pool:filter(nil,nil,query)
        FAUI.render(last)
    end
end
local function poolClick(key)
    local d=pool
    local tab=tonumber(key:match("^poolTab([1-4])$"))
    local class=tonumber(key:match("^poolRole(%d+)$"))
    local pick=tonumber(key:match("^poolRow(%d+)$"))
    local listen=tonumber(key:match("^poolListen(%d+)$"))
    local letter=tonumber(key:match("^poolLetter(%d+)$"))
    releaseQuery()
    if key=="poolCancel" then endPool()
    elseif key=="poolSave" then
        if not d.changed or dispatch("savePool",d) then endPool()
        else d.note="Не удалось сохранить выбор" end
    elseif key=="poolKeyboard" then
        d.classOpen=false
        d.keyboard=not d.keyboard
    elseif d.keyboard and letter and letter>=1 and letter<=#alphabet then
        if #d.query<32 then d:filter(nil,nil,d.query..alphabet:sub(letter,letter)) end
    elseif d.keyboard and key=="poolDelete" then d:filter(nil,nil,d.query:sub(1,-2))
    elseif d.keyboard and key=="poolSpace" then
        if #d.query<32 then d:filter(nil,nil,d.query.." ") end
    elseif d.keyboard and key=="poolResults" then d.keyboard=false
    elseif key=="poolClear" or key=="poolResetView" then
        emptyQuery()
        d.classOpen,d.keyboard=false,false
        if key=="poolResetView" then d:filter(1,0,"") else d:filter(nil,nil,"") end
    elseif tab then
        d.classOpen,d.keyboard=false,false
        d:filter(tab)
    elseif key=="poolClass" then d.keyboard=false; d.classOpen=not d.classOpen
    elseif class and (class==0 or d.classes[class]) and d.classOpen then
        d.classOpen=false
        d:filter(nil,class)
    elseif d.classOpen then return
    elseif key=="poolNext" and d.page*d.perPage<#d.rows then d.page=d.page+1; d.note=nil
    elseif key=="poolBack" and d.page>1 then d.page=d.page-1; d.note=nil
    elseif key=="poolAll" or key=="poolNone" then d:bulk(key=="poolAll")
    elseif pick or listen then
        local i=pick or listen
        if i<1 or i>d.perPage then return end
        local row=d.rows[(d.page-1)*d.perPage+i]
        if not row then return end
        if pick then d:toggle(row)
        else d.note=dispatch("poolAudio",row.key) end
    end
end
local function preferences()
    if pool then return poolPage() end
    if selecting then return defensePage() end
    for i,row in ipairs(configRows) do preference(i,row) end
    local y=43+#configRows*31
    local tip="Для перемещения потяни за заголовок"
    if cfg.cover~=5 then
        if cfg.profile==4 or not cfg.team then tip="Для прикрытия включи показ союзников"
        elseif cfg.profile==5 or not cfg.sound then tip="Звук выключен. Подсказки остаются" end
    end
    label("tip",16,y,310,21,tip,12,mute,"center")
    button("reset",14,y+28,145,27,"Сброс настроек")
    button("close",167,y+28,159,27,"Готово",true)
    return y+67
end
local function section(id,y,title,right)
    label(id.."Caption",15,y,201,22,title,12,mute)
    label(id.."Legend",218,y,107,22,right,12,mute,"right")
    return y+24
end
local function group(rows,y)
    y=section("party",y,"ГРУППА","Атакуют")
    for i=1,math.min(6,#rows) do
        local k,r="row"..i,rows[i]
        local lvl=number(r.level,0,3)
        local danger=levelColor[lvl]
        local count=number(r.count,0,99)
        local hp=r.hp and number(r.hp,0,100)
        local color=hp and (hp<=30 and "FF8585" or hp<=55 and "F0C87C" or teal) or mute
        slab(k.."Bg",11,y,318,23,r.cover and "153D43" or lvl>0 and levelBg[lvl] or "172532")
        slab(k.."Sign",11,y,3,23,r.cover and teal or lvl>0 and danger or "31485A")
        label(k.."User",20,y,104,23,r.name,13,front)
        slab(k.."Track",128,y+9,49,5,"2D4352")
        if hp and hp>0 then slab(k.."HP",128,y+9,49*hp/100,5,color) end
        label(k.."Value",179,y,39,23,hp and hp.."%" or "-",12,color,"right")
        local tag=(r.tag and r.tag~="" and r.tag) or levelText[lvl]
        label(k.."Tag",224,y,77,23,tag,12,r.cover and teal or lvl>0 and danger or secondary,"center")
        label(k.."Hits",302,y,19,23,count>0 and count or "-",13,count>0 and danger or mute,"right")
        y=y+25
    end
    return y+4
end
local function sources(rows,y)
    y=section("damage",y,"АТАКУЮЩИЕ","Доля урона")
    for i=1,math.min(3,#rows) do
        local k,r="foe"..i,rows[i]
        local amt=number(r.pct,0,100)
        label(k.."Who",16,y,119,21,r.name,13,secondary)
        slab(k.."Track",139,y+8,137,5,"293A48")
        if amt>0 then slab(k.."Damage",139,y+8,137*amt/100,5,i==1 and "F2B769" or "A28C71") end
        label(k.."Value",278,y,46,21,amt.."%",13,front,"right")
        y=y+22
    end
    return y+4
end
local function report(rows,y)
    y=y+3
    for i=1,math.min(6,#rows) do
        local k,r="stat"..i,rows[i]
        if i%2==1 then slab(k.."Band",10,y,320,27,"172533") end
        label(k.."Label",17,y,208,27,r.name,13,secondary)
        label(k.."Value",226,y,97,27,r.value,14,teal,"right")
        y=y+27
    end
    return y+4
end
local function forecastBand(v,y)
    local warning=v.danger and "FF878B" or "FFD47C"
    local hint=v.skill and v.skill~=""
    local h=v.combo and 68 or hint and 45 or 27
    part("riskBand","Rim",10,y,320,h,v.danger and "45212B" or "3B301F")
    slab("riskStrip",10,y+6,3,h-12,warning)
    label("riskIcon",15,y,20,h,"!",19,warning,"center")
    label("riskText",36,y+3,v.combo and 139 or 286,21,v.forecast,14,warning)
    if v.combo then
        local b=v.combo
        label("riskOwner",177,y+3,143,21,b.who,13,warning,"right")
        label("riskSkill",36,y+24,218,19,b.first,13,front)
        label("riskTime1",255,y+24,65,19,b.firstTime,13,warning,"right")
        label("riskSecond",36,y+44,218,19,b.second,13,front)
        label("riskTime2",255,y+44,65,19,b.secondTime,13,warning,"right")
    elseif hint then label("riskSkill",36,y+24,286,18,v.skill,13,front) end
    return y+h+5
end
local function cooldownRows(list,y)
    y=section("cdList",y,"КД ПРОТИВНИКОВ","Осталось")
    for i,r in ipairs(list) do
        local k="cdLine"..i
        local color=r.soon and "F3BC69" or teal
        slab(k.."Bg",11,y,318,25,"182837")
        label(k.."Player",17,y,87,22,r.name,12,secondary)
        label(k.."Spell",108,y,157,22,r.ability,12,front)
        label(k.."Time",265,y,57,22,r.time,13,color,"right")
        if r.fill>0 then slab(k.."Fill",12,y+23,316*r.fill,2,color) end
        y=y+27
    end
    return y+3
end
local function body(v,lvl,ink,predict)
    local y=40
    local note=v.note and v.note~=""
    local sub=v.subtitle and v.subtitle~=""
    local h=34+(sub and 21 or 0)+(note and 19 or 0)
    part("notice","Rim",10,y,320,h,levelBg[lvl])
    slab("accent",10,y+6,3,h-12,ink)
    label("alert",21,y+3,300,28,v.title or "Угрозы нет",18,ink)
    local nextY=y+31
    if sub then
        label("sub",21,nextY,300,20,v.subtitle,14,front)
        nextY=nextY+21
    end
    if note then label("note",21,nextY,300,18,v.note,13,secondary) end
    y=y+h+5
    if predict then y=forecastBand(v,y) end
    if not v.stats and cfg.predict and v.cooldowns and #v.cooldowns>0 and (not cfg.compact or v.cdPage) then
        y=cooldownRows(v.cooldowns,y)
    end
    if v.stats then
        y=report(v.metrics or {},y)
    elseif not cfg.compact and not v.cdPage then
        if cfg.team and v.rows and #v.rows>0 then y=group(v.rows,y) end
        if cfg.detail and v.attackers and #v.attackers>0 then y=sources(v.attackers,y) end
    end
    return y+6
end
-- These are transparent siblings of the main panel. They never intercept
-- a target click, even when the user has the settings or cooldown pane open.
local function assist(b)
    local active=b.state=="now"
    local tint=active and "73F2D4" or "FAD18A"
    local h=b.hint and 72 or 54
    local tag=active and "ПРИКРОЙ" or b.state=="fade" and "СКОРО" or "ОПАСНО"
    part("assistEdge","Rim",0,0,300,h,active and "47C7B5" or "BD9359")
    part("assistBg","Rim",1,1,298,h-2,active and "102C36" or "302B25")
    part("assistIcon","Shield",8,8,31,31,tint)
    label("assistCall",44,3,83,24,tag,14,tint)
    label("assistWho",126,3,120,24,b.who,#b.who>12 and 12 or 15,front)
    label("assistHP",244,3,46,24,b.hp.."%",15,b.hp<=35 and "FF9895" or front,"right")
    local info=(b.class and b.class.."  /  " or "")..b.reason.."  /  Атакуют "..b.count
    label("assistReason",44,25,246,19,info,#info>35 and 11 or 12,secondary)
    if b.hint then label("assistSkill",44,44,246,19,b.hint,12,tint) end
    slab("assistTrack",10,h-6,280,2,"365766")
    if b.hp>0 then slab("assistFill",10,h-6,280*b.hp/100,2,b.hp<=35 and "FF9895" or tint) end
end
local function bursts(v)
    local help=cfg.cover~=5 and cfg.team and cfg.profile~=4 and v.cover
    local n=cfg.predict and cfg.badge~=false and v.bursts and math.min(2,#v.bursts) or 0
    if not help and n==0 then return end
    local offset=help and (help.hint and 78 or 60) or 0
    local bw,bh=size(help and 300 or 246),size(offset+n*52-4)
    badgeX=number((screen.fullVirtualSizeX-bw)/2,0,screen.fullVirtualSizeX-bw)
    badgeY=number(screen.fullVirtualSizeY*.252,0,screen.fullVirtualSizeY-bh)
    if left<badgeX+bw and left+width>badgeX and top<badgeY+bh and top+height>badgeY then
        badgeY=number(top-bh-8,0,screen.fullVirtualSizeY-bh)
        if badgeY+bh>top then
            if left>bw+8 then badgeX=left-bw-8
            elseif left+width+bw+8<=screen.fullVirtualSizeX then badgeX=left+width+8
            else badgeY=number(top+height+8,0,screen.fullVirtualSizeY-bh) end
        end
    end
    if help then assist(help); badgeX=badgeX+size(27) end
    for i=1,n do
        local b,k,y=v.bursts[i],"burst"..i,offset+(i-1)*52
        local red=b.tag=="БУРСТ"
        local tint=red and "FF8886" or "FFCD7A"
        part(k.."Edge","Rim",0,y,246,48,red and "B44D58" or "957241")
        part(k.."BG","Rim",1,y+1,244,46,red and "2D1925" or "2B2520")
        part(k.."Pill","Rim",6,y+5,58,20,red and "6A2737" or "584025")
        label(k.."Tag",7,y+4,56,21,b.tag,13,tint,"center")
        label(k.."Who",71,y+2,119,23,b.who,15,front)
        label(k.."Time",189,y+2,49,23,b.time,14,tint,"right")
        label(k.."Skill",12,y+23,225,19,b.skill,13,"E6DCE3")
        if b.fill>0 then
            slab(k.."Track",9,y+43,228,2,red and "663442" or "5F4A33")
            slab(k.."Fill",9,y+43,228*b.fill,2,tint)
        end
    end
end
function FAUI.render(v)
    if not shell then return end
    last=v or {}
    v=last
    stamp=stamp+1
    zoom=scales[cfg.scale] or 1
    local predict=cfg.predict~=false and not v.stats and v.forecast and v.forecast~=""
    local level=(settingsOpen or v.stats) and 0 or number(v.level,0,3)
    local ink=levelColor[level]
    local open=settingsOpen or v.visible or predict or v.stats or v.demo or cfg.autoHide==false
    local w=open and 340 or 144
    -- The backdrop is created before all foreground widgets.
    local sheet=controls.sheet
    if not sheet then
        controls.sheet={widget=copy(shell,"sheet","Rim")}
    end
    header(v,open,w,ink)
    local h=open and (settingsOpen and preferences() or body(v,level,ink,predict)) or 33
    part("sheet","Rim",1,1,w-2,h-2,base)
    local rim=level==0 and "486576" or ink
    if controls.sheet.rim~=rim then
        shell:SetBackgroundColor(rgb(rim)); controls.sheet.rim=rim
    end
    local changed=width~=size(w) or height~=size(h)
    width,height=size(w),size(h)
    if drag then move(left,top,changed) else move(cfg.x,cfg.y,changed) end
    bursts(v)
    for _,p in pairs(controls) do
        if p.shown and p.stamp~=stamp then p.widget:Show(false); p.shown=false end
    end
end
function FAUI.settings()
    endPool()
    selecting=false
    settingsOpen=not settingsOpen
    FAUI.render(last)
end
local function click(ev)
    local name=ev.widget and ev.widget:GetName() or ev.sender
    if type(name)~="string" or name:sub(1,3)~="FA_" then return end
    local key=name:sub(4)
    if key=="settings" or key=="close" then
        endPool()
        selecting=false
        settingsOpen=(key=="settings" and not settingsOpen)
    elseif pool then
        poolClick(key)
    elseif key=="foePool" and settingsOpen then
        pool=dispatch("openPool")
    elseif key=="defs" then
        page,selecting=1,true
        choices=dispatch("defList") or {}
    elseif key=="prevPage" or key=="nextPage" then
        page=page+(key=="nextPage" and 1 or -1)
    elseif key=="doneDefs" then selecting=false
    elseif key=="clearDefs" then
        dispatch("defClear")
        for _,entry in ipairs(choices) do entry.on=false end
    elseif key:match("^pick[1-8]$") then
        local entry=choices[(page-1)*8+tonumber(key:sub(5))]
        if entry and (entry.on or #cfg.saves<3) then
            dispatch("defPick",entry.key)
            entry.on=not entry.on
        end
    elseif key=="demo" or key=="stats" or key=="cd" then
        settingsOpen,selecting=false,false
        dispatch(key)
    elseif key=="reset" then
        dispatch(key)
    else
        for _,row in ipairs(configRows) do
            if row[1]==key then
                if row[3] then dispatch(key,(tonumber(cfg[key]) or 1)%#row[3]+1)
                else dispatch(key,not cfg[key]) end
                break
            end
        end
    end
    FAUI.render(last)
end
local function startDrag(ev)
    if not dndID or ev.srcId~=dndID then return end
    drag={x=left,y=top,mouseX=ev.posX,mouseY=ev.posY}
    controls.grip.widget:DNDConfirmPickAttempt()
end
local function dragging(ev)
    if not drag or ev.srcId~=dndID or ev.outside then return end
    local sx=screen.fullVirtualSizeX/math.max(1,screen.realSizeX)
    local sy=screen.fullVirtualSizeY/math.max(1,screen.realSizeY)
    move(drag.x+(ev.posX-drag.mouseX)*sx,drag.y+(ev.posY-drag.mouseY)*sy)
end
local function stopDrag(ev)
    if not drag or ev.srcId~=dndID then return end
    drag=nil
    controls.grip.widget:DNDConfirmDropAttempt()
    dispatch("position",{x=left,y=top})
end
local function cancelDrag()
    if drag then move(drag.x,drag.y); drag=nil end
end
local function onResolution()
    screenSize()
    drag=nil
    FAUI.render(last)
end
function FAUI.init(config,action)
    cfg,dispatch=config,action
    if shell then FAUI.render(last); return end
    screenSize()
    shell=copy(mainForm,"panel","Root")
    shell:Show(false)
    FAUI.render({visible=false})
    shell:Show(true)
    dndID=controls.grip.widget:DNDRegisterGeneric(true)
    common.RegisterReactionHandler(click,"FA_Button")
    common.RegisterReactionHandler(queryChanged,"FA_SearchChanged")
    common.RegisterReactionHandler(releaseQuery,"FA_SearchDone")
    common.RegisterEventHandler(startDrag,"EVENT_DND_PICK_ATTEMPT")
    common.RegisterEventHandler(dragging,"EVENT_DND_DRAG_TO")
    common.RegisterEventHandler(stopDrag,"EVENT_DND_DROP_ATTEMPT")
    common.RegisterEventHandler(cancelDrag,"EVENT_DND_DRAG_CANCELLED")
    common.RegisterEventHandler(onResolution,"EVENT_POS_CONVERTER_CHANGED")
end
