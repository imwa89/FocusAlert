-- FocusAlert. Client-independent combat model. All timestamps are in ms.
FAEngine = {}
FAEngine.__index = FAEngine

local WINDOW, COHIT, LIMIT = 1500, 220, 2048
FAEngine.windowMs = WINDOW

local function finite(n)
    return type(n) == "number" and n - n == 0
end

function FAEngine.new()
    return setmetatable({ events = {}, first = 1, size = 0, last = {}, moves = {} }, FAEngine)
end

local function advance(e, now)
    if e.time and now < e.time then
        -- Client clock reset, e.g. a zone change. Never join two sessions.
        e.events, e.first, e.size, e.last, e.moves = {}, 1, 0, {}, {}
    end
    e.time = now
    while e.size > 0 and now - e.events[e.first].time >= WINDOW do
        e.events[e.first] = nil
        e.first, e.size = e.first % LIMIT + 1, e.size - 1
    end
end

-- The adapter supplies the owner's id for pets, and nil for an unknown source.
function FAEngine:hit(now, src, dst, amount, ability, periodic)
    if not finite(now) or not finite(amount) or amount <= 0 or dst == nil or src == dst then return end
    advance(self, now)
    local splash = false
    if src ~= nil and not periodic then
        -- Tag BOTH sides of a co-hit, including the first target of the cast.
        for i = self.size - 1, 0, -1 do
            local h = self.events[(self.first + i - 1) % LIMIT + 1]
            if now - h.time > COHIT then break end
            if h.src == src and h.ability == ability and not h.periodic and h.dst ~= nil and h.dst ~= dst then
                h.splash, splash = true, true
            end
        end
    end
    local tail = (self.first + self.size - 1) % LIMIT + 1
    self.events[tail] = { time = now, src = src, dst = dst, amount = amount,
                          ability = ability, periodic = periodic, splash = splash }
    if self.size == LIMIT then
        self.first = self.first % LIMIT + 1
    else
        self.size = self.size + 1
    end
end

local function byDamage(a, b)
    if a.pct == b.pct then return a.order < b.order end
    return a.pct > b.pct
end

-- Only one vote per known attacker. The strongest recent direct target must
-- take a clear majority of their damage. Old hits fade as a new target emerges.
local function vote(sources, active, scale)
    for src, s in pairs(sources) do
        local b = s.best
        if b and b.weight > s.total * 0.58 and b.direct * scale >= 1.2 then
            local a = active[b.dst]
            a.votes = a.votes + 1
            a.focus = a.focus + b.direct
            a.voters[src] = b.last
        end
    end
end

local function severity(a, u, scale)
    local p, hp = a.confirmed * scale, u.hp
    local focused = a.row.focused
    if not u.protected then
        if focused and (p >= 28 or hp <= 35 or (u.cc and (hp <= 55 or p >= 16))) then return 3 end
        if hp <= 25 and p >= 12 then return 3 end
    end
    if focused then return 2 end
    p = a.pressure * scale
    if p >= 5 or (hp <= 30 and p >= 2.5) then return 1 end
    return 0
end

