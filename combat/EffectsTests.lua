-- Run after Effects.lua using the same text encoding as the addon.
local checks = 0
local function test(expect, info, name)
    checks = checks + 1
    local kind = FAEffects.kind(info, name)
    assert(kind == expect, tostring(checks) .. ": " .. tostring(kind) .. " vs " .. tostring(expect))
end
for _,name in ipairs({"Черепаха", "Защита", "Ледяная цитадель", "Маятник",
                       "Покров Света", "Резонансный барьер", "Астральная форма"}) do
    test("ward", {isPositive=true}, name)
    test(nil, {isPositive=false}, name)
end
for _,name in ipairs({"Берсерк", "Тёмная мощь", "Темная мощь", "Дикая охота",
                       "Мания", "Превосходство", "Буйство стихий"}) do
    test("burst", {isPositive=true}, name)
    test(nil, {isPositive=false}, name)
end
for _,g in ipairs({"stuns","fears","Disarms","sleep","sleeps","controls"}) do
    test("cc", {isPositive=false,groups={[g]=true}}, "Эффект класса")
    test(nil, {isPositive=true,groups={[g]=true}}, "Эффект класса")
end
test("cc", {isPositive=false}, "Гипноз")
test("cc", {isPositive=false,sysName="Stun"})
test(nil, {isPositive=false,sysName="DiminishingStun",groups={controls=true}}, "Оглушение")
test(nil, {isPositive=false,sysName="StunImmunity"})
test(nil, {isPositive=true,sysName="Stun"}, "Оглушение")
test(nil, {isPositive=false,groups={magics=true,stackablemagics=true}}, "Яд")
test(nil, {isPositive=false,groups={controls=true}}, "Замедление")
test(nil, {isPositive=true}, "Защита от оглушения")
test(nil, {isPositive=true}, "Аспект Защиты")
test(nil, {isPositive=true}, "Доблесть")
test(nil, {isPositive=false,groups="controls"}, "Уязвимость")
test(nil, {}, "Берсерк")
test(nil, nil, nil)
return checks
