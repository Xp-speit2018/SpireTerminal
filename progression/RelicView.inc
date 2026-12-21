        static object RelicView(RelicModel relic)
        {
            string? body=null;
            var more=new System.Collections.Generic.List<object>();
            try {
                foreach(var tip in MegaCrit.Sts2.Core.HoverTips.IHoverTip.RemoveDupes(relic.HoverTips)){
                    if(tip is MegaCrit.Sts2.Core.HoverTips.HoverTip h){
                        if(body==null){body=h.Description;continue;}
                        more.Add(new {title=h.Title,text=h.Description});
                    } else if(tip is MegaCrit.Sts2.Core.HoverTips.CardHoverTip c){
                        more.Add(new {title=c.Card.Title,text=Safe(()=>c.Card.GetDescriptionForPile(PileType.Deck,null))});
                    }
                }
            } catch(Exception) { /* Some icon-backed tips need the graphical client. */ }
            return new {status=relic.Status.ToString(),used=relic.IsUsedUp,stack=relic.StackCount,body,more};
        }
        static object QuestView(AbstractModel q) => q switch {
            RelicModel r=>new {title=Safe(()=>r.Title.GetFormattedText()),text=RelicText(r)},
            CardModel c=>new {title=c.Title,text=Safe(()=>c.GetDescriptionForPile(PileType.Deck,null))},
            _=>new {title=q.Id.Entry,text=""}
        };
