using System.Collections;
using System.Reflection;
using MapTileCapture.Protocol;
using MapTileCapture.Server;
using Newtonsoft.Json;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace MapTileCapture.Capture;

/// <summary>
/// Creates a new character and performs a recipe's steps with it. A step that fails ends the stage, since the
/// later steps build on it.
/// </summary>
internal sealed class StageController(
    CaptureWebSocketServer server,
    MonoBehaviour host,
    IModLogger logger
) : IDisposable
{
    private Coroutine? _active;
    private SceneChangeOperation _change = new();
    private bool _cancelled;

    public bool IsBusy => _active != null;

    public void Cancel() => _cancelled = true;

    public void Dispose()
    {
        if (_active != null)
            host.StopCoroutine(_active);
        _active = null;
        _change.Dispose();
    }

    private void Send(object message) => server.Send(JsonConvert.SerializeObject(message));

    public void Error(string error, int step = 0) =>
        Send(
            new
            {
                type = "stage_error",
                step,
                error,
            }
        );

    public void Start(string json)
    {
        CaptureStageRequest? request;
        try
        {
            request = JsonConvert.DeserializeObject<CaptureStageRequest>(json);
        }
        catch (JsonException ex)
        {
            Error(ex.Message);
            return;
        }
        if (request == null)
            Error("Empty request");
        else if (request.Problem() is string problem)
            Error(problem);
        else
        {
            _cancelled = false;
            _active = host.StartCoroutine(Run(request));
        }
    }

    private IEnumerator Run(CaptureStageRequest request)
    {
        yield return null;
        int current = 0;
        string? failure = null;
        var create = Guarded(StageCharacter.Create(request.Character!), e => failure = e);
        while (failure == null && create.MoveNext())
            yield return create.Current;
        for (int i = 0; failure == null && i < request.Steps.Length; i++)
        {
            current = i + 1;
            if (_cancelled)
            {
                failure = "Cancelled.";
                break;
            }
            var step = request.Steps[i];
            var steps = Guarded(Perform(step, current), e => failure = e);
            while (failure == null && steps.MoveNext())
                yield return steps.Current;
            if (failure == null)
                Send(
                    new
                    {
                        type = "stage_step",
                        step = current,
                        done = step.Do,
                    }
                );
        }
        _active = null;
        if (failure != null)
        {
            logger.LogError($"Stage step {current}: {failure}");
            Error(failure, current);
        }
        else
            Send(new { type = "stage_complete" });
    }

    /// <summary>Run a coroutine and report its first exception, which Unity would only log.</summary>
    internal static IEnumerator Guarded(IEnumerator inner, Action<string> fail)
    {
        while (true)
        {
            object? value;
            try
            {
                if (!inner.MoveNext())
                    yield break;
                value = inner.Current;
            }
            catch (Exception ex)
            {
                var cause = ex is TargetInvocationException { InnerException: { } real }
                    ? real
                    : ex;
                fail(cause is StageException ? cause.Message : cause.ToString());
                yield break;
            }
            if (value is IEnumerator nested)
            {
                bool failed = false;
                var guarded = Guarded(nested, e =>
                {
                    failed = true;
                    fail(e);
                });
                while (guarded.MoveNext())
                    yield return guarded.Current;
                if (failed)
                    yield break;
            }
            else
                yield return value;
        }
    }

    private IEnumerator Perform(StageStep step, int number)
    {
        switch (step.Do)
        {
            case "travel":
                _change = new SceneChangeOperation();
                yield return _change.Run(
                    step.Scene,
                    Landscape.Point(step.At!),
                    step.Sun,
                    0f,
                    90f,
                    () => _cancelled
                );
                if (!_change.Loaded)
                    throw new StageException(_change.Error ?? $"Could not reach {step.Scene}.");
                yield return new WaitForSecondsRealtime(3f);
                StageActions.CloseTips();
                break;
            case "light":
                StageScene.SetLight(step.Hour, step.SunAngle);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "stand":
                StageActions.Stand(step);
                yield return new WaitForSecondsRealtime(1f);
                break;
            case "greet":
                StageActions.Target(step.Who, 5f);
                GameData.TextInput.Hail();
                yield return new WaitForSecondsRealtime(1f);
                break;
            case "say":
                GameData.TextInput.typed.text = step.Text;
                GameData.TextInput.CheckInput();
                yield return new WaitForSecondsRealtime(1f);
                break;
            case "give":
                StageActions.Give(step.Who, step.Item);
                yield return new WaitForSecondsRealtime(1f);
                break;
            case "accept":
                if (GameData.AHUI.ListWindow.activeInHierarchy)
                    GameData.AHUI.CommitItem();
                else if (GameData.TradeWindow.WindowParent.activeSelf)
                    GameData.TradeWindow.CompleteTrade();
                else
                    throw new StageException("No trade window is open.");
                yield return new WaitForSecondsRealtime(1f);
                break;
            case "use":
                yield return StageActions.Use(step.Item);
                break;
            case "open":
                StageWindows.Open(step.Window);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "select":
                StageActions.SelectSpell(step.Item);
                yield return new WaitForSecondsRealtime(0.3f);
                break;
            case "details":
                StageActions.ShowDetails(step.Item);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "level":
                StageFight.RaiseLevel(step.Level);
                break;
            case "carry":
                StageActions.Carry(step.Items, step.Count);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "smith":
                StageActions.Smith(step.Items);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "search":
                GameData.AHUI.Searchbox.text = step.Text;
                GameData.AHUI.UpdateSearch();
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "price":
                StageActions.Price(step.Item, step.Count);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "wear":
                StageFight.Wear(step.Items);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "enemies":
                yield return StageFight.PlaceEnemies(
                    step.Who,
                    step.Count,
                    step.Distance,
                    step.TurnedAway
                );
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "summon":
                yield return StageFight.Summon(step.Spell, step.Forward, step.Side);
                break;
            case "invite":
                yield return StageParty.Invite(step.Who, step.Forward, step.Side);
                break;
            case "inspect":
                GameData.InspectSim.InspectSim(StageParty.Member(step.Who));
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "click":
                StageWindows.Button(step.Text).GetComponent<Button>().onClick.Invoke();
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "song":
                yield return StageFight.Song(step.Items);
                break;
            case "fight":
                StageParty.Fight();
                break;
            case "hold":
                StageActions.Hold(step.Who);
                // The effects of an interrupted spell fade in the meantime.
                yield return new WaitForSecondsRealtime(6f);
                break;
            case "portals":
                yield return StageActions.OpenPortals(step.Items);
                break;
            case "finish":
                StageActions.FinishQuest(step.Quest);
                break;
            case "treasure":
                StageTreasure.Reveal(Landscape.Point(step.At!));
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "dig":
                StageTreasure.Dig();
                // The dirt that flies up settles in the meantime.
                yield return new WaitForSecondsRealtime(4f);
                break;
            case "guardians":
                yield return StageTreasure.CallGuardians(step.Items, step.Distance);
                break;
            case "fish":
                StageFishing.StandAtShore(Landscape.Point(step.At!), step.Bearing);
                yield return StageFight.PlaceEnemies("", 0, 0, false);
                yield return StageFishing.Cast();
                break;
            case "assign":
                foreach (string title in step.Items)
                    GameData.AssignQuest(StageActions.Quest(title).DBName);
                yield return new WaitForSecondsRealtime(0.5f);
                break;
            case "spawn":
                StageFight.SpawnAtHome(step.Who);
                yield return new WaitForSecondsRealtime(1f);
                break;
            case "kill":
                yield return StageFight.Kill(step.Who);
                break;
            case "screen":
                Screen.SetResolution(step.Size![0], step.Size[1], false);
                StagePicture.Scale = 1;
                yield return new WaitForSecondsRealtime(2f);
                if (Screen.width != step.Size[0] || Screen.height != step.Size[1])
                    throw new StageException($"The window is {Screen.width} x {Screen.height}.");
                break;
            case "guide":
                StageGuide.Show(step);
                yield return new WaitForSecondsRealtime(2f);
                break;
            case "close":
                StageWindows.CloseAll();
                yield return new WaitForSecondsRealtime(0.3f);
                break;
            case "wait":
                yield return new WaitForSecondsRealtime(step.Seconds);
                break;
            case "picture":
                StageActions.CloseTips();
                yield return StagePicture.Take(step, result =>
                    Send(
                        new
                        {
                            type = "stage_picture",
                            step = number,
                            path = step.OutputPath,
                            result,
                        }
                    )
                );
                break;
        }
        if (SceneManager.GetActiveScene().name is "Menu" or "LoadScene")
            throw new StageException("The character is no longer in the world.");
        if (!GameData.PlayerControl.Myself.Alive)
            throw new StageException("The character died.");
    }
}

/// <summary>A reason that the person who wrote the recipe can act on.</summary>
internal sealed class StageException(string message) : Exception(message);
