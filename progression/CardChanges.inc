        // Only retain references until the next decision. Resolve positions after
        // the engine finishes sorting, adding and removing cards.
        private readonly System.Collections.Generic.List<(int row,CardModel card,string? source)> changedCards=new();
        private readonly System.Collections.Generic.Dictionary<CardModel,string> values=new(System.Collections.Generic.ReferenceEqualityComparer.Instance);
        private static string Values(CardModel c)=>string.Join("/",c.DynamicVars.Values.Select(v=>v.EnchantedValue))+"|"+CounterText(c)+"|"+c.Enchantment?.Amount;
        private void CardChange(string kind,CardModel card){
            SampleHealth();
            string? source=null;
            if(kind!="成长" && observed!=null){
                // Never infer causality from the preceding pickup.
                foreach(var frame in new System.Diagnostics.StackTrace(false).GetFrames()){
                    var type=frame.GetMethod()?.DeclaringType;
                    while(type!=null && type.IsNested)type=type.DeclaringType;
                    if(type==null || !typeof(RelicModel).IsAssignableFrom(type))continue;
                    source=observed.Relics.FirstOrDefault(r=>r.GetType()==type)?.Id.Entry;
                    break;
                }
            }
            changedCards.Add((changes.Count,card,source));
            changes.Add(new[]{kind,CardChangeName(card)});
        }
        private object[] CardChanges(){
            var deck=observed!.Deck.Cards.ToArray();
            foreach(var card in deck){
                var next=Values(card);
                if(values.TryGetValue(card,out var last) && last!=next &&
                   !changedCards.Any(e=>ReferenceEquals(e.card,card)))CardChange("成长",card);
                values[card]=next;
            }
            var result=changedCards.Select(e=>(object)new {e.row,index=Array.FindIndex(deck,c=>ReferenceEquals(c,e.card)),e.source}).ToArray();
            changedCards.Clear();
            return result;
        }
