-- Exact effect names. Extend these lists with names seen on the live client.
-- Do not infer damage reduction from a generic magic / dispellable flag.
FAEffects = {}
local positive, negative = {}, {}
local function add(dst, kind, names)
    for i = 1, #names do dst[names[i]] = kind end
end

add(positive, "ward", {
    "Черепаха", "Глухая оборона", "Древесная кора", "Маятник",
    "Ледяная цитадель", "Колдовской барьер", "Астральная эгида",
    "Астральная форма", "Сфера отрицания", "Завеса тьмы", "Вуаль тьмы",
    "Акустический барьер", "Резонансный барьер", "Энергобарьер",
    "Покров Света", "Покров света", "Ограждающее слово", "Оберег", "Защита",
    "Щит теней", "Щит крови", "Броня Света", "Броня света", "Святое слово"
})
add(positive, "burst", {
    "Берсерк", "Тёмная мощь", "Темная мощь", "Мания", "Дикая охота",
    "Буйство стихий", "Штормовое предупреждение", "Превосходство"
})
add(negative, "cc", {
    "Оглушение", "Нокдаун", "Дезориентация", "Страх", "Немота",
    "Безмолвие", "Обезоруживание", "Ослепление", "Гипноз",
    "Сон", "Усыпление", "Заморозка", "Очарование", "Узилище"
})

-- Optional exact aliases. No substring matching: resistance/immunity and
-- the actual control may have similar system names.
FAEffects.system = {
    Stun = "cc", Fear = "cc", Sleep = "cc", Silence = "cc",
    Disarm = "cc", Knockdown = "cc", Blind = "cc", Hypnosis = "cc"
}

function FAEffects.kind(info, name)
    if type(info) ~= "table" then return nil end
    local key = info.sysName
    local alias = FAEffects.system[key]
    if info.isPositive == true then
        if alias == "ward" or alias == "burst" then return alias end
        return positive[name] or positive[key]
    end
    if info.isPositive ~= false then return nil end
    if name == "Замедление" then return nil end
    if type(key) == "string" and string.find(string.lower(key), "diminish", 1, true) then return nil end
    if alias == "cc" or negative[name] or negative[key] then return "cc" end
    local g = info.groups
    if type(g) == "table" and (g.controls or g.stuns or g.Disarms or g.fears or g.sleep or g.sleeps) then
        return "cc"
    end
    return nil
end
