using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace OneMoreFloor.Game.Characters
{
    /// <summary>One problem the fit check found: what, where, in which pose, and how bad.</summary>
    public readonly struct FitIssue
    {
        public readonly string Item;
        public readonly FitPose Pose;
        public readonly FitIssueKind Kind;
        public readonly float Amount;      // millimetres for Clip/Layer/Joint, a length ratio for Stretch
        public readonly int Vertices;
        /// <summary>Where (world space, in that pose): up to <see cref="FitChecker.MaxPoints"/> of the offending vertices.</summary>
        public readonly Vector3[] Points;

        public FitIssue(string item, FitPose pose, FitIssueKind kind, float amount, int vertices, Vector3[] points = null)
        {
            Points = points ?? Array.Empty<Vector3>();
            Item = item;
            Pose = pose;
            Kind = kind;
            Amount = amount;
            Vertices = vertices;
        }

        public override string ToString() => Kind == FitIssueKind.Stretch
            ? $"{Item} {Kind} x{Amount:0.00} ({Vertices} edges) in {Pose}"
            : $"{Item} {Kind} {Amount:0.0} mm ({Vertices} verts) in {Pose}";
    }

    public enum FitIssueKind
    {
        /// <summary>Visible skin (or hair under a hat) comes through the item.</summary>
        Clip,
        /// <summary>An inner layer comes through an outer one (pants through a shirt, a shirt through a scarf).</summary>
        Layer,
        /// <summary>The item folds deep into the body at a joint (hidden by the clothes now, but a sign of a bad bend).</summary>
        Joint,
        /// <summary>The item's or the body's edges stretch or squash far more than cloth or skin would.</summary>
        Stretch,
    }

    /// <summary>A pose to check: a clip at a time, or a set of Humanoid muscle values. Name is an id (the
    /// switcher shows it through the Dev string table, char_pose_*); a clip pose is named after its clip.</summary>
    public sealed class FitPose
    {
        public string Name;
        public AnimationClip Clip;
        public float Time;
        public int Sample;
        public int Samples;

        public override string ToString() => Clip != null ? $"{Name} {Sample}/{Samples}" : Name;
        public Dictionary<string, float> Muscles;

        /// <summary>Range-of-motion poses that push every joint clothes cross: arms up/down/forward, elbows and
        /// knees bent, a stride, a twist and lean, and the head turned and nodded.</summary>
        public static List<FitPose> RangeOfMotion() => new List<FitPose>
        {
            Muscle("rest"),
            Muscle("arms_up", ("Left Arm Down-Up", 1f), ("Right Arm Down-Up", 1f), ("Left Shoulder Down-Up", 1f),
                ("Right Shoulder Down-Up", 1f)),
            Muscle("arms_down", ("Left Arm Down-Up", -1f), ("Right Arm Down-Up", -1f)),
            Muscle("arms_forward", ("Left Arm Front-Back", 1f), ("Right Arm Front-Back", 1f), ("Left Arm Down-Up", 0.2f),
                ("Right Arm Down-Up", 0.2f), ("Left Forearm Stretch", -0.7f), ("Right Forearm Stretch", -0.7f)),
            Muscle("squat", ("Left Upper Leg Front-Back", 1f), ("Right Upper Leg Front-Back", 1f),
                ("Left Lower Leg Stretch", -1f), ("Right Lower Leg Stretch", -1f), ("Spine Front-Back", 0.6f)),
            Muscle("stride", ("Left Upper Leg Front-Back", 0.9f), ("Right Upper Leg Front-Back", -0.9f),
                ("Left Lower Leg Stretch", -0.5f), ("Left Arm Front-Back", -0.7f), ("Right Arm Front-Back", 0.7f),
                ("Left Arm Down-Up", -0.6f), ("Right Arm Down-Up", -0.6f)),
            Muscle("twist", ("Spine Twist Left-Right", 1f), ("Chest Twist Left-Right", 1f),
                ("Spine Left-Right", 1f), ("Chest Left-Right", 1f), ("Left Arm Down-Up", -0.6f), ("Right Arm Down-Up", -0.6f)),
            Muscle("head_turned", ("Head Turn Left-Right", 0.7f), ("Neck Turn Left-Right", 0.7f), ("Head Nod Down-Up", -0.7f),
                ("Neck Nod Down-Up", -0.7f), ("Left Arm Down-Up", -0.6f), ("Right Arm Down-Up", -0.6f)),
            Muscle("head_up", ("Head Nod Down-Up", 0.7f), ("Neck Nod Down-Up", 0.7f), ("Head Turn Left-Right", -0.7f),
                ("Neck Turn Left-Right", -0.7f), ("Left Arm Down-Up", -0.6f), ("Right Arm Down-Up", -0.6f)),
        };

        public static FitPose Muscle(string name, params (string muscle, float value)[] values) =>
            new FitPose { Name = name, Muscles = values.ToDictionary(v => v.muscle, v => v.value) };

        /// <summary>A clip sampled at a few evenly spaced times.</summary>
        public static IEnumerable<FitPose> Sampled(AnimationClip clip, int samples)
        {
            for (int i = 0; i < samples; i++)
                yield return new FitPose
                {
                    Name = clip.name,
                    Clip = clip,
                    Sample = i + 1,
                    Samples = samples,
                    Time = clip.length * i / samples,
                };
        }
    }

    public sealed class FitReport
    {
        public readonly List<FitIssue> Issues = new List<FitIssue>();
        public int PosesChecked;
        public bool Clean => Issues.Count == 0;

        /// <summary>The worst issue per item and kind.</summary>
        public IEnumerable<FitIssue> Worst() => Issues
            .GroupBy(i => (i.Item, i.Kind))
            .Select(g => g.OrderByDescending(i => i.Amount).First())
            .OrderBy(i => i.Item).ThenBy(i => i.Kind);
    }

    /// <summary>
    /// Checks a built character for clipping and bad bends in many poses. Each gear vertex knows the body-template
    /// vertex it was fitted to (UV set 2), so in every pose its height above the skin is measured straight along the
    /// skin's normal: below zero means it has gone inside. Layers are compared the same way (a shirt must stay above
    /// the pants, a scarf above the shirt). Edge lengths against the rest pose catch over-stretching at joints.
    /// </summary>
    public static class FitChecker
    {
        private static readonly GearSlot[] LayerOrder = { GearSlot.Pants, GearSlot.Shirt, GearSlot.Scarf };
        private const float MinEdge = 0.003f;
        public const int MaxPoints = 400;
        private const float OutsideFacing = 0.25f;

        public static FitReport Check(CharacterBuilder builder, IEnumerable<FitPose> poses)
        {
            var catalog = builder.Catalog;
            var report = new FitReport();
            EdgeCache.Clear();
            NearEdgeCache.Clear();
            var animator = builder.Animator;
            var body = CharacterBuilder.FindRenderer(builder.Body, "Body");
            var hidden = new HashSet<int>();
            foreach (var slot in new[] { GearSlot.Shirt, GearSlot.Pants })
            {
                var item = catalog.Item(builder.Look.Get(slot));
                if (item != null)
                    hidden.UnionWith(item.hidden);
            }

            var gear = new List<(GearSlot slot, string item, SkinnedMeshRenderer r, int[] ids)>();
            foreach (GearSlot slot in Enum.GetValues(typeof(GearSlot)))
            {
                var go = builder.Worn(slot);
                if (go == null)
                    continue;
                foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>())
                    gear.Add((slot, go.name, r, slot == GearSlot.Pet ? null : TemplateIds(r.sharedMesh)));
            }
            int[] bodyIds = TemplateIds(body.sharedMesh);
            int idCount = bodyIds.Max() + 1;
            var bodyFirst = new int[idCount];
            for (int i = 0; i < idCount; i++)
                bodyFirst[i] = -1;
            for (int i = 0; i < bodyIds.Length; i++)
                if (bodyFirst[bodyIds[i]] < 0)
                    bodyFirst[bodyIds[i]] = i;
            // Template vertices on the neck: there, a collar over a neck wrap or a wrap over a collar is a styling
            // choice (a bandana knotted under a collar), so layer order isn't checked.
            var neck = new bool[idCount];
            var weights = body.sharedMesh.boneWeights;
            for (int i = 0; i < bodyIds.Length && i < weights.Length; i++)
            {
                string top = body.bones[weights[i].boneIndex0].name;
                if (top == "Neck" || top == "Head")
                    neck[bodyIds[i]] = true;
            }

            var handler = new HumanPoseHandler(animator.avatar, animator.transform);
            var savedPose = new HumanPose();
            handler.GetHumanPose(ref savedPose);
            var muscleIndex = new Dictionary<string, int>();
            for (int i = 0; i < HumanTrait.MuscleCount; i++)
                muscleIndex[HumanTrait.MuscleName[i]] = i;
            var graph = PlayableGraph.Create("FitCheck");
            graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            var output = AnimationPlayableOutput.Create(graph, "Out", animator);
            var baked = new Mesh();
            var restLengths = new Dictionary<SkinnedMeshRenderer, float[]>();
            var parts = gear.Select(g => g.r).Append(body).ToList();
            float tol = catalog.clipToleranceMm / 1000f;
            float jointDepth = catalog.jointDepthMm / 1000f;
            bool rested = false;
            try
            {
                foreach (var pose in poses)
                {
                    ApplyPose(pose, animator, handler, graph, output, muscleIndex, savedPose);
                    report.PosesChecked++;
                    var bodyPos = Bake(body, baked, out var bodyNormal);
                    var offsets = new Dictionary<GearSlot, float[]>();
                    foreach (var (slot, item, r, ids) in gear)
                    {
                        var pos = Bake(r, baked, out var normal);
                        if (ids == null)
                        {
                            CheckPet(report, item, pose, pos, bodyPos, bodyNormal, tol);
                            continue;
                        }
                        var layer = offsets.TryGetValue(slot, out var l) ? l : offsets[slot] = Filled(idCount, float.NegativeInfinity);
                        var edge = NearEdge(r.sharedMesh);
                        int clip = 0, deep = 0;
                        float clipMax = 0, deepMax = 0;
                        var clipAt = new List<Vector3>();
                        var deepAt = new List<Vector3>();
                        var d = new float[pos.Length];
                        for (int v = 0; v < pos.Length; v++)
                        {
                            int id = ids[v];
                            int b = id < idCount ? bodyFirst[id] : -1;
                            if (b < 0)
                                continue;
                            d[v] = Vector3.Dot(pos[v] - bodyPos[b], bodyNormal[b]);
                            // Only the outside of an item can show a clip: the inner side of a thick item (a
                            // scarf's loop against the neck, a hat's rim lip) faces the body and is never seen.
                            if (Vector3.Dot(normal[v], bodyNormal[b]) < OutsideFacing)
                                continue;
                            // Layers compare the garments' main surfaces; trims (a collar, buttons) may sit over
                            // or under the next layer, as a bandana is knotted under a collar.
                            // Near a garment's opening (neckline, hem, cuff) either layer may sit on top: a scarf
                            // passes under a collar at the back of the neck. Openings don't set the layer's height.
                            if (r.name == item && !edge[v])
                                layer[id] = Mathf.Max(layer[id], d[v]);
                            if (hidden.Contains(id) && slot != GearSlot.Hat && slot != GearSlot.Scarf)
                            {
                                if (d[v] < -jointDepth) { deep++; deepMax = Mathf.Max(deepMax, -d[v]); if (deepAt.Count < MaxPoints) deepAt.Add(pos[v]); }
                            }
                            else if (d[v] < -tol)
                            {
                                clip++;
                                clipMax = Mathf.Max(clipMax, -d[v]);
                                if (clipAt.Count < MaxPoints) clipAt.Add(pos[v]);
                            }
                        }
                        if (clip > 0)
                            report.Issues.Add(new FitIssue(Name(item, r), pose, FitIssueKind.Clip, clipMax * 1000f, clip, clipAt.ToArray()));
                        if (deep > 0)
                            report.Issues.Add(new FitIssue(Name(item, r), pose, FitIssueKind.Joint, deepMax * 1000f, deep, deepAt.ToArray()));
                    }
                    CheckLayers(report, pose, builder, gear, bodyFirst, bodyPos, bodyNormal, offsets, tol, neck);
                    // Edge stretch against the first pose (the rest pose when the list starts with it).
                    foreach (var r in parts)
                    {
                        var pos = r == body ? bodyPos : Bake(r, baked, out _);
                        var lengths = EdgeLengths(r.sharedMesh, pos);
                        if (!rested)
                        {
                            restLengths[r] = lengths;
                            continue;
                        }
                        var rest = restLengths[r];
                        int bad = 0;
                        float worst = 1;
                        var at = new List<Vector3>();
                        var edges = EdgeCache[r.sharedMesh];
                        // Only stretching counts: cloth and skin squashed at a bend just fold. Tiny edges (button
                        // rims, fringe) are skipped: a fraction of a millimetre moving makes a large ratio there.
                        for (int e = 0; e < lengths.Length; e++)
                        {
                            if (rest[e] < MinEdge)
                                continue;
                            float ratio = lengths[e] / rest[e];
                            if (ratio > catalog.stretchLimit)
                            {
                                bad++;
                                worst = Mathf.Max(worst, ratio);
                                if (at.Count < MaxPoints) at.Add((pos[edges[2 * e]] + pos[edges[2 * e + 1]]) * 0.5f);
                            }
                        }
                        if (bad > 0)
                        {
                            string who = r == body ? "Body" : Name(gear.First(g => g.r == r).item, r);
                            report.Issues.Add(new FitIssue(who, pose, FitIssueKind.Stretch, worst, bad, at.ToArray()));
                        }
                    }
                    rested = true;
                }
            }
            finally
            {
                graph.Destroy();
                handler.SetHumanPose(ref savedPose);
                handler.Dispose();
                UnityEngine.Object.DestroyImmediate(baked);
            }
            return report;
        }

        private static string Name(string item, SkinnedMeshRenderer r) => r.name == item ? item : $"{item}/{r.name}";

        private static void ApplyPose(FitPose pose, Animator animator, HumanPoseHandler handler, PlayableGraph graph,
            AnimationPlayableOutput output, Dictionary<string, int> muscleIndex, HumanPose saved)
        {
            if (pose.Clip != null)
            {
                var playable = AnimationClipPlayable.Create(graph, pose.Clip);
                playable.SetApplyFootIK(false);
                playable.SetTime(pose.Time);
                output.SetSourcePlayable(playable);
                graph.Evaluate(0);
                playable.Destroy();
                return;
            }
            var human = new HumanPose
            {
                bodyPosition = saved.bodyPosition,
                bodyRotation = saved.bodyRotation,
                muscles = new float[HumanTrait.MuscleCount],
            };
            foreach (var (name, value) in pose.Muscles)
                if (muscleIndex.TryGetValue(name, out int i))
                    human.muscles[i] = value;
            handler.SetHumanPose(ref human);
        }

        private static void CheckLayers(FitReport report, FitPose pose, CharacterBuilder builder,
            List<(GearSlot slot, string item, SkinnedMeshRenderer r, int[] ids)> gear, int[] bodyFirst,
            Vector3[] bodyPos, Vector3[] bodyNormal, Dictionary<GearSlot, float[]> offsets, float tol, bool[] neck)
        {
            for (int outer = 1; outer < LayerOrder.Length; outer++)
            {
                var outerSlot = LayerOrder[outer];
                foreach (var (slot, item, r, ids) in gear)
                {
                    if (slot != outerSlot || ids == null || r.name != item)
                        continue;
                    var pos = Bake(r, new Mesh(), out var normal, destroy: true);
                    var edge = NearEdge(r.sharedMesh);
                    int bad = 0;
                    float worst = 0;
                    var at = new List<Vector3>();
                    for (int inner = 0; inner < outer; inner++)
                    {
                        if (!offsets.TryGetValue(LayerOrder[inner], out var under))
                            continue;
                        for (int v = 0; v < pos.Length; v++)
                        {
                            int id = ids[v];
                            if (id >= under.Length || float.IsNegativeInfinity(under[id]) || bodyFirst[id] < 0 || neck[id])
                                continue;
                            // An item's edge may tuck under the layer below (a bandana's sides under an open collar,
                            // a hem's last row): only the item's body counts.
                            if (edge[v] || Vector3.Dot(normal[v], bodyNormal[bodyFirst[id]]) < OutsideFacing)
                                continue;
                            float d = Vector3.Dot(pos[v] - bodyPos[bodyFirst[id]], bodyNormal[bodyFirst[id]]);
                            float gap = under[id] - d;
                            if (gap > tol)
                            {
                                bad++;
                                worst = Mathf.Max(worst, gap);
                                if (at.Count < MaxPoints) at.Add(pos[v]);
                            }
                        }
                    }
                    if (bad > 0)
                        report.Issues.Add(new FitIssue(Name(item, r), pose, FitIssueKind.Layer, worst * 1000f, bad, at.ToArray()));
                }
            }
        }

        /// <summary>Pets: no part may sink into the body (nearest body vertex, along its normal).</summary>
        private static void CheckPet(FitReport report, string item, FitPose pose, Vector3[] pos, Vector3[] bodyPos,
            Vector3[] bodyNormal, float tol)
        {
            var centre = Vector3.zero;
            foreach (var p in pos)
                centre += p;
            centre /= Mathf.Max(1, pos.Length);
            var near = new List<int>();
            for (int i = 0; i < bodyPos.Length; i++)
                if ((bodyPos[i] - centre).sqrMagnitude < 0.09f)
                    near.Add(i);
            if (near.Count == 0)
                return;
            int bad = 0;
            float worst = 0;
            var at = new List<Vector3>();
            for (int v = 0; v < pos.Length; v += 2)
            {
                int best = near[0];
                float bestD = float.MaxValue;
                foreach (int i in near)
                {
                    float dd = (bodyPos[i] - pos[v]).sqrMagnitude;
                    if (dd < bestD) { bestD = dd; best = i; }
                }
                float d = Vector3.Dot(pos[v] - bodyPos[best], bodyNormal[best]);
                if (d < -tol * 2)
                {
                    bad++;
                    worst = Mathf.Max(worst, -d);
                    if (at.Count < MaxPoints) at.Add(pos[v]);
                }
            }
            if (bad > 0)
                report.Issues.Add(new FitIssue(item, pose, FitIssueKind.Clip, worst * 1000f, bad, at.ToArray()));
        }

        private static Vector3[] Bake(SkinnedMeshRenderer r, Mesh mesh, out Vector3[] normals, bool destroy = false)
        {
            r.BakeMesh(mesh, true);
            var m = r.transform.localToWorldMatrix;
            var v = mesh.vertices;
            normals = mesh.normals;
            for (int i = 0; i < v.Length; i++)
                v[i] = m.MultiplyPoint3x4(v[i]);
            for (int i = 0; i < normals.Length; i++)
                normals[i] = m.MultiplyVector(normals[i]).normalized;
            if (destroy)
                UnityEngine.Object.DestroyImmediate(mesh);
            return v;
        }

        public static int[] TemplateIds(Mesh mesh)
        {
            var uv = new List<Vector2>();
            mesh.GetUVs(1, uv);
            var ids = new int[mesh.vertexCount];
            for (int i = 0; i < ids.Length; i++)
                ids[i] = i < uv.Count ? Mathf.RoundToInt(uv[i].x) : -1;
            return ids;
        }

        private static float[] Filled(int n, float value)
        {
            var a = new float[n];
            for (int i = 0; i < n; i++)
                a[i] = value;
            return a;
        }

        private static readonly Dictionary<Mesh, int[]> EdgeCache = new Dictionary<Mesh, int[]>();
        private static readonly Dictionary<Mesh, bool[]> NearEdgeCache = new Dictionary<Mesh, bool[]>();
        private const int EdgeRings = 2;

        /// <summary>Vertices on or within <see cref="EdgeRings"/> rings of an open edge of the mesh (vertices welded by
        /// position first, so UV seams don't count as edges).</summary>
        private static bool[] NearEdge(Mesh mesh)
        {
            if (NearEdgeCache.TryGetValue(mesh, out var near))
                return near;
            var v = mesh.vertices;
            var weld = new int[v.Length];
            var first = new Dictionary<Vector3Int, int>();
            for (int i = 0; i < v.Length; i++)
            {
                var key = Vector3Int.RoundToInt(v[i] * 20000f);
                if (!first.TryGetValue(key, out weld[i]))
                    first[key] = weld[i] = i;
            }
            var tris = mesh.triangles;
            var count = new Dictionary<long, int>();
            var links = new Dictionary<int, HashSet<int>>();
            for (int t = 0; t < tris.Length; t += 3)
                for (int k = 0; k < 3; k++)
                {
                    int a = weld[tris[t + k]], b = weld[tris[t + (k + 1) % 3]];
                    long key = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                    count[key] = count.TryGetValue(key, out int c) ? c + 1 : 1;
                    (links.TryGetValue(a, out var la) ? la : links[a] = new HashSet<int>()).Add(b);
                    (links.TryGetValue(b, out var lb) ? lb : links[b] = new HashSet<int>()).Add(a);
                }
            var flagged = new HashSet<int>();
            foreach (var pair in count)
                if (pair.Value == 1)
                {
                    flagged.Add((int)(pair.Key >> 32));
                    flagged.Add((int)(pair.Key & 0xffffffff));
                }
            for (int ring = 0; ring < EdgeRings; ring++)
            {
                var grow = new List<int>();
                foreach (int a in flagged)
                    if (links.TryGetValue(a, out var l))
                        grow.AddRange(l);
                flagged.UnionWith(grow);
            }
            near = new bool[v.Length];
            for (int i = 0; i < v.Length; i++)
                near[i] = flagged.Contains(weld[i]);
            NearEdgeCache[mesh] = near;
            return near;
        }

        private static float[] EdgeLengths(Mesh mesh, Vector3[] pos)
        {
            if (!EdgeCache.TryGetValue(mesh, out var edges))
            {
                var set = new HashSet<long>();
                var list = new List<int>();
                var tris = mesh.triangles;
                for (int t = 0; t < tris.Length; t += 3)
                    for (int k = 0; k < 3; k++)
                    {
                        int a = tris[t + k], b = tris[t + (k + 1) % 3];
                        long key = a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
                        if (set.Add(key)) { list.Add(a); list.Add(b); }
                    }
                edges = list.ToArray();
                EdgeCache[mesh] = edges;
            }
            var lengths = new float[edges.Length / 2];
            for (int e = 0; e < lengths.Length; e++)
                lengths[e] = Vector3.Distance(pos[edges[2 * e]], pos[edges[2 * e + 1]]);
            return lengths;
        }
    }
}
