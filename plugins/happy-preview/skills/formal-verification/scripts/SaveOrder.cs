#:property PublishAot=false
#:property NuGetAudit=false

using System;
using System.Collections.Generic;
using System.Linq;

const int requests = 3;
if (args is not ([] or ["--broken"]))
{
    Console.Error.WriteLine("Usage: dotnet run --file SaveOrder.cs -- [--broken]");
    return 2;
}

bool broken = args.Length == 1;
var schedules = new HashSet<string>();
int violations = 0, shortest = int.MaxValue;
string? first = null;
foreach (var order in Orders(0, []))
{
    if (!schedules.Add(string.Join(",", order.Select(step => step.Start ? step.Id : -step.Id))))
        throw new InvalidOperationException("Duplicate schedule");
    var store = new SaveStore(broken);
    var pending = new Dictionary<int, Snapshot>();
    var completed = new List<Snapshot> { Snapshot.Empty };
    var trace = new List<string>();
    bool failed = false;
    foreach (var step in order)
    {
        if (step.Start)
        {
            pending.Add(step.Id, store.Begin($"value-{step.Id}"));
        }
        else
        {
            store.Complete(pending[step.Id]);
            completed.Add(new Snapshot(step.Id, $"value-{step.Id}"));
            pending.Remove(step.Id);
        }

        var actual = store.Read();
        var expected = completed.MaxBy(item => item.Version)!;
        trace.Add($"{(step.Start ? "start" : "finish")}({step.Id})");
        if (expected == actual) continue;
        if (trace.Count < shortest)
        {
            shortest = trace.Count;
            first = $"{string.Join(" -> ", trace)}: expected {expected}, observed {actual}";
        }
        failed = true;
        break;
    }
    if (failed) violations++;
}

Console.WriteLine($"requests={requests} schedules={schedules.Count} violations={violations}");
if (schedules.Count != 15) throw new InvalidOperationException("Incomplete schedule enumeration");
if (first != null) Console.WriteLine(first);
return violations == 0 ? 0 : 1;

static IEnumerable<Step[]> Orders(int started, Step[] prefix)
{
    if (prefix.Length == 2 * requests)
    {
        yield return prefix;
        yield break;
    }

    for (int id = 1; id <= started; id++)
    {
        var finish = new Step(false, id);
        if (prefix.Contains(finish)) continue;
        foreach (var order in Orders(started, [.. prefix, finish]))
            yield return order;
    }
    if (started < requests)
        foreach (var order in Orders(started + 1, [.. prefix, new Step(true, started + 1)]))
            yield return order;
}

readonly record struct Step(bool Start, int Id);

sealed record Snapshot(int Version, string Value)
{
    public static readonly Snapshot Empty = new(0, "");
}

sealed class SaveStore(bool broken)
{
    private readonly object gate = new();
    private int issued;
    private Snapshot current = Snapshot.Empty;

    public Snapshot Begin(string value)
    {
        lock (gate) return new Snapshot(++issued, value);
    }

    public void Complete(Snapshot prepared)
    {
        lock (gate)
        {
            if (broken || prepared.Version > current.Version)
                current = prepared;
        }
    }

    public Snapshot Read()
    {
        lock (gate) return current;
    }
}
