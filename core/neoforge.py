"""Emit an independent NeoForge 1.21.1 project, including a test-only source set."""
import hashlib
import json
import re
import tomllib
from pathlib import Path
from .schema import read, validate
from .extensions import GROUPS
from .pixels import skin
from .models import atlas, rig_data, item_model as weapon_model
from .textures import texture
from .sheets import packed
from .plan import parse_tickets, plan_fingerprint

TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pretty(x):
    return (json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf8')


def template(name, context):
    s = (TEMPLATES / name).read_text('utf8')
    return re.sub('@([A-Z_]+)@', lambda m: context[m[1]], s).encode('utf8')


def register(x, block):
    name = x['id']
    if block:
        strength = f"{x.get('hardness', 1.5)}F, {x.get('resistance', 4)}F"
        props = f"BlockBehaviour.Properties.of().strength({strength}).lightLevel(s -> {x.get('light', 0)})"
        return (f'var block_{name} = BLOCKS.registerSimpleBlock("{name}", {props});\n'
                f'        ENTRIES.add(ITEMS.registerSimpleBlockItem("{name}", block_{name}));')
    props = f"new Item.Properties().stacksTo({x.get('stack', 64)})"
    if 'food' in x:
        f = x['food']
        props += (f".food(new FoodProperties.Builder().nutrition({f['nutrition']})"
                  f".saturationModifier({f['saturation']}F).build())")
    return f'ENTRIES.add(ITEMS.registerSimpleItem("{name}", {props}));'


def loot(item):
    return {'type': 'minecraft:block', 'pools': [{
        'rolls': 1, 'entries': [{'type':'minecraft:item','name':item}],
        'conditions':[{'condition':'minecraft:survives_explosion'}]}]}


CHUNK_SIZE = 64


def batches(lines, tests=False):
    """Keep each registration or test method bounded, including its local variables."""
    calls, definitions = [], []
    name = 'checkPart' if tests else 'registerPart'
    args = 'GameTestHelper test' if tests else ''
    for start in range(0, len(lines), CHUNK_SIZE):
        method = name + str(start // CHUNK_SIZE)
        calls.append(method + ('(test);' if tests else '();'))
        body = []
        if tests:
            body += ['var recipes = test.getLevel().getRecipeManager();',
                     'var access = test.getLevel().registryAccess();']
        body.extend(lines[start:start+CHUNK_SIZE])
        definitions.append(f'    private static void {method}({args}) {{\n        ' +
                           '\n        '.join(body) + '\n    }')
    return '\n        '.join(calls), '\n\n'.join(definitions)


def material(model,tile,payload,assets,group,name):
    if 'sheets' not in model:
        return model,atlas(model,tile)
    mapped,image,originals=packed(model)
    folder=assets+f'factory_sheets/{group}/{name}/'
    payload[folder+'index.json']=pretty([t['name'] for t in model['sheets']])
    for i,raw in enumerate(originals):
        payload[folder+str(i)+'.png']=raw
    if group=='mobs':
        mapped['textured']=True
    return mapped,image


def check_item_atlas(files, mid):
    """Local sprites in generated models must be discoverable by the 1.21.1 block atlas."""
    base = f'src/main/resources/assets/{mid}/'
    for path, raw in files.items():
        if not path.startswith(base+'models/') or not path.endswith('.json'):
            continue
        for ref in json.loads(raw).get('textures', {}).values():
            if not ref.startswith(mid+':'):
                continue
            sprite = ref.split(':',1)[1]
            if not sprite.startswith(('item/', 'block/')) or base+'textures/'+sprite+'.png' not in files:
                raise ValueError(f'{path} 引用了未收录到物品或方块图集的贴图 {ref}')


def render(folder):
    mid = folder.name
    p = read(folder / 'project.json')
    recipes = validate(p, mid)
    files, steps, java, assertions = {}, [], [], []
    def add(step, depends, title, payload):
        digests = {k:sha(v) for k,v in sorted(payload.items())}
        steps.append(dict(id=step, deps=depends, route='script',
                          summary=title + ' ' + sha(pretty(digests))))
        files[step] = payload

    ctx = dict(ID=mid, VERSION=p['version'], NAME=json.dumps(p['name'],ensure_ascii=False),
               LICENSE=json.dumps(p.get('license','All Rights Reserved'),ensure_ascii=False))
    meta = template('mods.toml',ctx)
    combo_enabled=any('combo' in w for w in p.get('weapons',[]))
    if combo_enabled:
        meta+=f'\n[[mixins]]\nconfig="{mid}.factory.mixins.json"\n'.encode()
    roles=p.get('characters',[])
    if roles:
        meta+=f'\n[[mixins]]\nconfig="{mid}.roles.mixins.json"\n'.encode()
    tomllib.loads(meta.decode())
    root = 'src/main/resources/'
    assets, data = root + 'assets/' + mid + '/', root + 'data/' + mid + '/'
    from .toolchain import wrapper_files
    add('project', [], '创建独立工程 ' + mid, {
        **wrapper_files(),
        root+'META-INF/licenses/MC-ModFactory.txt':(TEMPLATES.parent/'LICENSE').read_bytes(),
        root+'META-INF/licenses/NeoForged-MDK.txt':(TEMPLATES.parent/'licenses/NeoForged-MDK.txt').read_bytes(),
        'build.gradle':template('build.gradle',ctx), 'settings.gradle':template('settings.gradle',ctx),
        root+'META-INF/neoforge.mods.toml':meta, 'factory-project.json':pretty(p)})
    langs = {k:{'itemGroup.' + mid:p.get(field,p['name'])} for k,field in [('zh_cn','name'),('en_us','en')]}
    entries = []
    for group,kind in [('items','item'),('blocks','block')]:
        block = group == 'blocks'
        for x in p[group]:
            name = x['id']
            key = f'{mid}:{name}'
            entries.append('entry.' + name)
            java.append(register(x,block))
            for lang, field in [('zh_cn','name'),('en_us','en')]:
                langs[lang][f'{kind}.{mid}.{name}'] = x.get(field,x['name'])
            payload = {assets+f'textures/{kind}/{name}.png':texture(folder,x,block)}
            if block:
                model = mid + ':block/' + name
                payload[assets+f'blockstates/{name}.json'] = pretty({'variants':{'':{'model':model}}})
                payload[assets+f'models/block/{name}.json'] = pretty({'parent':'minecraft:block/cube_all','textures':{'all':model}})
                payload[data+f'loot_table/blocks/{name}.json'] = pretty(loot(key))
                item_model = {'parent':model}
                assertions.append(f'test.assertTrue(BuiltInRegistries.BLOCK.containsKey(ResourceLocation.parse("{key}")), "{key} block");')
            else:
                item_model = {'parent':'minecraft:item/generated','textures':{'layer0':mid+':item/'+name}}
            payload[assets+f'models/item/{name}.json'] = pretty(item_model)
            assertions.append(f'test.assertTrue(BuiltInRegistries.ITEM.containsKey(ResourceLocation.parse("{key}")), "{key} item");')
            add(entries[-1], ['project'], ('方块 ' if block else '物品 ') + key, payload)
    sources = {}
    ctx['BULLET_HASH']='disabled'
    engines=set()
    extensions = []
    extra = []
    tags = {}
    gear=p.get('weapons') or p.get('armor')
    ctx.update(ROLE_DURATION='ticks',ROLE_BANK='',ROLE_ENERGY='',ROLE_PAY='',ROLE_TICK='',ROLE_HIT='',ROLE_PERFECT='',ROLE_CAP='capacity',
               ROLE_COOL='',ROLE_LOCK='',ROLE_GATE='',ROLE_GAIN='',DODGE_POSE='',CHARGE_POSE='',ULTIMATE_POSE='')
    if roles:
        from .roles import skin as role_skin, source
        extra.extend(['FactoryRoles','FactoryRoleClient','FactorySmokeRoles','FactoryRelay','FactoryAvatar','FactoryMesh','FactoryMorph','FactorySkinning',
                      'FactoryDynamics','FactoryCloth','FactoryIk','FactoryGround','FactoryTerrain','FactorySoft','FactoryBullet'])
        if not p.get('mobs'):extra.append('FactoryRig')
        ctx['ROLE_DURATION']='FactoryRelay.duration(p,ticks)'
        ctx['ROLE_BANK']='if(FactoryRelay.active(p))return FactoryRelay.bank(p);'
        ctx['ROLE_ENERGY']='if(FactoryRelay.active(p))return FactoryRelay.energy(p);'
        ctx['ROLE_PAY']='if(FactoryRelay.active(p)){FactoryRelay.change(p,delta);return;}'
        ctx['ROLE_TICK']='if(!FactoryRelay.active(p))'
        ctx['ROLE_HIT']='FactoryRelay.active(p)?FactoryRelay.profile(p).gain():'
        ctx['ROLE_PERFECT']='FactoryRelay.open(p,"perfect");'
        ctx['ROLE_CAP']='(FactoryRelay.active(p)?FactoryRelay.profile(p).capacity():capacity)'
        if any('battle' in r for r in roles):
            ctx['ROLE_COOL']='if(!p.level().isClientSide())return FactoryActions.data(p,item).getLong("skill")>p.level().getGameTime();'
            ctx['ROLE_LOCK']='if(!p.level().isClientSide()){FactoryActions.data(p,item).putLong("skill",p.level().getGameTime()+FactoryActions.duration(p,ticks));return;}'
        assertions.append('FactorySmokeRoles.check(test);')
        extensions.append('bus.addListener(FactoryRoles::register);')
        ctx['ROLE_DATA']=','.join('read("'+source(r)+'")' for r in roles)
        ctx['ROLE_CLEAR']='FactoryActions.reset(p);' if gear else ''
        ctx['ROLE_METER']="""
            if(action!=null && action.key.equals("charge") && !FactoryActions.charging(p)){
                MOVES.remove(p);action=null;
            }
            var item=p.getMainHandItem().getItem();
            var combo=FactoryCombo.ITEMS.get(item);
            if(combo!=null && combo.arts()!=null){
                var a=combo.arts();
                if(!FactoryRelay.active(p)){energy=a.energy(p,item);cap=a.capacity();}
                if(a.ultimate()!=null)ult=(int)Math.max(0,FactoryActions.data(p,item).getLong("ultimate")-now);
            }""" if gear else ''
        ctx['ROLE_GATE']="""if(action==DODGE && !FactoryRoles.allowed(p,"dodge")
                || action==BEGIN && !FactoryRoles.allowed(p,"charge")
                || action==ULT && !FactoryRoles.allowed(p,"ultimate"))return false;"""
        ctx['ROLE_GAIN']='+FactoryRoles.bonus(p,"energy")'
        for k in ('dodge','charge','ultimate'):
            ctx[k.upper()+'_POSE']=f'FactoryRoles.signal(p,"{k}");'
        mixins=['FactorySkinMixin','FactoryPoseMixin']
        for cls in mixins:
            sources[f'src/main/java/factory/mod_{mid}/mixin/{cls}.java']=template(cls+'.java',ctx)
        sources[root+mid+'.roles.mixins.json']=pretty({
            'required':True,'minVersion':'0.8','package':f'factory.mod_{mid}.mixin',
            'compatibilityLevel':'JAVA_21','client':mixins,'injectors':{'defaultRequire':1}})
        for r in roles:
            if 'mesh' in r:
                from .mesh import resources
                sources.update(resources(folder,r,assets,engines=engines))
                if 'bullet' in engines and ctx['BULLET_HASH']=='disabled':
                    from .native_lib import checked_binary
                    binary,ctx['BULLET_HASH']=checked_binary(TEMPLATES.parent)
                    sources[root+'factory/mod_'+mid+'/factorybullet.dll']=binary
                    for notice in ('Bullet.txt','libcxx.txt','libcxxabi.txt','libunwind.txt','mingw.txt'):
                        sources[root+'META-INF/licenses/'+notice]=(TEMPLATES.parent/'licenses'/notice).read_bytes()
            if 'model' in r:
                name=r['id']
                model,image=material(r['model'],64,sources,assets,'characters',name)
                sources[assets+f'rigs/players/{name}.json']=pretty(rig_data(model))
                sources[assets+f'textures/players/{name}.png']=image
            sources[assets+'textures/characters/'+r['id']+'.png']=role_skin(r)
        for locale,words in [('zh_cn',['战技','切换角色','技能树','按 %s 选择角色','增伤 +%s%%','减伤 +%s%%','击杀回血 +%s','命中回能 +%s','解锁闪避','解锁蓄力','解锁大招']),
                             ('en_us',['Combat','Switch character','Skill tree','Press %s to select a character','Damage +%s%%','Guard +%s%%','Heal on kill +%s','Energy on hit +%s','Unlock dodge','Unlock charge','Unlock ultimate'])]:
            for code,label in zip(('category','swap','tree','select','power','guard','heal','energy','dodge','charge','ultimate'),words):
                prefix='key' if code in ('category','swap','tree') else 'role'
                langs[locale][f'{prefix}.{mid}.{code}']=mid+' · '+label if code=='category' else label
    if gear:
        extra.extend(['FactoryGear','FactorySkill','FactorySmokeSkill','FactoryCombo','FactoryArts','FactoryActions'])
        if combo_enabled:
            extra.extend(['FactorySwing','FactorySmokeCombo','FactorySmokeArts','FactorySmokeActions'])
            extensions.append('bus.addListener(FactoryCombo::register);')
            if any(any(k in w.get('arts',{}) for k in ('dodge','charge','ultimate')) for w in p['weapons']):
                extra.append('FactoryKeys')
                extensions.append('bus.addListener(FactoryActions::register);')
                for locale,words in [('zh_cn',['战技','闪避','蓄力攻击','大招']),('en_us',['Combat','Dodge','Charge','Ultimate'])]:
                    for code,label in zip(('category','dodge','charge','ultimate'),words):
                        langs[locale][f'key.{mid}.{code}']=mid+' · '+label if code=='category' else label
            sources[f'src/main/java/factory/mod_{mid}/mixin/FactoryArmMixin.java']=template('FactoryArmMixin.java',ctx)
            sources[root+mid+'.factory.mixins.json']=pretty({
                'required':True,'minVersion':'0.8','package':f'factory.mod_{mid}.mixin',
                'compatibilityLevel':'JAVA_21','client':['FactoryArmMixin'],'injectors':{'defaultRequire':1}})
        extensions.append('FactoryGear.MATERIALS.register(bus);')
    if p.get('mobs'):
        extra.extend(['FactoryMobs','FactoryMobClient','FactoryRig','FactoryMotion'])
        ctx['RIG_IDS'] = ','.join(json.dumps(m['id']) for m in p['mobs'] if 'model' in m)
        if ctx['RIG_IDS']:
            assertions.append('test.assertTrue(Math.abs(FactoryMotion.angle(new float[][]{{0,0},{10,90}},5,1)-Math.PI/4)<0.00001,"rotation interpolation");')
        extensions.extend(['FactoryMobs.TYPES.register(bus);','bus.addListener(FactoryMobs::attributes);'])
    if (combo_enabled or roles) and 'FactoryMotion' not in extra:
        extra.append('FactoryMotion')
    ctx['EXTENSIONS'] = '\n        '.join(extensions)
    if extra:
        extra.append('FactorySmokeGear')
    slots = {'helmet':'head','chestplate':'chest','leggings':'legs','boots':'feet'}
    for group in GROUPS:
        for x in p.get(group,[]):
            name = x['id']
            key = mid+':'+name
            deps = ['project']
            entries.append('entry.'+name)
            model = 'handheld' if group=='weapons' else 'generated'
            payload = {assets+f'textures/item/{name}.png':texture(folder,x,False),
                       assets+f'models/item/{name}.json':pretty({'parent':'minecraft:item/'+model,
                           'textures':{'layer0':mid+':item/'+name}})}
            for lang,field in [('zh_cn','name'),('en_us','en')]:
                title = x.get(field,x['name'])
                if group=='mobs':
                    langs[lang][f'entity.{mid}.{name}']=title
                    title+= ' 刷怪蛋' if lang=='zh_cn' else ' Spawn Egg'
                langs[lang][f'item.{mid}.{name}']=title
            if group=='weapons':
                axe = str(x['shape']=='axe').lower()
                vals = ', '.join(str(x[a]) for a in ('durability','damage','speed','reach'))
                if 'model' in x:
                    model,sprite=material(x['model'],4,payload,assets,'weapons',name)
                    payload[assets+f'textures/item/factory/{name}.png'] = sprite
                    payload[assets+f'models/item/{name}.json'] = pretty(weapon_model(model,mid+':item/factory/'+name))
                skill = 'null'
                if 'skill' in x:
                    s = x['skill']
                    skill = (f'new FactorySkill("{s["type"]}",{s["power"]}F,{s["cooldown"]},{s["cost"]},'
                             f'{s.get("radius",0)},{s.get("angle",0)})')
                    assertions.append(f'FactorySmokeSkill.check(test,"{key}",{skill});')
                    zh,en = {'sweep':('横扫','Sweep'),'pulse':('震荡','Pulse'),'heal':('治疗','Heal')}[s['type']]
                    desc = 'skill.'+mid+'.'+s['type']
                    langs['zh_cn'][desc] = '主手右键 · '+zh+' %s · 冷却 %s 秒'
                    langs['en_us'][desc] = 'Main hand use · '+en+' %s · %s s cooldown'
                combo='null'
                if 'combo' in x:
                    spec=x['combo']
                    parts=[]
                    for i,step in enumerate(spec['steps']):
                        frames=','.join('{'+','.join(str(n)+'F' for n in frame)+'}' for frame in step['keys'])
                        parts.append('new FactoryCombo.Step('+str(step['length'])+','+str(step['multiplier'])+'F,new float[][]{'+frames+'})')
                        for table in langs.values():
                            table[f'combo.{mid}.{name}.{i}']='[%s/%s] '+step['name']
                    arts='null'
                    if 'arts' in x:
                        from .arts import encode
                        arts='FactoryArts.read("'+encode(x['arts'])+'")'
                        for i,step in enumerate(x['arts'].get('air',{}).get('steps',[]),len(parts)):
                            for table in langs.values():
                                table[f'combo.{mid}.{name}.{i}']='↑ [%s/%s] '+step['name']
                        assertions.append(f'FactorySmokeActions.check(test,"{key}");')
                        assertions.append(f'FactorySmokeArts.check(test,"{key}",{skill});')
                    combo='new FactoryCombo('+str(spec['window'])+',new FactoryCombo.Step[]{'+','.join(parts)+'},'+arts+')'
                    assertions.append(f'FactorySmokeCombo.check(test,"{key}",{len(parts)});')
                supplier = f'() -> FactoryGear.weapon({axe}, net.minecraft.world.item.Tiers.{x["material"].upper()}, {vals}, {skill}, {combo})'
                check = f'weapon(test,"{key}",{axe},{vals})'
                tag = 'axes' if x['shape']=='axe' else 'swords'
                tags.setdefault(tag,[]).append(key)
            elif group=='armor':
                unit = slots[x['slot']]
                supplier = (f'FactoryGear.armor("{name}",net.minecraft.world.item.ArmorItem.Type.{x["slot"].upper()},'
                    f'net.minecraft.world.item.ArmorMaterials.{x["material"].upper()},'
                    f'{x["durability"]},{x["defense"]},{x["toughness"]}F,{x["resistance"]}F)')
                check = (f'armor(test,"{key}","{unit.upper()}",{x["durability"]},'
                         f'{x["defense"]},{x["toughness"]},{x["resistance"]})')
                tags.setdefault(unit+'_armor',[]).append(key)
            else:
                vals = ', '.join(str(x[a]) for a in ('health','speed','damage','defense'))
                supplier = f'FactoryMobs.create("{name}","{x["species"]}",0x{x["color"][1:]},{vals})'
                check = f'mob(test,"{key}",{vals})'
                if 'model' in x:
                    model,sprite=material(x['model'],64,payload,assets,'mobs',name)
                    payload[assets+f'rigs/{name}.json'] = pretty(rig_data(model))
                    payload[assets+f'textures/entity/{name}.png'] = sprite
                else:
                    payload[assets+f'textures/entity/{name}.png'] = skin(x)
                drop = x.get('drop')
                if drop:
                    if ':' not in drop:
                        deps.append('entry.'+drop)
                        drop=mid+':'+drop
                    payload[data+f'loot_table/entities/{name}.json'] = pretty({
                        'type':'minecraft:entity','pools':[{'rolls':1,'entries':[{'type':'minecraft:item','name':drop}]}]})
            java.append(f'ENTRIES.add(ITEMS.register("{name}", {supplier}));')
            assertions.append('FactorySmokeGear.'+check+';')
            add(entries[-1],deps,group+' '+key,payload)
    for tag,ids in tags.items():
        sources[root+f'data/minecraft/tags/item/{tag}.json'] = pretty(dict(replace=False,values=ids))
    for cls in extra:
        prefix = 'smoke' if cls.startswith('FactorySmoke') else 'src/main'
        sources[f'{prefix}/java/factory/mod_{mid}/{cls}.java'] = template(cls+'.java',ctx)
    for i,(name,r) in enumerate(recipes.items()):
        rid = f'{mid}:{name}'
        result = r['result']
        ingredients = list(r.get('key',{}).values()) + r.get('ingredients',[]) + [r.get('ingredient',{}),result]
        refs = {a.get('item',a.get('id','')) for a in ingredients}
        deps = sorted('entry.' + ref.split(':')[1] for ref in refs if ref.startswith(mid+':'))
        add('recipe.'+name, deps, '配方 ' + rid, {data+f'recipe/{name}.json':pretty(r)})
        assertions.append(
            f'var item{i} = recipes.byKey(ResourceLocation.parse("{rid}")).orElseThrow().value().getResultItem(access);\n        '
            f'test.assertTrue(item{i}.is(BuiltInRegistries.ITEM.get(ResourceLocation.parse("{result["id"]}"))) && '
            f'item{i}.getCount() == {result["count"]}, "{rid} result");')
    ctx['REGISTER'], ctx['REGISTER_METHODS'] = batches(java)
    ctx['ASSERTIONS'], ctx['CHECK_METHODS'] = batches(assertions, tests=True)
    sources.update({assets+'lang/'+k+'.json':pretty(v) for k,v in langs.items()})
    for prefix,cls in [('src/main','FactoryMod'),('smoke','FactorySmoke')]:
        sources[f'{prefix}/java/factory/mod_{mid}/{cls}.java'] = template(cls+'.java',ctx)
    add('assemble', entries+['recipe.'+k for k in recipes], '注册、语言文件和测试', sources)
    ordered = parse_tickets(steps)
    payload = {k:v for t in ordered for k,v in files[t.id].items()}
    check_item_atlas(payload, mid)
    return p, payload, dict(fingerprint=plan_fingerprint(ordered), tasks=steps,
                            order=[t.id for t in ordered], files={k:sha(v) for k,v in payload.items()})


def write_source(dest, files):
    for name, content in files.items():
        path = dest / name
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open('xb') as out:
            out.write(content)
        if name == 'gradlew':
            path.chmod(0o755)
