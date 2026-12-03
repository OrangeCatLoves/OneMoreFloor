using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace OneMoreFloor.Tests.EditMode.RoomChecks
{
    /// <summary>
    /// Finds z-fighting: two visible surfaces built into the same plane where they overlap, so the screen flickers
    /// between them as the camera moves (owner, 4 Dec 2026: the lift doorway's gold lining sat flush with the wall).
    /// Same-side surfaces fight; back-to-back surfaces fight only when one of them is double-sided.
    /// The game's depth buffer is 32-bit float (URP's default on desktop), which tells surfaces apart from about
    /// 0.005 mm at 40 m, so only surfaces built into the same plane fight. Those measure under 0.005 mm apart
    /// (rounding); the check flags surfaces less than 0.02 mm and 0.25 degrees apart where they overlap.
    /// Deliberate gaps in the build scripts are 2 mm or more.
    /// </summary>
    public static class SurfaceFights
    {
        private const float SamePlane = 0.00002f;  // metres between the two surfaces where they overlap
        private const float MaxAngle = 0.25f;      // degrees between the two surfaces
        private const float RealOverlap = 0.002f;  // overlaps thinner than this (touching edges) don't count
        private const float OffsetBin = 0.1f;      // coarse grouping of planes by offset; each pair is then measured
        private const float Slack = 0.0005f;       // bounding boxes of flat triangles are padded by this much

        private struct Triangle
        {
            public int Owner;
            public Vector3 A, B, C, Normal;
            public bool TwoSided;
            public Vector3 Min, Max;
        }

        public sealed class Fight
        {
            public string First;
            public string Second;
            public bool BackToBack;
            public int Count;
            public Vector3 Facing;   // the first surface's outward direction
            public Bounds Where;     // the area where the two surfaces overlap
            public string Sample;    // one fighting pair of triangles, corner by corner, and how far apart they are

            public override string ToString() =>
                $"{Count} x {First} + {Second}{(BackToBack ? " (back to back, double-sided)" : string.Empty)}, facing {Facing:F2}, at {Where.min:F3}..{Where.max:F3}";
        }

        /// <summary>Every pair of objects whose surfaces fight, most fighting triangles first. Optionally only inside a region.</summary>
        public static List<Fight> Find(Scene scene, Bounds? only = null)
        {
            var names = new List<string>();
            var triangles = new List<Triangle>();
            foreach (MeshRenderer renderer in RoomSurvey.AllTransforms(scene).Select(t => t.GetComponent<MeshRenderer>()).Where(r => r != null && r.enabled && r.gameObject.activeInHierarchy))
            {
                if (renderer.name.StartsWith("COL_") || (only.HasValue && !renderer.bounds.Intersects(only.Value)))
                    continue;
                MeshFilter filter = renderer.GetComponent<MeshFilter>();
                if (filter == null || filter.sharedMesh == null)
                    continue;
                Mesh mesh = filter.sharedMesh;
                Vector3[] vertices = mesh.vertices;
                Transform t = renderer.transform;
                int owner = names.Count;
                names.Add(renderer.name);
                for (int sub = 0; sub < mesh.subMeshCount; sub++)
                {
                    Material material = sub < renderer.sharedMaterials.Length ? renderer.sharedMaterials[sub] : null;
                    bool twoSided = material != null && material.HasProperty("_Cull") && Mathf.Approximately(material.GetFloat("_Cull"), 0f);
                    int[] indices = mesh.GetTriangles(sub);
                    for (int i = 0; i < indices.Length; i += 3)
                    {
                        Vector3 a = t.TransformPoint(vertices[indices[i]]), b = t.TransformPoint(vertices[indices[i + 1]]), c = t.TransformPoint(vertices[indices[i + 2]]);
                        Vector3 n = Vector3.Cross(b - a, c - a);
                        if (n.sqrMagnitude < 1e-12f)
                            continue;
                        var tri = new Triangle { Owner = owner, A = a, B = b, C = c, Normal = n.normalized, TwoSided = twoSided, Min = Vector3.Min(a, Vector3.Min(b, c)), Max = Vector3.Max(a, Vector3.Max(b, c)) };
                        if (only.HasValue && !new Bounds((tri.Min + tri.Max) / 2, tri.Max - tri.Min + Vector3.one * 0.001f).Intersects(only.Value))
                            continue;
                        triangles.Add(tri);
                    }
                }
            }

            // Group triangles by plane: the line the normal lies on (either way round) and the plane's offset along
            // that line's rounded direction, in coarse bins. Each triangle goes into two neighbouring offset bins,
            // so any two triangles whose offsets differ by less than a bin share one.
            var planes = new Dictionary<(int, int, int, long), List<int>>();
            for (int i = 0; i < triangles.Count; i++)
            {
                Vector3 n = triangles[i].Normal;
                Vector3 m = n.x + n.y * 0.31f + n.z * 0.17f >= 0 ? n : -n;
                var direction = (Mathf.RoundToInt(m.x * 40f), Mathf.RoundToInt(m.y * 40f), Mathf.RoundToInt(m.z * 40f));
                Vector3 reference = new Vector3(direction.Item1, direction.Item2, direction.Item3).normalized;
                Vector3 centre = (triangles[i].A + triangles[i].B + triangles[i].C) / 3f;
                long offset = (long)Math.Floor(Vector3.Dot(reference, centre) / OffsetBin);
                for (long bin = offset; bin <= offset + 1; bin++)
                {
                    var key = (direction.Item1, direction.Item2, direction.Item3, bin);
                    if (!planes.TryGetValue(key, out List<int> list))
                        planes[key] = list = new List<int>();
                    list.Add(i);
                }
            }

            float sameDirection = Mathf.Cos(MaxAngle * Mathf.Deg2Rad);
            var fights = new Dictionary<string, Fight>();
            var seen = new HashSet<long>();
            foreach (List<int> group in planes.Values)
            {
                if (group.Count < 2)
                    continue;
                // Sweep along x so only triangles whose x ranges overlap are compared.
                group.Sort((p, q) => triangles[p].Min.x.CompareTo(triangles[q].Min.x));
                for (int x = 0; x < group.Count; x++)
                {
                    Triangle p = triangles[group[x]];
                    for (int y = x + 1; y < group.Count; y++)
                    {
                        Triangle q = triangles[group[y]];
                        if (q.Min.x > p.Max.x + Slack)
                            break;
                        if (q.Min.y > p.Max.y + Slack || p.Min.y > q.Max.y + Slack || q.Min.z > p.Max.z + Slack || p.Min.z > q.Max.z + Slack)
                            continue;
                        long pair = ((long)Math.Min(group[x], group[y]) << 32) | (uint)Math.Max(group[x], group[y]);
                        if (!seen.Add(pair))
                            continue;

                        float cos = Vector3.Dot(p.Normal, q.Normal);
                        bool backToBack = cos < 0f;
                        if (Mathf.Abs(cos) < sameDirection || (backToBack && !p.TwoSided && !q.TwoSided))
                            continue;
                        if (p.Owner == q.Owner && SharesCorner(p, q))
                            continue;

                        // How far apart the two surfaces are where they meet: each plane's height at the middle of the overlap.
                        Vector3 low = Vector3.Max(p.Min, q.Min), high = Vector3.Min(p.Max, q.Max);
                        Vector3 middle = (low + high) / 2f;
                        Vector3 qNormal = backToBack ? -q.Normal : q.Normal;
                        float gap = Mathf.Abs(Vector3.Dot(p.Normal, middle - p.A) - Vector3.Dot(qNormal, middle - q.A));
                        if (gap > SamePlane || !Overlap(p, q))
                            continue;

                        string first = names[p.Owner], second = names[q.Owner];
                        if (string.CompareOrdinal(first, second) > 0)
                            (first, second) = (second, first);
                        string key = first + "|" + second + "|" + backToBack;
                        var where = new Bounds(middle, Vector3.Max(high - low, Vector3.zero));
                        if (fights.TryGetValue(key, out Fight fight))
                        {
                            fight.Count++;
                            fight.Where.Encapsulate(where);
                        }
                        else
                        {
                            fights[key] = new Fight
                            {
                                First = first, Second = second, BackToBack = backToBack, Count = 1, Facing = p.Normal, Where = where,
                                Sample = $"{p.A:F3} {p.B:F3} {p.C:F3} / {q.A:F3} {q.B:F3} {q.C:F3}; {gap * 1000f:F3} mm and {Vector3.Angle(p.Normal, qNormal):F2} degrees apart",
                            };
                        }
                    }
                }
            }
            return fights.Values.OrderByDescending(f => f.Count).ToList();
        }

        private static bool SharesCorner(Triangle p, Triangle q)
        {
            foreach (Vector3 u in new[] { p.A, p.B, p.C })
                foreach (Vector3 v in new[] { q.A, q.B, q.C })
                    if ((u - v).sqrMagnitude < 1e-8f)
                        return true;
            return false;
        }

        // The two triangles, flattened onto the first one's plane, overlap by more than RealOverlap (separating axis test).
        private static bool Overlap(Triangle p, Triangle q)
        {
            Vector3 n = p.Normal;
            Vector3 u = Vector3.Cross(n, Mathf.Abs(n.y) < 0.9f ? Vector3.up : Vector3.right).normalized;
            Vector3 v = Vector3.Cross(n, u);
            Vector2[] a = { Flat(p.A, u, v), Flat(p.B, u, v), Flat(p.C, u, v) };
            Vector2[] b = { Flat(q.A, u, v), Flat(q.B, u, v), Flat(q.C, u, v) };
            return !Separated(a, b) && !Separated(b, a);
        }

        private static Vector2 Flat(Vector3 point, Vector3 u, Vector3 v) => new Vector2(Vector3.Dot(point, u), Vector3.Dot(point, v));

        private static bool Separated(Vector2[] edges, Vector2[] other)
        {
            for (int i = 0; i < 3; i++)
            {
                Vector2 e = edges[(i + 1) % 3] - edges[i];
                var axis = new Vector2(-e.y, e.x);
                if (axis.sqrMagnitude < 1e-12f)
                    continue;
                axis.Normalize();
                float minA = float.MaxValue, maxA = float.MinValue, minB = float.MaxValue, maxB = float.MinValue;
                foreach (Vector2 point in edges) { float d = Vector2.Dot(point, axis); minA = Mathf.Min(minA, d); maxA = Mathf.Max(maxA, d); }
                foreach (Vector2 point in other) { float d = Vector2.Dot(point, axis); minB = Mathf.Min(minB, d); maxB = Mathf.Max(maxB, d); }
                if (Mathf.Min(maxA, maxB) - Mathf.Max(minA, minB) < RealOverlap)
                    return true;
            }
            return false;
        }
    }
}
