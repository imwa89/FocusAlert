"""Voice keys are stable, ASCII and independent of the order of the class lists."""
# Irina names only the observed opponent's skill. Ally calls stay class-based.
ENEMY = {
    'berserk':'Берсерк', 'rage':'Бойня','bedlam':'Бедлам','lunge':'Смертельный выпад',
    'judgment':'Приговор', 'discharge':'Разряд', 'light':'Частица Света',
    'dark':'Тёмная мощь', 'hand':'Длань тьмы', 'touch':'Касание смерти', 'breath':'Дыхание смерти',
    'hunt':'Дикая охота', 'flame':'Пламенные чары', 'trap':'Охотничий капкан',
    'shot':'Смертельный выстрел','storm':'Штормовая стрела','hail':'Град стрел',
    'front':'Грозовой фронт', 'meteor':'Ледяной метеор',
    'supreme':'Превосходство','psy':'Психоз','entropy':'Энтропия',
    'mania':'Мания','eater':'Пожиратель Искр','chaos':'Поток хаоса',
    'doomsday':'Судный день','entree':'Антре','romance':'Романс','express':'Экспрессия',
    'threat':'Красная угроза','colossus':'Колосс','beasts':'Царь зверей','sky':'Гнев небес',
    'elements':'Буйство стихий','tempest':'Штормовое предупреждение'
}
ENEMY_DEFENSE = {
    'ward':'Оберег','barrier':'Барьер','defend':'Защита','shield':'Щит','shadow':'Щит теней',
    'blood':'Щит крови','lightarmor':'Броня Света','holy':'Святое слово','word':'Ограждающее слово',
    'shroud':'Покров Света','advice':'Напутствие','lighthelp':'Вмешательство Света',
    'martyr':'Щит мученика','unity':'Оплот единства','vow':'Обет Света',
    'shelter':'Заслон','bark':'Древесная кора','shell':'Кровавая корка','spirit':'Праведный дух',
    'balance':'Баланс жизни','return':'Воля к жизни','mist':'Целебный туман','well':'Колодец жизни',
    'seed':'Росток жизни','heal':'Чудесное исцеление','healray':'Целительный Свет',
    'ray':'Живительный Свет','renew':'Обновление','cleanse':'Очищающий прилив',
    'purge':'Очищение','prayer':'Мольба','guard':'Страж','aura':'Аура защиты',
    'health':'Прилив здоровья','bravery':'Прилив храбрости','brave':'Храбрость',
    'song':'Соната','denial':'Речи отрицания','march':'Марш','overture':'Увертюра',
    'acoustic':'Акустический барьер','resonant':'Резонансный барьер',
    'armor':'Крепкая броня','field':'Силовое поле','clinic':'Здравница','sanatorium':'Санаторий',
    'energy':'Энергобарьер','aegis':'Астральная эгида','form':'Астральная форма',
    'magic':'Колдовской барьер','star':'Путеводная звезда','echo':'Петля времени',
    'sphere':'Сфера отрицания','veil':'Завеса тьмы','darkveil':'Вуаль тьмы',
    'turtle':'Черепаха','guardstance':'Глухая оборона','citadel':'Ледяная цитадель',
    'pendulum':'Маятник','veilshadow':'Покров тени','roar':'Рык поддержки',
    'splendor':'Благословение Покровителя','force':'Сила Духа',
}
EXTRA = {
    'jump':'Могучий прыжок','rush':'Рывок','chains':'Вихрь цепей','harpoon':'Гарпун',
    'sweep':'Подсечка','stomp':'Топот','harvest':'Кровавая жатва','bull':'Бычий удар',
    'adrenaline':'Прилив адреналина','headbutt':'Удар щитом','respite':'Передышка','cry':'Боевой клич',
    'sacrifice':'Самопожертвование','shout':'Рёв вожака','courage':'Доблесть','duel':'Вызов',
    'smoke':'Дымное облако','poison':'Ядовитые чары','root':'Опутывающие корни',
    'step':'Шаг сквозь тени','camo':'Камуфляж','blind':'Ослепление','sleep':'Сонная стрела',
    'slow':'Калечащий выстрел','grit':'Стальные шарики','flash':'Вспышка','speed':'Ускорение',
    'cold':'Ледяная статуя','comet':'Ледяная комета','teleport':'Телепортация','snow':'Сугроб',
    'shift':'Сдвиг','supernova':'Сверхновая','blizzard':'Вьюга','twister':'Торнадо',
    'swirl':'Смерч','thunder':'Гром и молнии','tornado':'Грозовая туча','balance':'Равновесие',
    'bloom':'Цветение','path':'Тайная тропа','woods':'Дыхание леса','king':'Владыка леса',
    'stun':'Электрошок','song':'Колыбельная','slumber':'Гипноз','scare':'Страх смерти',
    'mind':'Контакт разумов','horror':'Ужас','phantom':'Призыв фантомов','clone':'Двойник',
    'disintegrate':'Дезинтеграция','impulse':'Импульс','silence':'Безмолвие','prison':'Узилище',
    'angel':'Святой гнев','ground':'Святая земля','smite':'Кара небесная','devotion':'Пылкая молитва',
    'reanimate':'Реанимация','ties':'Узы крови','virus':'Вирус','disease':'Ритуал чумы',
    'fear':'Страх','feast':'Кровавый пир','execution':'Казнь','kingdom':'Астральный план',
    'ritual':'Последний ритуал','sacrifice_dark':'Тёмная жертва','shadowrun':'Полёт тени',
    'sneak':'Тихая поступь','rageform':'Апофеоз','exile':'Изгнание','razor':'Лезвия мучителя',
    'pain':'Разлом боли','tank':'Железный занавес','reaction':'Продувка реактора','draw':'Червоточина',
    'shocker':'Шокер','acid':'Кислотная турель','turret':'Лёгкая турель','mine':'Механический капкан',
    'bomb':'Кислотная бомба','heat':'Концентрат','injection':'Целебная инъекция','reaper':'Душегубка',
    'note':'Ноктюрн','requiem':'Реквием','anthem':'Мелодия войны','cloak':'Мантия певчего',
    'throw':'Сокрушительный бросок','knife':'Летающий клинок','songburst':'Крещендо',
    'unity':'Единение с тенью','revenge':'Возмездие','sentence':'Смертный приговор','break':'Преодоление',
    'invasion':'Вторжение',
    'sword':'Карающий меч','spite':'Злая воля','provoke':'Провокация','fanatic':'Исступление',
}
ENEMY.update({'d_'+k:v for k,v in ENEMY_DEFENSE.items()})
ENEMY.update({'x_'+k:v for k,v in EXTRA.items()})
# These are lookup tags for the voice picker, not claims about the caster.
# Some skills are shared. Their one checkbox applies to every class.
ROLES={
    'Бард':'entree romance express d_shadow d_health d_bravery d_brave d_song d_denial d_march d_overture d_acoustic d_resonant x_courage x_speed x_song x_note x_requiem x_anthem x_cloak x_throw x_knife x_songburst',
    'Воин':'berserk rage bedlam lunge d_turtle x_jump x_rush x_chains x_harpoon x_sweep x_stomp x_harvest x_bull x_adrenaline x_headbutt x_respite x_duel x_provoke',
    'Демонолог':'mania eater chaos d_sphere d_veil d_veilshadow x_duel x_kingdom x_ritual x_sacrifice_dark x_shadowrun x_sneak x_rageform x_exile x_razor x_pain x_invasion x_spite',
    'Жрец':'judgment discharge light d_ward d_lightarmor d_holy d_word d_advice d_unity d_heal d_healray d_ray d_prayer d_bravery d_star x_sacrifice x_courage x_blind x_angel x_smite x_devotion x_fanatic',
    'Инженер':'threat colossus d_health d_bravery d_brave d_field d_clinic d_sanatorium d_energy x_courage x_speed x_teleport x_tank x_reaction x_draw x_shocker x_acid x_turret x_mine x_bomb x_heat',
    'Маг':'front meteor d_magic d_citadel x_flash x_cold x_comet x_snow x_shift x_supernova x_blizzard x_stun x_disintegrate x_silence',
    'Мистик':'supreme psy entropy d_form d_echo x_slumber x_mind x_horror x_phantom x_clone x_impulse',
    'Некромант':'dark hand touch breath d_blood d_shell d_guard d_health d_darkveil x_courage x_step x_scare x_reanimate x_ties x_virus x_disease x_feast x_injection x_reaper',
    'Разведчик':'hunt flame trap shot storm hail d_return d_pendulum x_smoke x_poison x_camo x_sleep x_slow x_grit x_provoke',
    'Храмовник':'doomsday d_shroud d_lighthelp d_martyr d_vow d_shelter x_headbutt x_cry x_duel x_prison x_ground x_execution x_revenge x_sentence x_break x_sword',
    'Язычник':'beasts sky d_bark d_balance d_mist d_well d_seed d_renew d_cleanse d_health d_bravery d_brave d_roar x_shout x_courage x_root x_speed x_twister x_swirl x_thunder x_tornado x_balance x_bloom x_path x_woods x_king',
}
def roles():
    groups={k:[] for k in ENEMY}
    for i,keys in enumerate(ROLES.values(),1):
        for key in keys.split():
            assert key in groups and i not in groups[key],key
            groups[key].append(i)
    return {key:ids or [len(ROLES)+1] for key,ids in groups.items()}
def recordings():
    for key,text in ENEMY.items():
        yield 'foe_'+key,'female',text
def lua():
    groups=roles()
    code=['-- Sorted list and voice index generated from audio/skill_names.py.',
          'names.classes={"'+'","'.join([*ROLES,'Без привязки'])+'"}',
          'names.catalog={']
    for k,v in sorted(ENEMY.items(), key=lambda item:item[1].casefold().replace('ё','е')):
        flags=','.join('[%s]=true'%i for i in groups[k])
        code.append('    {key="'+k+'",name="'+v+'",roles={'+flags+'}},')
    return '\n'.join(code+['}'])
if __name__=='__main__':
    from pathlib import Path
    import json
    here=Path(__file__).parent
    data=[{'id':k,'voice':v,'text':s} for k,v,s in recordings()]
    assert len({x['id'] for x in data})==len(data)
    (here/'spell_voices.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    assert len({x['text'].lower().replace('ё','е') for x in data})==len(data)
    print(len(ENEMY),'enemy recordings')
