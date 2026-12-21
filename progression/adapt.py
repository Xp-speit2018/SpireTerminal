from pathlib import Path
def patch(name,*pairs):
 p=Path('build/progress',name+'.cs')
 t=p.read_text('utf8')
 for a,b in pairs:
  assert a in t
  t=t.replace(a,b,1)
 p.write_text(t,encoding='utf8')
patch('Workshop',('const string dir="D:/SteamLibrary/steamapps/workshop/content/2868840/";','var dir=System.IO.Path.Combine(AppContext.BaseDirectory,"..","solver")+"/";'),('dir+"3747602295/"+sub','dir+sub'),('3790899961/CombatSolver.dll','CombatSolver.dll'))
patch('SettlementObserver',('var win = result.Outcome == EpisodeOutcome.Win;', 'var win = result.Outcome == EpisodeOutcome.Win; TerminalProgress.Finish(ctx,win);'))
patch('SavedRunProbe',('Workshop.ObserveSetup();','''Workshop.ObserveSetup();
        if(args.Has("fresh-progress")){
            HostIo.Out.WriteLine(JsonSerializer.Serialize(TerminalProgress.Serialize(MegaCrit.Sts2.Core.Saves.ProgressState.CreateDefault())));
            return 0;
        }'''),('var summary = new SettlementObserver();','TerminalProgress.Pending=null; var summary = new SettlementObserver();'),('settlement=summary.Data','profile_progress=TerminalProgress.Pending,settlement=summary.Data'),('while(reply=="snapshot" || reply=="foresee"){','''while(reply=="snapshot" || reply=="foresee" || reply=="abandon-progress"){
                if(reply=="abandon-progress"){
                    TerminalProgress.Finish(context,false,true);
                    HostIo.Out.WriteLine(JsonSerializer.Serialize(new {profile_progress=TerminalProgress.Pending}));
                    HostIo.Out.Flush();reply=Console.In.ReadLine();continue;
                }'''))
patch('SavedRunProbe',('VeteranProfile.UseTerminalProfile(profile);','{ VeteranProfile.UseTerminalProfile(profile); TerminalProgress.Install(); }'),
('TerminalProgress.Pending=null;', 'TerminalProgress.Pending=null; TerminalProgress.Room=null;'),
(' if(next?.StartsWith("launch "', ''' TerminalProgress.Restoring=null;
 if(next?.StartsWith("checkpoint ")==true){
    using var pair=JsonDocument.Parse(next.Substring(11));
    TerminalProgress.Restoring=pair.RootElement[0].GetString();
    reload=pair.RootElement[1].GetString();
 }
 if(next?.StartsWith("launch "'''),
('new { snapshot=SaveBootstrap.Store?.RoomJson,','new { snapshot=SaveBootstrap.Store?.RoomJson,room_progress=TerminalProgress.Room,'))
patch('SavedRunProbe',('player.RelicObtained+=r=>Emit("遗物+",r.Id.Entry);','''void WatchWax(RelicModel r){
                if(!r.IsWax || r.IsMelted)return;
                void Changed(){
                    if(!r.IsMelted)return;
                    r.StatusChanged-=Changed;
                    Emit("融化",r.Id.Entry);
                }
                r.StatusChanged+=Changed;
            }
            foreach(var r in player.Relics)WatchWax(r);
            player.RelicObtained+=r=>{WatchWax(r);Emit(r.IsWax?"蜡制+":"遗物+",r.Id.Entry);};'''),
('Emit("遗物−",r.Id.Entry)','Emit(r.IsWax?"蜡制−":"遗物−",r.Id.Entry)'),
('relic_state=player.Relics.Select(Counter)', '''wax=player.Relics.Select(r=>r.IsMelted?"melted":r.IsWax?"wax":null).ToArray(),
                relic_state=player.Relics.Select(Counter)'''))
patch('SavedRunProbe',('        private static int? Counter(',Path('progression/RelicView.inc').read_text('utf8')+'        private static int? Counter('),
('                wax=player.Relics', '''                relic_views=pathFlag?player.Relics.Select(RelicView).ToArray():null,
                quests=pathFlag?context.Run.Map.GetAllMapPoints().Where(m=>m.Quests.Count>0).Select(m=>new {pos=m.coord.row+"."+m.coord.col,items=m.Quests.Select(QuestView).ToArray()}).ToArray():null,
                wax=player.Relics'''))
patch('SavedRunProbe',
('text=RelicText(x.Relic)', 'text=RelicText(x.Relic),view=RelicView(x.Relic)'),
('text=RelicText(o.Relic)', 'text=RelicText(o.Relic),view=RelicView(o.Relic)'),
('slots.Add(new {group,name,price=', 'slots.Add(new {group,name,view=entry is MerchantRelicEntry mr && entry.IsStocked && mr.Model!=null?RelicView(mr.Model):null,price='),
('static object RelicView(', 'public static object RelicView('),
('text=Bridge.RelicText(x.ToMutable())','text=Bridge.RelicText(x.ToMutable()),view=Bridge.RelicView(x.ToMutable())'))
patch('SavedRunProbe',
('            observed=player;', '            observed=player; values.Clear(); changedCards.Clear();'),
('Emit(c.CurrentUpgradeLevel>level?"升级":"降级",Name(c))','CardChange(c.CurrentUpgradeLevel>level?"升级":"降级",c)'),
('Emit(c.Enchantment==null?"解除附魔":"附魔",Name(c))','CardChange(c.Enchantment==null?"解除附魔":"附魔",c)'),
('Emit("卡牌+",Name(c))','CardChange("卡牌+",c)'),
('Emit("卡牌−",Name(c))','CardChange("卡牌−",c);values.Remove(c)'),
('            var timeline=changes.ToArray();','            var card_changes=pathFlag?CardChanges():null; changedCards.Clear();\n            var timeline=changes.ToArray();'),
('type = "decision", timeline,','type = "decision", timeline, card_changes, transforms=stats?.CardsTransformed.Select(t=>new[]{t.OriginalCard.Id.Entry,t.FinalCard.Id.Entry}).ToArray(),'))
probe=Path('build/progress/SavedRunProbe.cs').read_text('utf8')
name=probe[probe.index('            string Name(CardModel c)=>'):probe.index('            void Watch(CardModel c)')]
patch('SavedRunProbe',(name,''),('        private string? lastHealth;',Path('progression/CardChanges.inc').read_text('utf8')+name.replace('            string Name','        private string CardChangeName')+'        private string? lastHealth;'))
