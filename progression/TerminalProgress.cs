using System;
using System.Linq;
using System.Text.Json;
using MegaCrit.Sts2.Core.Saves;
using MegaCrit.Sts2.Core.Timeline;
using MegaCrit.Sts2.Core.Timeline.Epochs;
using MegaCrit.Sts2.Core.Nodes.Screens.GameOverScreen;
using MegaCrit.Sts2.Core.Runs;
using SpireHost.Driver;
using SpireHost.Boot;
namespace SpireHost;

internal static class TerminalProgress
{
    // Capture the profile at the same boundary as the run, before room effects.
    public static string? Room,Restoring;
    public static void Install()
    {
        var patch=new HarmonyLib.Harmony("spire.terminal.progress");
        patch.Patch(typeof(HostSaveStore).GetMethod("WriteFile",new[]{typeof(string),typeof(string)})!,
            postfix:new HarmonyLib.HarmonyMethod(typeof(TerminalProgress),nameof(Capture)));
        patch.Patch(typeof(VeteranProfile).GetMethod("Restore")!,
            postfix:new HarmonyLib.HarmonyMethod(typeof(TerminalProgress),nameof(Restore)));
    }
    public static void Capture(string __0)
    {
        if(__0.EndsWith("current_run.save",StringComparison.OrdinalIgnoreCase))
            Room=Serialize(SaveManager.Instance.Progress).ToString();
    }
    public static void Restore()
    {
        if(Restoring==null)return;
        var result=JsonSerializationUtility.FromJson<SerializableProgress>(Restoring);
        if(!result.Success || result.SaveData==null)throw new InvalidOperationException("Invalid room progress");
        SaveManager.Instance.Progress=ProgressState.FromSerializable(result.SaveData,new MegaCrit.Sts2.Core.Saves.Validation.DeserializationContext());
        Room=Restoring;
    }
    public static object? Pending;
    public static object Serialize(ProgressState p)
    {
        var state=p.ToSerializable();
        state.SchemaVersion=SaveManager.Instance.GetLatestSchemaVersion<SerializableProgress>();
        return JsonDocument.Parse(JsonSerializationUtility.ToJson(state)).RootElement.Clone();
    }
    public static void Finish(RunContext context,bool win,bool abandoned=false)
    {
        if(!VeteranProfile.IsTerminalProfile)return;
        try
        {
            var manager=SaveManager.Instance;
            var p=manager.Progress;
            var run=context.Run;
            var save=context.RunManager.ToSave(null);
            if(long.TryParse(Environment.GetEnvironmentVariable("SPIRE_CLOCK_ORIGIN"),out var start))
                save.RunTime=Math.Max(0L,DateTimeOffset.UtcNow.ToUnixTimeSeconds()-start);
            if(win)save.WinTime=save.RunTime;
            manager.UpdateProgressWithRunData(save,win);
            var remaining=manager.GetUnlocksRemaining();
            if(!abandoned && !save.IsCustomGame && remaining>0)
            {
                int threshold=NGameOverScreen.GetScoreThreshold(remaining);
                int points=p.CurrentScore+ScoreUtility.CalculateScore(run,win);
                if(points>=threshold && threshold>0)
                {
                    manager.GrantNextUnlock();
                    points=Math.Min(points-threshold,Math.Max(0,NGameOverScreen.GetScoreThreshold(remaining-1)-1));
                }
                p.CurrentScore=points;
            }
            var first=EpochModel.GetId<NeowEpoch>();
            if(!p.HasEpoch(first))p.UnlockSlot(first);
            for(int pass=0;pass<EpochModel.AllEpochIds.Count();pass++)
            {
                var reveal=manager.GetRevealableEpochs().Where(e=>e.State is EpochState.Obtained or EpochState.ObtainedNoSlot).ToArray();
                if(reveal.Length==0)break;
                foreach(var e in reveal)
                {
                    if(e.State==EpochState.ObtainedNoSlot)p.UnlockSlot(e.Id);
                    p.RevealEpoch(e.Id);
                    // NeowEpoch.QueueUnlocks also grants Silent before expanding the timeline.
                    if(e.Id==first)manager.ObtainEpochOverride(EpochModel.GetId<Silent1Epoch>(),EpochState.ObtainedNoSlot);
                    foreach(var next in EpochModel.Get(e.Id).GetTimelineExpansion())
                        if(!p.HasEpoch(next.Id) || p.Epochs.Any(x=>x.Id==next.Id && x.State==EpochState.ObtainedNoSlot))
                            p.UnlockSlot(next.Id);
                }
            }
            Pending=Serialize(p);
        }
        catch(Exception ex){Console.Error.WriteLine(ex);Pending=null;}
    }
}