-- A switch is attributed only if at least two of the SAME attackers were
-- previously observed focusing another party member. No inference from HP.
local function transfers(e, now, active, result)
    for src, p in pairs(e.last) do
        if not active[p.dst] or now - p.time >= WINDOW * 2 then e.last[src] = nil end
    end
    for dst, m in pairs(e.moves) do
        if not active[dst] or not result[m.from] or now - m.time >= WINDOW then e.moves[dst] = nil end
    end
    for dst, a in pairs(active) do
        if result[dst].focused then
            local counts, joined, from, best = {}, {}, nil, 1
            for src, lastHit in pairs(a.voters) do
                local old = e.last[src]
                if not old or old.dst ~= dst then
                    local moved = old and lastHit > old.time and lastHit - old.time <= WINDOW
                    old = { dst = dst, origin = moved and old.dst or nil, start = now }
                    e.last[src] = old
                    if old.origin then joined[old.origin] = true end
                end
                old.time = lastHit
                if old.origin and active[old.origin] and now - old.start < WINDOW then
                    counts[old.origin] = (counts[old.origin] or 0) + 1
                end
            end
            for origin in pairs(joined) do
                local n = counts[origin]
                if n > best then best, from = n, origin end
            end
            if from then
                local m = e.moves[dst]
                if m and m.from == from then
                    -- Late arrivals increase the count without restarting the alert.
                    m.count = math.max(m.count, best)
                else
                    e.moves[from] = nil
                    e.moves[dst] = { from = from, time = now, count = best }
                end
            end
        end
    end
    for dst, m in pairs(e.moves) do
        result[dst].from, result[dst].switched = m.from, m.count
    end
end

function FAEngine:step(now, units, sensitivity)
    if not finite(now) or type(units) ~= "table" then return {} end
    advance(self, now)
    local scale = finite(sensitivity) and math.max(0.6, math.min(1.4, sensitivity)) or 1
    local active, result, sources = {}, {}, {}
    for id, u in pairs(units) do
        local row = { level = 0, count = 0, pct = 0, attackers = {}, switched = 0, focused = false,
                      directPct=0, directAge=WINDOW }
        result[id] = row
        if finite(u.hp) and u.hp > 0 and finite(u.maxhp) and u.maxhp > 0 then
            active[id] = { ratio = 100 / u.maxhp, total = 0, pressure = 0, confirmed = 0, votes = 0,
                           focus = 0, voters = {}, bySrc = {}, row = row }
        end
    end
    for i = 0, self.size - 1 do
        local h = self.events[(self.first + i - 1) % LIMIT + 1]
        local a = active[h.dst]
        if a then
            local pct = h.amount * a.ratio
            a.total = a.total + h.amount
            local age = now - h.time
            local weighted = pct * (h.splash and 0.12 or h.periodic and 0.2 or 1)
            a.pressure = a.pressure + weighted
            -- Show pressure immediately. Hold focus and critical alerts until
            -- the rest of the cast has had time to reach the other members.
            if age >= COHIT then a.confirmed = a.confirmed + weighted end
            if h.src ~= nil then
                local b = a.bySrc[h.src]
                if not b then
                    b = { id = h.src, dst = h.dst, damage = 0, direct = 0, weight = 0, order = i }
                    a.bySrc[h.src] = b
                    local r = a.row
                    r.count = r.count + 1
                    r.attackers[r.count] = b
                end
                b.damage = b.damage + h.amount
                if age >= COHIT and not h.splash and not h.periodic then
                    a.row.directPct=a.row.directPct+pct
                    a.row.directAge=math.min(a.row.directAge,age)
                    local recency = 1 - age / WINDOW
                    local weight = h.amount * recency * recency * recency
                    local s = sources[h.src]
                    if not s then s = { total = 0 }; sources[h.src] = s end
                    s.total = s.total + weight
                    b.direct, b.weight, b.last = b.direct + pct, b.weight + weight, h.time
                    if not s.best or b.weight > s.best.weight then s.best = b end
                end
            end
        else
            -- Do not replay old hits on a member who died or left the party.
            h.dst = nil
        end
    end
    vote(sources, active, scale)
    for id, a in pairs(active) do
        local r = a.row
        r.focused = a.votes >= 2 and a.focus * scale >= 7
        r.pct, r.level = a.total * a.ratio, severity(a, units[id], scale)
        for i = 1, r.count do
            local b = r.attackers[i]
            b.pct = b.damage / a.total * 100
        end
        if r.count > 1 then table.sort(r.attackers, byDamage) end
        for i = 1, r.count do
            local b = r.attackers[i]
            r.attackers[i] = { id = b.id, pct = b.pct }
        end
    end
    transfers(self, now, active, result)
    return result
end
