package factory.mod_@ID@;

import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.GameType;
import static factory.mod_@ID@.FactoryRoles.*;

final class FactorySmokeRoles {
    static void check(GameTestHelper t){
        var p=t.makeMockPlayer(GameType.SURVIVAL);
        var restored=t.makeMockPlayer(GameType.SURVIVAL);
        try {
            t.assertTrue(index(p)==-1 && !learn(p,0),"inactive character");
            for(int i=0;i<ALL.length;i++){
                var r=ALL[i];
                book(p).putLong("ready",0);
                t.assertTrue(cycle(p) && index(p)==i && !cycle(p),"role and switch lock");
                if(r.battle()!=null){
                    var b=r.battle();
                    var strike=b.entry();
                    t.assertTrue(FactoryRelay.duration(p,100)==b.cooldownPct() && FactoryRelay.duration(p,1)>=1,"cooldown scale");
                    boolean paid=strike.enabled() && strike.cost()<=b.start();
                    t.assertTrue(snapshot(p).energy()==b.start()-(paid?strike.cost():0)
                        && snapshot(p).cap()==b.capacity() && snapshot(p).entry()==(paid?strike.cooldown():0),
                        "entry cost and independent capacity");
                    t.assertTrue(!FactoryRelay.enter(p,false),"entry cooldown or insufficient energy");
                    FactoryRelay.change(p,-10000);
                    t.assertTrue(snapshot(p).energy()==0,"energy minimum");
                    FactoryRelay.change(p,10000);
                    t.assertTrue(snapshot(p).energy()==b.capacity(),"energy maximum");
                    t.assertTrue(snapshot(p).skill()==0 && snapshot(p).dodge()==0,"isolated skill timers");
                    FactoryRelay.bank(p).putLong("skill",p.level().getGameTime()+31+i);
                    FactoryRelay.bank(p).putLong("dodge",p.level().getGameTime()+26+i);
                    FactoryRelay.clear(p);
                    FactoryRelay.open(p,b.trigger());
                    var next=ALL[(i+1)%ALL.length].battle();
                    boolean offer=ALL.length>1 && next!=null && next.link().enabled();
                    t.assertTrue(snapshot(p).window()==(offer?b.window():0),"relay opportunity");
                    FactoryRelay.clear(p);
                }
                var save=progress(p,r);
                t.assertTrue(save.getInt("points")==r.startPoints() && snapshot(p).mask()==0,"isolated points");
                for(int k=0;k<r.killsPerPoint();k++)kill(p);
                t.assertTrue(save.getInt("points")==r.startPoints()+1,"kill reward");
                save.putInt("points",999);
                for(int j=0;j<r.tree().length;j++) {
                    var n=r.tree()[j];
                    if(!n.parent().isEmpty())t.assertTrue(!learn(p,j),"prerequisite");
                }
                save.putInt("points",0);
                t.assertTrue(!learn(p,0) && !learn(p,-1) && !learn(p,r.tree().length),"bad node or insufficient points");
                save.putInt("points",999);
                for(int j=0;j<r.tree().length;j++) {
                    var n=r.tree()[j];
                    int points=save.getInt("points");
                    t.assertTrue(learn(p,j) && !learn(p,j) && save.getInt("points")==points-n.cost(),"pay once");
                }
                t.assertTrue(snapshot(p).mask()==(1<<r.tree().length)-1,"unlock mask");
                t.assertTrue(bonus(p,"power")>=r.power() && bonus(p,"guard")<=75,"passive bounds");
                FactoryRelay.clear(p);
                var nbt=p.saveWithoutId(new CompoundTag());
                restored.load(nbt);
                t.assertTrue(index(restored)==i && snapshot(restored).mask()==snapshot(p).mask()
                    && snapshot(restored).points()==snapshot(p).points(),"role save roundtrip");
                if(r.battle()!=null)t.assertTrue(snapshot(restored).energy()==r.battle().capacity()
                    && snapshot(restored).skill()==31+i && snapshot(restored).dodge()==26+i,"restore energy and cooldown");
                signal(p,"ultimate");
                t.assertTrue(snapshot(p).action().equals("ultimate"),"pose");
            }
            book(p).putLong("ready",0);
            t.assertTrue(cycle(p) && index(p)==-1 && snapshot(p).action().isEmpty(),"restore original player");
            book(p).putLong("ready",0);
            t.assertTrue(cycle(p) && snapshot(p).mask()==(1<<ALL[0].tree().length)-1,"switch back");
            if(ALL[0].battle()!=null){
                t.assertTrue(snapshot(p).skill()==31 && snapshot(p).dodge()==26,"first role timers retained");
                if(ALL.length>1 && ALL[1].battle()!=null && ALL[1].battle().link().enabled()){
                    FactoryRelay.clear(p);
                    FactoryRelay.open(p,ALL[0].battle().trigger());
                    book(p).putLong("ready",0);
                    t.assertTrue(cycle(p) && index(p)==1 && snapshot(p).window()==0,"consume relay once");
                    var b=ALL[1].battle();
                    t.assertTrue(snapshot(p).link()==b.link().cooldown() && snapshot(p).energy()==b.capacity()-b.link().cost()
                        && snapshot(p).action().equals("link") && !FactoryRelay.enter(p,true),"link cost, animation and lock");
                }
                System.out.println("FACTORY_RELAY_PASS "+ALL.length);
            }
            System.out.println("FACTORY_ROLES_PASS "+ALL.length);
        } finally {FactoryRelay.clear(p);p.discard();restored.discard();}
    }
}
