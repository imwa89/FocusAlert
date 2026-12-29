-- Run in Lua 5.1 with Engine.lua loaded first. No game state is required.
local passed, checks = 0, 0
local function check(ok, text)
    checks = checks + 1
    assert(ok, text or "check failed")
end
local function near(a, b)
    check(math.abs(a - b) < 0.00001, tostring(a) .. " vs " .. tostring(b))
end
local function test(name, fn)
    local e = FAEngine.new()
    local u = { a = {hp=98,maxhp=1000}, b = {hp=80,maxhp=1000}, c = {hp=62,maxhp=1000} }
    local ok, msg = pcall(fn, e, u)
    assert(ok, name .. " " .. tostring(msg))
    passed = passed + 1
end
local function burst(e, t, dst, dmg, src1, src2)
    e:hit(t, src1 or 1, dst, dmg, 91)
    e:hit(t, src2 or 2, dst, dmg, 92)
end

test("idle state",function(e,u)
    local r = e:step(0,u)
    for k in pairs(u) do
        local a = r[k]
        check(a.level == 0 and a.count == 0 and a.pct == 0 and a.switched == 0 and a.from == nil and #a.attackers == 0)
    end
end)
test("strict rolling window",function(e,u)
    burst(e,0,"a",40)
    check(e:step(0,u).a.level == 1)
    check(e:step(219,u).a.level == 1)
    check(e:step(220,u).a.level == 2)
    check(e:step(1499,u).a.level == 2)
    local r = e:step(1500,u).a
    check(r.level == 0 and r.pct == 0 and r.count == 0)
end)
test("owner and pet aggregate, opaque keys",function(e,u)
    local owner, other, dst = {}, {}, {}
    u[dst] = {hp=81,maxhp=2000}
    e:hit(0,owner,dst,50,"spell")
    e:hit(1,owner,dst,70,"pet")
    check(e:step(221,u)[dst].count == 1)
    e:hit(222,other,dst,80,"spell")
    local r = e:step(450,u)[dst]
    check(r.level == 2 and r.count == 2)
    near(r.pct,10)
    near(r.attackers[1].pct,60)
    near(r.attackers[2].pct,40)
    check(r.attackers[1].id == owner and r.attackers[2].id == other)
end)
test("ties retain first hit order",function(e,u)
    local one, two = {}, {}
    burst(e,0,"a",50,one,two)
    local r = e:step(300,u).a
    check(r.count == 2 and r.attackers[1].id == one and r.attackers[2].id == two)
end)
test("single strong hit never fakes a group",function(e,u)
    e:hit(0,1,"a",400)
    check(e:step(500,u).a.level == 1)
    u.a.hp = 22
    check(e:step(600,u).a.level == 3)
    u.a.protected = true
    check(e:step(700,u).a.level == 1)
end)
test("unknown source preserves raw percentage",function(e,u)
    e:hit(0,nil,"a",80)
    e:hit(0,1,"a",20)
    local r = e:step(250,u).a
    check(r.count == 1 and r.level == 1)
    near(r.pct,10)
    near(r.attackers[1].pct,20)
end)
test("small periodic ticks do not sound a focus alarm",function(e,u)
    for i=1,20 do e:hit(i, i%3, "a", 9, "dot", true) end
    local r = e:step(300,u).a
    check(r.count == 3 and r.level == 0)
    near(r.pct,18)
end)
test("splash marks first and last victim",function(e,u)
    burst(e,0,"a",65)
    check(e:step(100,u).a.level == 1)
    burst(e,110,"b",70)
    burst(e,205,"c",56)
    local r = e:step(500,u)
    for k in pairs(u) do check(r[k].level == 0 and r[k].count == 2) end
    near(r.a.pct,13)
end)
test("two skills with split damage are not a focus",function(e,u)
    e:hit(0,1,"a",50,40); e:hit(0,1,"b",50,41)
    e:hit(0,2,"a",50,42); e:hit(0,2,"b",50,43)
    local r = e:step(500,u)
    check(r.a.level == 1 and r.b.level == 1)
end)
test("a tiny second hitter cannot elevate a duel to focus", function(e,u)
    e:hit(0,1,"a",110); e:hit(20,2,"a",3)
    check(e:step(500,u).a.level == 1)
end)
test("brief switch stays visible and expires",function(e,u)
    burst(e,0,"a",45)
    check(e:step(300,u).a.level == 2)
    burst(e,700,"b",50)
    local r = e:step(1000,u)
    check(r.a.level == 1 and r.b.level == 2)
    check(r.b.from == "a" and r.b.switched == 2)
    check(e:step(1100,u).b.switched == 2)
    check(e:step(2499,u).b.from == "a")
    local b = e:step(2500,u).b
    check(b.from == nil and b.switched == 0 and b.level == 0)
end)
test("two groups of attackers do not imply a switch",function(e,u)
    burst(e,0,"a",60)
    e:step(300,u)
    burst(e,700,"b",60,2,3)
    local r = e:step(1000,u)
    check(r.b.level == 2 and r.b.from == nil)
end)
test("late transfer between fights rejected",function(e,u)
    burst(e,0,"a",65); e:step(300,u)
    burst(e,1750,"b",65)
    local r = e:step(2100,u)
    check(r.b.level == 2 and r.b.switched == 0)
end)
test("reversal does not leave two active switches",function(e,u)
    burst(e,0,"a",60); e:step(300,u)
    burst(e,600,"b",60); e:step(900,u)
    burst(e,1200,"a",60)
    local r = e:step(1500,u)
    check(r.a.from == "b" and r.a.switched == 2 and r.b.from == nil)
end)
test("third mover joins the same switch only once",function(e,u)
    burst(e,0,"a",60); e:hit(0,3,"a",50,93)
    e:step(300,u)
    burst(e,600,"b",60)
    check(e:step(900,u).b.switched == 2)
    e:hit(970,3,"b",50,93)
    check(e:step(1200,u).b.switched == 3)
    check(e:step(1300,u).b.switched == 3)
    check(e:step(2400,u).b.switched == 0)
end)
test("no critical alert on first low-health member hit by splash",function(e,u)
    u.a.hp = 19
    burst(e,0,"a",95)
    local raw=e:step(100,u).a
    check(raw.level==1 and not raw.focused)
    burst(e,180,"b",105)
    local done=e:step(500,u).a
    check(done.level<2 and not done.focused)
end)
test("old weak hits do not prematurely confirm the new cast",function(e,u)
    u.a.hp = 20
    burst(e,0,"a",10)
    burst(e,500,"a",110)
    local early=e:step(690,u).a
    check(early.level==1 and not early.focused)
    local final=e:step(720,u).a
    check(final.level==3 and final.focused)
end)
test("critical single hit is distinct from coordinated focus",function(e,u)
    u.a.hp = 19
    e:hit(0,1,"a",190,5)
    check(e:step(219,u).a.level==1)
    local result=e:step(220,u).a
    check(result.level==3 and not result.focused)
end)
test("damage divided by maximum health not current HP",function(e,u)
    burst(e,0,"a",45)
    u.a.hp = 31
    local r = e:step(300,u)
    check(r.a.level == 3)
    near(r.a.pct,9)
    u.a.protected = true
    check(e:step(400,u).a.level == 2)
    u.a.protected, u.a.hp, u.a.cc = false, 50, true
    check(e:step(500,u).a.level == 3)
    u.a.cc = false
    check(e:step(600,u).a.level == 2)
end)
test("large concentrated damage at high HP",function(e,u)
    burst(e,0,"a",150)
    check(e:step(300,u).a.level == 3)
end)
test("sensitivity and clamps",function(e,u)
    burst(e,0,"a",29)
    check(e:step(300,u,0.6).a.level == 0)
    check(e:step(300,u,1).a.level == 1)
    check(e:step(300,u,1.4).a.level == 2)
    check(e:step(300,u,50).a.level == 2)
end)
test("invalid inputs and self damage",function(e,u)
    for _,v in ipairs({0,-100,0/0,math.huge,"1",false}) do e:hit(0,1,"a",v) end
    e:hit(0,"a","a",50); e:hit(0,1,nil,100)
    e:hit(nil,1,"a",100); e:hit(0,2,"b",80); u.b.maxhp=0
    check(e:step(300,u).a.pct == 0 and e:step(300,u).b.pct == 0)
    check(next(e:step(400,nil)) == nil)
end)
test("party leave and rejoin",function(e,u)
    burst(e,0,"a",55); e:step(230,u)
    local old = u.a
    u.a = nil
    check(e:step(240,u).a == nil)
    u.a = old
    check(e:step(250,u).a.level == 0)
    burst(e,500,"b",60)
    check(e:step(750,u).b.from == nil)
end)
test("death and revive",function(e,u)
    burst(e,0,"a",50)
    u.a.hp = 0
    check(e:step(300,u).a.level == 0)
    u.a.hp = 100
    check(e:step(400,u).a.level == 0)
end)
test("clock rollback starts a fresh session",function(e,u)
    burst(e,5000,"a",45); e:step(5300,u)
    burst(e,100,"b",60)
    local r = e:step(350,u)
    check(r.a.level == 0 and r.b.level == 2 and r.b.from == nil)
end)
test("ring overflow and recovery",function(e,u)
    for i=1,3500 do e:hit(0,1,"a",1,"dot",true) end
    check(e.size == 2048)
    near(e:step(100,u).a.pct,204.8)
    burst(e,2000,"a",40)
    check(e:step(2300,u).a.level == 2 and e.size == 2)
end)
test("replay, determinism and invariants",function(e,u)
    local keys = {"a","b","c"}
    local seed=42
    local function random(n)
        seed=seed*16807%2147483647
        return seed%n+1
    end
    for t=1,1200 do
        for i=1,random(9) do
            e:hit(t*50,random(9),keys[random(3)],random(20),random(8),random(4)==1)
        end
        local r=e:step(t*50,u)
        local rr=e:step(t*50,u)
        for k,b in pairs(r) do
            check(b.level >= 0 and b.level <= 3 and b.count == #b.attackers and b.count <= 9)
            check((b.from == nil and b.switched == 0) or (b.switched >= 2 and b.from ~= k))
            check(b.level == rr[k].level and b.from == rr[k].from and b.switched == rr[k].switched)
            local sum,prior=0,100
            for _,src in ipairs(b.attackers) do
                check(src.pct <= prior and src.pct > 0)
                sum,prior=sum+src.pct,src.pct
            end
            near(sum,b.count > 0 and 100 or 0)
        end
    end
    local clean=e:step(65000,u)
    check(e.size==0 and next(e.last)==nil and next(e.moves)==nil and clean.a.pct==0)
end)
return passed, checks
